# Rotating Session Identifiers After MFA or Step-Up Authentication

Someone opens a login page and receives a **temporary session** before entering a password. After the password is correct, they still have to verify a second factor. When MFA completes, the system may **elevate the session to a fully authenticated state**. If it keeps the same **session identifier (session ID)** that existed prior to authentication, an attacker who previously knew or fixed that ID may gain an opportunity to use the victim's new authenticated state.

The core control is **rotating the session identifier when trust boundaries change** (*session ID regeneration/rotation on authentication or privilege elevation*): issuing a new identifier, binding the verified authentication level to the new session, and making the old identifier **no longer usable to enjoy the new privileges**. This must be done upon completing MFA login and when a session undergoes **step-up authentication**, rather than merely regenerating a cookie superficially.

This lesson belongs to the **Authentication Sessions and Identity Federation** chapter of module **SECURITY_AUTHENTICATION_MULTI_FACTOR_AUTHENTICATION** with the goal of *understanding the nature of multi-factor authentication and related factors*. The knowledge is **general information security**, independent of any specific programming language, framework, web server, or login platform.

**After this lesson, you will be able to:**

1. Distinguish between **session ID**, session state, and MFA evidence.
2. Explain the **session fixation** mechanism and why successful authentication does not automatically eliminate that risk.
3. Design the **pre-auth → MFA pending → MFA completed → step-up** flow with corresponding identifiers and privileges.
4. Determine how to **create a new session, invalidate the old session, transition valid state**, and handle concurrent requests.
5. Distinguish rotating **session cookies**, **access tokens**, **refresh tokens**, and separate sessions of the **Identity Provider (IdP)** vs. **Relying Party/Service Provider (RP/SP)**.
6. Write a testing checklist ensuring that old IDs can no longer be used after completing MFA or elevating authentication level.

## 1. What Is a Session ID and How Does It Differ from an MFA Result?

A **session** is a service-managed context associating consecutive requests with a principal, authentication state, and access permissions. A browser may hold a cookie containing a **session ID**, while the server uses that ID to retrieve session data.

Conceptual structure example:

~~~text
Browser cookie:
  __Host-session=<RANDOM_VALUE_NOT_A_REAL_EXAMPLE>

Server-side session data:
  session_id: <secret identifier, never displayed/logged>
  account_id: user-example
  auth_state: primary_verified
  assurance: MFA requirement not yet completed
  authenticated_at: <timestamp, if any>
  expires_at: <expiration timestamp>
~~~

**A session ID is a bearer secret in many architectures:** anyone holding the valid value can send requests attached to that session, unless additional binding or protection layers exist. Therefore, the ID must be **unguessable, unexposed, and securely transmitted and stored**.

**MFA success**, by contrast, is **an event/evidence** indicating that authentication requirements were met. That result does not automatically replace the ID held in a cookie or token. The application must **update session boundaries properly**.

### Three Data Types That Must Not Be Equated

| Component | Function | Common mistake |
| --- | --- | --- |
| **Session ID** | Points to a session or represents authority to use the session | Keeping the same ID before and after privilege elevation |
| **Authentication state** | Indicates which factors were verified, when, and at what assurance level | Trusting an **mfa=true** flag sent by the client |
| **MFA evidence** | Valid OTP, WebAuthn assertion, federated authentication result from IdP... | Treating single-use evidence as permanent authority or using it for another session |

Rotating the session ID addresses **a risk of session takeover across privilege changes**; it does not replace **accurately verifying MFA evidence**.

## 2. Why Rotate the ID: The Session Fixation Mechanism

**Session fixation** occurs when an attacker forces or tricks a victim into using a session ID that the attacker **already knew or controlled before the victim authenticated**. If the service keeps using that ID after successful login, the attacker can resubmit the ID and inherit the victim's logged-in state.

~~~mermaid
sequenceDiagram
    participant T as Attacker
    participant U as Victim
    participant S as Service
    T->>S: Obtains/knows a pre-auth session ID
    T-->>U: Causes browser to use the known ID
    U->>S: Enters login credentials and completes MFA
    alt Service does NOT rotate ID
        S->>S: Elevates privileges directly on the old ID
        T->>S: Submits the known ID
        S-->>T: Risk of gaining access as the victim
    else Service rotates ID properly
        S->>S: Issues new ID, invalidates old ID
        S-->>U: New session cookie
        T->>S: Retries old ID
        S-->>T: Rejected
    end
~~~

Key takeaway: the attacker in this model **does not need to bypass MFA themselves** if the service turns the **previously known ID** into the key to the victim's MFA-authenticated session.

### Fixation vs. Hijacking

- **Session fixation:** the attacker knows/sets the ID **before** the user logs in or elevates privileges; the service keeps the same ID across the security boundary.
- **Session hijacking:** the attacker steals or abuses an **already authenticated ID/token** via XSS, compromised device, logs, proxy, or another vector.

**Rotating the ID after MFA mitigates fixation but does not prevent all forms of hijacking.** If the new ID is subsequently leaked, cookie security, XSS prevention, device protection, session limits, and token revocation are still required.

## 3. Moments Requiring a New Trust Boundary

Not only at initial login—**every significant change in authentication level or privilege** warrants evaluating whether to rotate the session ID.

| State transition | Example | Session management requirement |
| --- | --- | --- |
| Unauthenticated → authenticated | Complete single-step sign-in | Issue a new ID rather than elevating a guest ID |
| Passed password → completed MFA | Valid password, then TOTP or FIDO | Issue a new MFA session ID; pre-MFA ID must hold no high privileges |
| Normal session → stepped-up | Additional verification when opening admin panel | Rotate ID or create tightly bound elevated session/capability |
| Role/privilege change | Becoming an administrator, accessing sensitive resources | Update session and rotate ID when privilege level changes; check authorization |
| Account recovery | Completing recovery process | Revoke/rotate sessions per policy; inspect old sessions |
| Credential change | Changing password, adding/removing MFA | Evaluate revoking related sessions; protect subsequent authentication |
| Risk-triggered reauthentication | Old session suspected, user re-proves identity | Stop trusting old ID/context unconditionally |

**Distinction to maintain:** after the user completes **MFA for login**, you generally must cut a clean boundary between the **partially authenticated session** and the **full session**. For **step-up**, you can either create a new session carrying higher assurance or use **separate elevated evidence/scope tightly bound to the session/action**; never allow a **previously known old ID** to automatically inherit elevated privileges.

## 4. Multi-Step Session State Model

A multi-step sign-in flow should manage state explicitly:

~~~mermaid
flowchart TD
    A[anonymous / pre-auth] --> B{Initial factor valid?}
    B -- No --> X[Keep low state or reject]
    B -- Yes --> C[primary_verified / mfa_pending]
    C --> D{MFA valid, matching challenge?}
    D -- No --> Y[Do not grant full privileges]
    D -- Yes --> E[Rotate session ID, terminate pre-MFA ID]
    E --> F[authenticated / mfa_completed]
    F --> G{Action needs higher level?}
    G -- No --> H[Access per current permissions]
    G -- Yes --> I[Step-up challenge]
    I --> J{Meets new assurance level?}
    J -- No --> H
    J -- Yes --> K[Rotate session and privilege boundary]
    K --> L[elevated / scoped and time-limited]
~~~

### Low State Does Not Mean Free-For-All Session

In the **mfa_pending** state, the application may need a temporary ID to:

- Know which account is completing verification.
- Bind the MFA challenge to the exact login attempt.
- Count attempts, enforce timeouts, and handle cancellation.
- Let the user choose among registered MFA methods.

However, it **must not**:

- Access data reserved for fully authenticated accounts.
- Change security factors or recovery phone/email via a shortcut.
- Issue full-privilege API tokens.
- Self-set **mfa_completed** from a browser-supplied parameter.

**The server itself** verifies conditions and determines state. If MFA fails/expires, no event may automatically elevate privileges.

## 5. Proper ID Rotation Flow at MFA Success

A server-side design can implement the following steps:

1. **Read and verify pre-MFA session:** current ID exists, is unrevoked, belongs to the right login context, and holds only appropriate permissions.
2. **Verify MFA challenge:** right account, registered method, unexpired, right session/purpose, and not replayed.
3. **Generate new ID:** use a cryptographically secure random generator with sufficient entropy, never reusing old IDs.
4. **Create post-MFA session:** bind exact account, authentication timestamp, verified methods/assurance, and session policy.
5. **Invalidate old ID:** transition old session to **revoked/consumed** or remove its validity so it cannot be used past the privilege cutover.
6. **Complete state transition atomically/consistently:** prevent concurrent requests from getting both old and new IDs unintentionally elevated.
7. **Send new cookie/token over protected channel:** only after the server holds the corresponding session state.
8. **Check permissions per request:** never assume having a cookie grants all permissions; resources must evaluate authentication level and authorization.

~~~mermaid
sequenceDiagram
    participant U as Browser
    participant S as Service
    participant DB as Session Store
    U->>S: Submit MFA evidence with old ID
    S->>DB: Read pre-MFA state and challenge
    S->>S: Verify evidence for right account/session
    S->>S: Generate unguessable new ID
    S->>DB: Create new MFA session and invalidate old ID
    DB-->>S: Confirm consistent state
    S-->>U: Set-Cookie with new ID
    U->>S: Next request uses new ID
    S-->>U: Access per MFA state and policy
~~~

**Core constraint:** past the success point, a request using the **old ID** must **never receive the new MFA level**. Changing the cookie value in the browser while keeping the **old ID valid with elevated privileges** on the server **fails the objective**.

### Algorithmic Logic Pattern

~~~text
verifyMfaAndRotate(oldSessionId, mfaResponse):
    old = loadSession(oldSessionId)
    require old is valid and old.authState == MFA_PENDING
    require old.mfaChallenge matches this request and is not expired
    require verifyAuthenticator(old.accountId, mfaResponse) == SUCCESS

    newSessionId = secureRandomSessionId()
    newSession = createSession(
        id = newSessionId,
        account = old.accountId,
        authState = MFA_COMPLETED,
        assurance = verifiedAssurance,
        authTime = currentTime,
        policyVersion = currentPolicy
    )

    atomically:
        require old is still valid and challenge is unused
        consume old.mfaChallenge
        persist newSession
        revoke oldSessionId

    setSecureSessionCookie(newSessionId)
    return success
~~~

This is **language-neutral pseudocode**, not runnable example code. In real architectures, ensuring consistency depends on the session store, transactions, locking, and distributed infrastructure. **Errors or retries** must be handled so elevated privileges are not granted if the state transition fails to complete.

## 6. Do Not "Upgrade in Place" an ID Already Usable Beforehand

A common anti-pattern:

~~~text
Before MFA:
    session_id = SID_A
    authenticated = false
    mfa_pending = true

After MFA:
    session_id = SID_A     <-- ID unchanged
    authenticated = true
    mfa_completed = true
~~~

If **SID_A** was already known or fixed by an attacker, they can use it after the victim completes MFA. The danger is not that the server stores a boolean; it lies in **the identifier carrying new privileges being identical to the identifier before the authentication boundary**.

The principled approach:

~~~text
Before MFA:
    SID_A -> low-privilege session

After MFA succeeds:
    SID_B -> MFA-satisfied session
    SID_A -> revoked / no longer usable

New requests:
    only SID_B carries the new MFA state
~~~

**Do not modify IDs by predictable rules**, such as appending **mfa** to the old ID. The new ID must be an independent, sufficiently unguessable random value.

### When to Rotate the ID?

- If the flow has **password → MFA**, you can rotate the ID upon crossing the first boundary and **rotate again when MFA completes**; never let a pre-auth ID become a fully privileged ID.
- If the flow uses a **passkey performing full verification right at login**, create the authenticated session with a new ID after WebAuthn verification succeeds.
- If an application logs in via an IdP, the application session **must still be issued/rotated at the application itself** after verifying the federated identity result.

The key trigger is **a change in privileges or assurance level**, not the number of screens the user saw.

## 7. Step-Up: Elevating Assurance Within an Existing Logged-In Session

**Step-up authentication** differs from initial login. For instance, a user has a regular session to view a profile, yet opening the admin page or changing MFA requires fresher/stronger authentication.

Two common management patterns:

**Option A — Rotate the current session:** upon successful step-up, issue a **new ID**, invalidate the old ID, and store the higher assurance level with a specific expiration/scope.

**Option B — Keep the baseline session while creating separate elevated evidence/capability:** the elevated capability is bound to the **account, active session, action, expiration, and authentication requirements** via server-controlled mechanisms; the old session ID is not itself elevated. This option is often more complex and must guard against sharing/stealing the new capability token.

In this lesson, if a system **chooses to elevate the session itself**, the critical rule is **rotating the identifier upon elevating authentication level**.

| Attribute | Regular session | Post-step-up session/capability |
| --- | --- | --- |
| Identity | Verified enough for routine ops | Same identity, **new assurance level** |
| Session ID | Regular-level ID | New ID if elevating the session |
| Scope | Normal resources | Only approved operations/permission groups |
| Lifetime | Per normal session policy | Potentially shorter and requiring fresh proof |
| Evidence | Initial login timestamp and method | Adds appropriate **auth_time, method, assurance, purpose** |
| When step-up expires | Elevated privileges expire | Must **downgrade/transition state safely**, potentially rotating again |

### Do Not Keep Elevated Privileges Forever

If a login session has a long lifetime, **one step-up** must not automatically unlock every future sensitive operation. **Freshness**, scope, action, and risk shifts must be accounted for. If privileges drop after step-up expires, ensure the client cannot still use old IDs/tokens to claim high privileges.

**An MFA step-up does not automatically mean the user approved a specific transaction.** Changing recipients, transferring funds, or granting roles requires separate **authorization and transaction binding** when policy demands.

## 8. Generating Secure Session IDs

Even if rotated at the right moment, the new ID must still be unguessable.

Requirements:

- Generated by a **cryptographically secure random number generator (CSPRNG)**.
- Sufficient entropy; common practice is **at least 128 bits of high-quality randomness** for bearer-style IDs, with exact levels per architecture/policy.
- Must not contain passwords, OTPs, emails, user IDs, roles, timestamps, or inferable values.
- Never reuse IDs from prior sessions.
- Never pass IDs in URLs/query strings where they easily leak via history, referrers, and logs.
- Never write **raw session ID/token values** into application logs, tracing, tickets, or analytics.
- Support server-side revocation and expiration; protect the session store from unauthorized access.

**Session IDs should not carry data needing decryption to determine permissions.** Architectures using JWTs or signed tokens have their own rules for verification, validity, and revocation; **token signatures do not replace privilege rotation when increasing authentication level**.

### New IDs Need Not Relate Syntactically to Old IDs

Avoid patterns like:

~~~text
SID_A + "-mfa"
hash(SID_A)
SID_A + timestamp
base64(userId + authLevel)
~~~

These easily create predictable relationships or leak information. A server-controlled **independent new identifier** is required.

## 9. Protecting Session Cookies After Rotation

In cookie-based web systems, the new ID should be issued via **Set-Cookie** with appropriate protective attributes.

Conceptual configuration example:

~~~http
Set-Cookie: __Host-session=<NEW_SESSION_ID>; Path=/; Secure; HttpOnly; SameSite=Lax
~~~

Typically important attributes:

| Attribute/control | Purpose |
| --- | --- |
| **Secure** | Only sends cookie over appropriate HTTPS connections |
| **HttpOnly** | Restricts JavaScript from reading the cookie via standard interfaces |
| **SameSite** | Reduces certain cross-site cookie transmission scenarios |
| **Path** | Defines path scope; with the **__Host-** prefix it must be **/** |
| **Omit Domain** with **__Host-** prefix | Binds cookie to current host per prefix rules |
| **Max-Age/Expires** | Assists cookie lifetime; **does not replace** server-side session expiration |
| **CSRF protection** | Prevents unwanted state-changing requests |
| **HTTPS/HSTS and content policies** | Reduces channel and application session exposure/hijacking risks |

**SameSite does not automatically solve all CSRF.** Appropriate CSRF controls such as anti-CSRF tokens, origin checks, action bindings, and endpoint policies are needed. **HttpOnly also does not eliminate XSS**: malicious script running on a valid origin can send requests carrying the user's cookie even without directly reading the ID.

### Synchronizing Cookies and CSRF After ID Rotation

If CSRF tokens or other protective values are tied to the old session, they must be **reissued or securely updated** after rotation. Otherwise, the browser may encounter unexpected errors or the system may retain stale security bindings inappropriately.

Never fix post-rotation CSRF errors by **temporarily disabling CSRF checks** on sensitive endpoints.

## 10. Cutting Off Old ID Privileges Must Take Effect on the Server

Sending a **new cookie** does not automatically invalidate the old ID. If the session store still accepts the old ID and returns the **newly elevated state**, session fixation remains.

A clear **cutover point** must be established:

- The old ID is revoked or restricted so it **cannot access post-authentication resources**.
- The new ID holds the corresponding authentication/assurance data.
- MFA evidence/challenges cannot be reused.
- Distributed systems must not allow different nodes to accept conflicting states.
- If cutover fails, a state where **"both old and new IDs have elevated privileges"** must never arise.

### Handling Concurrent In-Flight Requests

While the user authenticates, the browser may still have:

- Another tab sending requests with the old ID.
- A background request awaiting processing.
- A duplicate MFA submission caused by network errors.
- Another tab still showing the pre-MFA interface.

These requests **must not automatically inherit the new MFA level** merely because they arrive later in time. Every request must be evaluated by the **ID and valid state at permission-check time**, and sensitive actions must **re-verify before commit**.

Some old requests may return **401/403 or require a page reload** after rotation. This is generally acceptable behavior, provided the application does not cause an infinite login loop or unnecessarily lose user data.

### Do Not Rotate IDs on Every Single Request

Rotating at **security boundaries** differs from constantly changing IDs on every operation. Rotating too frequently can cause **race conditions, multi-tab breakage, and session errors** without commensurate benefit. Clear policies are needed for **login, step-up, renewal, and revocation**.

## 11. Migrating Session Data: What to Keep, What to Drop?

A pre-auth session sometimes holds convenience data like language, shopping cart, or navigation notices. You should not **blindly copy the entire old session object** to the authenticated session if it contains untrusted state.

| Data type | Handling upon ID rotation |
| --- | --- |
| Valid UI preferences | May migrate via an allowlist |
| Ordinary cart/drafts | Migrate after verifying permissions and integrity |
| Old MFA challenge | **Do not carry over as privilege or reusable challenge** |
| **mfa_pending** state | Replace with verified authentication result |
| Client-supplied **isAdmin** flag | **Do not trust/do not copy** |
| Verified account data | Fetch from trusted source, bind to exact principal |
| Old-session-bound CSRF token | Reissue or refresh per design |
| Sensitive pending action | Keep verifiable link; do not auto-execute |
| Suspected tampered data | Discard or re-verify |

**Post-MFA privileges must be built from server-side verification outcomes and current policy**, not from arbitrary fields carried over in a lower-privilege session.

### Do Not Auto-Attach Sensitive Actions to a New Login

A pending transaction might exist in a pre-auth tab. After MFA succeeds, you still need **confirmation of exact contents and authorization** before execution; completing login must never be treated as implicit consent to that operation.

## 12. Handling Errors Mid-Rotation

Many real-world failures can occur:

- MFA succeeds, yet saving the new session fails.
- Server saves the new session, yet the Set-Cookie response never reaches the browser.
- A retry request reuses an already-consumed challenge.
- An application node has not yet received the old session's revocation status.
- The browser blocks the cookie due to mismatched SameSite/Domain/Path settings.

### Fail-Safe Handling Policy

- **Never elevate the old ID to "help login avoid errors."**
- If a new session cannot be issued consistently, **do not grant high privileges**; prompt the user to restart authentication.
- If the new cookie is lost, the user may have to sign in again. That inconvenience is safer than letting the old ID become an MFA-authenticated session.
- On retries, avoid spawning unmanaged high-privilege sessions; use challenge state and safe transactions to distinguish completion from unauthorized reuse.
- Never disable CSRF or MFA just to avoid post-rotation errors.
- Provide meaningful error messages **without leaking session IDs/challenges/secrets**.

### Balancing Availability and Security

Not every system has a single database transaction spanning cookies and the session store. Designs must therefore account for **server committed while client missed the cookie**. Recovery must rely on **reauthentication or verified recovery mechanisms**, never "reopening" privileges on an exposed old ID.

## 13. Session Cookies, Access Tokens, and Refresh Tokens Are Different Layers

Not every system uses a session store with opaque cookies. Some APIs use **access tokens** or **JWTs**, alongside **refresh tokens**.

| Type | Characteristics | When MFA/step-up succeeds |
| --- | --- | --- |
| **Opaque server-side session ID** | ID looking up data on server | Create new ID; revoke old ID and transition assurance safely |
| **Stateful access token** | Can be looked up/introspected or revoked | Issue new token with verified scopes/assurance; invalidate old token when needed |
| **Self-contained JWT access token** | Holds signed claims, independently accepted by resource servers | Issue new token; design explicitly so old token **cannot use new privileges** and handle revocation/propagation delay |
| **Refresh token** | Used to request new access tokens | Consider rotation, token family, revocation, and binding per policy |
| **OIDC ID token** | Proves an authentication event to client per protocol | **Not** an access token for calling APIs or an app session cookie |

### Challenges with Self-Contained JWTs

If an old access token remains unexpired and resource servers accept it **without state lookup**, swapping tokens on the client **does not revoke the old token immediately**. Appropriate choices include:

- Short access token lifetimes.
- Denylists or checking state/session versions for critical resources.
- Token introspection/stateful architectures.
- Revoking refresh tokens and token families.
- Clearly separating **pre-step-up scopes/assurance** from **post-step-up scopes/assurance** at every resource server.

**Do not merely edit claims in an already-issued JWT**; issue a properly signed new token and adjust acceptance policies for old tokens. Under no circumstances may a **pre-step-up token automatically act as a post-step-up token**.

### Avoid Equating Token Rotation with Phishing Resistance

Rotating tokens and session IDs manages the **lifecycle of access authority**. It does not turn a manually typed OTP into **phishing-resistant MFA**, nor does it completely solve theft of the newly issued token.

## 14. SSO/Federation: IdP Sessions Differ from Application Sessions

In **federated identity**, a user may authenticate at an **Identity Provider (IdP)** and access multiple applications (**Relying Parties/Service Providers**). You must distinguish **at least two session boundaries**:

~~~mermaid
flowchart LR
    U[User Browser] --> IDP[Identity Provider]
    IDP -->|Verified auth result| RP1[RP App A]
    IDP -->|Verified auth result| RP2[RP App B]
    RP1 --> S1[App A Session]
    RP2 --> S2[App B Session]
~~~

- **IdP session:** determines when the user needs to reauthenticate at the identity provider.
- **RP/SP session:** determines whether the user is currently authorized to use a specific application, based on verified federated results.

**The IdP rotating its session ID does not mean the RP application cookie was rotated.** When the RP receives a policy-compliant MFA/step-up result, the RP must still **issue/rotate its own session boundary** if session privileges increase.

### SSO Example

1. User enters admin app **RP A** with a regular-level session.
2. RP A requests step-up at the IdP.
3. IdP verifies the user with an appropriate method and sends the result via the federation protocol.
4. RP A **verifies the result, freshness, and assurance level**.
5. RP A issues a **new session ID** or tightly bound elevated capability; the regular-level app ID must not receive the new privileges.
6. RP A continues checking authorization and step-up duration per its resources.

**Visiting the IdP page or seeing an MFA screen is not server-side proof.** The RP must verify a **valid response/token meeting the exact requirements**.

## 15. With OpenID Connect, How to Check Freshness and Auth Level?

In **OpenID Connect (OIDC)**, an RP can request reauthentication or an appropriate auth level via parameters/policies such as:

- **max_age:** requests a maximum age for prior authentication; when used, check **auth_time** per OIDC rules.
- **prompt=login:** requests the IdP to perform interactive reauthentication; does not by itself guarantee a specific MFA method.
- **acr_values:** requested authentication context values, **dependent on the RP–IdP contract and configuration**.
- **acr:** authentication context/level info per IdP semantics and policy.
- **amr:** authentication methods used, when present; do not infer every assurance requirement solely from a claim string.
- **auth_time:** time the IdP authenticated the user per protocol.

### Checks the RP Must Not Skip

1. Verify valid **ID token**: signature, issuer, audience, expiration, and relevant protocol rules.
2. Verify **state/nonce** and **PKCE** per flow type and respective role to mitigate flow mix-ups, CSRF, and authorization code abuse.
3. Verify **auth_time** truly meets RP freshness requirements, rather than trusting **"just came back from IdP page."**
4. Verify **acr/amr** against IdP **semantics, configuration, and commitments**, without treating arbitrary values as equivalent MFA levels.
5. Map the result into the **RP session's assurance** per server policy.
6. **Rotate the RP's session ID** upon elevation and revoke use of the old ID by design.

**acr_values is an outgoing request or preference, not proof the IdP complied.** The RP must inspect the actual returned result and assurance agreement. An active SSO session at the IdP also does not mean fresh MFA just occurred for a sensitive operation at the RP.

### Do Not Use an ID Token as an Access Token

ID tokens serve **client login/identification per OIDC**; access tokens have different audiences, scopes, and usage rules. Manage access tokens, refresh tokens, and internal RP sessions separately. A new ID token does not automatically revoke all old application cookies/tokens.

## 16. With SAML, Verifying Auth Results and SP Sessions

In the **SAML** model, a Service Provider (SP) can request IdP authentication and receive a verified **SAML Response/Assertion**.

Relevant controls:

- Verify signature and **issuer** per trust configuration.
- Verify **audience, recipient/destination, expiration**, and assertion conditions.
- Verify **InResponseTo** or request binding when applicable to the flow.
- Verify **AuthnContext** (e.g., AuthnContextClassRef) per IdP–SP semantics/policy to assess authentication level.
- Handle **SessionIndex/SessionNotOnOrAfter** and logout mechanisms per design, **without equating** them to the SP's internal cookie lifecycle.
- After accepting a valid result, the **SP re-manages its own session ID** along the new security boundary.

**A successful SAML assertion does not mean the application rotated its session cookie.** The SP must enforce elevation policy and revoke the old ID itself.

### Federated Identity Must Match the Exact Subject

If a valid response for Account X is mistakenly bound to Account Y's session, the system can create **session confusion/account switching**. The RP/SP must bind federated login results to the **right request, right account, and right session**, rather than checking the signature and blindly overwriting identity.

## 17. Logout and Session Revocation in an SSO Ecosystem

A user can log out of App A while the IdP session persists, or log out of the IdP while an RP app that issued its own session remains open. This depends on protocols, configuration, and each system's **single logout/back-channel logout** support.

Therefore:

- Rotating the session ID after MFA in **one application** does not automatically update all other applications.
- Revoking an app session **does not automatically revoke** access tokens issued by another IdP/authorization server unless coordinated mechanisms exist.
- Revoking an IdP session **does not inherently invalidate** all live RP sessions without federated logout/policy mechanisms.
- During incidents, identify **all related sessions and tokens** needing revocation, rather than merely clearing one browser cookie.
- Test logout implementations by how they **actually behave**, not just by clicking a "Log out everywhere" button.

**Rotation and revocation are controls at each trust boundary.** Federation adds multiple boundaries rather than replacing the application's session management responsibilities.

## 18. Logging and Monitoring Session Rotation

Logs must prove **the authentication elevation created a new session boundary**, without turning logs into a session ID leak.

### Data to Include

- Independent **event_id/correlation_id**, never the bearer session ID.
- Privacy-protected account and application identifiers.
- **Event types:** login_completed, mfa_completed, step_up_completed, session_rotated, old_session_revoked.
- Verified authentication level/method and timestamp.
- **Rotation/revocation** outcome with non-sensitive reason codes.
- Session generation/version or **non-credential audit identifier**, access-controlled.
- Anomalous states: attempts to use old ID post-rotation, repeated challenges, state transition failures.

### Strictly Never Log

- Raw session IDs or cookies.
- Raw access tokens, refresh tokens, ID tokens.
- Passwords, OTPs, TOTP seeds, private keys, recovery codes.
- Secret authentication data in URLs, exceptions, or HTTP headers.
- Full SSO payloads without valid justification and commensurate protection.

### Signals to Monitor

| Signal | Meaning |
| --- | --- |
| Old ID still accesses resources post-MFA | **Critical bug** in session boundary or revocation |
| Multiple high-privilege sessions spawn from one challenge | Race condition or retry abuse |
| Session rotation fails yet API returns success | Privilege inconsistency |
| Account A's step-up applied to session B | Subject/session mix-up |
| Assurance level elevated by client | Client-data trust flaw |
| IdP reports stale auth yet RP still elevates | Freshness/claim validation flaw |
| Repeated use of revoked IDs | Could be stale tabs or attack behavior; investigate context |
| Spike in post-rotation cookie errors | Cookie attribute, CORS/redirect, or race issue |

**Do not treat every post-rotation old request as fraud:** stale tabs and in-flight requests can cause legitimate retries. Yet **never re-grant elevated privileges to the old ID for convenience**.

## 19. Testing Matrix: Focus on Invalidating the Old ID

Test using **authorized accounts and environments**. Never try hijacking real users' sessions or exposing session token values.

| Test case | Mandatory result |
| --- | --- |
| Guest session before login, after complete login | New ID differs from pre-auth ID |
| Password correct, MFA incomplete | No full-MFA privileges |
| MFA fails | No high privileges granted, no valid MFA ID |
| MFA succeeds | Issues new ID with matching assurance |
| Pre-MFA ID used after MFA succeeds | **Cannot access post-MFA resources** |
| Revoked ID sent in another request | Rejected/restricted per policy |
| Inject fixed pre-auth cookie into test browser | Cannot inherit test victim's post-MFA session |
| Submit same MFA challenge twice | Does not create two unauthorized high-privilege sessions |
| MFA challenge of session A used in session B | Rejected |
| Step-up from normal session | Elevated rights only usable with new ID or tightly bound scoped mechanism |
| Old pre-step-up ID calls high-privilege API | Rejected |
| Step-up expires | High privileges expire; old ID/claims cannot bypass policy |
| Multiple tabs still holding old requests | Old requests are not elevated; UX handles reload appropriately |
| Client misses new cookie | Never auto-elevate old ID for convenience recovery |
| New session saved while old session unrevoked | Test FAILS; consistent cutover design needed |
| Cookie updated while old API token remains valid | Old token receives no new privileges; clear revocation policy |
| OIDC step-up returns `auth_time` too old | RP does not raise assurance |
| OIDC/SAML response for another account | Does not misbind identity/session |
| IdP did MFA yet RP elevates same ID | Test FAILS if RP elevates on the same ID |
| ID token passed to API as access token | Rejected for wrong purpose |
| Old CSRF token after session rotation | Must not break CSRF policy; renewal mechanism works |
| Logs/traces contain raw session ID or bearer token | Security test FAILS |
| Logout/revoke after suspected session theft | Targeted IDs/tokens are no longer valid |

**Test server-side instead of merely observing the UI.** Capture both IDs as **test-environment variables**, keep them out of logs, and call test endpoints to prove the old ID **is truly rejected**.

### A Crucial Pass Criterion

Do not merely prove **SID_A differs from SID_B**. You must also prove:

1. **SID_A can no longer access the new boundary.**
2. **SID_B is only issued after verifying proper MFA/step-up.**
3. **SID_B carries policy-compliant assurance, principal, and lifetime.**
4. **No fallback path/other token turns SID_A into a high-privilege session.**

## 20. Real-World Analysis Scenarios

### Scenario A — Pre-Login Cookie Unchanged After MFA

A login page issues cookie **SID_A**. The user enters valid password and OTP code, yet the server only flips **mfa_completed=true** on the same ID.

**Analysis:** session fixation risk if the ID was previously known or fixed. Must issue a new ID, invalidate the old ID, and verify the server actually rejects the old cookie.

### Scenario B — Step-Up into Admin Page Keeping Privileges on Old ID

A user has a normal session; after verifying a FIDO key, the system assigns **isAdmin=true** to the active session object.

**Analysis:** rotate the ID at the elevation boundary or use a tightly bound scoped elevated capability; always check authorization. Strong authentication **does not itself grant admin roles**, it only refreshes/elevates evidence about the user.

### Scenario C — Two Open Tabs

Tab A just completed MFA and received a new cookie. Tab B already sent a request with the old cookie.

**Analysis:** the old request may legitimately fail. The server grants it no MFA privileges; the client can reload or resubmit normal operations under the new ID after checking CSRF and avoiding duplicate execution.

### Scenario D — New Session ID While Old ID Persists

The service generates **SID_B** and sends it to the browser, yet the session store still accepts **SID_A** with post-MFA privileges.

**Analysis:** swapping cookies alone is insufficient. Must revoke the old ID, verify multi-node consistency, and verify requests using the old ID are genuinely restricted.

### Scenario E — Old JWT Access Token Still Unexpired

After step-up, the RP issues a new JWT with high assurance claims. The old JWT is still accepted by an API.

**Analysis:** the old token **must not enjoy high privileges** merely because it shares the user; check claims/authorization and consider appropriate revocation/expiration. If policy requires immediate revocation, standalone stateless JWTs may fail unless additional controls exist.

### Scenario F — IdP Verifies MFA Yet RP Elevates Same Cookie

An admin app redirects the user to the IdP. The IdP completes MFA and returns the user to the app, yet the RP only sets the session flag to **assurance=high**.

**Analysis:** the RP must verify the federated result and issue its own new session boundary. The IdP does not automatically solve session fixation inside the RP.

### Scenario G — MFA Succeeds Yet New Cookie Is Lost

The server revokes the old session, saves the new session, and returns Set-Cookie, yet the connection drops.

**Analysis:** the user may need to reauthenticate. Never reopen the old ID with high privileges to fix the error; handle via secure recovery/session renewal.

### Scenario H — Diagnostic Logs Contain Full Tokens

While debugging rotation issues, ops enables logging full HTTP Cookie and Authorization headers.

**Analysis:** this leaks active sessions. Must strip bearer secrets from logs at collection, restrict access, and handle exposed tokens via incident response procedures.

## 21. Self-Assessment Exercises

**Exercise 1.** Why must a website rotate the session ID when a user transitions from **mfa_pending** to **mfa_completed**? Compare session fixation and session hijacking.

**Exercise 2.** The server sent cookie SID_B after MFA, yet SID_A still resolves to an **mfa_completed** session. Is the design compliant? Why?

**Exercise 3.** Draw the state diagram for **anonymous → password_verified → mfa_pending → fully_authenticated** and identify when IDs rotate.

**Exercise 4.** An OTP challenge for session A is submitted alongside session ID B. What bindings must the server check and what should it return?

**Exercise 5.** A regular session is stepped up to edit security info. Identify the **account, assurance, auth_time, purpose, expiry** fields that must be stored in the new state.

**Exercise 6.** After ID rotation, an old tab returns 401. Should the old ID be re-allowed to avoid annoying the user? Propose how to handle multiple tabs.

**Exercise 7.** Explain why the **HttpOnly** attribute is insufficient against all XSS, and why **SameSite** does not replace CSRF protection.

**Exercise 8.** An application uses self-contained JWTs, and an old access token has 30 minutes left. What limits block immediate revocation? Propose a layered solution.

**Exercise 9.** An app uses OIDC: the IdP reports an **auth_time** older than the RP's requirement. May the RP raise assurance simply because it received a valid ID token?

**Exercise 10.** Distinguish **IdP session**, **RP session**, and **SAML/OIDC assertion/token**. Which party is responsible for rotating the app's session cookie when elevating privileges?

**Exercise 11.** A debug layer logs full request headers post-MFA. How can it nullify the benefit of rotation, and where must it be fixed?

**Exercise 12.** Design a testing matrix with **pre-MFA ID, post-MFA ID, pre-step-up ID, post-step-up ID**. List APIs that old IDs must never access after privilege elevation.

### Answer Guidelines

- Session fixation is **abusing an ID known prior to the account owner's authentication**. Rotating the ID at security boundaries stops that ID from inheriting new privileges.
- **Rotating the cookie without invalidating the old ID server-side** is insufficient.
- MFA/assurance status must be **server-verified**; never accept client-sent flags.
- Session rotation on step-up must account for **lifetime, scope, account, and concurrent requests**.
- In federation, **the RP manages RP sessions itself** even when the IdP performed strong authentication.
- Old JWTs or access tokens only lose privileges according to **lifetime, revocation status, and resource-server policy**, never automatically because a new RP cookie was issued.

## 22. MFA/Step-Up Session Rotation Checklist

- [ ] Pre-auth, post-auth, and post-step-up session IDs are managed along clear **privilege boundaries**.
- [ ] Pre-auth IDs are never retained when becoming fully authenticated sessions.
- [ ] Upon MFA completion, the server **issues an independent, random new ID** with sufficient entropy.
- [ ] Pre-MFA IDs are **revoked or strictly barred from post-MFA privileges**.
- [ ] When elevating the session itself, the ID is rotated or a secure scoped capability prevents the old ID from gaining privileges.
- [ ] MFA challenges bind to the exact account, session, and purpose, and are validly usable only once.
- [ ] Assurance/method/auth_time state is verified and stored **server-side**.
- [ ] Never accepts **mfa=true** or **isAdmin=true** from the client as evidence.
- [ ] Session state transitions are consistent; two IDs never hold high privileges outside policy.
- [ ] In-flight requests, multiple tabs, and retries do not elevate old IDs.
- [ ] Session cookies are protected with HTTPS/Secure/HttpOnly/SameSite and appropriate scope settings.
- [ ] CSRF tokens are renewed or transitioned securely; CSRF is never disabled post-rotation.
- [ ] Session IDs are never placed in URLs, query strings, local logs, tickets, or analytics.
- [ ] Privilege flags or untrusted pre-auth data are never blindly copied into the new session.
- [ ] Expiration, inactivity timeout, and **step-up freshness** exist per policy.
- [ ] Capable of downgrading or revoking high privileges when step-up expires.
- [ ] When using access/refresh tokens or JWTs, lifecycles and revocation of old tokens are clearly defined.
- [ ] When using OIDC/SAML, RP/SP verifies responses/claims and **rotates its own application session**.
- [ ] Safely handles Set-Cookie failures, session store errors, distributed caches, and multi-node deployments.
- [ ] Tests verify **old IDs are actually rejected**, not just that two IDs differ.
- [ ] Rotation/revocation event logs support investigation without storing raw bearer tokens.
- [ ] Rotation is not treated as a substitute for phishing-resistant MFA, XSS protection, token management, or authorization.

## 23. Summary

**When MFA completes or authentication level rises, the session's trust boundary changes.** Continuing to use a session ID issued before that boundary risks letting an ID previously known to an attacker **inherit post-authentication privileges**. Rotating session identifiers is a vital defense against **session fixation**.

A compliant design must do **both**:

1. **Issue an independent new ID**, storing verified assurance for the right account and session.
2. **Invalidate or strip privileges from the old ID** in a truly server-enforced manner, including across concurrent requests.

In multi-step systems, the **MFA pending** stage must never count as completed login. In **step-up** flows, elevated privileges must be scoped and time-limited. In **SSO/federation**, strong IdP authentication does not automatically rotate RP cookies; each application must manage its own session boundaries.

**Key takeaway:** *Rotating a session ID is not merely swapping a cookie value. It is a verified transfer of authority with a hard cutover: the old ID can no longer open the door to the new authentication level.*

### Further Reading

- **OWASP Session Management Cheat Sheet:** session ID management, preventing session fixation, renewal, and cookie attributes.
- **OWASP Authentication Cheat Sheet:** reauthentication, MFA, and handling risky events.
- **NIST Digital Identity Guidelines (SP 800-63B):** authentication assurance, session management, lifetimes, and reauthentication.
- **OpenID Connect Core:** ID token, auth_time, acr/amr, max_age, prompt, and validating authentication results.
- **OASIS SAML 2.0:** Assertion, AuthnContext, SessionIndex, and application session correlation.

When deploying to production systems, consult **current applicable standard versions, specific session/token architectures, and organizational assurance requirements**. This lesson provides reference principles and tests, not a turnkey configuration applicable verbatim to every service.
