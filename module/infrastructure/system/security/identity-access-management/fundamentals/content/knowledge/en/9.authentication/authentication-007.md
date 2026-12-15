# Reauthentication — Reauthentication

A user logs in early in the day, leaves their machine unlocked, and returns several hours later. The application still receives a valid session cookie. When a request arrives to replace an authenticator or grant administrative privileges, is that cookie enough to conclude the current actor still controls the account owner's authenticator?

Reauthentication is requiring and verifying authentication evidence again within a previously authenticated context. It prevents applications from relying indefinitely on an old login, while establishing the basis for decisions that demand fresher evidence. This mechanism must be enforced server-side and tied to session policy, authentication methods, and the protected operation.

## 1. What problem does reauthentication solve?

A login outcome belongs to a point in time. Afterward, a device may be left unattended, a cookie may be stolen, or the access context may change. An active session proves the caller is presenting the session credential; it does not by itself prove the user just exercised control over their authenticator again.

Reauthentication demands appropriate evidence to re-establish trust per policy. However, it does not eliminate all threats: malware on the device, phishable methods, or weak recovery flows can still lead to account takeover.

In session management guidance, NIST distinguishes reauthentication requirements from session maintenance and defines them by authentication assurance context. Do not pick an arbitrary timeout and claim every system achieves the same assurance level. See [NIST Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html).

### Distinguishing closely related concepts

| Mechanism | What changes? | What must not be inferred |
| --- | --- | --- |
| Reauthentication | An additional evidence verification event occurs per policy | That the user gains extra business permissions |
| Step-up authentication | Evidence satisfies higher or supplemental requirements | That every reauthentication is a step-up |
| Refresh token | Client obtains a new token via token issuance mechanism | That the user just entered or used an authenticator |
| Session activity renewal | Activity marker or expiration updates per policy | That active authentication time became fresher |
| Transaction confirmation | User confirms intent regarding operation details | That reauthentication occurred just from clicking a button |
| Authorization | Decides what the principal may do on a resource | That fresh authentication requirements can be skipped |

For example, re-verifying an equivalent method after a session idle timeout can be reauthentication. Requiring a stronger method for a sensitive function can simultaneously be reauthentication and step-up. Merely re-sending an existing cookie should not be called fresh proof when policy requires using an authenticator.

## 2. When is reauthentication needed?

### 2.1. By session time limits

Systems typically distinguish time boundaries:

- Inactivity (idle) timeout: period without activity counted per policy.
- Overall session lifetime or authentication period: a cap not extended indefinitely by routine requests.
- Operation freshness window: maximum elapsed time since an authentication event satisfying a function's requirements.

These limits answer different questions. A session that just made a request seconds ago may still have originated from a login many hours earlier.

Hypothetical design example: a session has an 8-hour overall limit and a 20-minute inactivity limit, whereas replacing an authenticator requires evidence accepted within the past 5 minutes. These are illustrative numbers; organizations must choose values based on risk, UX, architecture, and compliance requirements.

If reauthentication succeeds, which counters reset must follow policy. Do not default to resetting every timer and making sessions infinite; nor assume every timeout type is satisfied by the same evidence.

### 2.2. Before sensitive operations

Typical candidates include changing passwords, adding or removing authenticators, updating recovery info, granting special privileges, or exporting large scopes of data. OWASP recommends requiring reauthentication for sensitive functions and after relevant risk events. See [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html).

Requirements depend on intent. Changing a public display detail differs from changing a recovery notification address. Do not group every action under “edit profile” and apply one uniform policy merely because they share a screen.

### 2.3. When risk or state changes appear

Account recovery, device changes, detected anomalous behavior, or suspected credential exposure may trigger fresh authentication requirements. Signals must be judged by trustworthiness; a single IP change does not by itself prove account compromise.

If the account or session is already known to be revoked, do not use reauthentication to bypass the revocation. Handle account state, credentials, and incidents via an authoritative process before restoring access.

## 3. Managing authentication timestamps properly

### 3.1. Do not use the wrong timestamp

| Timestamp field | Meaning | Can it substitute for fresh authentication time? |
| --- | --- | --- |
| `lastActivityAt` | Latest request or activity recorded by server | No |
| `sessionCreatedAt` | Local session creation time | Not necessarily; session may derive from an old SSO result |
| `tokenIssuedAt` | Token issuance time | Not necessarily; may be newly issued without active auth |
| `verifiedAuthenticationAt` | Time of verified authentication event | Yes, if method and context satisfy policy |
| `credentialChangedAt` | Time a credential was changed | Does not prove current actor reauthenticated |

The field names above illustrate an application model. Define provenance and semantics before use rather than picking any timestamp that looks recent.

### 3.2. Freshness always pairs with method and scope

A simple condition can be expressed as:

```text
Requirements satisfied when all hold:
  principal and session remain eligible
  AND a verified authentication event exists for the exact principal
  AND method satisfies the operation's policy
  AND event falls within the accepted time window
  AND result is used within its permitted scope
```

A password verified just now does not satisfy every requirement merely because it is fresh. If policy requires a method with other properties or additional factors, those conditions must be checked.

Authoritative time comes from the server or a verified result from a trusted issuer. Do not use client-supplied clocks to decide freshness. In distributed systems, handle bounded clock skew, implausible timestamps, and overly stale data; do not widen windows indefinitely just to avoid errors.

## 4. Reauthentication flow for a sensitive operation

Suppose a user already has a valid session and requests to replace an authenticator. The application determines current evidence is not fresh enough for that operation.

```mermaid
sequenceDiagram
    participant U as User and browser
    participant A as Application
    participant V as Verifier or IdP
    participant D as Account management service
    U->>A: Request to replace authenticator
    A->>A: Check session, permissions, and freshness requirement
    A-->>U: Reauthentication required; operation not executed yet
    U->>V: Complete required method
    V-->>A: Authentication result per integration mechanism
    A->>A: Verify evidence, subject, transaction, and freshness
    A->>A: Complete one-time transaction and update session context
    A->>D: Recheck permissions and state before mutation
    D-->>A: Valid mutation result
    A-->>U: Report operation outcome
```

### Step 1 — Gate at the enforcement point

The backend determines the need for fresh evidence based on action type and policy. Do not merely pop up a UI dialog while leaving the authenticator-replacement endpoint open to direct unverified requests.

The application may hold the operation intent as temporary state, but must not modify the sensitive resource before reauthentication requirements pass. Distinguish clearly between “saved draft awaiting verification” and “executed change”.

### Step 2 — Create a pending transaction

The transaction should have an unpredictable identifier, expiration, attempt limits, principal, session binding, and purpose. For operations needing content binding, also store a reference or normalized representation of the intended change.

Simulated internal example:

```yaml
transactionRef: reauth-example-71
subject: user-example-427
sessionGeneration: session-generation-example-3
purpose: authenticator.replace
pendingChangeRef: change-example-19
requiredMethodPolicy: approved-account-change-method
maxAuthenticationAgeSeconds: 300
transactionLifetimeSeconds: 120
state: PENDING
```

Durations are illustrative choices for the example, not universal configurations. References are not session cookies. Authoritative data is kept server-side or protected appropriately; clients must not arbitrarily alter `subject`, `purpose`, or `state`.

### Step 3 — Verify evidence and subject

Use a method validly bound to the account and accepted by policy. If authenticating through an IdP, verify the result per protocol; if verifying directly, use the functionality of the chosen authentication component.

Crucially, the reauthenticated principal must match the transaction's account. If the browser has multiple SSO accounts signed in and the user picks a different account, never use that result to approve a change for the original account.

Each challenge must be bound per protocol, non-reusable, and properly attempt-limited. A “reauthenticated” notice from JavaScript or a `reauthenticated=true` field is not evidence.

### Step 4 — Update the session in a controlled manner

Record the verified authentication event alongside method, timestamp, and usage scope. When rotating the session identifier per session management rules, handle invalidating the old identifier and rebinding server-side pending transactions so old cookies do not unintentionally inherit the new result.

Do not simply set a permanent boolean like `hasReauthenticated=true`. Satisfied conditions can expire, be revoked, or be unsuitable for subsequent operations.

### Step 5 — Recheck before executing

While the user completes the challenge, the account might be locked, a role removed, or transaction content altered. Therefore, before committing the action, recheck mutable conditions and enforce authorization.

One-time transactions need replay protection and proper concurrency control. If the operation requires atomicity or idempotency, handle that at the business layer; completing authentication does not automatically solve duplicate request submissions.
