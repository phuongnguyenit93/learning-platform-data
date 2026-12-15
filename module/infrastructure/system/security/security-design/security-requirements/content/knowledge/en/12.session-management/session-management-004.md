# Session hijacking

## 1. What is session hijacking?

**Session hijacking** is when an unauthorized party uses or takes control of an authenticated session to perform actions on behalf of a legitimate user.

In a session model using bearer credentials, the system typically accepts whoever presents a valid session cookie or token. If an attacker obtains this credential, they may not need to know the password or repeat the MFA step used at login.

For example, an employee logs into an administrative portal using MFA. Later, the session cookie is leaked through a logging tool. An attacker sends that cookie to the application and is recognized as the employee. The initial MFA step worked properly, yet the post-authentication session was hijacked.

This lesson focuses on translating that risk into security requirements: protecting session credentials, limiting reuse, detecting anomalous indicators, revoking access, and verifying effectiveness. Numbers in the examples are choices for a hypothetical system and must be determined anew according to actual risk levels.

## 2. Distinguishing easily confused scenarios

| Scenario | Nature | Relationship to session hijacking |
|---|---|---|
| Password theft | Obtaining credentials used to authenticate | Can create a new session; distinct from taking over an existing session |
| Session hijacking with leaked credential | Using a valid session’s credential | Focus of secrecy controls and session anti-replay |
| Session fixation | Making the victim use a session ID already known or controlled by the attacker before authentication | Can lead to session takeover if login fails to rotate ID and invalidate old binding |
| CSRF | Causing the victim’s browser to send unintended requests with existing credentials | Does not necessarily require reading or stealing the cookie |
| XSS | Running unauthorized code in the application’s context | Can read script-accessible tokens or use the session directly within the browser |
| Authorization flaw | Authenticated user accesses resources beyond their permissions | Can amplify damage after session hijacking, though it is an independent issue |

These distinctions directly affect requirements. `HttpOnly` helps restrict scripts from reading cookies, yet does not stop malicious scripts within the same application from sending requests carrying that cookie. `SameSite` helps restrict certain cross-site requests, yet does not render a stolen credential non-replayable.

Rotating the session ID at login addresses fixation risk at the authentication boundary. It does not protect a newly issued session ID stolen afterward.

## 3. Session threat model

### 3.1. Assets and exposure points

Session credentials can pass through multiple components:

```mermaid
flowchart LR
    B[Browser] --> E[Reverse proxy or gateway]
    E --> A[Application]
    A --> S[Session store]
    E -. Risk of logging secret headers .-> L[Logs and telemetry]
    A -. Risk of logging credentials .-> L
    S -. Risk of replicas or backups .-> D[Operational data stores]
```

Identify where credentials are created, stored, transmitted, verified, and destroyed. Protecting cookies in the browser is insufficient if a proxy logs the entire `Cookie` header or a debug endpoint echoes the session ID.

Common risk sources include:

- Unprotected transport channels or TLS termination configured at the wrong trust boundary.
- XSS, third-party scripts, or compromised client-side components.
- Session IDs appearing in URLs, history, logs, error messages, or support records.
- Session stores, data replicas, or observability tools accessed without authorization.
- Overly broad cookie scopes, increasing impact when a related host is compromised.
- Predictable identifiers, accepting arbitrary client-chosen identifiers, or flawed lifecycle management.
- Revocation taking effect on one node while another node still accepts the session.

A fully compromised browser or device is a critical boundary: cookie flags cannot guarantee secrecy against malware or privileged components on the device.

### 3.2. Illustrative abuse chain

1. User authenticates and is issued a session credential.
2. Credential leaks through an exposure point.
3. Attacker uses it from another environment.
4. Application only verifies the credential is still valid and grants access.
5. Attacker reads data or performs sensitive operations.
6. User logs out, yet related sessions or credentials are not fully revoked.

Security requirements must break this chain at multiple points: reduce exposure likelihood, limit the abuse window, require additional assurance for sensitive operations, and enforce verifiable access termination.

Not every system can detect step 3 immediately. If the credential is a bearer token without additional binding, the attacker’s requests can look very similar to legitimate requests.

## 4. Requirements for issuing and accepting session credentials

### 4.1. Unpredictable and carrying no business meaning

An opaque session design may specify:

> Session secrets must be generated using a cryptographic random number generator with at least 128 bits of effective entropy, containing no identity or permission data in a form the client can modify to dictate session state.

String length does not equal entropy. Concatenating a timestamp, user ID, and small value can produce a long string that remains guessable. Encrypting a sequential value also does not automatically turn a design into a secure session issuance mechanism.

Prefer properly configured framework session mechanisms; if custom-designed, specify the randomness source, representation, and uniqueness checks. Guidance on session ID properties is available in [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html#session-id-properties).

For self-contained tokens such as JWTs, signatures protect integrity according to the profile. They do not prevent someone who obtained the token from replaying it.

### 4.2. Accept credentials only via designated channels

Example requirement for a web application:

> The application accepts session credentials only via the designated cookie; it does not accept session IDs from query strings, path parameters, or form fields as a fallback mechanism.

If multiple client types are supported, describe separate profiles. APIs using an `Authorization` header do not mean browsers must also store bearer tokens where scripts can read them.

Do not accept a session ID never issued by the server and then bind it to an account after login. Upon receiving an invalid credential, the system must not infer identity from a client-asserted field.

### 4.3. Protect the session store

The session store and its replicas are security assets. Restrict read permissions, write permissions, network access, and retention duration.

If the threat model includes read-only leakage of the session store, one may choose one-way storage of the verification secret instead of storing directly replayable credentials. This is a design decision that must align with the framework and lookup mechanism.

One-way storage does not protect against credentials stolen from the browser, nor against parties authorized to modify session state or control the application. Do not store the raw secret alongside its verifier value.

## 5. Protection in transit and in the browser

### 5.1. Protect the entire lifecycle with TLS

TLS requirements must cover requests carrying credentials and sensitive content, not only the login page.

> Session credentials must not be transmitted over unprotected connections. Session cookies must carry `Secure`; TLS termination points and downstream connections must be protected according to defined deployment boundaries.

If a gateway terminates TLS, specify whether the gateway-to-application leg is encrypted, who can access that network segment, and how identity headers added by the proxy are protected.

Do not trust a client-supplied “used HTTPS” header. Applications may rely only on forwarded metadata from trusted proxies.

HSTS can complement HTTPS usage per deployment policy, but it does not replace channel and cookie configuration.

### 5.2. Session cookies with clear scope

Example configuration for a web application running on a single host:

```http
Set-Cookie: __Host-session=<opaque-random-secret>; Secure; HttpOnly; Path=/; SameSite=Lax
Cache-Control: no-store
```

Values in angle brackets are placeholders, not sample credentials to put into systems.

Attributes serve distinct purposes:

- `Secure`: restricts sending the cookie over HTTPS connections per browser mechanics.
- `HttpOnly`: restricts cookie access from script APIs such as `document.cookie`.
- Omit `Domain`: restricts the cookie to the issuing host.
- `Path=/`: satisfies the prefix condition in the example; `Path` is not a trustworthy application isolation boundary.
- `SameSite=Lax`: example choice for certain navigation flows; suitability must be evaluated against business needs.

Browsers supporting the `__Host-` prefix require the cookie to have `Secure`, `Path=/`, and no `Domain`. Details on attributes and prefixes are at [MDN — Set-Cookie](https://developer.mozilla.org/en-US/docs/Web/HTTP/Reference/Headers/Set-Cookie).

If SSO or cross-site flows are needed, test callbacks and corresponding cookie policies. Do not broaden cookie scope across all subdomains just to quick-fix a login flow.

Applications without the same trust level should be isolated by appropriate host and architecture rather than relying on `Path` differences.

### 5.3. Cookie flags do not solve all XSS and CSRF

Malicious scripts running in the application’s context can still send requests carrying an `HttpOnly` cookie. Therefore, prevent XSS via safe APIs, context-appropriate encoding, and sanitization whenever user-supplied HTML is genuinely permitted. CSP is a supplementary layer, not a substitute for safe content handling. See [OWASP — XSS Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Cross_Site_Scripting_Prevention_Cheat_Sheet.html).

For state-changing requests using cookies, require CSRF defenses per design: anti-forgery tokens, origin checks, or measures suitable for the profile. `SameSite` is a supporting layer; “same-site” does not mean “same-origin”, and related hosts may not share the same trust level.

In this article’s cookie-based web profile, do not copy session credentials into `localStorage`, `sessionStorage`, or JavaScript config variables merely for API call convenience. Script-accessible locations fundamentally alter the credential exposure model.

## 6. Preventing fixation and managing session transitions

### 6.1. Rotate identifiers at security boundaries

Example requirement:

> Upon successful authentication, the application must issue a new session credential and make the pre-authentication identifier unable to access authenticated state. Carrying data over from the old session must occur only for allowlisted fields.

Do not copy permissions, identity, authentication level, or an “MFA completed” flag from pre-authentication state that the client can influence.

Other boundaries to evaluate include privilege elevation, re-authentication, user switching, and security-context switching. Tenant switching must always check membership; creating a new ID does not replace authorization checks.

### 6.2. Handling concurrent requests

Identifier rotation can encounter in-flight requests from multiple tabs. The specification must state when the old credential is rejected, how state transitions, and the response for stale requests.

For the hypothetical administrative portal:

> There is no grace window for a pre-authentication credential to access the authenticated session. Requests using the old credential must be treated as unauthenticated, even if a login request completes concurrently.

If a framework uses another compatibility mechanism, prove this invariant still holds. Do not keep an indefinite alias from the old ID to the new session.

### 6.3. Rotation does not cure all session takeovers

If an attacker holds the current credential and that credential alone suffices to rotate to the next credential, they can continue the session. Routine rotation alone does not prove the active user is the account owner.

For OAuth refresh tokens, choose a mechanism suited to the client type. RFC 9700 requires public-client refresh tokens to be sender-constrained or use rotation to assist replay detection. See [RFC 9700, section 2.2.2](https://www.rfc-editor.org/rfc/rfc9700.html#section-2.2.2).

If the system uses rotation, specify token relationships, atomic consumption, response upon old-token reuse, and behavior under concurrent requests. Do not turn old tokens into long-lived valid aliases just to avoid operational errors.

## 7. Time limits and impact of exposed sessions

### 7.1. Idle timeout and absolute timeout

The two limits have distinct meanings:

- **Idle timeout:** expires after a period without activity recognized as valid by policy.
- **Absolute timeout:** expires after a maximum duration from the defined session origin, even with ongoing activity.

Example for an administrative portal:

```yaml
sessionPolicy:
  idleTimeoutMinutes: 15
  absoluteLifetimeHours: 8
  sensitiveActionAuthenticationAgeMinutes: 5
  browserCookiePersistence: SESSION
```

This is an illustrative policy description, not a framework schema.

Limits must be enforced server-side. Cookie expiry or JavaScript timers cannot serve as the authoritative source of session validity.

Define which activities reset the idle timeout. Background heartbeats or polling should not by default keep a session alive forever. Absolute timeout must have a stable origin; if every refresh resets the origin without appropriate authentication, the absolute limit loses meaning.

Non-persistent cookies also do not prove all sessions end immediately when closing the window: browsers may have session-restore features. Server-side validity still requires control.

### 7.2. Step-up authentication for sensitive operations

Actions such as adding an authentication method, changing a recovery address, exporting sensitive data, or altering administrative privileges require appropriate assurance.

Example requirement:

> Before changing account recovery methods, the application must require fresh additional authentication commensurate with risk; the approval result must be bound to the action and data being confirmed.

Do not merely check “this session had MFA at login” if the goal is stopping someone holding a stolen session. Decide what additional evidence cannot be satisfied by the session credential alone.

A high-risk session should also not be used unilaterally to remove account-protecting authentication factors or enroll new factors without additional controls.

Step-up restricts certain actions, yet does not defend against all forms of compromised devices, user-confirmation trickery, or compromise of the authentication method itself.

## 8. Revocation must take effect where access occurs

### 8.1. Deleting cookies differs from invalidating sessions

Logout must handle both server-side state and client-side credentials.

> Upon logout, the application must invalidate the session per policy and send a cookie deletion directive with matching name and scope. Old credentials must not remain accepted merely because the client did not delete the cookie.

Example for the earlier cookie:

```http
Set-Cookie: __Host-session=; Max-Age=0; Secure; HttpOnly; Path=/; SameSite=Lax
```

Returning only a cookie-deletion header does not revoke a copy already held by an attacker. Conversely, once properly revoked server-side, replaying the old credential must fail even if the browser still sends it.

Password changes, lost-device reports, account locks, and security incidents require dedicated revocation rules. Do not assume frameworks automatically revoke all sessions after those events.

### 8.2. Multiple nodes, caches, and timelines

A measurable requirement:

> After a revocation operation is durably recorded at the authoritative state source, all HTTP nodes must stop accepting that session credential within at most 5 seconds.

This requirement must state how it is measured and its scope. If APIs still accept related access tokens for up to 2 minutes, record that as a separate budget rather than claiming “all access revoked in 5 seconds”.

Designs may use a centralized state store, per-account revocation versions, cache invalidation events, or other suitable mechanisms. A `revoked` flag in the database is ineffective if nodes trust stale caches for an hour.

When mandatory state cannot be verified due to session store failure, privileged protected requests must be denied per policy. Do not treat “no answer” as “session is still good”.

### 8.3. In-flight requests and long-lived connections

Requests that passed checks prior to revocation time may still be executing business logic. Define revocation boundaries for in-flight operations.

For irreversible or high-impact actions, the design needs an authoritative final decision point coordinating session validity checks and action recording to satisfy the chosen invariant. Simply adding a separate state read before writing data does not automatically eliminate race conditions.

Similarly, an open WebSocket or stream can outlive cookie validity. The specification must state how re-checking, disconnecting, and blocking new messages after revocation occur; checking only at handshake is insufficient if rapid access termination is required.

## 9. Detecting anomalous indicators

Signals that can aid detection include:

- Using the same session from incompatible contexts within a short timeframe.
- Unusual sequences of sensitive operations.
- Reusing a revoked credential or old token in a rotation mechanism.
- Drastic device environment changes combined with anomalous behavior.
- Repeated credential validation failures or invalid identifier probes.

Do not treat a single signal as absolute proof. IP changes can come from mobile networks, NAT, VPNs, or switching access points. User-Agent can be spoofed; device fingerprinting also has limitations and privacy impacts.

A tiered response policy may look like:

| Assessment level | Illustrative response |
|---|---|
| Minor context change, no sensitive behavior | Log signal and continue per policy |
| Elevated risk during sensitive action | Require additional authentication or block action |
| Evidence of unauthorized credential replay | Revoke affected scope, alert, and initiate recovery |
| Indicators of widespread takeover | Suspend sessions or account per incident procedure |

Test both true detection and false-positive impact. A rule locking every IP change can cause heavy disruption without stopping attackers sharing a network or spoofing context.

If binding credentials to a client key to curb replay, specify the protocol and key protection level. Do not treat storing a client-declared device ID as proof of device possession.

## 10. Evidence and incident response

### 10.1. Log events, do not log credentials

Events should help answer: which session (by audit identifier) experienced what, involving which identity, where, under which policy, and how the system responded.

Example:

```yaml
eventType: SESSION_REVOKED
auditSessionId: audit-session-483
principalId: person-17
reasonCode: USER_REPORTED_COMPROMISE
scope: ALL_ACCOUNT_SESSIONS
policyVersion: 6
correlationId: incident-915
outcome: SUCCESS
```

`auditSessionId` in the example is a separate observability identifier, not a secret usable for authentication.

Do not log raw cookies, full `Authorization` headers, refresh tokens, or URLs containing credentials. Apply this protection across applications, gateways, APM, traces, error reports, and support tools.

Data such as IPs, devices, and usage timestamps require clear purpose, retention limits, and viewer restrictions. Collecting more data does not automatically make detection more accurate.

### 10.2. Recovery is more than issuing a new session

When session compromise is confirmed, the procedure may include:

1. Identify affected sessions and related credentials to revoke.
2. Durably record revocation and verify effectiveness across access points.
3. Prevent remember-me or refresh mechanisms from recreating unauthorized access.
4. Require the user to re-authenticate using an appropriate method and notify via a verified channel.
5. Review sensitive changes during the affected window: permissions, auth factors, recovery addresses, and new integrations.
6. Remediate the credential exposure source and preserve necessary evidence.

Do not immediately delete all logs or session records just to “clean up”; revoked records may be retained per investigative policy without allowing them to continue authenticating.

If the leakage source remains open, issuing a new cookie and asking the user to try again may simply generate another credential to be stolen.

## 11. Sample security requirement set

| ID | Requirement | Acceptance evidence |
|---|---|---|
| SH-01 | Session credentials must be unpredictable and accepted only via approved channels | Randomness source design, framework config, and channel-acceptance tests |
| SH-02 | Credentials must not be sent over plain HTTP or appear in URLs and logs | HTTP observation, gateway, log, and trace inspection |
| SH-03 | Web cookies must carry defined attributes and scope | Actual headers and behavior on supported browsers |
| SH-04 | Successful authentication must issue a new credential; pre-auth IDs cannot access the authenticated session | Fixation tests and concurrent request tests |
| SH-05 | Session validity must be checked server-side, including timeouts, account state, and revocation | Replay requests after each event |
| SH-06 | Sensitive actions must meet policy authentication level and freshness | Tests with copied sessions lacking additional evidence |
| SH-07 | Revocation must have time budgets across HTTP, APIs, and long-lived connections | Measured from authoritative timestamp to last acceptance |
| SH-08 | Hijacking indicators must have response rules and audit logs | Simulated events, decisions, and response records |
| SH-09 | When required state sources are unavailable, privileged requests must not bypass checks | Session store and cache outage tests |
| SH-10 | Recovery must revoke re-issuance paths and address leakage sources | Tests covering refresh, remember-me, and related sessions |

These requirements must be concretized for each client type. A web cookie configuration does not substitute for a native-app or service-to-service profile.

## 12. Testing scenarios that can cause session takeover

The test cases below are criteria for implementation and acceptance; writing them does not mean the system has been tested.

| Test scenario | Expected result |
|---|---|
| Send a never-issued session ID | Not authenticated and not bound to an account after login |
| Hold pre-auth ID, log in, then replay old ID | Old ID cannot use privileges of the authenticated session |
| Read session cookie via standard script APIs | `HttpOnly` cookie cannot be read |
| Unauthorized script in page attempts to send a request using session | Clearly verifies limits of `HttpOnly`; XSS defenses and sensitive-action controls must be evaluated separately |
| Send state-changing cross-site request | Handled per chosen anti-CSRF policy |
| Call HTTP instead of HTTPS | Does not expose session credential over unprotected channel |
| Pass session ID via URL instead of cookie | Not accepted as a web-profile session credential |
| Send cookie copied before revocation | May still be accepted with bearer sessions; this is a risk to control, not assumed replay-resistant by default |
| Log out then replay credential from another environment | Rejected within the revocation budget |
| Change password or lock account | Affected sessions handled per published policy |
| Revoke at node A, continue calling node B | Does not exceed revocation latency limit |
| Session store unavailable with cache past allowed age | Does not proceed with privileged requests using unverified state |
| Send background polling for many hours | Does not exceed absolute timeout or defined activity policy |
| Open WebSocket then revoke session | Connection and subsequent messages handled within committed limits |
| Reuse old refresh token in a rotation profile | Detection, rejection, and revocation behave per specification |
| Inspect logs after success, error, and incident cases | Traceability data present without replayable credentials |

Credential-copying tests must only be performed with authorized test accounts and environments. Verify actual effects at protected endpoints, not just UI “logged out” messages.

### Example revocation latency measurement

With the hypothetical system’s 5-second HTTP budget:

- T0: revocation operation is durably written at the authoritative source.
- T1: last node stops accepting the credential.
- Pass condition: T1 − T0 does not exceed 5 seconds.

Test multiple nodes, caches holding stale entries, and long-lived connection paths. If tests cannot observe continuously, report measurement resolution as well; do not claim absolute precision from a few sparse requests.

For requests started before T0, evaluate against the specified in-flight request rules rather than mixing them with post-revocation new requests.

## 13. Design conclusions to maintain

Session hijacking demonstrates that security boundaries do not end at login. An active session credential can be a sufficient key to wield a user’s identity.

A verifiable design must clarify how credentials are protected, when sessions lose validity, how access is terminated across all relevant paths, and additional requirements for sensitive actions. Cookie flags, MFA, rotation, timeouts, and anomaly detection each address a portion of the risk; the effectiveness of the whole mechanism depends on how they work together and are enforced at actual access points.
