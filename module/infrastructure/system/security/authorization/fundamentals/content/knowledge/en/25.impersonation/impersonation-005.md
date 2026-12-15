# Impersonation Banner: Visual Warning When Accessing on Behalf of a User

## Learning Objectives

When support staff access a system **under another account's context** to reproduce a bug, it is very easy to forget that the current operation is not taking place in a normal working session. Consequences can include replying under the wrong identity, modifying data by mistake, sending notifications on the user's behalf, or performing sensitive actions beyond support scope.

An **impersonation banner** is a UI component that **clearly and continuously states** that the operator is in **impersonation mode**, indicates which subject is being represented, and provides a way to **end this mode**. It must remain consistent with the **server-verified session state**, rather than turning into a label toggled on and off by the client.

This lesson belongs to the **Impersonation** chapter of the `SECURITY_AUTHORIZATION_FUNDAMENTALS` module. The module's focus is authorization based on **subject–action–resource–context**, distinguishing authentication from authorization, practicing RBAC, ABAC, object/tenant-level permissions, server-side enforcement, auditing, and access testing. A banner is a **context-awareness control** that supports those mechanisms, **not a replacement** for them.

After studying, you will be able to:

1. Explain the **purpose, security boundaries, and mandatory contents** of an impersonation banner.
2. Distinguish **actual operator**, **represented user**, **effective authorization context**, and **workload**, avoiding identity confusion in the UI.
3. Design a banner that is **consistently noticeable, accessible by keyboard/screen reader, and mobile-friendly**, not relying on color alone.
4. Synchronize the banner with **session lifecycle**: start, active, expired, ending, verification failure, and page/tab switches.
5. Design a server **session-context API** along with React/TypeScript and CSS examples to display the banner safely.
6. Separate **End impersonation** from logout, protect CSRF, handle invalidation, session rotation, and prevent history reuse.
7. Build a **test matrix** covering functionality, accessibility, cross-tab behavior, UI spoofing, stale state, tenants, auditing, and no-side-effects.

## 1. What Problem Does an Impersonation Banner Solve?

Consider a multi-tenant training application:

```text
Operator: support agent Hoa, with limited support:impersonate permission
Target:   student An, belonging to tenant-A
Case:     ticket SUPPORT-217 about a course display bug
Mode:     support viewing the app under An's context
```

If the entire UI looks identical to An's regular login session, Hoa might:

- Forget she is acting on someone else's behalf and alter learning data.
- Send messages or run functions she is not authorized to perform in support mode.
- Switch to another tab that is still in an impersonation session.
- Copy screenshots without realizing they contain An's data.
- Not know how to exit the mode, leaving the support session open too long.
- See An's avatar/name in the navbar and think she logged in normally as An.

The banner provides **continuous awareness**: the operator is reminded that this is a **special, time-bound, and scoped mode**.

### Illustrative Example

```text
┌──────────────────────────────────────────────────────────────────────┐
│ USER IMPERSONATION MODE                                              │
│ You (support agent Hoa) are viewing under account An's context       │
│ Case SUPPORT-217 · Tenant A · Expires 15:30                          │
│                                                  [End support mode]  │
├──────────────────────────────────────────────────────────────────────┤
│                 Application content being viewed                     │
└──────────────────────────────────────────────────────────────────────┘
```

This is an **example of copy and layout**, not an actually rendered UI. How names/IDs and case IDs are displayed must comply with privacy policy.

### The Banner Is an Awareness Control, Not an Authorization Boundary

A visible banner **does not prove** requests were properly authorized. A hidden banner **must not remove/alter** actual permissions on the server. The security boundary is the **server-side session and authorization**; the banner helps the operator understand which context they are in and initiate ending the session.

## 2. Distinguishing Operator, Represented User, and Effective Context

In impersonation, at least two identities must be distinguished:

| Concept | Example | What Must It Be Used For? |
| --- | --- | --- |
| **Actual operator / actor** | Hoa, support agent | Authentication, checking `support:impersonate`, accountability auditing |
| **Represented user / target** | An, student | UI context and accessed data |
| **Support impersonation session** | `imp-217-01` | Privileged session with scope, TTL, case, and revocation |
| **Target tenant** | tenant-A | Organizational data/authorization boundary |
| **Workload identity** | support-api or worker | Technical identity, does not replace actual operator |
| **Effective permission** | Per support and target/resource policy | Does not default to all of An's or Hoa's permissions |

The banner should use wording that prevents confusion:

> **You (Hoa) are accessing on behalf of account An.**

Do not display only:

> **Logged in as: An**

because that phrasing omits the fact that **Hoa is still the real actor**.

### Impersonation Differs from Delegation

- **Delegation:** An proactively grants a limited set of actions to Binh; Binh still acts under Binh's own identity.
- **Impersonation:** Hoa is authorized to enter a special mode to **experience or operate under An's context** per support policy, with audits distinguishing Hoa and An.

Both require a source of authority, scope, duration, and real actor, but **do not use an impersonation banner to replace delegation policy**. If the app supports both modes, the UI must label them accurately rather than calling every on-behalf-of activity "logged in as user".

## 3. What Must the Banner Communicate?

A good banner immediately answers these questions:

1. **What mode am I in?** — Accessing on behalf of a user / support mode.
2. **Who is actually acting?** — Authenticated operator.
3. **Whose identity am I viewing under?** — Target user.
4. **What scope applies?** — Tenant/case or support permissions when appropriate.
5. **When does the mode end?** — Expiration timestamp or session status.
6. **How do I exit?** — Visible end button, not confused with logout.

| Information | Necessary? | Principle |
| --- | --- | --- |
| Impersonation mode label | **Mandatory under this UX pattern** | Clear text, not icon/color alone |
| Target user | Very important | Use a distinguishable label, limit PII |
| Actual operator | Very helpful | Avoid hiding who is acting |
| End button | Essential | Real operation with success/failure states |
| Tenant/workspace | When multi-tenant | Show only verified values |
| Case/ticket | When support policy uses cases | Avoid exposing sensitive case details |
| Expiration time | Helpful | Server is source of expiration |
| Restricted permissions | As needed | Describe policy accurately, don't promise nonexistent rights |
| Session/trace ID | Unnecessary for general display | Can be placed in a support details section |

### Never Put Secrets in the Banner

Do not display access tokens, refresh tokens, session cookies, internal secrets, or signed URLs. If a trace ID is needed for support, use an ID that cannot itself act as a credential and complies with logging/visibility policies.

### Target Labels and Privacy

Full names or emails can contain personal data. In sensitive environments, the banner can display:

```text
Accessing on behalf of: Student Account #4721
Tenant: School A
Case: SUPPORT-217
```

If the operator needs to cross-check name/email, display only the level of data needed for the permitted task; do not turn the banner into an accidental PII leak in screenshots or public screens.

## 4. Banner Placement and Prominence

The banner should be **noticeable, stable, readable, and hard to miss** while navigating the application.

### Recommended Layout

```text
┌───────────────────────────────────────────────────────────────────┐
│ Application header / primary navigation                           │
├───────────────────────────────────────────────────────────────────┤
│ ! USER IMPERSONATION MODE                                         │
│ Hoa is viewing under An's context · Tenant A · Ends at 15:30      │
│                                                    [End mode]     │
├───────────────────────────────────────────────────────────────────┤
│ Page content                                                      │
│ ...                                                               │
└───────────────────────────────────────────────────────────────────┘
```

The banner can sit directly above content or stick to the top edge of the viewport, depending on the app. **No single CSS positioning works for every layout**, but ensure:

- The banner appears on all **impersonation-supported views**.
- It is not covered by sticky headers, dialogs, snackbars, or navigation bars.
- It does not block access to the end button on mobile.
- It does not trap important content beneath a fixed element that users cannot scroll past.
- When opening dialogs or full-screen flows, an equivalent impersonation mode indicator remains visible.
- It does not appear only on the "start impersonation" page and vanish after a route change.

### Do Not Use a Small Icon Instead of a Banner

A tiny mask icon in the header corner is easily overlooked; operators may miss what it means. **Clear, persistent text** is needed throughout the entire session.

**Design conclusion:** a banner is not a toast notification that auto-dismisses after a few seconds. A toast can announce "Support mode started", but the banner provides the continuous signal.

## 5. Display Copy: Safe and Unambiguous Text

Several options:

| Situation | Clear Copy |
| --- | --- |
| Active session | **User impersonation mode.** You are viewing under account An's context. |
| With operator info | **Hoa (support) is accessing on behalf of An.** |
| Time-limited | **Support session ends at 15:30.** |
| Cannot verify session | **Cannot verify support mode status. Pause operations and retry.** |
| Session expired | **Impersonation session has expired.** Return to support portal. |
| Ending | **Ending impersonation mode...** |
| Ended successfully | **Impersonation mode ended.** You have returned to your support session. |

### Copy to Avoid

- "Hello An!" **alone** without indicating the operator is impersonating.
- "Successfully signed in as An" when the system actually only switched effective context.
- "You have full permissions as An" when support scope is restricted.
- "Dismiss warning" with a session-wide close button, causing the operator to forget the state.
- "Sign out of account" when the action only stops impersonation.
- "Session ended" **immediately on click** before server confirmation.

### On Very Small Screens

Can be condensed:

```text
[!] IMPERSONATING AN
    Hoa · Tenant A
    [End]
```

Content must retain **mode label + target + end button**; secondary details like case or timestamp can move to a second line or a "Details" area.

## 6. Visual Design and Accessibility

**Color alone is insufficient.** Users with color vision deficiency, low-contrast displays, or screen readers must still understand they are in a special mode.

### Principles

1. Include a **text label** for impersonation state.
2. Use warning icons as supplementary cues, not the sole indicator.
3. Verify **text/background contrast**, including hover, focus, and disabled states.
4. The end button has a clear accessible name and adequate click/touch target size.
5. Provide a visible **focus indicator** for keyboard navigation.
6. The banner does not steal focus unnecessarily on every render.
7. When **entering/exiting mode**, announce the transition via an appropriate live region.
8. Avoid repeating live-region announcements endlessly every timer tick.
9. Support text scaling/zoom and mobile reflow.
10. Avoid flashing animations; respect reduced motion.

### ARIA Roles

A banner region can use:

```html
<section
  role="status"
  aria-label="User impersonation status"
>
  <strong>User impersonation mode</strong>
  <p>Hoa is viewing under account An's context.</p>
  <button type="button">
    End user impersonation mode
  </button>
</section>
```

`role="status"` typically provides **polite** live announcements. If an urgent error occurs (e.g., session cannot be verified), an appropriately prioritized error notification can be used **without abusing** `role="alert"` for every update.

Do not auto-focus the banner on **every route change**, as it disrupts keyboard users' reading flow. When first entering mode, moving focus to the status heading or confirmation can work if UX flows call for it, but test with real screen readers.

## 7. The Banner Must Not Grant or Revoke Permissions

A flawed example:

```ts
// WRONG: frontend uses the banner as a source of authority.
const canEditUserData = uiState.isImpersonating;

// WRONG: user can hide the banner and the server implicitly treats it as ended.
function closeBanner() {
  localStorage.setItem("impersonation", "false");
}
```

Client-side state should only drive **display**. The server must:

- Authenticate the actual operator.
- Check `support:impersonate` on the target and tenant per policy.
- Create an **impersonation session** with scope, TTL, and audit.
- Determine actor and target itself on every request.
- Check function-level and object-level permissions in the proper context.
- Terminate/revoke the session on exit.
- Reject spoofed `isImpersonating=false` or `targetId=...` attempts to alter authority.

### Position of the Banner in Architecture

```text
AUTHENTICATION + AUTHORIZATION (server):
  decides who has permissions and which APIs execute

SESSION CONTEXT API (server):
  returns trusted impersonation state for display

IMPERSONATION BANNER (UI):
  helps operator recognize state and exit mode

AUDIT (server):
  records actual actor, target, action, resource, outcome
```

A banner failing to appear due to a frontend bug is a **UX/awareness control incident** to fix. Yet the system must still preserve accurate authorization even when the frontend breaks.

## 8. Session States and Banner State Machine

A banner is not just "on/off". Model states explicitly.

```mermaid
stateDiagram-v2
  [*] --> Checking
  Checking --> Ordinary: confirmed ordinary session
  Checking --> Impersonating: active impersonation session
  Checking --> Unavailable: context fetch/validation failed
  Ordinary --> Impersonating: start succeeded on server
  Impersonating --> Ending: user requests end
  Impersonating --> Expired: session expired/revoked
  Impersonating --> Unavailable: context cannot be verified
  Ending --> Ordinary: server confirmed termination
  Ending --> Unavailable: termination result uncertain
  Expired --> Ordinary: revalidate/recover to operator session
  Unavailable --> Checking: retry verification
```

### What Does Each UI State Display?

| UI State | Display | Allowed to Operate? |
| --- | --- | --- |
| `checking` | "Verifying session status..." | Do not expose unverified sensitive pages |
| `ordinary` | No impersonation banner | Only operator permissions in normal session |
| `impersonating` | Full banner, end button | Per server policy; sensitive actions may be restricted |
| `ending` | Keep impersonation indicator, button loading/disabled | Prevent repeated end clicks causing races |
| `expired` | Expiration notice, guide back to operator session | Cannot continue using expired permissions |
| `unavailable` | Verification failure notice, retry button | Do not guess ordinary and continue sensitive work |

**Never remove the banner immediately upon calling the stop API.** If the server returns an error, the operator may still be impersonating. Keep the state indicator or transition to **unavailable** to recheck; only state "ended" once the server confirms.

### Session Expiring While a Tab Is Open

Even if the UI still shows a banner with an old expiration timestamp, the server must reject requests once the session has expired. The UI should refresh context on tab focus, route changes, and when the expiration point is reached; never rely on a client timer as a security boundary.

## 9. The Server Is the Source of Truth for the Banner

A suitable endpoint:

```http
GET /api/session/context
Cookie: application_session=...
Accept: application/json
```

Returns **server-determined** state, never taking `targetUserId` from the client to guess mode.

Example ordinary support session:

```json
{
  "kind": "ordinary",
  "operator": {
    "id": "operator-Hoa",
    "displayLabel": "Hoa (support)"
  }
}
```

Example impersonation session:

```json
{
  "kind": "impersonating",
  "operator": {
    "id": "operator-Hoa",
    "displayLabel": "Hoa (support)"
  },
  "representedUser": {
    "id": "user-An",
    "displayLabel": "An — student account"
  },
  "tenant": {
    "id": "tenant-A",
    "displayLabel": "School A"
  },
  "caseLabel": "SUPPORT-217",
  "expiresAt": "2026-12-02T08:30:00Z",
  "sessionVersion": 7
}
```

Here, display label fields are used for **display**, not as permissions. The API does not need to return access tokens, internal role matrices, or unnecessary private data.

### HTTP Caching

For sensitive context, the backend should send:

```http
Cache-Control: no-store
Content-Type: application/json
X-Content-Type-Options: nosniff
```

Do not let CDNs/shared caches mix session contexts of two operators or two targets. Also consider browser bfcache, SSR, and hydration to avoid mistakenly showing an ordinary screen when actually impersonating.

### Validating Returned Data

The client must treat malformed JSON or missing fields as **unverifiable**, never inferring `kind !== "impersonating"` to mean ordinary.

```ts
// WRONG: any kind other than "impersonating" -> ordinary.
const isNormal = response.kind !== "impersonating";
```

An `ordinary` state is recognized only when the server returns the exact valid schema for that state.

## 10. Initializing Impersonation Must Precede the Banner

The banner is enabled only after the server **has authorized and successfully initialized** an impersonation session.

```mermaid
sequenceDiagram
    participant O as Support operator
    participant UI as UI / Banner
    participant API as Server PEP
    participant PDP as Authorization PDP
    participant SS as Session Store
    O->>UI: Select "Access on behalf of An"
    UI->>API: POST /support/impersonations
    API->>PDP: support:impersonate(operator, An, tenant, case)
    PDP-->>API: Permit + conditions
    API->>SS: Create scoped, time-limited session
    SS-->>API: Stored and active
    API-->>UI: Success; context can be reloaded
    UI->>API: GET /session/context
    API-->>UI: impersonating + operator + target
    UI-->>O: Display persistent banner
```

Checks typically required before starting:

- Operator authentication verified.
- `support:impersonate` permission and tenant/target scope per RBAC/ABAC.
- Ticket/case, purpose, duration, and approval/MFA if required by policy.
- Whether target user exists and is eligible to be impersonated.
- Actions restricted in support mode.
- Auditing the start and session bounds.

**Never turn on the banner just because a frontend button was clicked.** If the start API rejects, the UI must not pretend it is accessing on behalf of An.

## 11. Both Operator Identity and Represented Identity Must Be Preserved

One way to model context:

```ts
type VerifiedImpersonationContext = {
  impersonationSessionId: string;
  actualOperatorId: string;
  representedUserId: string;
  tenantId: string;
  issuedAtMs: number;
  expiresAtMs: number;
  sessionVersion: number;
  permittedScope: readonly string[];
  caseId: string | null;
};
```

This is a **server-side model**, not a payload trusted when sent by the client. On every request, the PEP must verify the session and evaluate the exact context.

### Two Types of Authority Must Not Be Merged

1. **Authority to start/switch mode:** is the operator allowed to impersonate the target?
2. **Authority to perform actions in mode:** which actions are permitted, on which resources, under which conditions?

A design may take the target's permissions as the **ceiling for reading**, while forbidding sensitive actions like assigning roles, deleting accounts, making payments, bulk-exporting data, or finalizing grades. Never default to "impersonate = all user permissions" unless policy explicitly states so.

The banner may read `"Some sensitive actions are restricted"` when true, but **restrictions must be enforced by the backend**, not merely by disabling buttons.

### Audits Must Preserve Both Identities

```text
actualOperatorId = operator-Hoa
representedUserId = user-An
action = course:read
resource = course-42
impersonationSessionId = imp-217-01
```

Never log `actorId=user-An` as if An accessed it herself, as that erases the origin of the support action.

## 12. React/TypeScript: Data Types for the Banner

The UI example below uses React + TypeScript. This is **illustrative code adaptable to a project**; it must be wired to a real router, CSRF, session API, and application state design. It does not enforce authorization itself.

### 12.1. API Contract for the UI

```tsx
type IdentityLabel = {
  id: string;
  displayLabel: string;
};

type SessionContext =
  | {
      kind: "ordinary";
      operator: IdentityLabel;
    }
  | {
      kind: "impersonating";
      operator: IdentityLabel;
      representedUser: IdentityLabel;
      tenant: IdentityLabel;
      caseLabel: string | null;
      expiresAt: string;
      sessionVersion: number;
    };

type BannerState =
  | { kind: "checking" }
  | { kind: "unavailable" }
  | { kind: "ending"; previous: Extract<SessionContext, {
      kind: "impersonating"
    }> }
  | SessionContext;
```

Using a discriminated union separating `ordinary` and `impersonating` avoids accidentally showing a banner with an empty target. However, TypeScript types **do not runtime-validate JSON**; a schema/decoder is needed to validate API responses.

### 12.2. Validating Data Before Display

```tsx
function isLabel(value: unknown): value is IdentityLabel {
  if (!value || typeof value !== "object") return false;
  const row = value as Record<string, unknown>;
  return typeof row.id === "string" &&
    row.id.length > 0 &&
    typeof row.displayLabel === "string" &&
    row.displayLabel.trim().length > 0;
}

function decodeSessionContext(value: unknown): SessionContext {
  if (!value || typeof value !== "object") {
    throw new Error("Invalid session context");
  }

  const row = value as Record<string, unknown>;
  if (row.kind === "ordinary" && isLabel(row.operator)) {
    return { kind: "ordinary", operator: row.operator };
  }

  if (
    row.kind === "impersonating" &&
    isLabel(row.operator) &&
    isLabel(row.representedUser) &&
    isLabel(row.tenant) &&
    (row.caseLabel === null ||
      typeof row.caseLabel === "string") &&
    typeof row.expiresAt === "string" &&
    Number.isFinite(Date.parse(row.expiresAt)) &&
    Number.isInteger(row.sessionVersion) &&
    (row.sessionVersion as number) >= 0
  ) {
    return row as Extract<SessionContext, {
      kind: "impersonating"
    }>;
  }

  throw new Error("Unknown or malformed session mode");
}
```

This snippet is only a basic decoder. Production needs label length limits, handling optional fields, and schema versioning; the server must still protect the **session source**. Validating responses does not make a client-created session ID trustworthy.

### 12.3. Banner Component with Copy and End Button

```tsx
import React from "react";

type Impersonating = Extract<SessionContext, {
  kind: "impersonating"
}>;

function ImpersonationBanner({
  context,
  ending,
  onEnd,
}: {
  context: Impersonating;
  ending: boolean;
  onEnd: () => void;
}) {
  const expiryLabel = new Intl.DateTimeFormat("vi-VN", {
    hour: "2-digit",
    minute: "2-digit",
    day: "2-digit",
    month: "2-digit",
  }).format(new Date(context.expiresAt));

  return (
    <section
      className="impersonation-banner"
      role="status"
      aria-label="User impersonation status"
      data-testid="impersonation-banner"
    >
      <div className="impersonation-banner__content">
        <strong className="impersonation-banner__heading">
          User impersonation mode
        </strong>

        <p>
          {context.operator.displayLabel} is accessing under
          account{" "}
          <strong>{context.representedUser.displayLabel}</strong>'s context.
        </p>

        <p className="impersonation-banner__metadata">
          Tenant: {context.tenant.displayLabel}
          {context.caseLabel
            ? " · Case: " + context.caseLabel
            : ""}
          {" · "}Expires: {expiryLabel}
        </p>
      </div>

      <button
        type="button"
        onClick={onEnd}
        disabled={ending}
        aria-label="End user impersonation mode"
      >
        {ending ? "Ending…" : "End mode"}
      </button>
    </section>
  );
}
```

React escapes text nodes automatically; **never use `dangerouslySetInnerHTML`** to insert names/emails/caseLabels into the banner. Labels returned by the backend must still be sanitized and stripped of sensitive details.

`Intl.DateTimeFormat` uses the client's locale/timezone unless specified; expiration times must be stored with timezone on the backend and server logic determines validity. The banner merely **formats** time for the viewer.

## 13. React: Boundary Keeping the Banner Synchronized with the Session

The component should live in the **app shell** wrapping all impersonation-supported routes, not inside an individual page that could unmount on navigation.

### 13.1. Loading Session Context and Handling Unknown States

```tsx
import React, {
  useCallback, useEffect, useRef, useState,
} from "react";

type BoundaryProps = {
  children: React.ReactNode;
  csrfToken: string; // Obtained from the app's trusted CSRF mechanism.
};

function ImpersonationBoundary({
  children, csrfToken,
}: BoundaryProps) {
  const [state, setState] = useState<BannerState>({
    kind: "checking",
  });
  const requestSequence = useRef(0);

  const refresh = useCallback(async () => {
    const seq = ++requestSequence.current;
    try {
      const response = await fetch("/api/session/context", {
        method: "GET",
        credentials: "same-origin",
        cache: "no-store",
      });
      if (!response.ok) throw new Error("Session context failed");

      const decoded = decodeSessionContext(await response.json());
      if (seq === requestSequence.current) {
        setState(decoded);
      }
    } catch {
      if (seq === requestSequence.current) {
        setState({ kind: "unavailable" });
      }
    }
  }, []);

  useEffect(() => {
    void refresh();

    const onFocus = () => void refresh();
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        void refresh();
      }
    };

    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);

    // Supplementary sync; NOT a permission revocation mechanism.
    const intervalId = window.setInterval(() => {
      if (document.visibilityState === "visible") {
        void refresh();
      }
    }, 30_000);

    return () => {
      requestSequence.current++;
      window.removeEventListener("focus", onFocus);
      document.removeEventListener(
        "visibilitychange", onVisibility,
      );
      window.clearInterval(intervalId);
    };
  }, [refresh]);

  const endImpersonation = async () => {
    if (state.kind !== "impersonating") return;
    const previous = state;
    setState({ kind: "ending", previous });

    try {
      const response = await fetch(
        "/api/support/impersonations/current/end",
        {
          method: "POST",
          credentials: "same-origin",
          headers: {
            "X-CSRF-Token": csrfToken,
          },
        },
      );
      if (!response.ok) throw new Error("End failed");

      // Never assume ordinary; server confirms
      // actual context via authoritative endpoint.
      await refresh();
    } catch {
      setState({ kind: "unavailable" });
    }
  };

  if (state.kind === "checking" ||
      state.kind === "unavailable") {
    return (
      <main className="session-state-blocked" role="status">
        <h1>Verifying access mode</h1>
        <p>
          {state.kind === "unavailable"
            ? "Cannot verify session. Pause operations."
            : "Loading session context from server."}
        </p>
        {state.kind === "unavailable" && (
          <button type="button" onClick={() => void refresh()}>
            Retry
          </button>
        )}
      </main>
    );
  }

  const active = state.kind === "impersonating"
    ? state
    : state.kind === "ending"
      ? state.previous
      : null;

  return (
    <>
      {active && (
        <ImpersonationBanner
          context={active}
          ending={state.kind === "ending"}
          onEnd={() => void endImpersonation()}
        />
      )}
      <div className="app-content">{children}</div>
    </>
  );
}
```

### Limitations to Address in a Real Application

This is an **educational sample**, not solving every production race:

- While `ending`, child components remain mounted; sensitive actions must be blocked server-side and interactions may need to be locked in UI.
- After `end`, if the stop API succeeds but fetching context fails, the UI enters `unavailable` instead of pretending ordinary.
- After stopping, navigate with `location.replace(...)` to the support page to avoid keeping target documents on screen. Navigate only after the backend confirms/resolves session state.
- Concurrent `refresh` calls can occur; sequences prevent some stale responses from overwriting newer ones, but the app needs **session version** and proper invalidation when switching modes.
- When started/stopped in another tab, UI cache updates may lag. The server must **always** check permissions on every request.
- In SSR/hydration apps, resolve authoritative context server-side before rendering sensitive content to prevent an ordinary-mode "flash".
- CSRF tokens must be generated/verified by a secure mechanism; never accept a string the client self-declares as valid.
- If backend start/stop rotates sessions, navigate or rehydrate matching actual authn/session mechanisms.

**Core lesson:** the component does not prove security on its own; **server session context** drives the UI, and **server authorization** drives permissions.

## 14. CSS: Highly Visible Without Blocking Content or Interaction

CSS example:

```css
.impersonation-banner {
  position: sticky;
  top: 0;
  z-index: 100;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  justify-content: space-between;
  gap: 1rem;
  padding: 0.75rem 1rem;
  border: 2px solid #754400;
  background: #fff4cf;
  color: #2b1c00;
  box-shadow: 0 2px 5px rgba(0, 0, 0, 0.12);
}

.impersonation-banner__heading {
  display: block;
  font-size: 1rem;
  font-weight: 800;
  letter-spacing: 0.01em;
}

.impersonation-banner p {
  margin: 0.2rem 0;
}

.impersonation-banner__metadata {
  font-size: 0.875rem;
}

.impersonation-banner button {
  min-height: 2.75rem;
  padding: 0.55rem 0.85rem;
  border: 2px solid currentColor;
  border-radius: 0.3rem;
  background: #2b1c00;
  color: #fff;
  cursor: pointer;
  font-weight: 700;
}

.impersonation-banner button:focus-visible {
  outline: 3px solid #0047ab;
  outline-offset: 3px;
}

.impersonation-banner button:disabled {
  opacity: 0.7;
  cursor: progress;
}

.session-state-blocked {
  max-width: 46rem;
  margin: 3rem auto;
  padding: 1.5rem;
}

@media (max-width: 40rem) {
  .impersonation-banner {
    flex-direction: column;
    align-items: stretch;
  }

  .impersonation-banner button {
    width: 100%;
  }
}

@media (prefers-reduced-motion: reduce) {
  .impersonation-banner,
  .impersonation-banner button {
    animation: none;
    transition: none;
  }
}
```

Colors are illustrative; check real contrast across your design system, dark mode, high contrast, and interactive states. `position: sticky` can be affected by scroll containers, overflow, and stacking contexts; **test on real layouts**. Do not slap on `z-index: 999999` and consider everything solved: dialogs, mobile browser bars, and full-screen editors may reside in other stacking contexts.

### The Banner Does Not Take Unreasonable Content Space

If using `position: fixed`, compensate for height and handle safe-area insets. If using sticky, ensure nested layouts do not render duplicate banners. The app shell should have **one global banner render source**.

## 15. Starting and Ending Impersonation Are Two Security Transitions

### Start

```text
ordinary operator session
   -> authorize support:impersonate
   -> create scoped impersonation session
   -> confirm active state
   -> render banner and target context
```

### End

```text
active impersonation session
   -> POST end (CSRF/session-authenticated)
   -> server revoke/invalidate scoped context
   -> rotate/downgrade credentials as required
   -> return to ordinary operator session or login
   -> confirm ordinary state
   -> remove banner and target content
```

**End impersonation is not necessarily Logout.** If the product maintains a trusted parent operator session, stop should return to the operator session. If the operator session has expired or needs re-authentication, stop can require login; never resurrect an invalid session.

### End API Pattern

```http
POST /api/support/impersonations/current/end
X-CSRF-Token: <session-bound-CSRF-value>
Cookie: application_session=...
```

The server must:

- Authenticate the request and authorization to operate on the current impersonation session.
- Enforce CSRF/same-origin checks matching the credential model.
- Audit end/expiry/revocation.
- Revoke scoped sessions/tokens/cookies per architecture.
- Prevent replaying old cookies/tokens to re-enter impersonation.
- Return trusted state or redirect without session fixation.
- Handle repeated end requests safely/idempotently per contract.

### When the End Button Fails

The UI must not remove the banner and show the "ordinary" operator page if the server has not confirmed. Instead report:

> Cannot verify exiting mode. Pause operations and retry.

Allow retrying or returning to authentication; exact behavior depends on the session model. If the backend actually ended the session yet the response was lost, the next revalidation will resolve the true state.

## 16. Banners Across Multiple Tabs, Route Changes, and Reloads

Operators often keep multiple tabs open:

```text
Tab 1: /courses/42
Tab 2: /students/19
Tab 3: /support/tickets/217
```

If impersonation is stored in a **shared cookie/session**, Tab 1 switching modes can leave Tab 2 using the same credentials without yet showing the banner. This creates a **context-awareness gap**, even though the server still enforces authorization.

### Safe Approaches

- Explicitly define impersonation scope as **per-tab** or **shared-session**.
- If shared-session: tabs must revalidate on focus, visibility change, navigation, or notification.
- `BroadcastChannel` or browser storage events can **prompt a UI refresh**, never be trusted as a session source.
- When stopped in one tab, other tabs must detect the session ended and stop displaying sensitive target content.
- To avoid "flashing" stale session info when returning from bfcache, check on `pageshow`/focus or apply appropriate cache policies.
- The API server validates every request; stale tabs must never write data.

### BroadcastChannel Example Only for Display Synchronization

```ts
// Illustrative code. Messages only trigger server revalidation.
const channel = new BroadcastChannel("support-session-mode");

channel.onmessage = event => {
  if (event.data?.type === "SESSION_MODE_MAY_HAVE_CHANGED") {
    void refreshSessionContextFromServer();
  }
};

function notifyOtherTabsAfterConfirmedTransition() {
  channel.postMessage({
    type: "SESSION_MODE_MAY_HAVE_CHANGED",
  });
}
```

**Never let a client message set `isImpersonating=false` and switch to ordinary itself.** A buggy same-origin script or a user editing storage must not alter authority. Final state must come from the server.

### Per-Tab Sessions Do Not Automatically Solve Every Risk

If using per-tab tokens, real isolation mechanisms are needed (not just storing a key in `sessionStorage` that can be copied), handling new tabs, deep links, postMessage, refresh, and logout. Never claim per-tab isolation relies on `sessionStorage` alone as a strong security boundary.

## 17. SPAs, SSR, Embedded Pages, and Full-Screen Modes

The banner must persist across special flows:

| Page Type | Risk | How to Check |
| --- | --- | --- |
| SPA route change | Component unmounts | Place banner in shared app shell |
| SSR/hydration | Flashes ordinary page before fetching context | Server resolves mode or gates content until verified |
| Full-screen editor | Banner hidden by layout | Equivalent indicator remains visible |
| Modal dialog | End button covered or focus trap blocks reaching it | Test workflow and ability to exit |
| Embedded iframe | Frame lacks banner, target data shown standalone | Design indicator in shell or each relevant surface |
| Micro-frontend | One app misses session mode | Shared mode contract, test every surface |
| External link | Operator leaves app and returns | Revalidate session context |
| Mobile browser | Tall banner, safe-area, small viewport | Reflow, adequately sized button, doesn't cover controls |
| Native mobile app | Web banner doesn't appear | Design equivalent native warning |

If pages can be **opened standalone** outside the app shell (e.g., a deep link to a report), decide explicitly whether that page supports impersonation or blocks it. Never let a new route serve target data while forgetting to show the status.

### A Banner Does Not Mean Every View Must Look Identical

A PDF previewer or video player may have its own toolbar. An **equivalent mode indicator** can be used, provided the operator cannot mistake it for an ordinary session and can safely return/exit.

## 18. Sensitive Actions During Impersonation Mode

A visible banner is **not enough** to prevent misuse of sensitive features. The server can forbid or require extra policy for:

- `membership:assign_role` or changing passwords, MFA, recovery methods.
- `grade:finalize` and modifying published grades.
- Payments, refunds, changing payment methods.
- `report:export_all`, bulk downloading personal data.
- `policy:publish` or system administration actions.
- Sending messages/posting content under the target's identity if disallowed by policy.
- Deleting accounts/resources or changing owners/tenants.
- Viewing ultra-sensitive info even if the target normally has access.

Example policy:

```text
Permit action under impersonation if:
  active impersonation session is valid
  AND operator has support permissions for tenant/target
  AND action is in allowedSupportActions
  AND base target/resource permissions satisfy conditions
  AND action is not in deniedSensitiveActions
  AND context/approval/mfa obligations are met
```

Some systems keep support **view-only**, no writes. The banner should then state accurately "View-only mode" and the UI may disable write buttons as guidance; however, **the server must still block write requests** even if the client removes `disabled`.

### Do Not Turn the Banner into a Promise of Permissions

"You are accessing as An" does not mean the operator can do everything An can do. Use "Viewing under An's context" when mode is restricted; never claim broader permissions than policy grants.

## 19. Binding the Banner Accurately to Tenant and Object

An operator may be allowed to impersonate user An in tenant A but not in tenant B. The banner must not take its displayed tenant solely from the URL or a selector without verifying the session.

### Tenant-Aware Context

```text
session:
  operator = Hoa
  representedUser = An
  allowedTenant = A

request:
  GET /tenants/B/courses/course-99

resource:
  course-99.tenantId = B
```

Policy must deny if impersonation is not allowed for B, even if An has membership in B or the client modifies `X-Tenant-Id`.

| Data | Trusted Source |
| --- | --- |
| Operator identity | Support authentication/session |
| Target identity | Server-issued impersonation session |
| Target tenant/scope | Session + authoritative resource repository |
| Resource tenant | Repository/backend |
| Policy and action | Server route/command, PAP/PDP |
| Banner label | Server-generated context API from matching sources |

If the operator opens another tenant in the UI, policy must determine whether switching context is allowed or requires **starting a new impersonation session**, never carrying old rights over to the new tenant. The banner must change alongside confirmed server state.

## 20. Banner and Audit: Never Confuse Actor with Represented User

An example audit record:

```json
{
  "timestamp": "2026-12-02T08:00:00Z",
  "actualOperatorId": "operator-Hoa",
  "representedUserId": "user-An",
  "impersonationSessionId": "imp-217-01",
  "tenantId": "tenant-A",
  "caseId": "SUPPORT-217",
  "action": "course:read",
  "resourceType": "course",
  "resourceId": "course-42",
  "policyVersion": "support-impersonation-v4",
  "authorizationDecision": "Permit",
  "executionOutcome": "Read",
  "traceId": "req-imp-721"
}
```

Distinguish clearly:

- **Started/Ended/Expired/Revoked:** lifecycle of the impersonation session.
- **Requested action:** which API the operator requested.
- **Authorization decision:** Permit/Deny/Indeterminate.
- **Execution outcome:** Applied/Read/Conflict/NotExecuted.
- **Actual operator:** accountable for the operation.
- **Represented target:** user whose context was used.
- **Workload:** technical worker/service if applicable.

**The banner does not replace auditing.** The UI may mask full names for privacy, yet server audits still require sufficient identifiers for investigation per security and retention policies. Conversely, displaying the target's name in the banner does not permit flooding logs with personal data.

### Should the Target User Be Notified?

This is a **product/legal/privacy decision**; do not assume the operator's banner is visible to the target. Some systems notify users about support sessions; some restrict visibility to operators and auditors, depending on policy. The banner is a notice **in the impersonating operator's UI**, not automatically an email or alert to the target account.

## 21. Security Failures and Scenarios Where the Banner Must Not Mislead

| Failure | Consequence | Design/Testing |
| --- | --- | --- |
| Banner shows only on start | Operator forgets state after route change | Render in global app shell |
| Banner has a permanent close button | UI loses indicator while session stays active | Disallow hiding solely via client local state |
| Banner read from `localStorage` | Can be tampered with, stale, or wrong tab | Read authoritative context from server |
| Start Denied yet UI turns banner on | Confuses operator into thinking support mode is active | Display only after server confirmation |
| Stop fails yet UI removes banner | Operator believes they returned to ordinary | Revalidate, hold uncertain state |
| Target ID wrong/missing | Operator unaware who they are viewing | Never render as ordinary on malformed schema |
| Spoofed `X-Act-As` header | Client selects unauthorized target | Server authenticates and authorizes start |
| Banner hidden by CSS on another page | Mode awareness lost | App-wide visual/integration coverage |
| SSR renders ordinary by mistake | Data flash and mode confusion | Gate render/SSR authoritatively |
| Shared cache mixes contexts | Another operator's banner displays wrongly | `Cache-Control: no-store` and partitioning |
| Cross-tab stop not updated | Old tab still shows target content | Revalidation + server enforcement |
| Banner covers dialogs/exit button | Cannot exit mode | Z-index/focus/mobile tests |
| Screen reader misses status | Users may fail to perceive mode | Text, role, focus, accessible controls |
| Client clears cookie while token stays alive | Stop does not actually revoke | Server invalidates/rotates session |
| API checks only client `isImpersonating` | BFLA/BOLA or privilege escalation | Server PEP on every action |
| Audit logs target as actor | Operator attribution lost | Separate actual operator and represented user |

### When the Banner Fails to Render

A frontend bug must not cause the system to auto-grant permissions. Choose a **fail-safe UI**: if mode cannot be verified or mandatory warning components fail, temporarily block the support screen until recovered/revalidated. The server still protects all APIs.

You cannot stop a user who controls their browser from using Developer Tools to hide CSS; the banner **is not a tamper-proof security boundary**. That is why the UI must never be used as proof of authorization.

### TOCTOU When Session Is Revoked Between Check and Write

Suppose a request starts while the impersonation session is active; PDP returns `Permit`. Then an administrator **revokes the session** or TTL expires, while the in-flight transaction is about to write data. This is a **time-of-check/time-of-use (TOCTOU)** scenario if policy requires the session to remain valid at commit. A banner updating accurately after expiry **does not protect** the operation already running on the backend. Domain services/transactions must preserve critical invariants on operator, target, impersonation-session revision, action/resource/tenant, and validity timestamp at the point of write, or apply equivalent consistency mechanisms.

```text
t0: Operator Hoa impersonates An, session imp-217-01 active
t1: PDP returns Permit for an action within support scope
t2: Session imp-217-01 is revoked, banner begins revalidating
t3: Stale request attempts to write to course-42
Expected: no commit violating policy, no success event emitted
```

Test using barriers or transaction hooks rather than relying on random timing; check database, outbox, jobs, and audit **before and after**. Distinguish the `Permit` decision at t1 from the `Conflict/NotExecuted` outcome at t3. Specify clear revocation-effect guarantees when using distributed caches/tokens.

## 22. Testing Banner Functionality Across Session States

Fixture setup:

```text
Operator Hoa:
  support:impersonate granted in tenant A
  parent operator session active

Target An:
  user-An, tenant A, active

Impersonation session imp-217-01:
  operator=Hoa
  target=An
  tenant=A
  case=SUPPORT-217
  expiresAt=08:30 UTC
  status=active
```

### Behavior Matrix

| State / Event | Expected Banner | Non-UI Behavior |
| --- | --- | --- |
| Ordinary operator session | No impersonation banner | Normal operator permissions |
| Start succeeds | Banner shows Hoa/An/tenant A accurately | Support session active |
| Start Denied | Do not fake an active banner | No new impersonation session |
| SPA route change | Banner stays visible | API continues checking session |
| Reload / deep link | Banner appears before sensitive content | State fetched from server |
| Open new tab on shared session | Banner appears once context verified | Never read context from localStorage |
| Stop succeeds | Banner disappears after revalidation | Server revokes scoped session |
| Stop times out | Do not claim fake completion | State unavailable/retry |
| Session expires | Expiration notice or block | No further Permits |
| Target user disabled | Context revoked/denied per policy | Impersonation cannot continue |
| Operator loses `support:impersonate` | Session handled per revocation policy | Unauthorized actions stopped |
| Server returns invalid JSON | Block/Unavailable | Do not infer ordinary |
| Tenant selector switches to B | Must request new context/policy | Do not silently transfer tenant rights |
| Restricted API action | Banner stays visible, may note limits | Server Denies with no side effects |
| Back button after stop | Do not restore privileged target view | Revalidate; safe page caching |

### Positive and Negative Controls

Include **positive tests**: a legitimately issued impersonation session actually renders the banner and lets the operator end it.

Also include **negative tests**: an operator lacking permission cannot start, even if the frontend injects a banner via DOM tampering. Backend tests must prove no session was created and no target data was accessed.

## 23. Playwright Example: Banner Persists Across Routes and Reloads

The snippets below are **illustrative**; selectors and auth fixtures must integrate into your real application.

```ts
import { test, expect } from "@playwright/test";

test("banner stays visible during impersonation navigation", async ({
  page,
}) => {
  // Server fixture created valid Hoa -> An session.
  await signInAsSupportOperator(page, "Hoa");
  await startApprovedImpersonation(page, "user-An");

  await page.goto("/courses");
  const banner = page.getByTestId("impersonation-banner");

  await expect(banner).toBeVisible();
  await expect(banner).toContainText(
    "User impersonation mode",
  );
  await expect(banner).toContainText("An");
  await expect(banner).toContainText("Hoa");

  await page.goto("/courses/course-42");
  await expect(banner).toBeVisible();

  await page.reload();
  await expect(banner).toBeVisible();
});

test("end action returns to ordinary server session", async ({
  page,
}) => {
  await signInAsSupportOperator(page, "Hoa");
  await startApprovedImpersonation(page, "user-An");

  await page.getByRole("button", {
    name: "End user impersonation mode",
  }).click();

  // Navigate/revalidate per actual implementation.
  await expect(page.getByTestId("impersonation-banner"))
    .not.toBeVisible();

  const context = await page.evaluate(async () => {
    const response = await fetch("/api/session/context", {
      credentials: "same-origin",
      cache: "no-store",
    });
    return response.json();
  });

  expect(context.kind).toBe("ordinary");
});
```

A test checking only that the banner disappears can **pass falsely** if the frontend simply hides the DOM node. The test above also inspects server context. However, add backend integration tests to confirm **old cookies/tokens cannot access the target after stop**, because a context endpoint itself could also be miswired.

### Denied Start Test

```text
Given: Operator Huy lacks support:impersonate for tenant A.
When:  Huy calls POST start to access on behalf of An.
Then:  API returns Deny/403 per contract.
And:   no impersonation session is created.
And:   /api/session/context remains ordinary.
And:   frontend does not display banner as if start succeeded.
And:   An's private data is not returned.
```

## 24. Unit Tests for UI State and Display Data

Beyond E2E, test components individually:

```tsx
import { render, screen, fireEvent } from "@testing-library/react";
import { expect, it, vi } from "vitest";

const impersonatingContext: Impersonating = {
  kind: "impersonating",
  operator: {
    id: "operator-Hoa",
    displayLabel: "Hoa (support)",
  },
  representedUser: {
    id: "user-An",
    displayLabel: "An",
  },
  tenant: {
    id: "tenant-A",
    displayLabel: "School A",
  },
  caseLabel: "SUPPORT-217",
  expiresAt: "2026-12-02T08:30:00Z",
  sessionVersion: 7,
};

it("shows operator and represented user separately", () => {
  const onEnd = vi.fn();
  render(
    <ImpersonationBanner
      context={impersonatingContext}
      ending={false}
      onEnd={onEnd}
    />,
  );

  expect(
    screen.getByText("User impersonation mode"),
  ).toBeTruthy();
  expect(screen.getByText(/Hoa \(support\)/)).toBeTruthy();
  expect(screen.getByText("An")).toBeTruthy();

  fireEvent.click(screen.getByRole("button", {
    name: "End user impersonation mode",
  }));
  expect(onEnd).toHaveBeenCalledTimes(1);
});

it("disables end while end request is in progress", () => {
  render(
    <ImpersonationBanner
      context={impersonatingContext}
      ending={true}
      onEnd={() => {}}
    />,
  );

  expect(screen.getByRole("button", {
    name: "End user impersonation mode",
  }).hasAttribute("disabled")).toBe(true);
});
```

Component tests do not prove the backend prevented bypasses. Someone can still craft an HTML banner with Developer Tools; authorization and auditing must never rely on that.

## 25. Accessibility Testing: Beyond Looking at Screenshots

Manual and automated checks required:

1. **Keyboard-only:** Tab to end button, Enter/Space activates properly.
2. **Screen reader:** Can discern impersonation mode, operator name, and target.
3. **Focus:** Focus is not stolen arbitrarily on every route.
4. **Live announcements:** Mode start/end is announced sensibly; not re-announced every 1 second.
5. **Contrast:** Text, button, focus indicator, and disabled state meet applicable standards.
6. **200–400% Zoom:** Text does not overlap; button remains operable.
7. **Mobile:** Button has adequate touch size, does not cover controls or safe area.
8. **High contrast/dark mode:** Notice does not disappear due to background/theme colors.
9. **Reduced motion:** No flashing or jarring motion.
10. **Localization:** Long names, diacritics (e.g., Vietnamese), RTL languages if supported.
11. **Dialogs/full-screen:** Banner or equivalent mode indicator stays visible.
12. **Error state:** When session cannot be verified, error message and retry button are read properly.

### Do Not Check Only `aria-label`

Having an `aria-label` does not guarantee usability. Test **reading order, focus, and live announcements** on target browsers/screen readers. Automation catches some issues, but never replaces manual testing.

## 26. Security Testing: Banner and Server Must Agree

Security scenario matrix:

| Scenario | UI Expectation | Server Expectation |
| --- | --- | --- |
| Client sets `isImpersonating=true` | May show fake DOM if locally tampered | **Does not** grant impersonation permission |
| Client hides banner via CSS | UI affected locally | Authorization unchanged |
| Client sends `X-Act-As=user-An` | Banner does not switch target | Server ignores spoofed header |
| Operator lacks `support:impersonate` | Start does not report success | Deny, no session created |
| Session revoked, stale tab | Revalidation blocks/updates state | Sensitive actions Denied |
| Stopped in Tab 1, Tab 2 still open | Tab 2 soon revalidates | Old token/session loses access |
| Swap target from An to Binh via query param | Banner does not switch itself | Must go through new start/authorization |
| Tenant A to B | Banner reflects trusted context | Cannot use A's permissions to read B |
| Operator loses support role | UI updates upon revalidation | Session rejected/revoked per policy |
| Network fails during stop | Does not claim ended | Does not assume state; no side effects |
| SSR/cache returns another person's context | Never displays cross-session data | `no-store`, session-bound responses |
| API returns 403 yet already queued a job | Banner may look fine | **Bug:** must not cause unauthorized side effects |

### Testing No-Side-Effects

An unauthorized request during impersonation should verify:

- Zero DB records inserted/updated/deleted.
- Zero business/outbox events created.
- Zero jobs/emails/webhooks enqueued on target's behalf.
- Zero roles/tokens granted or passwords changed.
- Zero new export files created.
- Zero data from another tenant in responses.
- Audit records actual operator and Deny/NotExecuted.

**An HTTP 403 alone is insufficient**, because an API might have written data before denying.

## 27. End-Impersonation Flow Across Tabs and Back Navigation

Scenario:

```text
08:00  Hoa opens Tab A impersonating An.
08:05  Hoa opens Tab B viewing An's submission.
08:10  Hoa clicks End in Tab A.
08:11  Hoa returns to Tab B via the Back button.
```

Goals:

- Tab A reports end success only after server confirmation.
- Tab B detects the context changed and stops treating itself as impersonating.
- Target APIs in Tab B deny requests once the session ended.
- Back/bfcache never resurrects a revoked session.
- If sensitive target content may linger in DOM/history, the app must clear data or redirect when mode expires.

### Controlling bfcache

You can listen to the `pageshow` event:

```ts
window.addEventListener("pageshow", event => {
  // Page restored from history/BFCache: revalidate.
  if (event.persisted) {
    void refreshSessionContextFromServer();
  }
});
```

This is purely a **UI refresh mechanism**, not a substitute for server checks. For pages holding sensitive data, also evaluate cache headers, lifecycle, and target browser behavior.

### Ending on One Device Does Not Automatically End Another Device

If an operator has multiple devices/sessions, policy must decide whether stop ends only the **current impersonation session** or all impersonation sessions for the same target. The banner should accurately reflect scope rather than claiming "all devices signed out" when only one session ended.

## 28. Observability, Operations, and Tracking Banner Quality

Because the banner is sensitive for operational safety, track operational signals:

- Rate of impersonation sessions created successfully yet client failed to load context.
- Rate of screens/routes displaying the banner while mode is active.
- Sessions that expired while clients failed to transition state.
- Count of failed or unverifiable stops.
- Cross-tab stale mode and context cache errors.
- Operator/represented-user mismatches between audit and UI responses.
- Accessibility and contrast regressions after theme/layout changes.
- Time from server revoke until UI detection, **never confused** with actual backend permission revocation latency.

### Do Not Measure Using Sensitive Data

Telemetry need not store full names, emails, or student content. Log trace IDs, protected session IDs, mode status, route classes, error codes, and design versions per security policy.

### When Incident Response Is Needed

If signs appear that the banner failed to render on a route or stop did not actually revoke a session, treat it as a **support safety issue**. Investigate together: start/end logs, session store, action audits, side effects, and invoked APIs—don't just patch CSS.

## 29. Hands-On Exercise

A training platform has support agent Hoa, user An in tenant A, and a valid support case. The system has a React SPA, REST API, GraphQL, export workers, and two session types: operator session and impersonation session.

**Tasks:**

1. **Design banner copy** stating actual operator, represented target, tenant, expiration time, and end button. Explain how to limit PII.
2. **Draw the state machine** including checking, ordinary, impersonating, ending, expired, and unavailable. What UI/interaction applies to each state?
3. **Define the session-context API**: what data it returns to UI, cache policy, and how to validate schema/unknown modes.
4. **Place the banner in the app shell** so it persists across route changes. Describe SSR/hydration, full-screen, and mobile handling.
5. **Write a React component** using semantic text, accessible button, responsive layout, and reasonable status announcements.
6. **Design start/end APIs** with RBAC/ABAC, tenant, target, case, TTL, CSRF, audit, and session invalidation.
7. **Ensure the banner is never used for authorization**: server checks action/resource on every request.
8. **Design multi-tab handling**: focus/visibility/bfcache revalidation and the difference between UI events and authoritative permissions.
9. **Build a matrix of at least 12 test cases**: start Permit/Deny, route change, reload, stop success/error, expired session, target switch, tenant switch, keyboard, screen reader, client storage tampering, and stale tab.
10. **Test no-side-effects** when the operator attempts forbidden actions like `membership:assign_role` or `grade:finalize` in support mode.
11. **Design auditing** recording operator, target, impersonation session, action/resource, policy version, and outcome.
12. **Analyze an incident**: the banner disappeared after opening GraphQL course detail in a micro-frontend, yet the server remained impersonating. Why must this be fixed even though the backend kept permissions accurate?

### Self-Check Question

**Scenario:** Hoa is accessing on behalf of An. After clicking "End", the frontend immediately sets `localStorage.isImpersonating=false` and hides the banner; the stop API returns `500`, leaving the server-side impersonation session active. Hoa proceeds to edit a course, thinking she returned to her ordinary session.

**Answer:** This is a **UI–server state desynchronization bug** prone to causing wrong-identity operations. The UI must never report having exited before the server confirms. Transition to `ending/unavailable`, revalidate authoritative session context, block sensitive interactions until verified, retry/safely stop, and audit. The backend must still evaluate permissions for every action; **hiding the banner must never alter security context**.

## Takeaways

**An impersonation banner is a visual, continuous, and accessible indicator** letting operators know **on whose behalf they are acting**, under **which operator identity**, within **what scope and duration**, and how to **end the mode**. The banner must appear consistently across routes, tabs, and reloads—never just a toast or small icon. Design must cover accessibility, mobile, privacy, clear copy, and error states.

**The banner does not grant permissions, prove identity, or replace auditing.** The server must keep actual operator and represented user separate, verify `support:impersonate` plus every action/resource/tenant, create/revoke scoped time-limited impersonation sessions, fail closed, and audit the origin of actions. **Only remove the banner once termination is verified; if verification fails, show an uncertain state rather than assuming an ordinary session.**
