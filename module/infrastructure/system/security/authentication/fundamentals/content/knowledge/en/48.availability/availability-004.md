# Fail-Open and Fail-Closed

## 1. What Are Fail-Open and Fail-Closed?

**Fail-open** and **fail-closed** describe how a system handles requests when a verification step cannot be completed or a security dependency fails.

- **Fail-open:** the system lets requests proceed even when required conditions cannot be fully verified.
- **Fail-closed:** the system denies or pauses requests when mandatory conditions cannot be verified.

In authentication, an example of fail-open is an API gateway that cannot reach the session store yet still lets requests through because the user "looks signed in." An example of fail-closed is a gateway denying protected requests when it cannot verify session or token status.

The two approaches affect confidentiality, integrity, availability, and safety differently. Fail-open can keep a service running while opening the door to unauthorized access. Fail-closed preserves security boundaries, though it may prevent legitimate users from signing in or completing transactions.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, fail-open and fail-closed apply to password verification, MFA, passkeys, certificates, sessions, token introspection, revocation, authorization policies, and service-to-service authentication. Proper design does not pick a single mode for the whole system; it defines which checks are mandatory, which failures can be served from trusted cached data, which actions must stop, and how degraded mode scope is bounded.

After this lesson, learners can:

- Explain fail-open and fail-closed in authentication.
- Distinguish verification errors from invalid credentials.
- Assess security and availability impact per endpoint/action.
- Identify which dependencies are security-critical.
- Design safe caches, timeouts, circuit breakers, and retries.
- Set freshness bounds for session, revocation, and policy data.
- Build degraded modes with clear scope, duration, and auditing.
- Avoid fail-open failures caused by session store, IdP, JWKS, MFA, or policy engine errors.
- Monitor outages, fallbacks, stale decisions, and security correctness.
- Test failure modes, recovery, and failover before production.

## 2. Security Decisions Require Trustworthy Evidence

A protected request typically involves several steps:
1. Verify credentials or session.
2. Identify principal, client, actor, and tenant.
3. Validate issuer, audience, expiry, signature, or session state.
4. Evaluate authentication context, assurance, and freshness.
5. Evaluate authorization for the resource/action.
6. Execute the action and record an audit entry.

If a mandatory step cannot reach a reliable decision, the system must determine whether cached evidence can be used, whether retry/step-up can be requested, or whether the request must be denied.

~~~mermaid
flowchart TD
    A[API request] --> B[Verify credential or session]
    B --> C{Evidence valid and fresh?}
    C -- No --> X[Deny / reauthenticate]
    C -- Yes --> D[Resolve principal and context]
    D --> E[Evaluate authorization]
    E --> F{Decision available and valid?}
    F -- No --> Y[Fail-safe outcome]
    F -- Yes --> G{Permit?}
    G -- No --> X
    G -- Yes --> H[Execute action]
    H --> I[Audit result]
~~~

Do not confuse two distinct cases:
- Credentials were verified and determined to be invalid.
- The system could not verify them because a dependency failed or timed out.

Both may result in a denial, but reason codes, metrics, user messages, and investigation steps must differ. An IdP timeout does not prove a password is wrong; conversely, a timeout is no reason to assume a password is right.

## 3. Fail-Open Does Not Mean Graceful Degradation

Graceful degradation reduces part of a system's functionality so it can continue delivering services that remain safe to operate. Fail-open bypasses a security check when it cannot be verified.

Examples of graceful degradation:
- When risk scoring fails, the API still permits reading low-sensitivity content if basic authentication and authorization are verified, while pausing recovery method changes.
- When the email notification provider fails, the system records a recovery request and queues the notification without finalizing an email change.
- When dashboard metrics fail, authentication continues because metrics are not on the authorization decision path.

Examples of fail-open:
- Session store fails, yet the API accepts any request carrying any cookie.
- Policy engine times out, yet the gateway defaults to `permit`.
- JWKS cannot be fetched, so the verifier accepts JWTs without checking signatures.
- MFA provider fails to respond, yet the system treats the challenge as succeeded.

Graceful degradation preserves core security conditions and trims only deferrable functionality. Never use this term to disguise a fail-open decision.

## 4. Fail-Closed Must Also Be Designed

Fail-closed does not mean every error anywhere must halt the entire application. It means a request must not proceed when its mandatory security conditions remain unverified.

You can:
- Deny a sensitive action while still letting users read help pages.
- Allow reading public data while halting private data access.
- Retain an already-verified session within a policy-approved cache window, denying once the cache expires.
- Return a retryable error when the IdP or policy service suffers a transient fault.
- Queue a deferrable operation without committing side effects before authorization completes.

Fail-closed requires sensible timeouts, clear messaging, and recovery paths. Returning undifferentiated HTTP 500 errors leaves users unsure whether to retry, re-login, or contact support. If every request retries infinitely, the system can trigger a retry storm and worsen the outage.

## 5. Classifying Dependencies by Security Role

Not every dependency requires the same failure mode. Know what evidence each dependency provides and what happens when that evidence is missing.

| Dependency | Role | Considerations on Failure |
| --- | --- | --- |
| Password verifier/database | Check passwords and credential status | If passwords cannot be verified, do not create sessions |
| Identity Provider | Authentication/federation and issuing assertions/tokens | Do not assume login succeeded; use existing sessions strictly per policy |
| JWKS endpoint | Provide public keys for signature verification | Use trusted cached keys within freshness policy or deny |
| Session store | Look up session, TTL, revocation, and state | Never accept unverifiable sessions |
| Token introspection | Check whether opaque tokens are active/revoked | Use cached results only within explicit bounds; deny when expired |
| MFA provider | Deliver or verify factors | Never treat timeouts as factor success |
| Risk engine | Provide risk signals | May use degraded policy by action and baseline |
| Authorization PDP | Render access decisions | Never permit without a trustworthy decision |
| Membership/tenant service | Verify principal-tenant relationships | Do not access tenant data if membership cannot be verified |
| Audit pipeline | Persist action evidence | May buffer by design; critical actions may require durable audit before commit |
| Metrics/dashboard | Operational visibility | May reduce observability; never substitutes for auth decisions |
| Email/SMS notification | Send alerts or OTPs | Do not complete verification-gated actions if delivery/verification is unfinished |
| Secret manager/HSM | Provide signing/decryption keys | Never invent replacement keys or skip signatures when keys are unavailable |

### 5.1. Security-Critical vs. Operational Dependencies

Security-critical dependencies supply data required to verify identity or authorization. Operational dependencies support monitoring, display, or notifications without necessarily sitting on the request authorization path.

For example, a metrics backend failure should not cause the gateway to skip token validation. Conversely, a session store failure can prevent a server from knowing whether a session was revoked, so requests depending on that state must be blocked.

### 5.2. Dependency Graphs

Draw dependency graphs to see how far failures propagate. A login flow may depend on the password database, rate limiter, MFA provider, session store, signing keys, and audit pipeline. An API request may depend on the JWT verifier, JWKS cache, policy engine, membership service, and data store.

Evaluate each dependency on:
- Which security decisions depend on it?
- Can cached data verify it?
- Does the cache enforce expiry/version/revocation?
- What is the maximum acceptable staleness?
- Which actions must stop when the dependency fails?
- Can operations be safely queued or retried?
- Is there a risk of retry storms or failover split-brain?

## 6. Decision Matrix by Action and Risk

An application exposes many endpoint types. Choose failure behavior based on the impact of falsely permitting a request versus falsely denying a legitimate request.

| Action | Example | Typical Appropriate Failure Policy |
| --- | --- | --- |
| Public content | Reading help pages | May continue if identity is unnecessary |
| Reading personal data | Viewing profiles or invoices | Requires verified authentication and authorization |
| Updating profile | Changing address or preferences | Deny if session/policy cannot be verified |
| Changing credentials | Changing password, adding passkey/MFA | Fail-closed and re-authenticate when needed |
| Changing recovery | Changing recovery email/phone | Fail-closed, step-up, and notification policy |
| Payment/transfer | Creating transactions | Fail-closed with transaction authorization |
| Privilege admin | Assigning roles or revoking access | Fail-closed and durable audit |
| Service-to-service write | Reserving stock or updating ledgers | Fail-closed if workload identity/authorization cannot be verified |
| Telemetry | Sending non-sensitive metrics | May buffer/drop per policy; never grant access |
| Notification | Sending post-action alert emails | May queue after action commits if policy allows |

Do not apply this table mechanically. A read endpoint can also be highly sensitive; an internal action may directly impact funds or privileges. Classify based on threat model and business impact.

### 6.1. Failure Behavior by Sensitivity Level

Three tiers can be defined:
- **Low impact:** may use caches or degraded mode with bounded freshness.
- **Sensitive:** requires current evidence or very short caches with additional checks.
- **Critical:** requires online verification or fresh evidence; deny if a mandatory dependency fails.

Document the tiers and policy owners. Never leave individual services to improvise outage behavior.

## 7. Session Store Unavailable

Server-side sessions typically need a session store to look up session state, idle expiry, revocation, and principal binding. If the store times out or is unavailable, the system cannot tell whether a presented cookie represents a valid session.

Dangerous responses:
- Creating a new session from the cookie if not found.
- Accepting any syntactically valid cookie.
- Using a client-supplied principal ID instead of a session lookup.
- Skipping revocation checks because Redis is unresponsive.
- Treating store errors as valid sessions to avoid logging users out.

Safe design:
1. Enforce short, bounded timeouts on session lookups.
2. Distinguish `not found`, `expired`, `revoked`, and `store unavailable`.
3. Never create an authenticated session if lookup cannot complete.
4. For sensitive operations, never use stale session state outside policy.
5. Verified sessions may use a local cache within a defined maximum window if the cache ensures integrity and adequate revocation freshness.
6. Deny requests once cache freshness expires.
7. Display a temporary error or request retry; do not report wrong password.
8. Monitor store errors, cache age, and dependency-driven rejections.

### 7.1. Session Caches and Staleness Bounds

Caches can hold snapshots of verified sessions to reduce store dependency. However, snapshots may miss recent logouts or revocations.

Specify:
- Maximum TTL.
- Invalidation channel.
- Version or revocation epoch.
- Behavior when invalidation events are lost.
- Online checks for critical actions.
- Maximum stale window approved by the risk owner.

Never treat a cache as the source of truth if it can keep accepting revoked sessions longer than policy allows.

## 8. Token Introspection and JWT/JWKS Outages

### 8.1. Opaque Token Introspection

Resource servers may call the authorization server to check token active status, expiry, scope, and principal. If the introspection endpoint fails:
- Do not assume a token is active simply because an earlier request succeeded.
- Cached introspection results may be used within a bounded TTL.
- Cache keys must bind to token reference, issuer, and audience.
- Never cache `active` indefinitely.
- Deny when caches expire or tokens are known to be revoked.
- Use circuit breakers to avoid flooding a failing authorization server.

Sensitive actions may require online introspection or ultra-short caches. Low-risk actions may accept caches within an approved window, while measuring stale acceptance.

### 8.2. JWT and JWKS Unavailable

Signed JWTs can be verified locally using cached public keys. A temporary JWKS endpoint failure does not necessarily make every token immediately unverifiable if verifiers already hold valid keys from a trusted issuer and caches remain within policy.

Requirements:
- Use only keys fetched from trusted issuer/JWKS URIs.
- Cache keys by `kid` and `issuer`.
- Check cache age and key status policy.
- Never load keys from arbitrary `jku`/`x5u` headers in tokens.
- Never accept algorithms or keys outside the allowlist.
- When encountering an unknown `kid` and JWKS is unreachable, reject tokens requiring the unknown key.
- Never accept a token merely because its payload decodes.

### 8.3. Key Rotation During an Outage

If the issuer rotates signing keys while verifiers cannot fetch updated JWKS, tokens signed with the new key may be rejected. Tokens signed with the old key may be accepted only if the old key remains in the trust set and within the rotation overlap policy.

Never retain old keys indefinitely to avoid login failures; doing so defeats revocation of compromised keys. Set a maximum stale period and emergency key revocation procedures.

## 9. Identity Provider Outages and Federation

When an IdP is unavailable:
- Do not complete new logins by trusting unverified callbacks.
- Do not skip signature, issuer, audience, `state`, `nonce`, or redirect binding checks.
- Existing RP sessions may be kept if valid under local policy.
- Do not extend sessions indefinitely just because the IdP is down.
- When sessions expire, present a retryable status or approved fallback.
- For accounts with independent local credentials, an alternative login method may be offered if permitted by policy and without weakening assurance.

### 9.1. Previously Verified Sessions

An RP can maintain sessions established from earlier successful federation. An IdP outage need not log every user out immediately. However, consider:
- Local session expiry.
- Absolute lifetime.
- Revocation/logout event propagation.
- Account disablement or credential compromise.
- Current risk/action.
- Re-authentication/step-up requirements.

If the RP misses IdP logout or account disable events, stale sessions may persist. Define a maximum stale window and check status for critical actions.

### 9.2. Break-Glass Accounts

Some systems require emergency accounts independent of the IdP to restore operations. Break-glass is not an ordinary bypass:
- Credentials stored and controlled separately.
- Very limited number of accounts.
- Strong MFA and minimal access scope.
- Used strictly under incident procedures.
- Dual control/approval where feasible.
- Immediate alerts upon use.
- Immutable auditing and post-incident review.
- Rotate credentials after use.

Never store break-glass passwords in runbooks or shared logs.

## 10. MFA Provider Unavailable

If an SMS, email, push, or external MFA provider fails, a timeout is not proof of factor success.

Appropriate behavior:
- Do not grant a session or step-up grant if the factor has not been verified.
- Allow bounded retries.
- Offer another registered, policy-approved authenticator.
- Provide a separate recovery flow with appropriate proofing.
- Never automatically drop from phishing-resistant MFA to SMS because a provider failed.
- Never expose account/factor details to unverified users.
- Monitor provider outages and factor-specific failures.

### 10.1. TOTP Differs from External Delivery

TOTP can be verified locally by the server if secrets and clock windows are available, independent of SMS gateways. However, if the database holding TOTP secrets or the key-encryption service is unavailable, codes cannot be treated as valid. Enforce clock skew bounds and replay counters per policy.

### 10.2. Push Fatigue and Timeouts

A push challenge timeout means no outcome was received in the allotted window. Never treat a timeout as approval. If users receive multiple prompts from retries, enforce rate limits and display transaction context to prevent push fatigue.

## 11. Authorization Policy Engine Unavailable

The PDP decides whether a request is permitted. If the PDP fails, the PEP must not auto-permit solely because the principal is authenticated.

Options:
- Deny actions requiring the PDP.
- Use a decision cache with policy version, context binding, and TTL.
- Permit an independently defined policy set of public/read-only actions.
- Queue deferrable actions, executing them only after a decision is verified.
- Return a retryable error and log an event.

### 11.1. Cached Authorization Decisions

Cached decisions must bind to:
- Principal/subject and issuer.
- Client/actor.
- Tenant.
- Resource/action.
- Policy version.
- Relevant attributes and relationship versions.
- Authentication assurance/freshness.
- Expiry and revocation state.

If a user loses a role or a resource changes owner, cached decisions can turn stale. Use invalidation, version checks, or short TTLs. Never cache broad permits like "user is admin" and apply them across all resources.

### 11.2. Indeterminate Is Not Permit

If the PDP returns `indeterminate` due to a PIP timeout, missing attributes, or policy evaluation errors, never default it to `permit`. Define explicit outcomes: deny, challenge, retry, or an approved degraded action.

## 12. Risk Engine and Device Intelligence Unavailable

Risk scoring typically adds signals about IPs, devices, behavior, or threat intelligence. Not every endpoint must depend on a risk vendor for basic authentication.

Possible design:
- Basic authentication still requires valid credentials/sessions.
- Low-impact actions may proceed under baseline policy if the risk service fails.
- Sensitive actions require step-up or temporary denial.
- Critical actions fail closed when risk signals are mandatory.
- Explicitly record `risk service unavailable` so it is not confused with a low risk score.

Never turn "no risk score" into "low risk." `Missing`, `stale`, and `low-risk` are three distinct states.

### 12.1. Do Not Lock Accounts Over Risk Dependency Outages

If the risk vendor goes down, locking all accounts can trigger an availability incident. It is better to apply action-based degraded policies, restrict sensitive privileges, and track requests routed through that mode.

Never permit changing recovery emails, resetting MFA, or transferring funds simply because the risk engine failed to answer.

## 13. Secret Manager, HSM, and Signing Keys Unavailable

Signing keys, encryption keys, and HSMs are security dependencies. When key services fail:
- Never sign tokens with fake or default keys.
- Never skip signature validation.
- Never reuse revoked old keys just to maintain availability.
- Never write plaintext private keys temporarily to disk/logs.
- Verification may continue using cached public keys if trust policy allows.
- Stop issuing new tokens if safe signing is impossible.
- Queue retryable tasks until the key service recovers.

### 13.1. Key Rotation and Overlap

During routine rotation, the issuer can mint tokens with the new key while keeping the old public key during an overlap window so verifiers validate unexpired tokens. During a key compromise, normal overlap may become unsafe; perform emergency revocation and accept controlled disruption.

Metrics must separate `key service unavailable`, `unknown kid`, `signature invalid`, and `revoked key`. Never lump them into a generic error that hides compromise signals.

## 14. Circuit Breakers, Timeouts, and Retries

When dependencies fail, unbounded request retries can trigger cascading collapses. Authentication paths sit in front of many requests; a small outage can generate massive retry volume.

### 14.1. Timeouts

Set timeouts within the overall request budget. Do not let login requests wait indefinitely on the session store, IdP, MFA provider, and PDP. Timeouts must be short enough to protect thread/connection pools yet realistic for normal latency.

### 14.2. Circuit Breakers

A circuit breaker stops calling a failing dependency past a failure threshold and transitions to half-open to test recovery. It shields the dependency from retry storms, but does not itself decide to allow requests.

When the circuit is open:
- Security-critical checks still must not be skipped.
- Use caches only if permitted by policy and still fresh.
- Without sufficient evidence, return a retryable denial.
- Emit metrics for circuit state and fallback outcomes.

### 14.3. Retries with Backoff and Jitter

Retries fit only transient faults and idempotent operations. Use exponential backoff, jitter, attempt caps, and an overall deadline. Never infinitely retry password verification or OTP submissions, which can trigger lockouts or abuse.

Never retry side effects like money transfers without an idempotency key. For session creation, avoid creating duplicate sessions when clients retry after ambiguous timeouts.

### 14.4. Bulkheads

Isolate connection/thread pools for the IdP, MFA, session store, and analytics so one slow dependency does not exhaust all authentication service resources. An analytics outage must never stall login verification.

## 15. Controlled Degraded Mode

Degraded mode is a service state continuing operations under pre-defined limits.

A safe degraded mode requires:
- Explicit activation criteria.
- Permitted and prohibited actions/endpoints.
- Which dependency is failing.
- Cached data used and maximum age.
- Maximum duration.
- Authorized human/automated activator.
- Dedicated audits and metrics.
- Automatic exit once the dependency recovers.
- Runbooks and rollback.

Examples:

| Dependency Outage | Can Maintain | Should Halt or Restrict |
| --- | --- | --- |
| Metrics backend | Login and API auth continue; buffer metrics if supported | Never drop auth because metrics are missing |
| Email notification | Create requests and queue notifications | Do not finalize recovery changes requiring verification |
| Risk engine | Public/low-risk actions per baseline | High-risk actions or risk-dependent step-ups |
| JWKS endpoint | Verify with fresh cached trusted keys | Tokens using unknown `kid`s or stale key caches |
| Session store | Verified cache within narrow TTL if policy allows | Unverifiable sessions, revocation-sensitive actions |
| PDP | Fresh context/version-bound cached decisions if allowed | Actions lacking trustworthy decisions |
| MFA provider | Registered alternative factor methods | Do not grant step-up without proof |
| HSM/signing service | Verify with trusted public keys | Do not issue tokens if unable to sign safely |

### 15.1. Degraded Mode Must Never Activate Silently

When entering degraded mode:
- Log start/end events.
- Record dependency and policy version.
- Track affected request volume.
- Alert the owner.
- Surface appropriate status to operators.
- Set a deadline and return automatically to normal mode when safe.

Never let a temporary fallback turn into a permanent unreviewed path.

## 16. Availability of Audits and Side Effects

A key question is whether an action may commit if the audit service is down.

Not all telemetry requires durable synchronous writes. Metrics may be buffered/dropped per policy. However, security or financial actions require durable audit records for investigation and compliance obligations.

Approaches:
- Write audit events to a durable local store/outbox before or within the same transaction.
- Use a transactional outbox to commit business state and audit intent consistently.
- Publish events asynchronously after commit.
- Retry delivery idempotently.
- Monitor queue lag and dead-letter queues.

For critical actions, if durable audit intent cannot be guaranteed, policy may deny the action. Low-risk actions may proceed if the local outbox is durable.

### 16.1. Do Not Equate Audits with Metrics

Metrics pipelines can drop some data points without losing audit proof. Important audit records require dedicated schemas, access controls, integrity, and retention. Do not let dashboard outages break login, nor skip mandatory audits because the SIEM is slow.

## 17. Fail-Open/Fail-Closed for Sign-Out and Revocation

Sign-out typically requires invalidating the server-side session. If the revocation service or session store fails:
- Do not display "fully signed out" if the server has not recorded the revocation.
- Local cookies may be cleared so the browser stops sending the session, though the server session may remain active.
- Display accurate status or retry appropriately.
- Revoke the refresh token family when possible.
- Write logout intent to a durable queue/outbox if the architecture supports it.
- Track propagation across all verifiers.

With self-contained tokens, deleting the token on the client does not revoke copied tokens. If the revocation registry is unavailable, resource servers may keep accepting tokens until expiry per designed semantics. Keep access token lifetimes short and enforce policies for critical actions.

### 17.1. Local Logout vs. Global Logout

Distinguish:
- Local sign-out: deletes credential/session material on the current device.
- Server session revoke: invalidates a specific session.
- Revoke all sessions: invalidates all sessions for an account.
- IdP logout: terminates the session at the identity provider.
- Credential revoke: invalidates keys/passkeys/certificates or refresh grants.

Metrics and responses must reflect the exact scope completed. Never claim "revoked all" when only clearing cookies in the current browser.

## 18. Monitoring and Alerting for Failure Policies

Monitor:
- Dependency timeout/error rates.
- Circuit breaker state.
- Cache hits and cache age.
- Stale decisions used.
- Dependency-driven fail-closed denials.
- Degraded mode start/end.
- Selected fallback methods.
- Session store outages.
- Introspection/JWKS failures.
- MFA delivery/verification failures.
- PDP `indeterminate` outcomes.
- Revoke propagation delay.
- Requests accepted using cached evidence.
- Requests denied due to stale/unknown evidence.
- Retry counts and queue lag.

Measure not only dependency availability, but also the security decisions made while dependencies are down.

### 18.1. Meaningful Alerts

Example alerts:
- Security-critical check bypassed or fallback permitted outside policy.
- Cache exceeds maximum stale age.
- Revoked sessions still accepted.
- Circuit breaker open too long.
- Degraded mode exceeds deadline.
- Spike in unknown signing keys.
- MFA timeouts spike after deployment.
- PDP `indeterminate` rate spikes.
- Audit outbox/queue lag exceeds SLA.
- Retry storm or connection pool saturation.

Alerts need owners, severities, runbooks, and concrete actions.

## 19. Example: Session Store Outage in a Financial Application

A financial application stores server-side sessions in Redis. The Redis cluster loses connectivity in one region.

Design:
1. The gateway enforces a short timeout on session lookups.
2. The session service distinguishes `store unavailable` from `session not found`.
3. Verified sessions may use a local cache within a very short maximum stale window for selected low-risk reads, if permitted by policy.
4. Fund transfers, recovery changes, adding MFA, and privilege administration require current session/revocation verification; when unverifiable, temporarily deny.
5. Circuit breakers prevent requests from piling onto the failing Redis cluster.
6. Never mint new sessions from unverified cookies.
7. Metrics record store failures, cache age, denied requests, and degraded mode.
8. Alerts notify the owner; runbooks shift traffic or fail over.
9. Upon recovery, synthetic checks create, validate, revoke, and confirm session rejection.
10. Reconcile session state across primary/replica and verify no revoked sessions were resurrected.

~~~mermaid
flowchart TD
    A[Request with session cookie] --> B[Session store lookup]
    B --> C{Store available?}
    C -- Yes --> D[Validate current session state]
    C -- No --> E[Check approved cache]
    E --> F{Cache fresh and action allowed?}
    F -- Yes --> G[Limited degraded read path]
    F -- No --> H[Fail-closed response]
    D --> I{Session active and authorized?}
    I -- Yes --> J[Execute allowed action]
    I -- No --> H
    G --> K[Record degraded event and alert]
    H --> K
    J --> L[Audit result]
~~~

Not every read request can use a cache. Financial data or sensitive personal data may require tighter revocation freshness. Policies must classify specific endpoints.

## 20. Testing Fail-Open and Fail-Closed

| Test Case | Expected Result |
| --- | --- |
| Session store timeout | Unverified sessions are not accepted |
| Session store returns not found | Reject session; do not confuse with outage |
| Session store returns revoked | Reject immediately per policy |
| Session cache fresh during degraded mode | Only allowlisted actions continue |
| Session cache exceeds maximum age | Fail-closed |
| JWKS endpoint fails, cached keys trusted | Verify per cache policy and freshness |
| JWT with unknown `kid` when JWKS fails | Reject |
| Invalid JWT signature | Reject; do not fail-open |
| Introspection timeout | Use only fresh cache per policy; deny if expired |
| MFA provider timeout | Do not treat challenge as succeeded |
| Alternative registered MFA factor | Use only if policy permits |
| IdP outage with existing RP session | Enforce local expiry/revocation policy |
| IdP outage with new login | Do not skip federation verification |
| PDP timeout | Do not permit by default |
| Cached permit with old policy version | Invalidate/deny per policy |
| PIP returns unknown attribute | Do not turn `unknown` into `allow` |
| Risk engine outage | Degraded behavior per action; never treat `missing` as `low risk` |
| HSM/signing service failure | Never issue tokens with fake keys or skip signatures |
| Audit backend failure | Outbox/durable audit or deny action per policy |
| Metrics backend failure | Authentication retains all controls |
| Email provider fails during recovery | Do not finalize changes requiring email verification |
| Circuit breaker open | Do not skip security checks |
| Retry storm | Backoff, jitter, bounded attempts, and bulkheads operate |
| Logout revoke timeout | Do not report server revocation complete |
| Multi-region revoke outage | Measure propagation; sensitive actions blocked if stale |
| Dependency recovery | Half-open/recovery and synthetic checks succeed |
| Degraded mode past deadline | Alert/escalation and auto-exit per policy |
| Fail-open config regression | Tests catch permits when security dependencies are unknown |

### 20.1. Fault Injection

In test/staging environments, proactively:
- Disconnect the session store.
- Slow down the IdP or MFA provider.
- Return JWKS with new uncached keys.
- Cause PDP timeouts or `indeterminate` responses.
- Drop invalidation events.
- Introduce clock skew.
- Fill up queues/audit outboxes.
- Make the metrics collector unavailable.
- Send duplicate/reordered revoke events.

Verify responses, side effects, audits, metrics, and recovery. Never run fault injection directly in production without change control and approved scope.

## 21. Review Checklist

| Question | Sign of Good Design |
| --- | --- |
| Are security-critical dependencies listed? | Dependency graph and owners exist |
| Are invalid credentials distinct from unavailable dependencies? | Separate reason codes and responses |
| Does every action have a failure policy? | Classified by impact/risk |
| Is `unknown` ever treated as `allow`? | No; default-deny for mandatory conditions |
| Do caches have freshness bounds? | TTL, version, invalidation, and maximum stale |
| Are session store outages handled? | Unverified cookies are rejected |
| Does JWKS outage have a policy? | Only fresh trusted cached keys are used |
| Is MFA timeout treated as success? | No |
| Do PDP/PIP outages have fallbacks? | Bound/versioned cached decisions or deny |
| Is missing risk distinct from low risk? | `missing`/`stale`/`low` are separated |
| Do circuit breakers preserve security checks? | Outages never turn into permits |
| Are retries bounded? | Timeouts, backoff, jitter, and deadlines |
| Is degraded mode bounded? | Explicit endpoints, duration, owner, and audit |
| Are audits durable? | Outbox/durable records for required actions |
| Is logout/revoke effectiveness measured? | Propagation and synthetic validation |
| Is break-glass controlled? | MFA, approval, alerting, audit, and rotation |
| Does monitoring track fallbacks? | Cache age, degraded mode, and stale acceptance |
| Has recovery been tested? | Failover, cache refresh, and revoke consistency |
| Is fault injection performed? | Session, IdP, MFA, PDP, HSM, queue, and metrics |

### Self-Check Scenarios

**Scenario 1:** The session store is unresponsive. Should the gateway accept cookies because users logged in earlier?

**Answer:** Not by default. Previously verified session caches may be used only if within the maximum stale window and the action is permitted by the degraded policy. If unverifiable, temporarily deny.

**Scenario 2:** The JWKS endpoint fails, but the verifier holds cached public keys from a trusted issuer. Must all JWTs always be rejected?

**Answer:** Not necessarily. Verification may proceed using fresh cached keys per policy. Tokens with an unknown `kid` or caches past maximum age must be rejected.

**Scenario 3:** The MFA provider times out. Can we assume the user approved to preserve UX?

**Answer:** No. A timeout is not proof. Use bounded retries or an alternative registered, policy-approved factor.

**Scenario 4:** The risk engine is unavailable. Can all actions be permitted because no risk was detected?

**Answer:** No. A missing risk signal is not low risk. Apply action-based degraded policy; restrict sensitive actions or require step-up.

**Scenario 5:** The PDP fails, yet the JWT contains a `write` scope. Can the API authorize on its own?

**Answer:** Only if policy defines that scope as sufficient for that exact action/resource and the backend can independently evaluate all remaining conditions. If the PDP is a mandatory dependency for the decision, deny or use a valid cached decision.

**Scenario 6:** The metrics backend fails. Should logins be denied to guarantee telemetry?

**Answer:** Not necessarily. Metrics are usually not a security decision dependency. Metrics may be buffered/dropped per policy while authentication retains core controls. Mandatory audits must be handled separately.

**Scenario 7:** The revoke API returns success, yet one region still accepts the old session. Can global logout be reported as complete?

**Answer:** No. Measure propagation across all verifiers and report only the completed scope. Sensitive actions must apply policy when revocation state is inconsistent.

**Scenario 8:** A break-glass account is used during an IdP outage. Should a static password be placed in the runbook for the whole team?

**Answer:** No. Credentials must be individually controlled with MFA, narrow access scope, approval, alerting, auditing, and post-use rotation.

## 22. Takeaways

**Fail-closed denies requests when mandatory security conditions cannot be verified; fail-open lets requests proceed even when evidence is not fully verified.** Fail-open can create bypasses; fail-closed can reduce availability. Decisions must be grounded in dependency type, action, data, impact, and availability of trustworthy caches.

Never treat timeouts as valid credentials, missing risk as low risk, PDP `indeterminate` as `permit`, or MFA timeouts as approval. Caches must enforce TTLs, versions, invalidation, and maximum stale windows. Circuit breakers, timeouts, backoff, jitter, and bulkheads protect availability but must never skip security checks. Degraded modes require endpoint allowlists, time limits, owners, auditing, and monitoring. Test fault injection, session revocation, JWKS rotation, IdP/MFA/PDP outages, and recovery to prove the system preserves both reasonable availability and trust boundaries.
