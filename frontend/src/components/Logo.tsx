import type { ReactNode } from 'react';

export const APP_NAME = 'Health Insurance Chatbot';

// The app glyph from the brand icon family: a plus built from two bars and the signal dot on its baseline
export function LogoMark({ size = 28 }: { size?: number }): ReactNode {
  return (
    <svg
      viewBox="192 288 640 448"
      height={size}
      width={Math.round((size * 640) / 448)}
      className="block flex-none"
      aria-hidden="true"
      data-testid="logo-mark"
    >
      <rect x="352" y="288" width="128" height="448" fill="var(--text)" />
      <rect x="192" y="448" width="448" height="128" fill="var(--text)" />
      <rect x="704" y="608" width="128" height="128" fill="var(--accent)" />
    </svg>
  );
}

export function Logo({ size = 22 }: { size?: number }): ReactNode {
  return (
    <span className="inline-flex items-center gap-2.5" data-testid="app-logo">
      <LogoMark size={size} />
      <span className="text-lg font-semibold tracking-tight text-fg">{APP_NAME}</span>
    </span>
  );
}

export function TokenRow({ count = 7, signalAt = 2 }: { count?: number; signalAt?: number }): ReactNode {
  return (
    <span className="token-row" aria-hidden="true" data-testid="token-row">
      {Array.from({ length: count }, (_, index) => (
        <span key={index} className={index === signalAt ? 'signal' : undefined} />
      ))}
    </span>
  );
}
