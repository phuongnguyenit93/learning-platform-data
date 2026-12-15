# Choosing Token Lifetimes Based on Risk and UX Requirements

Token lifetime determines how long a stolen or misused credential can continue to be accepted, while also affecting how often users must re-authenticate, token refresh latency, and system operability. Tokens that live too long widen the window of abuse; tokens that expire too quickly can cause applications to refresh continuously, disrupt active sessions, or become overly dependent on the token-issuing service.

This lesson belongs to the **Token Lifecycle** chapter of the **Security - JSON Web Token (JWT)** module. The concepts apply to JWT security in general, independent of programming language, platform, or framework.

## 1. Objectives and Decision Principles

After completing this lesson, the reader will be able to:

1. Identify the security and user experience factors that influence token lifetimes.
2. Distinguish between access token, refresh token, ID token, and login session lifetimes.
3. Design access-token lifetimes, refresh-token lifetimes, idle timeouts, and absolute session lifetimes.
4. Understand the role of `exp`, `iat`, `nbf`, and clock skew in JWTs.
5. Choose appropriate refresh, rotation, revocation, and re-authentication policies.
6. Adjust lifetimes based on client type, resource sensitivity, and incident detection capabilities.
7. Evaluate trade-offs using scenarios, metrics, and testing rather than picking a single fixed number for every token.

**Core principle:** a token's lifetime should be the maximum duration for which the system accepts the risk of a credential being abused, within defined user experience and operational constraints. There is no single TTL that fits every system.

## 2. What Does Token Lifetime Affect?

Token lifetime creates a trade-off between security, user experience, and operations.

| When TTL is longer | When TTL is shorter |
| --- | --- |
| Fewer refresh operations or re-authentications. | Shorter window of abuse for a stolen token. |
| Fewer requests to the authorization server. | Permission or policy changes can take effect sooner when new tokens are issued. |
| Applications can continue operating longer during authorization server outages. | Greater dependency on the refresh flow and authorization server availability. |
| A leaked token can be replayed for longer. | Increased refresh frequency, potential race conditions, and client synchronization errors. |
| Stale permissions may persist long after a user is locked or a scope is revoked. | Higher risk of disruption if a refresh token expires, is revoked, or cannot be renewed. |

TTL is not the only mechanism for controlling risk. Revocation capabilities, sender-constraining, anomaly detection, audience/scope restrictions, and re-authentication requirements for sensitive actions all influence the decision.

## 3. Define the Threat Model Before Choosing a TTL

Before selecting numbers, answer the following questions:

- Where is the token stored: memory, browser storage, cookie, mobile secure storage, or a workload secret store?
- Who could obtain the token if the client, device, or server is compromised?
- Is the token a bearer token or bound to the sender's client/key?
- Which resources can the token access, and how severe is the blast radius?
- How quickly can a stolen or misused token be detected?
- Can tokens, sessions, refresh-token families, or keys be revoked immediately?
- Does the system support re-authentication or step-up authentication?
- How long do users need to sustain their work, and what level of interruption is acceptable?
- What is the availability profile of the authorization server and refresh dependencies?

### 3.1. Factors That Increase Risk

- The token carries broad scopes, a wide audience, or administrative privileges.
- The token is used across multiple devices or untrusted networks.
- The token is stored in an environment exposed to XSS, malware, log leakage, or unprotected backups.
- The system lacks revocation or anomaly detection.
- The token can authorize irreversible transactions.
- The user has access to sensitive data or multiple tenants.
- The token is shared across multiple services or applications.

### 3.2. Factors That Affect User Experience

- How long does a typical working session last?
- Does the application perform long-running operations, uploads, edits, or pending transactions?
- Can users re-authenticate quickly and safely?
- Can the client refresh in the background without user interaction?
- Can the device go offline or experience unstable connectivity for extended periods?
- Are multiple tabs or multiple processes refreshing the same session concurrently?

Do not let the demand that "users never have to log in again" automatically dictate TTL. Define the desired experience first, then choose controlled session-maintenance mechanisms.

## 4. Distinguishing Types of Lifetimes

A system can maintain several independent expiration boundaries:

| Concept | Meaning |
| --- | --- |
| **Access token lifetime** | The duration for which a resource server accepts an access token. |
| **Refresh token lifetime** | The duration for which a client can use a refresh token to request new tokens, subject to policy. |
| **ID token lifetime** | The duration for which an ID Token is valid within the client's authentication context. Do not use it in place of an access token. |
| **Idle timeout** | The maximum period of recognized inactivity in a session before re-authentication is required. |
| **Absolute session lifetime** | The maximum total duration of a session, even if the user remains active. |
| **Maximum token age** | The maximum acceptable age since issuance, which can be checked using `iat` and policy. |
| **Re-authentication interval** | The maximum interval before requiring the user to re-authenticate or perform step-up authentication. |
| **Key acceptance window** | The duration for which a verifier still trusts an old public key to verify previously issued tokens. |

These boundaries are not synonymous. For instance, an unexpired refresh token does not mean an old access token is still valid; an active session does not mean every token ever issued for that session must continue to be accepted.

## 5. Access Token: Short Lifetime Based on Scope and Risk

Access tokens are typically sent to resource servers to access APIs. If it is a bearer token, whoever holds the token can use it within the audience, scopes, and lifetime accepted by the server.

When choosing an access-token lifetime, consider:

- The sensitivity of the API and data.
- Whether scopes and audience are broad or narrow.
- Where the token is stored and the risk of theft.
- Whether sender-constraining such as DPoP or mTLS is used.
- Background refresh capability and authorization server availability.
- How quickly new permissions or account lockouts must take effect.
- System-wide latency and load caused by refresh traffic.

For APIs with high privileges or sensitive data, access tokens should typically have shorter lifetimes and narrower scopes. For low-sensitivity tasks, long processing durations, or environments with unstable connectivity, a different balance may be needed. The decision must be grounded in the threat model and practical controls.

### 5.1. Short TTL Alone Does Not Guarantee Security

A 5-minute token can still be abused for 5 minutes if an attacker steals it immediately after issuance. If the system lacks revocation, privilege limits, or replay detection, a short TTL only bounds the time window partially.

Conversely, an excessively short TTL can generate high refresh traffic, turning the authorization server into a critical bottleneck and increasing concurrency-related failure risks. TTL must be paired with a refresh strategy, retry policy, and rate limiting.

### 5.2. Do Not Extend Access Tokens by Modifying `exp`

A client must not modify `exp`, `iat`, or other JWT claims to extend a token's lifetime. Altering the payload invalidates the signature. Only the issuer is allowed to issue a new token after verifying the refresh credential and applying current policy.

## 6. Refresh Token: Longer Lifetime Under Strict Control

A refresh token allows a client to obtain a new access token without prompting the user to log in every time the access token expires. Refresh tokens are typically higher-value credentials than access tokens because they can mint many future access tokens.

A refresh token does not have to be a JWT. An opaque random string stored and managed on the authorization server side usually makes revocation, rotation, and reuse detection easier. If a refresh token is a JWT, server-side state or additional policy is still required to revoke or rotate individual tokens or sessions.

When choosing a refresh-token lifetime, consider:

- How well the refresh token storage location is protected.
- Whether the client is a public client or a confidential client.
- Whether the device provides hardware-backed keys or secure storage.
- Whether refresh-token rotation and reuse detection are enabled.
- Whether idle expiration and absolute expiration are enforced.
- Whether a token family can be revoked upon device loss or suspected compromise.
- How users can re-authenticate or recover their accounts.

Do not simply set a "very long" refresh token lifetime to achieve persistent UX. Long lifetimes must be accompanied by storage protection, rotation, device/client binding, and revocation capabilities.

## 7. Idle Lifetime and Absolute Lifetime

These two limits address two distinct risks.

### 7.1. Idle Timeout

Idle timeout limits how long an inactive session remains valid. When the user does not use the application for the specified duration, the refresh credential or session must expire.

Update the idle timer only on meaningful, authenticated activity. Do not allow endless background polling to keep a session alive indefinitely unless that is explicitly intended by policy.

### 7.2. Absolute Lifetime

Absolute lifetime caps the total duration of a session from creation or the last authentication event according to policy. Continuous activity or access-token refreshes must not extend this limit indefinitely.

Example:

~~~text
session_created_at = 09:00
idle_timeout       = 30 minutes
absolute_lifetime  = 8 hours

last_meaningful_activity = 10:15
idle_expiry               = 10:45
absolute_expiry           = 17:00
effective_session_expiry  = min(idle_expiry, absolute_expiry)
~~~

These numbers illustrate the calculation only, not a universal recommendation. When a session expires under either limit, the client must go through the authentication flow again according to policy.

### 7.3. Do Not Let Refresh Turn Absolute Lifetime Into Infinite Sliding Expiration

If every refresh resets both idle and absolute lifetimes, a refresh token could maintain access indefinitely as long as the client remains periodically active. Preserve the original absolute expiry or require re-authentication after a maximum duration.

## 8. JWT Claims Related to Lifetime

JWT Registered Claims provide commonly used timestamps:

| Claim | Meaning | Policy Usage |
| --- | --- | --- |
| `exp` | Expiration Time | The token must not be accepted on or after its expiration time. |
| `iat` | Issued At | Issuance timestamp; can be used to check token age or detect anomalous timestamps. |
| `nbf` | Not Before | The token must not be accepted before this time. |

Time claims in JWT use `NumericDate`, representing the number of seconds from the Unix epoch in UTC, optionally with fractional seconds per the specification. Do not interpret them as local date-time strings.

### 8.1. `exp` Is the Acceptance Boundary

Per RFC 7519, a token must not be accepted on or after its expiration time. Verifiers should enforce a policy requiring `exp` for token types that need finite lifetimes, even though the general JWT specification does not mandate `exp` on every JWT.

If a token profile requires `exp`, a missing claim must be rejected. Do not assign a long default expiration at the verifier when the issuer omits `exp`.

### 8.2. `iat` Does Not Replace `exp`

`iat` indicates when the token was issued; it does not by itself define an expiration time. A token with `iat` but no `exp` may remain valid indefinitely if the verifier does not enforce a maximum age policy.

If a maximum age limit is needed:

~~~text
token_age = current_time - iat
accept only if token_age <= max_token_age
~~~

Validate that `iat` is well-formed, not excessively in the future beyond allowed skew, and not accepted if it exceeds the maximum age. `max_token_age` is a separate policy, not an implicit meaning of the claim.

### 8.3. `nbf` and Effective Start Time

`nbf` can be useful when a token is issued ahead of its intended activation time. Do not use `nbf` to extend a token or replace `exp`. The verifier must reject the token when the current time is before `nbf`, allowing only a small policy-defined clock skew.

## 9. Clock Skew and Time Synchronization

Distributed systems can experience clock drift. If the issuer and verifier have different system clocks, newly issued or recently expired tokens may be rejected unexpectedly.

Some verifiers support leeway/clock skew:

- A small skew tolerance may be allowed when checking `exp` and `nbf`.
- Leeway must be bounded and configured consistently.
- Do not use a large leeway to compensate for misconfigured system clocks.
- Synchronize server clocks using reliable time sources.
- Monitor clock drift and alert when thresholds are exceeded.

Leeway extends the window during which a token is accepted. If `exp` is 10:00 and the verifier allows a 60-second leeway, the token may be accepted until roughly 10:01 depending on implementation. Therefore, account for leeway in your risk window and rotation calculations.

## 10. How to Build a TTL Policy

A practical workflow:

1. Classify tokens by profile and audience.
2. Determine the impact if a token is leaked or replayed.
3. Measure typical task processing durations and working session lengths.
4. Determine the acceptable level of disruption when the refresh service fails.
5. Set an upper bound on access-token lifetime.
6. Design refresh tokens, idle timeouts, absolute lifetimes, and re-authentication rules.
7. Account for clock skew, caching, retries, and revocation propagation times.
8. Test load, refresh concurrency, and dependency failures.
9. Monitor real-world metrics and adjust via a change-management process.

Constraints can be expressed conceptually as:

~~~text
access_token_ttl <= maximum_exposure_window
refresh_token_ttl <= approved_session_lifetime
session_expiry = min(idle_expiry, absolute_expiry)
~~~

`maximum_exposure_window` and `approved_session_lifetime` must come from a risk assessment. Do not treat these expressions as formulas that automatically generate numbers without data and policy.

### 10.1. Qualitative Decision Matrix

| Risk / Requirement | Adjustment Direction |
| --- | --- |
| Administrative privileges or high-value transactions | Shorter access TTL, narrower scopes, step-up/re-auth for sensitive actions. |
| Low-sensitivity data, long-running tasks | Longer access TTL may be considered within policy limits, paired with proper refresh/revocation. |
| Shared or easily lost devices | Shorter sessions, strict idle timeout, easily revocable refresh credentials. |
| Personal devices with secure storage | UX can be improved via refresh flows, while still enforcing absolute expiry and rotation. |
| Long-offline clients | Consider re-auth capabilities, queued operations, and offline action limits; do not default to infinite TTL. |
| No effective revocation mechanism | Reduce token lifetime and scope; improving revocation should be an architectural priority. |
| Refresh rotation and reuse detection enabled | Longer sessions may be supported under policy, while still requiring absolute expiry and refresh token protection. |

## 11. Selection Examples by Client Type

### 11.1. Web Browsers

Characteristics:

- Cookies can be sent automatically by the browser.
- XSS can manipulate the page and issue requests with the user's privileges, even if cookies are `HttpOnly`.
- Browsers can be closed, have multiple tabs open, or run in the background.
- CSRF defenses are required if credentials are stored in cookies.

Design direction:

- Keep access tokens short-lived or held in a server-side session depending on architecture.
- Protect refresh/session credentials with appropriate cookie attributes and CSRF defenses.
- Enforce idle timeout and absolute session lifetime.
- Require re-authentication for password changes, authentication-factor changes, or sensitive transactions.
- Do not treat infinite background activity as user activity.

### 11.2. Mobile Applications

Characteristics:

- Devices can go offline or lose connectivity.
- Refresh tokens can be stored in OS-provided secure storage.
- Devices can be lost, rooted/jailbroken, or backed up insecurely.

Design direction:

- Use short access tokens to reduce the replay window.
- Apply rotation, reuse detection, and client binding to refresh tokens where appropriate.
- Store refresh tokens in OS-provided secure storage.
- Support per-device/per-session revocation if a device is lost.
- Enforce an absolute lifetime and require re-login after a maximum duration.

Secure storage lowers risk but does not turn the device into a fully trusted environment.

### 11.3. Service-to-Service

Characteristics:

- Typically no interactive user is present.
- Workloads can acquire new tokens automatically.
- Tokens usually represent a service identity with narrow scopes.

Design direction:

- Use short-lived access tokens with audiences restricted to target services.
- Workloads use strong client authentication or workload identity.
- Acquire new tokens via client credentials or workload federation rather than holding long-lived refresh tokens when unnecessary.
- Cache tokens for a reasonable duration to avoid requesting a new token on every request.
- Implement retry jitter and single-flight refresh to prevent thundering herds.

### 11.4. Batch Jobs and Long-Running Tasks

Do not issue multi-hour tokens solely because a batch job runs for hours. Instead:

- Split the job into safely resumable steps.
- Renew access tokens as needed using workload identity.
- Restrict audience/scope for each step.
- Use idempotency keys and checkpoints to handle retries.
- Abort the job if credentials are revoked or policy changes.

## 12. Refresh Strategy and User Experience

Refresh tokens enable short-lived access tokens without forcing users to log in repeatedly. However, refreshing must be designed to avoid loops, race conditions, or unintended session extensions.

### 12.1. Proactive Refresh Before Access Token Expiration

A client can begin refreshing ahead of `exp` by a buffer margin to prevent in-flight requests from failing mid-operation due to expiration. The buffer should account for:

- Clock skew between client and issuer.
- Network latency.
- Refresh processing time.
- In-flight or queued requests.
- Server leeway acceptance behavior.

Do not refresh too early in a tight loop. The client should schedule refreshes using a timer derived from a verified expiration timestamp or trusted metadata, with backoff on errors.

### 12.2. Single-Flight Refresh

If multiple concurrent requests detect that the access token is about to expire, the client may fire multiple simultaneous refresh requests. With refresh-token rotation, only one request can successfully consume the old refresh token; the remaining requests may be treated as reuse.

Solution:

- Share a single in-flight refresh operation across waiting requests.
- Have other requests await the result of that refresh operation.
- Update the access and refresh tokens together as a consistent pair.
- Prevent delayed responses from overwriting a newer token with an older one.
- Handle refresh failures or revoked sessions cleanly.

### 12.3. Avoid Infinite Refresh Loops

If the refresh token is expired, revoked, or invalid, the client must terminate the session and prompt for re-login per policy. Do not retry refresh requests indefinitely or continue sending an expired access token.

## 13. Refresh-Token Rotation and Reuse Detection

Refresh-token rotation issues a new refresh token on every successful refresh and invalidates the old one. If the old token is presented again, the system can detect that the refresh token may have been copied.

High-level flow:

~~~mermaid
sequenceDiagram
    participant C as Client
    participant AS as Authorization Server
    C->>AS: Refresh token R1
    AS->>AS: Validate R1 and session/token family
    AS-->>C: Access token A2 + refresh token R2
    Note over AS: R1 is marked as used
    C->>AS: Refresh token R2
    AS-->>C: Access token A3 + refresh token R3
    C->>AS: R1 is reused
    AS->>AS: Detect reuse via token family
    AS->>AS: Revoke family or apply incident policy
~~~

### 13.1. Persisting Token Family State

The authorization server must track the lineage of rotated refresh tokens belonging to the same grant/session. When an older token is reused, the server can identify the associated token family and revoke active tokens in that family.

### 13.2. Handling Reuse vs. Concurrent Requests

Reuse detection needs to distinguish attacks from client errors caused by race conditions, retries, or lost responses. Single-flight client design is critical. The server may apply a very narrow grace policy if needed for safe retries, but must never open a window for extended replay.

When credible reuse is detected:

- Revoke the refresh token family per policy.
- Optionally revoke the associated session/grant.
- Require the user to re-authenticate.
- Log a security event and trigger alerts.
- Never log raw refresh tokens.

## 14. Revocation and Limitations of Stateless JWTs

JWT access tokens can be verified locally via signatures and claims. Consequently, once issued, a verifier may continue accepting a token until `exp` unless an additional state check exists.

Options:

| Mechanism | How It Works | Trade-off |
| --- | --- | --- |
| Short-lived access token | Wait for the token to expire naturally | Simple, but does not provide immediate revocation. |
| `jti`-based denylist | Verifier checks revoked token IDs | Stateful; requires storage and synchronization. |
| Session/version check | Compare version claim against current state | Enables per-user/per-session revocation, but requires lookup. |
| OAuth token introspection | Resource server queries authorization server for token status | Adds dependency and latency; cacheable per policy. |
| Key revocation/denylist | Stop trusting a `kid` or key | Impacts all tokens signed by that key. |
| Sender-constrained token | Bind token to client's key | Reduces replay by parties holding only the token, but does not replace revocation. |

A short TTL reduces the waiting window when revocation is absent. If logout or account lockout must take effect near-instantly, an appropriate state/revocation mechanism is required; shortening `exp` alone may not suffice.

## 15. Re-Authentication and Step-Up Authentication

An active session does not mean every action should be permitted without re-authentication.

Require re-authentication or step-up authentication when:

- Changing passwords or authentication factors.
- Adding or removing MFA methods.
- Changing recovery email or phone number.
- Creating or exporting API credentials.
- Executing high-value transactions.
- Accessing highly sensitive data.
- Risk signals appear, such as a new device, unusual location, or suspicious behavior.

In OIDC-capable profiles, `auth_time`, `acr`, or `amr` can be used to evaluate the time of last authentication and authentication assurance level. Verifiers must validate claims according to the profile; do not infer MFA solely from the presence of a JWT.

The re-authentication interval is a separate policy. Step-up does not necessarily require terminating the entire session; an additional authentication prompt can be required for the sensitive action.

## 16. Token Lifetime and Sender-Constraining

A bearer token can be replayed by anyone who obtains it. Sender-constraining ensures a token can only be used when the client proves possession of the bound key or credential.

Examples:

- **DPoP:** the token is bound to the client's public key; requests carry a proof signed with the corresponding private key.
- **mTLS-bound access token:** the token is bound to the client certificate, which the resource server verifies on incoming requests.

Sender-constraining reduces the risk of stolen tokens being used from a different device. However:

- It does not fully protect if the attacker controls the client itself and can invoke proof signing.
- It does not replace expiration, audience, scope, revocation, or re-authentication.
- It adds complexity for client key and certificate management.
- End-to-end support must be verified across clients, proxies, gateways, and resource servers.

When strong sender-constraining is in place, a risk assessment may justify a different lifetime than for pure bearer tokens, though never an unlimited one.

## 17. Common Lifetime Design Mistakes

| Anti-pattern | Consequence | Remediation |
| --- | --- | --- |
| One TTL for all token types | Access, ID, and refresh tokens have different purposes and risks. | Define separate policies per token profile. |
| Very long-lived access tokens to avoid refreshing | Stolen tokens have a long replay window; stale privileges persist. | Shorter access tokens with controlled refresh flows. |
| Non-expiring refresh tokens | Credentials can maintain access indefinitely. | Enforce idle timeout, absolute lifetime, rotation, and revocation. |
| Resetting absolute expiry on every refresh | Sessions can be extended forever. | Preserve original absolute expiry or enforce re-auth. |
| `iat` only, without `exp` or maximum age | Tokens may have no effective age limit. | Require `exp` per profile and enforce maximum age if needed. |
| Excessive clock skew | Expired tokens remain accepted longer than intended. | Synchronize clocks and configure a small leeway. |
| Concurrent refreshes across multiple tabs | Token rotation races; legitimate requests flagged as reuse. | Single-flight refresh and atomic token updates. |
| No revocation despite immediate logout requirement | Old JWTs continue to be accepted until `exp`. | Use denylist, session checks, introspection, or appropriate TTLs. |
| Increasing TTL to mask authorization server outages | Temporarily reduces dependency but widens the risk window. | Improve availability, caching, and refresh retries. |
| Extending tokens based on endless background activity | Sessions never expire even when the user is absent. | Require meaningful activity, idle timeout, and absolute lifetime. |

## 18. Policy Selection Examples for Three Scenarios

### 18.1. Standard Data-Reading Application

An internal application where users view moderately low-sensitivity data. A moderately short access token can be chosen, with background refresh to avoid frequent logins, an idle timeout based on inactivity, and an absolute lifetime aligned with a work shift. Session revocation is required when an account is locked or a device is lost.

### 18.2. System Administration Portal

Tokens can access configuration and administrative privileges. Use a shorter access-token lifetime, tightly scoped audience/scopes, a shorter idle timeout, a clear absolute lifetime, and step-up authentication for sensitive changes. Privilege changes or account revocation must take effect via revocation/session checks or equivalent mechanisms.

### 18.3. Batch Processing Service

A batch job running for several hours does not necessarily need a multi-hour access token. The workload can obtain fresh tokens as needed via workload identity, with restricted audience and scopes. The client should cache tokens, refresh proactively before expiry, and implement retry/backoff; if the workload is revoked, the job must stop or handle safe checkpointing.

These scenarios illustrate decision-making criteria. Actual TTL values must be derived from organizational risk analysis, compliance requirements, operational capacity, and telemetry data.

## 19. Post-Deployment Monitoring and Tuning

Do not treat TTL as a one-time decision. Monitor:

- Refresh success and failure rates.
- Frequency of unexpected user re-logins.
- Requests failing due to mid-operation token expiration.
- Refresh-token reuse and revocation events.
- Tokens rejected due to `exp`, `nbf`, `iat`, or maximum age.
- Authorization server latency and availability.
- Concurrent refresh requests, retry storms, and quota consumption.
- Time elapsed from account lockout/revocation until all resource servers stop accepting the token.

When tuning:

1. Roll out changes per client/profile or user cohort.
2. Test in staging with clock, cache, and network behavior closely matching production.
3. Assess impact on sessions, refresh rotation, and mobile/offline clients.
4. Deploy with active monitoring and rollback capability.
5. Record the policy version to trace which rules governed a given token's issuance.

Never use raw JWTs, `sub`, or `jti` as metric labels. Use bounded-cardinality profile IDs, outcomes, and reason categories.

## 20. Lifetime Selection Checklist

**Risk assessment**

- [ ] Determine whether the token is bearer or sender-constrained.
- [ ] Identify audience, scope, data sensitivity, and replay impact.
- [ ] Evaluate token storage, XSS/malware exposure, and device compromise risk.
- [ ] Determine revocation capabilities and incident detection latency.

**Lifetime policy**

- [ ] Separate policies exist for access, refresh, ID, and specialized token profiles.
- [ ] Access-token TTL reflects privilege scope and acceptable risk window.
- [ ] Refresh tokens enforce idle and absolute lifetimes.
- [ ] Sessions enforce appropriate idle timeouts and absolute lifetimes.
- [ ] Re-authentication/step-up is required for sensitive actions.
- [ ] Refreshing cannot extend absolute lifetime indefinitely.

**JWT time claims**

- [ ] Token profiles require `exp` when finite token lifetimes are needed.
- [ ] `iat` is validated if maximum token age is enforced.
- [ ] `nbf` is validated properly when used by the profile.
- [ ] `NumericDate` is handled in UTC/Unix time.
- [ ] Clock skew is small and bounded, and clocks are synchronized.

**Refresh and revocation**

- [ ] Refresh implements single-flight or equivalent concurrency-race prevention.
- [ ] Refresh-token rotation and reuse detection are implemented where appropriate.
- [ ] Revocation by token/session/family or an equivalent mechanism is available.
- [ ] Clients stop refreshing when credentials are revoked or absolute lifetime expires.
- [ ] Retry/backoff is implemented to prevent refresh storms.

**Operations**

- [ ] Metrics cover expiration, refresh, revocation, latency, and availability.
- [ ] Browser, mobile, M2M, and batch clients are tested under realistic profiles.
- [ ] A TTL change and rollback procedure is in place.
- [ ] Runbooks exist for refresh-token reuse and token compromise.

## 21. Standard References

- [RFC 7519 — JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519): `exp`, `iat`, `nbf`, and `NumericDate`.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): access tokens and refresh tokens.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): token revocation.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): inspecting token status.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): refresh token rotation, replay detection, and authorization flow protection.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens using proof-of-possession.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): binding access tokens to certificates.
- [OpenID Connect Core 1.0](https://openid.net/specs/openid-connect-core-1_0.html): ID Token, `auth_time`, `acr`, and `amr`.
- [NIST SP 800-63B — Digital Identity Guidelines: Authentication and Authenticator Management](https://pages.nist.gov/800-63-4/sp800-63b.html): authentication session management, reauthentication, and authenticator lifecycle.

**Key takeaway:** Access tokens should generally be short-lived according to their privilege scope and replay exposure; refresh tokens may live longer but require storage protection, rotation, reuse detection, idle timeouts, absolute lifetimes, and revocation. `exp` bounds token acceptance; `iat` and `nbf` add age and validity-start rules. Choose TTLs based on risk, user experience, and operability, then measure and tune continuously.
