# Session fixation

## 1. What is session fixation and why specify it separately?

**Session fixation** is a scenario where an attacker causes a victim to use a session identifier that the attacker already knows or can use, and the system subsequently binds the victim’s authentication result to that same identifier. The attacker reuses the known identifier to access the authenticated session.

The design flaw lies in **carrying a session identifier from an untrusted context into a higher-privilege context without changing the access binding appropriately**. The victim’s password may remain secret, login may happen over HTTPS, and the user may complete MFA; the post-login session can still be used by whoever holds the old ID.

For example, a website issues session ID `S0` to an unauthenticated visitor to keep language and cart settings. The attacker obtains `S0` and, through a channel the system accepts, causes the victim’s browser to use it. The victim logs in successfully. If the server simply adds `userId` to session `S0`, both the victim and the attacker can send `S0` to access the victim’s account.

In the security requirements module, “prevent session fixation” must be translated into observable behaviors: where the ID changes, what access the old ID loses, which data is retained, and what evidence demonstrates there is no path back to the authenticated session via the old ID.

### 1.1. Concepts to distinguish

| Concept | Meaning in this lesson |
| --- | --- |
| Session ID | Value sent by the client for the server to locate or verify a session |
| Session state | Server-side state or protected state within the session mechanism |
| Authentication context | Identity, authentication method, assurance level, and authentication timestamp of the session |
| Authorization context | Permissions the system grants the session on resources |
| Rotation | Replacing the session identifier/access credential at a defined boundary |
| Invalidation | Making an identifier or session no longer accepted within the specified scope |

Changing the value shown in the browser is insufficient if the server still accepts the old ID and maps it to the same privileged session. Similarly, deleting a cookie in one browser does not invalidate a copy of the cookie held by another client.

### 1.2. Distinguishing from closely related issues

| Issue | Key characteristic | Related control direction |
| --- | --- | --- |
| Session fixation | ID is already known/usable by the attacker before the victim completes authentication | Rotate ID at authentication boundaries, do not elevate old ID, and control ID acceptance sources |
| Session hijacking | Attacker steals or misuses a session, e.g., capturing a token after login | Token protection, anti-leakage, revocation, and usage controls |
| Session ID prediction | ID can be guessed due to weak generation | Suitable random generator and avoid predictable inputs |
| CSRF | Browser sends an unwanted request with existing credentials | Anti-CSRF mechanisms and request-context verification |
| Login CSRF | Victim is logged into a session with an attacker-chosen account | Protect login flow and bind authentication transactions |

These issues can occur together, but one measure cannot be used to infer that all have been addressed. A strong random session ID can still suffer from fixation if the server retains a valid ID that the attacker already knew. Rotating the ID after login also does not by itself solve login CSRF.

## 2. Attack model: no need to guess the ID

To understand the risk, consider an application using server-side sessions and an `APPSESSION` cookie.

```mermaid
sequenceDiagram
    participant A as Attacker's client
    participant V as Victim's browser
    participant S as Application server
    A->>S: Start an unauthenticated session
    S-->>A: Session ID S0
    Note over A,V: Through a weakness, the victim uses S0
    V->>S: Log in with S0 and valid credentials
    S->>S: Design flaw: attach userId to S0
    S-->>V: Login succeeds, still using S0
    A->>S: Send S0 to an authenticated resource
    S-->>A: Victim's data
```

`S0` may be generated completely at random by the server itself. The attacker only needs to possess a pre-authentication session and make the victim use that session; choosing an arbitrary ID string is not strictly necessary.

Key conditions of the scenario:

1. The attacker knows or can use a session identifier before the victim authenticates.
2. There is a path to inject that identifier into the victim’s flow that the application accepts.
3. The system upgrades the session to authenticated or increases privileges while still allowing the old ID to use the new privileges.
4. No other binding effectively prevents the attacker’s client from using that session.

Additional bindings such as device signals or network addresses can help detect anomalies, but they should not replace rotating the ID and disabling access via the old ID. Network addresses can be shared, change legitimately, or be controlled by intermediate infrastructure.

## 3. Session ID acceptance channels are part of security requirements

### 3.1. Do not accept session IDs from everywhere

An application might accept IDs from cookies, URLs, query strings, bodies, custom headers, or framework URL-rewriting mechanisms. If only cookies are protected while `sessionId` is still accepted in the URL, an alternate channel can sustain fixation capability.

For web applications choosing cookies as the session channel, requirements should explicitly state:

> The server accepts session identifiers only from the designated cookie. Values of the same name in URLs, query strings, request bodies, or headers must not be used to select or replace a session.

If an API is designed to use tokens in headers, that is a separate contract that must be specified. Do not automatically allow the same endpoint to accept multiple session credential types just because a library supports it.

Accepting session IDs via URLs also risks leaking the ID through browser history, logs, copied links, or URL-processing components. Removing IDs from URLs both reduces ID-seeding paths and eliminates certain leak paths, though rotation at authentication boundaries is still required.

### 3.2. Accept only server-managed IDs

If a client sends a non-existent ID, the server should not adopt that arbitrary value as the ID of a new session. The server may reject the request or create a new session with a server-generated ID, depending on the endpoint’s contract.

However, this requirement only addresses client-chosen IDs. It does not completely block an attacker from using a valid ID already issued by the server. Therefore, the following are simultaneously required:

- Control over generating and accepting session IDs.
- Control over channels introducing IDs into requests.
- Rotating IDs upon authentication or policy-defined privilege context changes.
- Preventing the old ID from reaching new state or privileges.

### 3.3. Cookie scope and cookie injection

An overly broad cookie scope can increase exposure from less-trusted applications or subdomains. The system must identify which applications can set session-related cookies and whether cookie names conflict.

Attributes that typically require specification:

| Cookie attribute/setting | Purpose | Limitations to remember |
| --- | --- | --- |
| `Secure` | Send cookie only over HTTPS per browser behavior | Does not invalidate the old ID on the server |
| `HttpOnly` | Restrict JavaScript cookie access via standard APIs | Does not replace XSS prevention or rotation |
| Appropriate `SameSite` | Limit certain cross-site cookie-sending contexts | Not a general-purpose anti-fixation mechanism |
| Omit `Domain` when unnecessary | Scope cookie to the host that set it | Still requires controlling applications and ID channels on that host |
| `__Host-` prefixed cookie name where appropriate | Require supporting browsers to enforce `Secure`, `Path=/`, and no `Domain` | Must test compatibility and all actual flows |

`HttpOnly` is not automatically included with the `__Host-` prefix; if the system requires it, configure it separately. `SameSite` must also be chosen according to login flows, callbacks, and real integrations. Do not write a blanket value and assume all SSO flows keep working.

If a request contains multiple cookies with the same name, the server usually does not receive the original `Domain`/`Path` attributes in the `Cookie` header to distinguish their sources. Contracts must avoid conflicting names/scopes and handle ambiguous situations safely rather than assuming “the first cookie is always right”.

## 4. Core requirement: rotate the ID and sever the old ID’s privileges

### 4.1. Rotation must occur at authentication boundaries

After credentials are verified and before the session is used to perform authenticated actions, the system must switch to a new server-generated identifier. The new ID must have unpredictability suited to the session mechanism and must not be derived directly from the old ID, user ID, or time.

Desired flow:

```text
S0: unauthenticated session
        |
        | authentication succeeds + rotation
        v
S1: logged-in session

S0 must not access authenticated privileges/state of S1.
```

Verifiable conditions include both `S1 != S0` and that `S0` can no longer exercise post-authentication privileges. Simply checking that the returned cookie changed is insufficient.

Depending on the architecture, the system may update a session record’s ID or create a new session and destroy the old one. Implementations differ, but the security outcome must be equivalent: the party holding the pre-authentication ID does not receive the privileges of the post-authentication session.

### 4.2. Do not maintain an alias from the old ID to the new session

A dangerous “compatibility” pattern is storing a mapping `S0 -> S1` and transparently routing every request bearing `S0` to session `S1`. An attacker holding `S0` would be transitioned into the new privileges just like the victim.

If parallel browser requests need handling, the forwarding mechanism must not grant authenticated state, return the new ID, or provide a path to recover the new session based solely on the old ID. Availability must be solved while preserving trust boundaries.

The old ID can be rejected outright or treated as having no session depending on the endpoint contract. If a new anonymous session is created, that session must be independent and must not carry the privileges of the newly authenticated account. In all cases, the old ID must not continue serving as a key to the logged-in session.

### 4.3. Boundaries to identify in the specification

Beyond initial login, the system must evaluate transitions that elevate or alter trust context:

- Completing MFA when that step raises authentication assurance.
- Step-up authentication before a sensitive operation.
- Switching to administrative mode or authorized impersonation.
- Logging in as a different user in the same browser.
- Switching organization/tenant context if that operation alters the session’s authorization binding by design.

Not every user-data change requires the same rotation policy. The specification must list the application’s specific boundaries and define what the old ID is permitted to do after each boundary. Rotating the ID also does not replace resource authorization checks or revoking removed permissions.

## 5. Pre-login session is not a trusted state source

### 5.1. Transfer state using an allowlist

Applications often wish to retain shopping carts, language, or form progress after login. Copying the entire old session to the new session can carry over attributes previously set by an attacker.

Example anonymous session contents:

```text
locale = vi
cartReference = cart-42
returnUrl = /account
userId = value written by a buggy flow
isAdmin = true
mfaComplete = true
```

Authentication or authorization attributes in an anonymous session must not be treated as authoritative. `userId`, roles, authorized tenants, MFA status, and privilege flags must be established from trusted authentication results and authorization decisions.

Even data permitted to persist needs business-level validation:

| Pre-login state | Handling to specify |
| --- | --- |
| Locale/UI preferences | Retain only values belonging to a valid set |
| Anonymous shopping cart | Apply ownership, merge rules, and appropriate content checks |
| Post-login redirect URL | Use only validated destinations; do not forward arbitrary URLs verbatim |
| Authentication context | Re-establish from trusted authentication results |
| Roles/permissions/tenants | Recompute or verify against authoritative permission sources |
| Session-bound CSRF token | Re-issue/re-bind per design after session transition; do not copy blindly |

Rotation protects the session identifier. It does not prove data carried over from the old session is safe. A cart or transaction prepared by another party still requires business validation rules even after the post-login session properly rotates its ID.

### 5.2. Do not elevate a session upon partial login completion

In multi-step login, “password verified, MFA pending” must be distinguished from fully authenticated. Sensitive endpoints must not simply check `userId != null` and permit access.

Example states:

```text
ANONYMOUS
    -> PASSWORD_VERIFIED_MFA_PENDING
    -> AUTHENTICATED
    -> STEP_UP_VERIFIED
```

Each policy-defined boundary crossing must have an appropriate session-binding mechanism. If an attacker holds an ID from a prior step, that ID must not exercise privileges of a later step. Challenge data, attempt counts, and expiration still require controls per the authentication design; rotating the ID alone does not replace those controls.

Failed logins must also not leave behind a privileged authentication context. If the flow errors after password verification but before completing session transition, the system must avoid leaving a half-authenticated state accepted by other endpoints.

## 6. Session transition transactions and multi-node environments

### 6.1. Do not elevate the old ID even in an intermediate step

The following sequence can create an unintended access window:

```text
1. Attach userId and roles to S0.
2. Write S0 to the session store.
3. Only afterward rotate S0 to S1.
```

Between steps 2 and 3, a concurrent request carrying `S0` may be treated as logged in. The design must ensure attaching the authentication context and cutting off use of the old ID form a consistent transition for authorization checks.

The following pseudocode describes the contract, not a framework API or copy-paste-ready code:

```text
completeAuthentication(oldId, verifiedAuthentication):
    require verifiedAuthentication came from a trusted authenticator

    atomically in the session system:
        require oldId has not already completed a conflicting transition
        oldState = read pre-auth state if still valid
        safeState = select and validate allowlisted fields
        newId = generate unpredictable new ID
        create session newId with safeState and verifiedAuthentication
        invalidate oldId for post-auth privileges/state
        do not create an alias allowing oldId to access newId

    send newId via cookie per defined contract
    do not log raw oldId/newId
```

“Atomically” is a requirement on observable outcomes, not a claim that every session store supports identical transactions. Concrete mechanisms may use atomic operations, versioning, locks, or an appropriate state model. If a library guarantees this only partially, the missing portion must be addressed in the architecture.

### 6.2. Caches and session replicas must align with the goal

In a multi-node system, rotating an ID on node A while node B still accepts elevated state under the old ID causes anti-fixation requirements to fail.

The specification must define:

- Authoritative source of session state and invalidation status.
- When a session transition is considered complete.
- How other nodes learn the old ID is no longer valid for new privileges.
- Behavior when the session store, cache, or synchronization channel fails.
- Constraints on requests already executing at transition time.

For login fixation protection, there should be no grace period during which the pre-login ID still accesses post-login session privileges. If the caching mechanism cannot guarantee this, change the implementation instead of merely writing “eventual consistency” in the docs.

### 6.3. Concurrent requests and cookie-delivery failures

Browsers can send multiple requests simultaneously or multiple tabs may log in together. Prevent two requests from concurrently transitioning `S0` and overwriting each other’s results or restoring the old session. A transition losing a conflict must be handled explicitly, such as prompting to restart the appropriate flow; do not link the old ID to an authenticated session merely to avoid UI errors.

If the server transitioned the session but the response carrying the new cookie fails to reach the client, the application must recover safely. It may require re-login depending on design, but must not restore privileges under `S0` because “the client did not receive S1”. Cleaning up unused new sessions belongs in the session lifecycle policy.

For requests started before transition time, the specification must clarify the authorization decision point and behavior for long-running tasks. Unauthenticated requests must not automatically gain privileges just because a shared session object was just attached to a user. For sensitive operations, avoid executing against a mutated state reference without checking the appropriate context.

## 7. Applying to federated login and tokens

### 7.1. SSO does not replace local application session rotation

An Identity Provider authenticating a user does not mean the application’s local session is protected from fixation. The callback-receiving application must still validate the login transaction per the protocol used, verify the result, and create/transition the local session appropriately.

Values used to bind login transactions, such as `state` or `nonce` when required by the protocol, serve specific purposes. Do not treat them as reusable session IDs in place of the application session. Conversely, rotating the session ID does not replace validating protocol values and bindings.

Requirements must cover every path that creates an authenticated session: login forms, SSO callbacks, magic login links, access recovery mechanisms, or auto-login paths if supported by the system. A correct primary login path leaves risk exposed if a secondary callback retains the pre-authentication ID.

### 7.2. Self-contained token sessions

Do not phrase the control merely as “rotate the cookie” if the application also uses header tokens or tokens tied to another session record. Identify exactly which credentials grant access.

With a self-contained token model, elevating identity/privileges requires issuing new credentials from a trusted source. A pre-authentication token must not continue to be interpreted as stronger authentication evidence merely because the server updated an associated mapping. If refresh tokens or auxiliary tokens exist, specify their lifecycle and bindings so no privilege-recovery path exists using old credentials.

One cannot “edit claims” of an already-issued token without creating a new token with corresponding integrity protection. Having issued a new token also does not prove the old token lost privileges. Authentication, authorization, and revocation semantics of the specific model in use must be verified.

## 8. Verifiable requirements set

Suppose an account management portal uses cookies and a shared session store. The following requirements illustrate how to link risks to behaviors and acceptance evidence.

| ID | Requirement | Acceptance evidence |
| --- | --- | --- |
| SF-01 | Server accepts session IDs only via the designated cookie for web endpoints | Values in URL, query, body, and headers do not select or replace a session |
| SF-02 | IDs not issued/managed by the server must not be accepted verbatim as a new session ID | Send a client-chosen ID; server rejects or creates an independent new ID per contract |
| SF-03 | Every transition from anonymous to authenticated session issues a new ID before granting post-login privileges | Post-auth ID differs from pre-auth ID across every login flow in scope |
| SF-04 | Pre-login ID cannot access the authentication context, protected data, or ID of the post-login session | A second client using the old ID is denied and receives no upgrade path to the new session |
| SF-05 | MFA/step-up and listed privilege boundaries must not grant new privileges to prior-step session credentials | ID from before each boundary cannot perform actions at the new privilege level |
| SF-06 | Only allowlisted and validated pre-login attributes are carried over to the new session | Valid UI state is retained; principal/role/MFA attributes set by untrusted sides are ignored |
| SF-07 | Rotation outcomes take effect on all nodes serving protected endpoints, with no grace window granting new privileges to the old ID | Using the old ID across nodes after transition completion yields no new privileges |
| SF-08 | Session cookies are set with policy-defined name, scope, and attributes; ambiguous cookies are handled safely | Inspect responses and behavior with duplicate cookie names in in-scope flows |
| SF-09 | Session transition failures must not return login completion while the old ID exercises new privileges | Simulate store errors, conflicts, and response failures; old ID is never observed holding post-auth privileges |
| SF-10 | Audit logs identify session transition events and outcomes without storing raw session IDs | Events include transition type, timestamp, outcome, and correlation ID per log policy |

“Every flow” must be concretized into the list of endpoints/flows within project scope. That phrase is no substitute for inventorying form logins, SSO callbacks, MFA, step-up, and other session-creation paths the application actually provides.

## 9. Designing acceptance scenarios with two independent clients

### 9.1. Primary case: using a valid server-issued ID

Tests should use two independent cookie jars in an authorized testing environment. If two tabs share the same cookie jar, the new cookie may update across both automatically and prevent testing the old ID.

```text
Client A: start an anonymous session, receive S0, and keep a copy of S0.
Client B: in a controlled test setup, adopt S0 before login.
Client B: log in using a valid test account.
Client B: receive S1, confirm S1 differs from S0.
Client B: use S1, access resources with proper permissions.
Client A: still using S0, call the authenticated resource.
Expected: A does not receive B's data/privileges and does not obtain S1 from S0.
```

Setting the cookie under test control does not by itself prove an ID-seeding vector exists in the wild. It tests the security of the **session transition boundary** when the pre-login ID is already known. Testing ID-seeding paths is a separate test effort based on the application’s real attack surface.

### 9.2. Additional cases

| Test case | Objective |
| --- | --- |
| Arbitrary never-issued ID | Detect whether server accepts client-chosen IDs |
| Valid pre-issued anonymous ID | Test fixation without depending on ID guessability |
| Failed login | Do not leave old session with a usable authentication context |
| Completing MFA or step-up | Lower-assurance ID cannot exercise higher-level privileges |
| SSO callback | Federated flow obeys the same local session boundary |
| Sending ID via URL/query/body | No out-of-contract ID acceptance channels |
| Parallel requests across multiple nodes | No window elevating old ID or restoring old state |
| Session store error during transition | Errors do not bypass rotation or elevate old session |
| Duplicate cookie names/scopes | Do not pick the wrong cookie based on unguaranteed ordering assumptions |
| Carrying over session attributes | Do not inherit role, principal, or MFA flags from untrusted state |

A test suite that sends only a chosen ID string and sees the server issue another ID can miss the core flaw: the server rejects unknown IDs yet still elevates a valid anonymous ID already held by an attacker.

### 9.3. Writing Given–When–Then criteria

```gherkin
Feature: No privilege elevation using pre-login session ID

  Scenario: Another client holds an anonymous ID before the victim logs in
    Given A holds a valid session ID S0 issued by the application for an anonymous session
    And B uses S0 in a controlled test setup
    When B completes the required authentication flow
    Then B receives a session ID S1 different from S0
    And S1 has only the permissions of the authenticated identity
    And A using S0 cannot access resources requiring login
    And A cannot obtain S1 or S1's authentication context using S0 alone
    And this result holds across all serving nodes within test scope
```

Distinguish HTTP status codes from security outcomes. An endpoint may redirect to a login page or return `401` depending on design; the critical criterion is that no protected data is returned, no privileged action executes, and no path to the new session is disclosed. Do not declare success from an error status code alone if business side effects still occurred.

## 10. Audit, monitoring, and incident handling

Rotation events may log transition type, outcome, timestamp, pre/post authentication levels, and a system-managed correlation ID. If relationships between sessions must be tracked, use a reference mechanism suited to the logging model and access permissions; do not put raw session IDs in logs merely for easy correlation.

Example event without session credentials:

```json
{
  "eventType": "session.authentication_transition",
  "transition": "anonymous_to_authenticated",
  "outcome": "SUCCESS",
  "oldSessionAccess": "NO_AUTHENTICATED_ACCESS",
  "correlationId": "auth-flow-b784",
  "principalRef": "account-582",
  "nodeId": "web-node-2"
}
```

`oldSessionAccess` in the log is merely what the system recorded, not a substitute for testing behavior with the old ID. Principal data and login history also require appropriate access and retention policies.

Signals worth reviewing include repeated use of a replaced ID, spikes in transition failures, or successful logins where multiple sources continue attempting to use the old ID. However, stale requests from multiple tabs or slow networks can produce similar signals. Correlate context rather than assuming every stale request is an attack.

When a fixation flaw is confirmed, remediation is not just fixing one `Set-Cookie` response. Fix the session transition path, assess issued sessions that may be affected, revoke per incident scope, and confirm other login flows do not share the same design defect. These actions must follow the real system’s incident response process.

## 11. Misconceptions to avoid

- **“Random session IDs cannot suffer fixation.”** An attacker can obtain a valid server-issued ID and make the victim use it.
- **“HTTPS and HttpOnly are enough.”** They protect specific leakage paths; they do not sever privileges of an ID already known before authentication.
- **“A new cookie differing from the old cookie means it is secure.”** The server may still maintain an alias or another node may still accept the old ID with new privileges.
- **“Keeping the old ID for a few seconds to avoid errors is harmless.”** If the transition window grants post-authentication privileges, it still gives the holder of the old ID an access window.
- **“MFA prevents all session sharing.”** If the prior step’s ID is elevated directly into the MFA-completed session, the holder of that ID can still enjoy the new state.
- **“Copying the entire session preserves user experience.”** Untrusted state can contain attributes or business references that should not be transferred intact.
- **“The framework enables it by default so no requirement is needed.”** You must know exactly which flows the framework handles, which config is active, and whether any custom login paths bypass that mechanism.

## 12. Self-check questions

1. Why can an unpredictable yet validly issued session ID still participate in a fixation attack?
2. After login, how can you prove the old ID is no longer a path to the new session beyond comparing two cookies?
3. Which attributes in an anonymous session are allowed to persist, and what source recreates principal, roles, tenant, and MFA status?
4. If the application has multiple nodes or session caches, where is the consistent transition point and how are stale requests handled?
5. Do SSO, MFA, and step-up flows pass through the same secure session-transition mechanism as form login?
6. If the client fails to receive the new cookie, does the recovery mechanism inadvertently re-grant privileges to the pre-login ID?
7. Do acceptance tests use two independent clients and a genuine server-issued anonymous ID?

Anti-session fixation requirements must ensure that anyone holding a pre-authentication session credential cannot benefit from the identity or privileges formed after authentication. Rotation, old-ID invalidation, carried-state controls, and acceptance testing across all session-creation flows together establish the evidence for this.
