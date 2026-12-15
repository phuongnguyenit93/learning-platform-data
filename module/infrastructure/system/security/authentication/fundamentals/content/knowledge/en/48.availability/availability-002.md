# Identity Provider Outage

An **identity provider outage** is a condition in which an Identity Provider (IdP) or an essential component in the authentication chain fails to serve its expected function, within required latency bounds, or at the required level of trust. An incident can prevent new users from signing in, block applications from refreshing tokens, prevent resource servers from looking up opaque tokens, or stop systems from fetching the public keys needed to verify JWTs.

In the **SECURITY_AUTHENTICATION_FUNDAMENTALS** module, learners study identity authentication principles from credentials, passwords, MFA, passkeys, and certificates to tokens, sessions, identity linking, and account recovery. The IdP is a critical authority in these flows: it verifies credentials, enforces authentication policies, issues assertions/tokens, and maintains certain federation state. When an IdP suffers an outage, the system must preserve availability within limits permitted by security policy while avoiding accepting unverified identities or tokens.

Key point: **an IdP outage does not mean every request must stop, nor does it mean every request should be allowed through.** Impact depends on credential type, how resource servers verify tokens, existing session state, key/metadata freshness, and resource sensitivity. A sound design defines upfront which parts can continue using already-verified evidence, which parts must wait for the IdP, and which parts must fail closed.

## 1. Identity Providers and Their Role in the System

An Identity Provider is a system that verifies principals and provides authentication information to relying parties (RPs), applications, or resource servers according to an agreed protocol and trust configuration.

An IdP may:
- Verify passwords, passkeys, MFA, certificates, or other authenticators.
- Manage accounts, authenticators, recovery, and user status.
- Issue ID Tokens, access tokens, SAML assertions, or authorization codes.
- Serve discovery documents and signing keys.
- Provide token introspection, userinfo, or federation metadata.
- Maintain IdP sessions to support Single Sign-On (SSO).
- Enforce policies on authentication freshness, assurance, and risk.

A system may depend on an external IdP, an internal IdP, or multiple IdPs. Some applications manage their own sessions after verifying an assertion; some resource servers call introspection per request; others use self-contained JWTs and verify signatures locally.

### 1.1. Distinguishing Components

| Component | Role | Impact When Component Fails |
| --- | --- | --- |
| **Authorization endpoint** | Initiates authentication/authorization at the IdP. | New users or users needing re-login cannot start the flow. |
| **Token endpoint** | Exchanges authorization codes or refresh tokens for tokens. | Login callbacks or refreshes may fail to complete. |
| **JWKS endpoint** | Provides public keys for verifiers to check JWT signatures. | Verifiers lack new keys or cannot pick up key rotations. |
| **Introspection endpoint** | Returns the status of opaque/reference tokens. | Resource servers cannot verify tokens using the online model. |
| **Discovery/metadata endpoint** | Provides issuer, endpoints, and protocol metadata. | New clients or restarted components may fail to configure. |
| **UserInfo endpoint** | Provides user claims for an access token. | Applications may lack profile data needed for features. |
| **MFA/push service** | Delivers or verifies additional factors. | Authentication flows requiring MFA may be disrupted. |
| **Federation broker** | Connects to upstream IdPs or partners. | Only flows federated via that upstream are affected or slowed. |

Do not rely on a single health check to conclude whether the entire IdP is healthy or broken. The authorization endpoint can work while the token endpoint fails; JWKS may be reachable even while the MFA provider is out.

### 1.2. The IdP Is a Trust Authority, Not Just a Web Login Page

An unreachable login page is an obvious symptom, but trust dependencies also live in issuer identity, signing keys, metadata, token status, and federation relationships. When an outage occurs, the system must know what evidence was already verified beforehand and what evidence requires an online authority.

## 2. Classifying Outages

Classifying an incident by component and failure mode helps choose the right response.

### 2.1. Authentication Outage

The authorization endpoint, credential verification, or MFA service cannot serve requests. Users without a valid session generally cannot complete login. Users with existing sessions may continue access if local sessions remain valid and policy permits.

### 2.2. Token Issuance/Refresh Outage

The token endpoint cannot exchange authorization codes or refresh tokens. Login flows may stall at the callback; mobile apps or backends may fail to obtain new access tokens. Existing access tokens may remain valid until expiry depending on token type and resource server checks.

### 2.3. JWKS/Key Distribution Outage

Verifiers cannot fetch new signing keys or metadata. If keys are already known and validly cached, verifiers may continue verifying tokens signed by those keys within cache/trust policy limits. If a token carries an unknown `kid`, the verifier must not guess or accept the signature without a trusted public key.

### 2.4. Introspection Outage

Resource servers using opaque tokens or requiring online status cannot call introspection. Without a policy-valid cache, the server does not know whether a token is active or revoked. Never treat an introspection timeout as an `active` result.

### 2.5. Federation/Upstream Outage

An upstream IdP, social login provider, or enterprise federation partner is unresponsive. Accounts using that upstream are affected; local accounts or other flows may continue working. Never automatically switch to a different issuer solely because email addresses match.

### 2.6. Network and Infrastructure Outage

DNS, routing, TLS certificates, clock synchronization, proxies, load balancers, databases, or secret managers can make an IdP appear down. Determine whether the fault lies in the IdP itself or on the connectivity path from clients/services to the IdP.

### 2.7. Security Incidents Disguised as Availability Incidents

Certain situations must be treated as security incidents:
- A signing key is revoked or suspected of compromise.
- Discovery/JWKS responses change abnormally.
- DNS/TLS interception occurs.
- Token validation fails following an uncontrolled key rotation.
- Credential stuffing or request floods overload the IdP.
- Attackers attempt to exploit fallbacks during an outage.

Never lower verification standards merely to turn availability dashboards green again.

## 3. Determining Impact Scope

Upon detecting an IdP outage, first establish who and what components are affected.

### 3.1. Principal Groups

- New users without a session.
- Users with an existing browser/application session.
- Users requiring re-authentication or step-up.
- Mobile apps needing refresh tokens.
- Backend workloads using client credentials.
- Resource servers using local JWT validation.
- Resource servers using opaque token introspection.
- Federated services depending on an upstream IdP.
- Administrators needing break-glass access.

Each group carries different dependencies and risk levels. Do not apply a single failover decision across all of them.

### 3.2. Impact Layers

| Layer | Question to Answer |
| --- | --- |
| **User sign-in** | Can new users authenticate? |
| **Existing session** | Are already-verified sessions still valid? |
| **Token renewal** | Can tokens be refreshed or authorization codes exchanged? |
| **Token validation** | Do verifiers have the required keys/status? |
| **Authorization** | Are current claims and permission data sufficient? |
| **Recovery/admin** | Can accounts be recovered or emergency operations performed? |
| **Audit/monitoring** | Can actions during the outage be logged and investigated? |

### 3.3. Impact Matrix by Token/Session Type

| Mechanism | Depends on IdP per Request? | Ability to Continue During Outage |
| --- | --- | --- |
| **JWT access token with cached key** | Possibly not, if verifier checks locally and policy accepts key/cache state. | May continue within expiry, key trust, and revocation policy limits. |
| **Opaque token with online introspection** | Yes, unless a valid status cache exists. | Continues only if cache policy permits and freshness is sufficient. |
| **Server-side browser session** | Typically does not need the IdP per request after RP verification. | May continue until idle/absolute timeout or revocation policy. |
| **Mobile access token** | Depends on JWT/opaque and API validation. | Current token may work if still valid and API can verify it. |
| **Refresh token** | Usually requires the token endpoint. | Cannot refresh while the endpoint is down. |
| **New SAML/OIDC login** | Requires IdP or upstream. | Cannot complete if the authority is unresponsive. |
| **Workload certificate/mTLS** | Does not necessarily need the IdP per request. | May continue if certificates, trust chain, and revocation policy remain valid. |

This table describes common dependencies. Actual decisions must follow the system's protocol, token profile, key management, and policies.

## 4. Fail-Closed and Degraded Mode Principles

Fail closed means denying when the system cannot verify a mandatory security condition. Degraded mode is an intentionally restricted operating mode while a dependency is unavailable.

The two concepts are not opposites. A system can continue serving low-sensitivity resources via already-verified sessions while failing closed on new logins, unverifiable tokens, or privileged operations.

### 4.1. When Must the System Fail Closed?

- Token signature cannot be verified or no trusted key is available.
- Token has the wrong issuer, audience, or type.
- Token is expired or not yet valid.
- Introspection is unresponsive and no policy-valid cache exists.
- Account status cannot be verified for an action requiring online checks.
- Session is known to be revoked or has a version mismatch.
- Mandatory MFA/step-up cannot be completed.
- Recovery or authenticator changes lack sufficient proofing.

Never convert a timeout, DNS failure, or HTTP 5xx into "authentication success."

### 4.2. When Can It Continue?

Execution may continue if the application holds previously verified evidence and policy explicitly defines:
- A local browser session remains active, has not hit idle/absolute expiry, and has no revoke signal.
- A JWT access token is verified with a cached key and satisfies issuer, audience, algorithm, type, expiry, and scope checks.
- A workload certificate remains valid and trust/revocation policy permits.
- Read-only or low-sensitivity resources are allowed to use cached data with bounded freshness.
- Offline functionality was designed upfront with explicit bounds.

Continuing to use an already-verified session/token is not the same as asserting a new identity. Never mint new sessions or elevate privileges solely from stale state when policy requires fresh authentication.

### 4.3. Degraded Mode Must Be Designed Upfront

Do not leave each service to improvise when the IdP times out. A central policy or reviewed configuration must define:
- Which resources may continue.
- Which credential types are accepted.
- Maximum cache freshness.
- Which actions are disabled.
- Maximum degraded mode duration.
- Who has authority to enable/disable it.
- Exit criteria and post-outage reconciliation.

## 5. JWT Validation When the JWKS Endpoint Is Unavailable

JWT access tokens can be verified locally if the resource server has a valid public key. This is an availability advantage, but only within trust and cache policy limits.

### 5.1. Cached Signing Keys

Verifiers may cache JWKS from a configured issuer. During an outage:
- Use cached keys if they remain in the trust configuration and policy permits.
- Verify signatures against an algorithm allowlist.
- Match issuer and audience strictly.
- Check `exp`, `nbf`, token type, and required claims.
- Never trust keys supplied inside the token itself.
- Never ignore an unknown `kid`.

Key caches must track fetch time, issuer, key ID, algorithm, and freshness. Never cache JWKS indefinitely.

### 5.2. Unknown `kid`

If a token presents a `kid` absent from the JWKS cache:
1. Perform a single bounded JWKS refresh if the endpoint is reachable.
2. Apply timeouts and backoff; avoid creating a request storm.
3. If the endpoint remains down or the key does not appear, reject the token.
4. Record a reason code and alert appropriately.
5. Never fall back to a similar-looking key, an unrelated old key, or a client-supplied key.

An unknown `kid` may represent a legitimate key rotation or a forged token. When a trusted key cannot be obtained, the verifier has no basis to accept the signature.

### 5.3. Key Rotation and Emergency Revocation

Key caching improves availability but creates an acceptance window for old keys. If a signing key is compromised, continuing to use cached keys may accept attacker-signed tokens.

Define:
- Cache max-age and refresh schedules.
- Handling for JWKS outages.
- An independent emergency key denylist/revocation channel.
- Propagation across all verifiers.
- Cache purge procedures.
- Token lifetimes during key rotation windows.
- How to distinguish a routine outage from a key compromise.

If key compromise is suspected, prioritize security incident response and revoke the key under emergency policy. Never extend cache lifetimes just to preserve availability.

## 6. Opaque Tokens and Introspection Outages

Opaque tokens usually do not carry enough information for resource servers to verify them independently. Servers call the introspection endpoint to check whether the token is active and retrieve needed metadata.

### 6.1. Timeout Does Not Mean Active

If introspection times out:
- Do not treat an error response as `active=true`.
- Do not infer subject or scope from the token string.
- Do not skip audience/resource binding.
- Do not retry infinitely on the request path.
- Do not switch to an unconfigured issuer.

### 6.2. Introspection Cache

Introspection results may be cached to reduce dependency and survive brief outages. The cache requires:
- Keys derived from a secure token fingerprint; never store raw tokens in cache key logs.
- Short TTLs aligned with token expiry.
- No caching of positive/negative results beyond policy.
- Invalidation mechanisms when revocation events arrive.
- Bounded `stale-if-error`.
- Distinction between cache hit, miss, expired, and stale.

A stale positive cache can allow a revoked token to continue working. Therefore, bound the stale window by resource sensitivity; privileged actions or high-impact transactions may require online validation and fail closed.

### 6.3. Cache and Revocation Consistency

If revocation events are delayed or lost, cached `active` entries may become stale. Monitor event lag, invalidation success, and maximum stale age. For sensitive resources, use online checks or version/epoch checks with appropriate consistency.

## 7. Existing Sessions and Signed-In Users

IdP outages impact new logins most visibly. Users with an existing RP/application session may continue for a period if the RP verifies and manages sessions itself.

### 7.1. Relying Party Browser Sessions

The RP can:
- Verify session cookies server-side.
- Enforce idle timeouts and absolute timeouts.
- Check cached or synchronized account/session versions.
- Enforce authorization according to current policy.
- Serve requests without an IdP round-trip.

Do not extend absolute lifetimes indefinitely during an outage. If a session expires, requests requiring new authentication may fail; the UI should explain that sign-in services are temporarily disrupted.

### 7.2. Re-Authentication and Step-Up

If an action requires fresh authentication or new MFA, an old session does not satisfy that requirement. You may:
- Allow users to continue low-sensitivity operations.
- Temporarily disable operations requiring step-up.
- Hold the transaction in a pending state briefly.
- Allow safe cancellation and post-outage retry.
- Use a local authenticator or alternate authority only if approved by policy.

Do not assume user presence or local biometrics automatically replace an IdP-required step-up unless protocol/policy provides equivalent proof.

### 7.3. Logout During an Outage

Local logout should still revoke the RP session on the server and clear cookies. If global logout to the IdP cannot complete, record which parts succeeded and which remain pending. Never claim full SSO sign-out when only the local session was revoked.

## 8. Refresh Tokens and Mobile Applications

Mobile apps often hold refresh tokens to obtain new access tokens. When the IdP token endpoint is down:
- Valid unexpired access tokens may continue being used if API validation works.
- Refresh requests require timeouts and retries with backoff.
- Do not delete the refresh token over a single transient network error.
- Do not issue multiple concurrent refresh requests.
- Do not retry tokens known to be revoked or flagged for reuse.
- Once tokens expire, transition the app into an appropriate signed-out/degraded state and explain how to retry.

Clients should distinguish network timeouts, server 5xx, `invalid_grant`, `invalid_client`, and policy denials. Only some errors are transient. A refresh coordinator should serialize requests and prevent stale responses from overwriting newer auth state.

### 8.1. Backoff and Retries

Retries require:
- Finite timeouts.
- Exponential backoff with jitter.
- Client/service retry budgets.
- Respecting `Retry-After` where appropriate.
- Circuit breakers when dependencies are failing.
- Concurrency limits.
- No retrying credential or protocol errors that time cannot fix.

Simultaneous client retries can prolong an outage. Use jitter and server-side rate limiting to mitigate thundering herds.

### 8.2. Expired Tokens

Never extend `exp` on the client or modify JWTs. If an access token has expired and cannot be refreshed, the resource server must reject it. Apps may retain authorized cached offline data, but must not send protected requests with expired tokens.

## 9. Federation and Multiple IdPs

An organization may operate multiple upstream IdPs, tenants, or brokers. Redundancy helps only when identity mapping and trust relationships are explicitly designed.

### 9.1. Failing Over to Another IdP

Before failing over, verify:
- Which issuers are trusted for that client/resource.
- Whether subject mappings are stable and unique.
- Whether the backup IdP's MFA/assurance is equivalent.
- Whether redirect URIs and client registrations are configured.
- Whether claims, groups, and tenant mappings match.
- Whether user consent and account linking must be re-established.
- How logout/revocation across IdPs is handled.

Never automatically accept a new issuer based on matching email addresses or display names. Doing so can cause incorrect account linking or account takeover.

### 9.2. Home Realm Discovery

If users select a tenant or domain to choose an IdP, one tenant's outage should not impact others. Routing requires an issuer allowlist and trusted configuration. Never use user-supplied URLs as issuer endpoints.

### 9.3. Upstream Outage

A broker can remain operational even if one upstream IdP fails. It may continue serving verified sessions, but cannot authenticate new users through that upstream unless a registered fallback method exists.

## 10. Workload Identity and Service-to-Service Authentication

IdP outages also affect service accounts, OAuth client credentials, workload identity federation, and certificate enrollment.

### 10.1. Client Credentials

If a service fetches access tokens from the token endpoint, an outage can block issuing new tokens. Current tokens may continue until expiry if resource servers can verify them. Services must not embed client secrets in fallback code or switch to a user account.

### 10.2. Certificates and mTLS

Workloads using certificates can continue TLS authentication if:
- Certificates have not expired.
- Private keys remain protected.
- Trust chains remain trusted by verifiers.
- Revocation policies can be satisfied.
- Certificate identities still map properly in authorization.

Certificate renewal may be impacted if CA/IdP enrollment endpoints fail. Maintain sufficiently long renewal windows and controlled emergency issuance procedures. Never accept arbitrary certificates to avoid downtime.

### 10.3. Workload Token Caches

Service-to-service token caches require:
- Correct audience/resource.
- Expiry margin to avoid mid-request expiration.
- Concurrency-safe refresh.
- Bounded stale behavior.
- No token logging.
- Revocation and rotation upon credential compromise.

Never share tokens across workloads in different trust boundaries just to reduce IdP calls.

## 11. Resilience Patterns for IdP Dependencies

Resilience patterns curb cascading failures without changing security semantics.

### 11.1. Timeouts

Set timeouts per endpoint and latency budget. Overly long timeouts hold connections/threads; overly short ones cause false failures on slow networks. Account for DNS, TLS handshake, connect, response, and retry budgets.

### 11.2. Circuit Breakers

Circuit breakers halt calls to a failing dependency once failures cross a threshold, giving the system time to recover. When open:
- Return an explicit dependency error.
- Use caches strictly within defined stale policies.
- Never convert errors into authentication success.
- Allow bounded half-open probes.
- Track state transitions and open duration.

### 11.3. Bulkheads and Concurrency Limits

Isolate pools/queues for IdP calls from other internal requests. Bound concurrent introspection/refresh/discovery requests so an IdP outage does not exhaust threads, connections, or memory across the entire application.

### 11.4. Retries with Backoff

Retry only transient errors and idempotent operations or those with clear transaction semantics. Authorization code exchanges and refresh token rotation require care because blind retries can hit already-consumed one-time codes/tokens. Use idempotency or protocol-aware client libraries if the server supports it.

### 11.5. Metadata and Key Caching

Cache discovery/JWKS to reduce runtime request-path dependencies. Caches must include:
- Issuer allowlist.
- Fetch timestamp and max-age.
- Refresh schedule.
- `stale-if-error` policy.
- Unknown `kid` behavior.
- Emergency invalidation.
- Observability into cache age and refresh results.

Do not cache all IdP responses identically. Metadata, public keys, token introspection, and user profiles have different freshness/risk requirements.

## 12. Multi-Region and High Availability

An IdP may span multiple regions or replicas. Applications must understand consistency, routing, and failover semantics.

### 12.1. Active-Active vs. Active-Passive

Active-active can distribute requests across regions, but sessions, key rotation, account state, and revocations require synchronization. Active-passive may be simpler, but failover times and RTO must be measured.

Do not rely solely on DNS failover. Client connection pools, TLS sessions, DNS caches, and token issuer configurations may retain old endpoints.

### 12.2. Session and Revocation Consistency

Questions to answer:
- How long does a logout/revoke in region A take to reach region B?
- Can token refreshes run concurrently in two regions?
- How are session versions/account epochs updated?
- Does cache invalidation have guaranteed delivery?
- During a network partition, which region may issue tokens?
- Is there a risk of two regions issuing different sessions for the same transaction?

If consistency cannot be guaranteed, restrict functionality during partitions rather than letting both sides issue broad credentials independently.

### 12.3. RTO and RPO

Recovery Time Objective (RTO) is the target time to restore service. Recovery Point Objective (RPO) is the acceptable amount of data/state loss. For an IdP, RPO must specifically account for account disables, authenticator revocations, signing key status, and revocation state. Restoring old backups must never resurrect revoked accounts or credentials.

## 13. Break-Glass Access

Break-glass is controlled emergency access when the primary authentication authority or control plane fails. It carries high risk and must be designed and rehearsed in advance.

### 13.1. Principles

- Used strictly for defined operational or incident-response purposes.
- Isolated from personal accounts and the outaged IdP.
- Minimal number of accounts.
- Protected by strong credentials, stored and controlled independently.
- Restricted by network, host, resource, and time.
- Requires approval or dual control where circumstances permit.
- Every use generates audit evidence.
- Revoked/rotated immediately after the incident ends.
- Actions and accessed data are reviewed.

### 13.2. Do Not Create Long-Lived Backdoors

Never use a shared password for the whole team, hardcode master secrets, disable MFA system-wide, or open public admin endpoints. Break-glass is not an everyday alternative login mechanism for regular users.

### 13.3. Sample Procedure

1. The incident commander confirms the IdP outage and impact scope.
2. Authorized personnel activate break-glass per runbook.
3. Two individuals verify/approve if policy requires.
4. Credentials are checked out from an independently controlled vault or hardware authenticator.
5. Access is granted strictly for the necessary resources and duration.
6. Record actor, approver, reason, start/end times, and action reference.
7. Once the IdP recovers, terminate break-glass access, rotate credentials, and review audits.

## 14. Degraded Service and Business Continuity

An application can provide limited functionality during an outage if resources and risks have been classified.

### 14.1. Resource Classification

| Resource/Action Type | Example | Reference Handling |
| --- | --- | --- |
| **Public** | Public docs, status page. | May be served without authentication. |
| **Low-risk read-only** | Cached content without sensitive data. | May serve within freshness limits and verified authorization. |
| **User private data** | Profiles, personal documents. | Continue only if verified session/token remains valid and permissions are fresh enough. |
| **Sensitive actions** | Changing email, recovery methods, creating API keys. | Usually requires IdP/step-up; suspend if unverifiable. |
| **Privileged/admin** | Assigning roles, managing users, changing policies. | Fail closed or separate controlled break-glass. |
| **Financial/high-impact** | Fund transfers, transaction approvals. | Requires authorization/freshness and transaction confirmation; do not lower standards. |

### 14.2. Read-Only Mode

Read-only mode may allow viewing cached data if:
- The user/session was previously verified.
- Cache entries are bound to the right principal/tenant.
- Data is not older than policy permits.
- No revoke/disable signal is known.
- No writes or privilege changes are executed.
- Bounded by time and audited.

If cache ownership by the right principal cannot be proven, do not display private data.

### 14.3. Pending Operations

An operation requiring the IdP may be held in a pending state rather than failing outright. Upon recovery:
- Revalidate user/session.
- Check that the transaction remains valid.
- Confirm payload integrity.
- Prevent replay and double-submit.
- Require fresh approval/freshness if needed.
- Cancel transactions whose TTL has expired.

Never automatically execute a sensitive transaction simply because a user clicked submit before the outage.

## 15. Monitoring and SLIs/SLOs for IdP Dependencies

Measure both IdP availability and the application's ability to consume that dependency.

### 15.1. Metrics to Track

- Per-endpoint availability and latency.
- DNS resolution, TLS handshake, and connection errors.
- Token issuance/refresh successes and failures.
- Introspection latency, timeouts, and cache hit/stale rates.
- JWKS fetch success, cache age, unknown `kid` counts, and refresh failures.
- Discovery/metadata refresh status.
- Authentication/MFA challenge outcomes.
- Session creation/rejection and refresh retries.
- Circuit breaker state, concurrency, and queue depth.
- Revocation propagation and account status freshness.

Never put passwords, tokens, session IDs, emails, or user IDs in metric labels. Use bounded-cardinality reason codes and client classes.

### 15.2. SLIs and SLOs

Example SLIs:
- Ratio of valid authorization/token endpoint requests completed successfully.
- Ratio of resource requests verified within the latency budget.
- Ratio of introspection calls completed within threshold.
- Ratio of revoke events enforced within target time.
- Ratio of login flows completed, separating user input errors from dependency errors.

SLOs must distinguish IdP service SLOs from application end-to-end SLOs. A healthy IdP combined with broken DNS/proxies in one region still causes an application outage.

### 15.3. Synthetic Monitoring

Use test accounts and safe transactions to check:
- Discovery and authorization endpoints.
- End-to-end authorization code + PKCE.
- Token endpoint and refresh.
- JWKS fetch and local signature validation.
- Introspection.
- Upstream federation.
- MFA challenges.
- Logout/revocation.

Synthetic tests must not use high-privilege production accounts or expose real secrets in logs. Limit frequency so they do not generate significant load.

## 16. Incident Response for IdP Outages

A runbook should help operators diagnose, contain impact, and recover in a controlled manner.

### 16.1. Verification and Triage

1. Confirm alerts across multiple sources: synthetic probes, service telemetry, and IdP status.
2. Check DNS, TLS, network, proxies, and clocks.
3. Identify affected endpoints and tenants/upstreams.
4. Separate 4xx policy/credential errors from 5xx, timeouts, and connection failures.
5. Determine whether this is a security incident such as key compromise.
6. Record the start timestamp and recent deployments/config changes.

### 16.2. Containment and Degraded Mode

1. Engage the incident owner and communication channel.
2. Apply pre-approved degraded policies.
3. Maintain strict validation for signatures, issuer, audience, expiry, and authorization.
4. Temporarily disable logins/step-up/privileged actions if unverifiable.
5. Use caches only within allowed freshness windows.
6. Bound retries and concurrency to prevent overload.
7. Activate break-glass strictly under defined conditions.
8. Audit policy changes and emergency privileges.

### 16.3. Recovery

1. Confirm IdP endpoints and dependencies have stabilized.
2. Refresh discovery/JWKS per allowlist and verify key rotations.
3. Drain refresh backlogs with rate limiting and jitter.
4. Revalidate session/token state and delayed revocation events.
5. Cancel expired or invalid pending transactions.
6. Disable degraded mode layer by layer across resource classes.
7. Revoke break-glass access and rotate credentials.
8. Monitor error rates, latency, and synthetic flows post-recovery.

### 16.4. Post-Incident Review

- Root cause and timeline of each phase.
- Affected endpoints, tenants, regions, and user groups.
- Counts of failed login/refresh/session operations.
- Whether any requests were accepted during stale windows.
- Whether revocations/key rotations propagated properly.
- Whether fallbacks were misused or exceeded limits.
- Effectiveness of runbooks, alerts, and communications.
- Action items with owners and deadlines.

## 17. Threat Model for Identity Provider Outages

| Threat | How It Happens | Impact | Control |
| --- | --- | --- | --- |
| **Fail-open authentication** | IdP timeout treated as login success. | Attackers gain access without proof. | Fail closed on mandatory checks; resource-scoped degraded mode. |
| **Stale positive introspection** | Cached `active` entry used after token revocation. | Revoked tokens retain access. | Short TTL, invalidation, and bounded `stale-if-error`. |
| **Unknown signing key** | Verifier accepts unknown `kid` or skips signature check. | Forged JWTs accepted. | Single bounded refresh; reject without trusted key. |
| **Compromised key in stale cache** | Continuing to trust a revoked key. | Attackers sign cache-valid tokens. | Emergency key revocation channel and cache purge. |
| **Refresh retry storm** | Clients retry simultaneously during token endpoint errors. | Both IdP and clients overload. | Backoff, jitter, retry budgets, circuit breakers. |
| **Unsafe IdP failover** | Switching issuers based only on matching email. | Wrongful account linking or takeover. | Issuer allowlist, subject mapping, and assurance equivalence. |
| **Session lifetime extension** | Extending sessions indefinitely during outages. | Stale sessions outlive policy. | Enforce absolute timeouts regardless. |
| **Revocation propagation gap** | A region misses revoke events. | Revoked sessions remain usable. | Reconciliation, version checks, synthetic negative tests. |
| **Break-glass abuse** | Emergency accounts become permanent backdoors. | Hard-to-detect privilege misuse. | Dual control, scope/time limits, audit, post-incident rotation. |
| **Stale authorization data** | Old role/group claims remain in use. | Users retain revoked privileges. | Authorization freshness, version/epoch checks, restrict sensitive actions. |
| **Monitoring blind spot** | Checking only the login page, missing token/JWKS/introspection. | Late outage detection or misjudged scope. | Per-dependency and per-endpoint synthetic probes. |
| **Recovery transaction replay** | Pending actions execute after outage ends even though expired. | Invalid account modifications. | TTL, one-time transactions, revalidation on resume. |

## 18. Practical Scenario: IdP Outage During Peak Hours

**Context:** An enterprise uses OIDC for web and mobile apps. The authorization endpoint responds slowly; the token endpoint times out; the JWKS endpoint is up, though caches in some regions are old; resource APIs verify JWTs locally. Another group of APIs uses opaque tokens and introspection. Signed-in users experience refresh failures.

**Analysis:**

1. New logins and refresh tokens may fail because the token endpoint is timing out.
2. JWTs with validly cached keys can continue being verified locally.
3. Verifiers with stale JWKS caches must not accept a new `kid` without fetching the trusted public key.
4. Opaque-token APIs cannot treat introspection timeouts as `active`.
5. Browser RP sessions can continue until idle/absolute timeout if no revoke signal exists and policy allows.
6. Step-up and privileged actions requiring a fresh IdP check must be paused or use pre-approved fallback mechanisms.
7. Simultaneous retries can keep the token endpoint overloaded longer.

**Response Plan:**

- Incident commander confirms the token endpoint outage and assesses JWKS/introspection separately.
- Enable reviewed degraded mode: allow already-verified sessions/JWTs to continue within bounds; halt new logins, refreshes, and step-up actions when unverifiable.
- Keep signature, issuer, audience, expiry, token type, and authorization checks intact.
- Opaque-token APIs use introspection caches within policy freshness; once expired, fail closed for resources requiring online verification.
- Clients use backoff/jitter, do not delete refresh tokens on timeouts alone, and avoid refresh storms.
- Monitor key cache age, revoke propagation, and rejected requests.
- Once the token endpoint recovers, drain refreshes gradually under rate limits; revalidate sessions, revocations, and pending transactions.
- Disable degraded mode per dependency after synthetic tests succeed.

**Question:** Should we enable a mode accepting tokens signed by any cached key? No. Accept only keys in the issuer's trust configuration permitted by policy; unknown `kid`s or suspected compromised keys must be rejected.

## 19. Checklist for Designing IdP Outage Resilience

- [ ] Inventory IdPs, issuers, upstreams, endpoints, and dependencies per client/resource.
- [ ] Distinguish authorization, token, JWKS, introspection, discovery, userinfo, and MFA outages.
- [ ] Classify principals: new users, existing sessions, mobile refresh, workloads, and admins.
- [ ] Document which sessions/tokens can be verified offline and their limits.
- [ ] Define fail-closed behavior for signatures, issuer, audience, expiry, MFA, and authorization.
- [ ] Design degraded modes by resource type, action, and assurance.
- [ ] Never convert timeouts or HTTP 5xx into authentication success.
- [ ] Cache JWKS/discovery with max-age, refresh, stale policies, and emergency invalidation.
- [ ] Reject unknown `kid`s when trusted keys cannot be fetched.
- [ ] Cache introspection with TTL, revocation invalidation, and bounded `stale-if-error`.
- [ ] Never extend idle/absolute lifetimes or token expiries beyond policy.
- [ ] Manage refresh retries with timeouts, backoff, jitter, circuit breakers, and concurrency limits.
- [ ] Ensure clients handle refresh rotation and response races safely.
- [ ] Fail over only to pre-registered issuers with subject mapping and equivalent assurance.
- [ ] Establish clear workload credential/certificate lifecycles and renewal windows.
- [ ] Define multi-region consistency for sessions, account status, keys, and revocation.
- [ ] Maintain independent break-glass accounts with narrow scope, approval, auditing, and rotation.
- [ ] Classify resources as public, read-only, private, sensitive, privileged, and financial.
- [ ] Implement synthetic tests for authorization, token, JWKS, introspection, MFA, federation, and revocation.
- [ ] Monitor endpoint availability, cache age, revoke propagation, retries, and circuit breakers.
- [ ] Maintain runbooks for confirmation, containment, degraded mode, recovery, and post-incident review.
- [ ] Use UTC, reason codes, and safe correlation references; never log tokens or session IDs.
- [ ] Rehearse outages, key compromises, upstream failures, and region partitions.

## 20. Self-Check Questions

**1. What is an Identity Provider outage?**  
An incident in which an IdP or authentication dependency such as authorization, token, JWKS, introspection, MFA, or federation fails to serve requests properly.

**2. Does an IdP outage invalidate all existing sessions?**  
No. RP sessions or JWTs may continue if already verified, unexpired, and permitted by policy; new logins and refreshes may still fail.

**3. When introspection times out, can the token be treated as active?**  
No. A timeout is not a verification result. Use only policy-valid caches; otherwise fail closed.

**4. What happens if JWKS is down but keys are cached?**  
Tokens using known keys may continue being verified within freshness and revocation policy limits. Unknown `kid`s must be rejected if a trusted key cannot be fetched.

**5. Should sessions be extended during an IdP outage?**  
Not automatically. Idle timeouts, absolute timeouts, and token expiries must still be enforced per policy.

**6. When should degraded mode be used?**  
When previously verified evidence exists and classified resources/actions are allowed to continue within a bounded window with explicit policy and ownership.

**7. Why not automatically fail over to an IdP with matching emails?**  
Email is not a unique identity mapping. Issuer trust, subject mapping, tenant, and assurance equivalence are required.

**8. How does break-glass differ from a backdoor?**  
Break-glass is emergency access with scope, expiry, approval, audit, and revoke/rotate procedures; a backdoor is permanent or uncontrolled access.

**9. Should an app immediately delete a refresh token upon timeout?**  
Not by default. Timeouts may be transient; distinguish network/5xx errors from `invalid_grant` or `revoked` and retry with backoff.

**10. What must be done after the IdP recovers?**  
Refresh metadata/keys per trust configuration, drain backlogs within limits, reconcile revocation/session state, cancel expired transactions, exit degraded mode, and review the incident.

**Takeaway:** Resilience to Identity Provider outages must be designed around already-verified evidence, token/session type, and resource sensitivity. Allowing valid sessions or JWTs to continue within limits can keep services running; unknown keys, introspection timeouts without valid caches, new authentications, and mandatory step-ups must follow fail-closed policies. Caches, failovers, degraded modes, and break-glass access all require bounds, monitoring, auditing, and drills before an incident occurs.
