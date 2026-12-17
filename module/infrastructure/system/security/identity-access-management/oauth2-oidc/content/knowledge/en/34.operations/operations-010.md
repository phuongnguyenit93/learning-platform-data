# Drilling Provider Outages and Configuration Cutovers

OAuth 2.0 and OpenID Connect (OIDC) depend on one or more identity services: OpenID Provider (OP), Authorization Server (AS), token endpoint, JWKS, introspection, UserInfo, revocation, and logout endpoints. During an outage, capabilities rarely fail identically at once. New logins may fail while APIs still verify previously issued JWTs; refresh tokens may fail while existing access tokens remain valid; opaque tokens may fail immediately if Resource Servers (RS) require live introspection.

Operating OAuth/OIDC therefore requires separate plans per failure mode, per endpoint, and per token type. Drills must prove the system continues operating within defined limits, preserves security checks, and recovers trusted configuration cleanly. Moving to a different provider or issuer requires handling identity mapping, client registrations, signing keys, audiences, sessions, consent, and token lifecycles.

This lesson covers general OAuth 2.0/OIDC operations across web, SPA, native apps, APIs, and workloads, independent of Java, Spring, or Spring Security.

## 1. Distinguishing Provider Outage from Provider Migration

Two distinct scenarios are often loosely called “switching providers,” yet they differ fundamentally:

- **Provider outage / regional failover:** one region or endpoint of the same issuer becomes temporarily unavailable. The system can fail over to a preconfigured backup region if it serves the same trust domain, identical issuer semantics, and compatible keys/configuration.
- **Provider migration:** transitioning from one issuer/identity provider to another. This changes the trust relationship and typically client registrations, key sets, subject identifiers, sessions, consent, and token issuance. Never treat this as transparent failover.

| Scenario | Can Switch Automatically? | Key Conditions |
| --- | --- | --- |
| One token endpoint instance fails while another region for the same issuer is healthy | Possibly, if backup endpoint is configured and provider guarantees compatible semantics | Identical issuer/trust domain, TLS, client config, `state`, and consistent grant state. |
| JWKS endpoint briefly fails while RS holds needed keys in cache | Can continue verifying current tokens per policy | Trusted keys, unexpired tokens, and all other validation checks remain enforced. |
| Opaque token introspection endpoint fails | May continue only within defined cache/policy limits | Never automatically treat tokens as `active` when status cannot be verified. |
| Switching from issuer A to issuer B | Should not switch issuers automatically as a retry | Requires planned migration, identity mapping, client registrations, and separate trust configuration. |
| Primary provider compromised | More than an outage | Requires incident response, controlled trust teardown, token/key assessment, and formal notifications. |

The issuer identifies the token-issuing authority. Never alter the configured issuer merely to keep requests “moving.” An RS must know exactly which issuers are trusted, which keys belong to each issuer, and which audience tokens target.

## 2. Mapping OAuth/OIDC Dependencies

Before running drills, inventory every dependent endpoint and capability. An application may invoke some endpoints directly and others indirectly through SDKs, gateways, or backends.

| Component | Role | Impact When Unavailable |
| --- | --- | --- |
| Discovery/metadata | Publishes issuer, endpoints, and capabilities | Newly starting clients cannot fetch configuration; valid cached metadata may carry over within policy limits. |
| Authorization endpoint | Authenticates users and handles authorization requests | New logins, reauthentication, and step-up flows may fail. |
| Token endpoint | Exchanges codes, refreshes tokens, or executes grants | Cannot exchange codes or refresh; existing tokens remain usable while valid and verifiable by RSs. |
| JWKS endpoint | Supplies public keys to verify JWTs | Tokens signed by cached keys remain verifiable; tokens using unknown new keys cannot be verified safely. |
| Introspection endpoint | Returns state for opaque tokens or online-checked tokens | Introspection-dependent RSs cannot confirm `active` state without valid cache entries. |
| UserInfo endpoint | Supplies user claims via access token | Features needing fresh profiles may fail; never substitute unverified data. |
| Revocation endpoint | Requests token revocation | Clients cannot confirm revocation; track pending state and retry safely. |
| End-session/logout endpoint | Terminates OP session per OIDC/provider profile | Local RP logout can still run; OP-side SSO logout may be delayed. |
| Federation/identity source | Connects upstream IdPs or directories | Specific user cohorts or authentication methods may be disrupted. |

### 2.1. Creating a Flow Dependency Matrix

For each client type, document:

- Active grant/response flows.
- Endpoints invoked during login, callback, refresh, logout, and API requests.
- Token format: JWT or opaque; Bearer or sender-constrained.
- Whether RSs verify offline or via introspection.
- Where JWKS/metadata are cached and for how long.
- Whether the client uses a backend/BFF or holds tokens in browser/native runtime.
- Number of issuers, regions, tenants, and client registrations.
- Which features may continue while the provider is disconnected.

Never assume all applications share one token type or cache policy. A BFF may store refresh tokens server-side; an SPA may need to request new tokens; an API using opaque tokens may depend on introspection per request.

## 3. Classifying Incident Severity

Classify provider outages by scope and impact rather than HTTP status alone:

| Level | Examples | Typical Impact |
| --- | --- | --- |
| Degraded | Elevated latency, sporadic timeouts, one slow region | Slow logins/refreshes, rising retries, potential refresh races. |
| Partial outage | One endpoint or one region failing | Logins succeed while refresh, introspection, or logout fails. |
| Regional outage | Entire provider region down | Clients must switch to a backup region within the same trust domain if available. |
| Global outage | Issuer or control plane unreachable | Logins, token issuance, metadata/key rotation, and admin actions disrupted. |
| Security incident | Signing key, client credential, or provider control plane compromised | May require halting token/issuer acceptance, revoking credentials, and executing recovery plans. |

### 3.1. Distinguishing Outages from Misconfigurations

TLS certificate errors, DNS faults, clock skew, wrong issuer, wrong audience, or bad JWKS URIs can mimic provider outages. Before failing over regions or changing providers, verify:

- DNS resolution and network route to the configured endpoint.
- TLS handshake, certificate chain, hostname, and certificate validity dates.
- HTTP status, latency, timeouts, and redacted response bodies.
- Whether metadata `issuer` matches the configured issuer.
- Whether JWKS contains the required `kid`/key.
- Whether clocks on clients, AS, and RS are synchronized.
- Whether client IDs, secrets/certificates, or endpoint configs changed.

Never switch to another issuer simply because the current endpoint returned errors. If the root cause is a configuration or trust mismatch, blind failover risks authorization server mix-up or accepting tokens from an unintended authority.

## 4. Behavior When Individual Endpoints Fail

### 4.1. Authorization Endpoint

When the authorization endpoint is unavailable:

- New users cannot start or complete logins.
- Reauthentication and step-up MFA will fail.
- Existing RP sessions may continue within local lifetimes and policies.
- Never synthesize fake logins or bypass MFA requirements just to preserve UX.
- Display a retryable error with a correlation ID; never expose internal provider details.

If an RP already holds a valid session, the application can permit work within session limits and policies. Operations requiring reauthentication, fresh consent, or step-up must be deferred or denied when conditions cannot be verified.

### 4.2. Token Endpoint

When the token endpoint fails:

- Authorization codes cannot be exchanged for tokens; never send codes to another fallback endpoint unless it belongs to the exact same trusted issuer/configuration.
- Refresh tokens cannot obtain new access tokens.
- Existing access tokens remain usable until expiration if RSs can verify them and policy permits.
- Never retry infinitely or aggressively; enforce timeouts, exponential backoff, jitter, and circuit breakers.
- Never forward refresh tokens or authorization codes to another provider merely because the primary endpoint fails.

Authorization codes are typically single-use. If a code-exchange request times out after the AS processed it and the response drops, do not assume the code remains unused. Clients must handle indeterminate state per protocol/provider: inspect responses/errors, avoid blind replay, and initiate a fresh authorization transaction when needed.

### 4.3. JWKS Endpoint

RSs normally cache public keys fetched from JWKS. If the JWKS endpoint briefly fails:

- RSs can keep verifying tokens using trusted cached keys.
- Tokens carrying an unknown new `kid` must be rejected if trusted keys cannot be fetched.
- Never disable signature checks or accept tokens with unknown keys.
- Never fetch arbitrary `jku`/`x5u` URLs embedded inside JWTs.
- Once the endpoint recovers, refresh JWKS per policy with request caps and monitor key rotation.

Overly short caches widen the blast radius of brief JWKS outages. Overly long caches retain revoked keys longer than desired. Design TTLs, refresh strategies, key overlap, and emergency key removal in advance.

### 4.4. Introspection Endpoint

For opaque access tokens or tokens requiring online status checks, RSs depend on introspection. If the endpoint fails:

- Use cached `active=true` entries only within TTLs approved by risk owners.
- Once cache expires and status cannot be verified, fail closed or apply defined degraded policies.
- Never default timeouts to `active=true`.
- Never log raw tokens while retrying or recording failures.
- Monitor cache hit rates, timeouts, stale responses, and outage duration.

In offline JWT deployments, an introspection outage might not disrupt signature verification; however, if policy enforces online revocation or membership checks, those checks are still affected.

### 4.5. UserInfo Endpoint

If UserInfo briefly fails, applications can keep using verified unexpired claims from the session/token per policy. Never pull profile data from unverified caches or trust client-submitted email claims as subject identity.

UserInfo responses must bind to the expected subject/access token and issuer. If fresh attributes are mandatory for authorization decisions, enforce stale-data policy rather than treating an outage as proof of ongoing authorization.

### 4.6. Revocation and Logout Endpoints

When the revocation endpoint fails:

- The RP must still terminate local sessions and clear cookies/session state.
- Record revocation as unconfirmed; never tell users all tokens were revoked.
- If retries are supported, store pending work in secure, encrypted, retention-bounded queues without logging raw tokens.
- Once the provider recovers, retry per policy and verify confirmation.
- RSs must keep enforcing token expiration, introspection, denylists, or status events as designed.

When the OP logout endpoint fails, the RP can still complete local logout. The OP SSO session may persist until expiration or logout retry. UIs should accurately distinguish local logout from OP logout if surfaced to users.

## 5. Offline JWTs vs. Opaque Tokens Under Outages

| Access Token Model | Provider Dependency per API Request? | Resilience During Provider Outage |
| --- | --- | --- |
| Offline-verified JWT with cached JWKS | Usually no, absent extra online status checks | Continues until token expiry as long as issuer, audience, signature, and time checks pass. |
| JWT requiring online introspection/denylist | Yes, for the status check step | Bounded by cache TTL and fail-open/closed policy. |
| Opaque token with per-request introspection | Yes | Cannot confirm `active` state when introspection fails without valid cache/fallback policy. |
| Sender-constrained token | Depends on proof/certificate verification and related dependencies | DPoP/mTLS proofs verify locally, while issuer, audience, status, and key trust still require verification. |

Offline JWTs withstand data-plane outages better, at the cost of slower revocation. Opaque/introspection models centralize control at the cost of tighter runtime AS dependency. Neither choice is free; choose based on availability targets, revocation latency, and resource sensitivity.

### 5.1. Never Accept Expired Tokens to “Keep Services Running”

Never extend `exp`, skip `nbf`, disable audience checks, or accept unverified signatures during outages. Any clock-skew grace period must remain small, bounded, and aligned with token profiles—never turned into arbitrary token extension.

### 5.2. JWKS Caching and Key Rotation

Safe rotation publishes new keys ahead of signing, maintains overlap, stops signing with old keys, and removes old keys per policy. RSs refresh JWKS safely upon unknown `kid`.

During an outage, previously unseen keys cannot be trusted. If failing over to a backup region, that region must serve keys governed under the same trust domain or preapproved trust config.

## 6. Client Behavior: Retries, Timeouts, and Circuit Breakers

Bad client retry logic can turn brief blips into full outages. Thousands of clients retrying aggressively can crush the token endpoint right as the provider recovers.

### 6.1. Timeouts and Retries

- Set per-endpoint connect and request timeouts.
- Use exponential backoff with jitter to spread retries.
- Honor `Retry-After` whenever returned.
- Bound retry counts and overall retry windows.
- Retry only requests whose semantics permit it.
- Never loop retries on `invalid_client`, `invalid_grant`, `invalid_request`, or unrecoverable config errors.

### 6.2. Never Blindly Retry Authorization Code Exchanges

Authorization codes are single-use credentials. If a client sends a token request and loses connection before receiving the response, the AS may have consumed the code and minted tokens. Resending the code may return `invalid_grant` or trigger replay alarms.

Clients must:

1. Record transaction IDs and request states.
2. Distinguish pre-send connection errors from post-send timeouts.
3. Never log codes or verifiers.
4. Never send codes to a different issuer.
5. When outcomes are indeterminate, close the old transaction and prompt the user to start a fresh authorization flow with appropriate UX.

### 6.3. Refresh Token Rotation and Concurrent Refreshes

Multiple tabs or workers can attempt to refresh the same token concurrently. Under refresh token rotation, the second request carrying the old token may be flagged as reuse, revoking the token family.

Clients/BFFs should:

- Serialize refreshes per session/token family.
- Use appropriately scoped single-flight/locking.
- Persist new refresh tokens atomically.
- Prevent concurrent callers from reusing old refresh tokens after rotation succeeds.
- Handle indeterminate timeouts per provider semantics without endlessly looping old tokens.
- Trigger reauthentication and incident signals per policy on reuse detection or `invalid_grant`.

### 6.4. Circuit Breakers

Circuit breakers halt calls to persistently failing endpoints, return controlled errors, and probe recovery after cooldown. Separate breakers per endpoint/provider so a UserInfo failure does not trip the token endpoint.

Never use a circuit breaker to fail over to an arbitrary issuer. Breakers only gate retries to configured trusted endpoints; failover requires an approved list of regions sharing identical trust semantics.

## 7. Regional Failover Within the Same Issuer

Regional failover works only when a provider exposes multiple endpoints for the same issuer and guarantees consistent metadata, signing keys, client registrations, grants, sessions, and state under contract.

### 7.1. Preconditions Before Enabling Failover

- Backup endpoint TLS and DNS verified.
- Issuer remains identical to configured value.
- Metadata/endpoint mappings verified.
- JWKS and key rotations synchronized per provider commitment.
- Client registrations, redirect URIs, grants, and auth methods present in the backup region.
- Token endpoint accesses consistent code/refresh token state.
- Introspection, revocation, and logout preserve compatible semantics.
- Backup region rate limits, quotas, and capacity support full load.
- Clear failback path and sync monitoring exist.

### 7.2. Never Infer Same Issuer From Similar Hostnames

Two distinct hostnames can serve one issuer, while two lookalike hostnames can belong to entirely different issuers. Match issuers by verified metadata and approved trust config, never by guessing domain names or branding.

### 7.3. Stateful Regional Cutover

A controlled sequence:

1. Confirm primary endpoint/region failure via independent health checks.
2. Confirm backup endpoint belongs to the same issuer/trust domain.
3. Validate TLS, metadata, JWKS, and client config.
4. Shift a small canary percentage or pilot cohort if supported.
5. Monitor login, token exchange, refresh, introspection, and error rates.
6. Ramp traffic once metrics stabilize.
7. Document the active serving region and failback criteria.

Never shift traffic to an untested backup endpoint solely because it responds HTTP `200`.

## 8. Migrating to a New Issuer/Provider

Migrating to a new issuer changes trust boundaries. Tokens from issuer B are not automatically accepted simply because matching users existed at issuer A. Clients and RSs must know which issuers are trusted, which tokens target which APIs, and how subjects map.

### 8.1. Pre-Migration Inventory

Collect:

- List of `client_id`s and client types.
- Redirect URIs, post-logout redirect URIs, and grant/response types.
- Client authentication methods, secrets/certificates, and credential lifecycles.
- Issuers, metadata, and authorization/token/JWKS/UserInfo/introspection/revocation/logout endpoints.
- Signing algorithms, key IDs, and key rotation policies.
- Scopes, resources/audiences, consents, and custom claims.
- Subject/user, tenant, group, role, and pairwise subject identifier mappings.
- Session cookies, refresh tokens, token families, and token lifetimes.
- Upstream federation, MFA, passkeys, account recovery, and risk policies.
- RSs and gateways currently trusting the existing issuer.

### 8.2. User Identity: Never Rely Solely on Email

In OIDC, stable subject identity within an issuer is typically the `(iss, sub)` pair. `sub` can be pairwise per client and often differs across providers. Emails can change, be recycled, or remain unverified; never merge two accounts automatically on email match alone.

Mapping A to B requires verified identity ownership:

- Users log in/reauthenticate across old and new issuers in a controlled flow.
- Account links rely on verified proof rather than client-submitted emails.
- Handle one email mapping to multiple accounts or tenants.
- Audit-log old and new issuer/subject mappings with timestamps and verification sources.
- Establish procedures for account collisions, unlinking, and recovery.

Never rewrite `iss` on old tokens or treat issuer A tokens as issuer B tokens. RSs must verify each issuer against its dedicated config.

### 8.3. Client Registration and Redirect URIs

The new provider typically requires fresh client registrations or dedicated settings. Verify:

- New client IDs and public/confidential classifications.
- Exact redirect URIs and post-logout redirect URIs.
- Enabled PKCE methods, response types/modes, and grants.
- Client authentication methods and secrets/certificates.
- Permitted scopes, resources, and audiences.
- CORS/token endpoint behavior if SPAs call directly.
- Consent, logout, and session policies.

Do not copy old client secrets to the new provider without compelling reason and proper secret management. Never add wildcard redirect URIs just to make migration “work easily.”

### 8.4. Signing Keys and JWKS

RSs must trust issuer B's JWKS URI via approved metadata/config. Never merge B's keys into A's key set in a way that erases issuer boundaries. Verify algorithms, key uses, key IDs, certificate chains if any, and rotation procedures.

If a transition window accepts tokens from both issuers, configurations must:

- Explicitly allowlist issuers A and B.
- Map JWKS separately per issuer.
- Validate audiences/resources per token.
- Namespace subject/tenant mappings explicitly.
- Enforce an end date for dual trust.
- Track token issuance and acceptance metrics per issuer.

Never accept tokens from arbitrary issuers based on a self-declared `iss` inside the JWT. `iss` must match an allowlist and trusted key configuration.

## 9. Phased Migration Strategy

A safe migration typically proceeds in stages:

| Phase | Activities | Exit Gate |
| --- | --- | --- |
| 1. Discover | Inventory clients, users, tenants, RSs, claims, scopes, and integrations | Complete owners and dependency map. |
| 2. Design | Finalize identity mapping, issuer trust, client registrations, keys, claims, and rollback | Threat model and migration plan approved. |
| 3. Prepare | Provision clients on new provider, configure metadata/JWKS, test redirects and policies | Smoke and security tests pass. |
| 4. Pilot | Migrate small user/client/tenant cohort | Logins, APIs, refreshes, logouts, and audits stable. |
| 5. Dual operation | Permit two issuers under controlled allowlists and mappings | Metrics meet targets; zero cross-issuer confusion. |
| 6. Migrate | Gradually transition users/clients and sessions per plan | New issuer adoption hits target. |
| 7. Drain | Stop issuing from old issuer; expire or revoke old tokens per policy | Zero dependencies left on old issuer. |
| 8. Decommission | Remove old trust/clients/keys on schedule and retain required audits | Zero legitimate traffic left; rollback/retention sign-off complete. |

### 9.1. Dual Issuer Does Not Mean Unbounded Dual Trust

During transition, RSs may accept tokens from two issuers temporarily. This must remain a time-bounded setup with explicit issuer allowlists, audience mappings, key sources, and a sunset deadline. Never write fallback logic like “if issuer is unknown, try the other provider.”

### 9.2. Active Tokens and Sessions

Old tokens can remain accepted until expiration while RSs still trust issuer A. Balancing UX and risk for existing sessions involves:

- Letting short-lived low-risk tokens expire naturally.
- Revoking old grants/refresh tokens if the old provider still supports it and new minting must stop.
- Enforcing status checks/denylists if access tokens must be blocked before `exp`.
- Requiring users to re-login during session migration or identity-link verification.
- Never extending old token lifetimes merely to avoid re-login prompts.

## 10. Configuration Must Be Governed as a Trust Artifact

Issuers, endpoints, JWKS URIs, client IDs, redirect URIs, algorithms, and audiences are security configurations. Changing them alters which authority the system trusts.

### 10.1. Configuration Governance Principles

- Store configs per environment and issuer; never read them from client-controlled query strings or headers.
- Manage under version control or audited config systems with strict access control.
- Separate secrets/private keys from general config using secret managers/HSMs/KMSs.
- Peer-review changes to issuers, JWKS, endpoints, audiences, redirect URIs, and signing algorithms.
- Require explicit sign-off for significant trust-boundary changes.
- Emit running configuration versions in telemetry to aid incident correlation.
- Maintain pre-tested rollback artifacts rather than un-audited emergency manual edits.

### 10.2. Never Auto-Trust Discovery From Arbitrary Issuers

OIDC Discovery helps clients find endpoints and capabilities, but clients must start from configured/trusted issuers. Never accept an arbitrary issuer URL from a user, fetch its metadata, and trust returned endpoints.

Confirm metadata `issuer` matches expected values exactly. Apply SSRF defenses when backends fetch discovery/JWKS: permit only approved endpoints, block unintended internal addresses, and block arbitrary redirects.

### 10.3. Changing Signing Algorithms

Never automatically accept whatever algorithm a token header requests. RSs and clients must enforce algorithm allowlists per profile and issuer. Algorithm migrations require compatibility, key-use, and policy testing; never downgrade to weak algorithms merely to keep legacy providers running.

## 11. Provider Outage Runbook

Runbooks need owners, escalation contacts, dashboards, dependency maps, and preapproved actions. Example sequence:

### Step 1: Detect and Scope

- Run independent health checks across authorization, token, JWKS, introspection, UserInfo, revocation, and logout.
- Distinguish provider outage, DNS/TLS faults, misconfigurations, expired credentials, and internal network issues.
- Identify affected regions, issuers, clients, tenants, and capabilities.
- Record start timestamp, correlation ID, and error category; redact all credentials.

### Step 2: Stabilize Systems

- Trip circuit breakers on failing endpoints per policy.
- Cap retries, apply backoff/jitter, and obey `Retry-After`.
- Prevent refresh storms via single-flight/serialization.
- Keep token validation and authorization policies intact.
- Communicate login/API impact accurately based on scope.

### Step 3: Select Degraded Mode

- Offline JWTs: continue only with trusted keys, unexpired tokens, and policy approval.
- Opaque/introspection: rely on caches within approved TTLs, then fail closed if status cannot be verified.
- Login/step-up: reject or defer gracefully when the AS cannot authenticate.
- Local logout: keep ending RP sessions and clearing cookies.
- Revocation: record unconfirmed status and retry safely once the provider recovers.

### Step 4: Execute Regional Failover If Eligible

- Confirm backup region shares the exact issuer/trust domain.
- Verify metadata, TLS, JWKS, client registrations, token/refresh state, and quotas.
- Shift traffic via canary or preapproved percentages.
- Monitor success rates, latency, `invalid_grant`, `invalid_token`, issuer mismatches, and key lookups.
- Halt cutover immediately if trust or identity mapping errors appear.

### Step 5: Recover and Reconcile

- Confirm primary endpoint has stabilized.
- Wait out stability windows per runbook before failing back immediately on one `200`.
- Clean up failed refreshes/sessions and incomplete transactions.
- Replay pending revocations/logouts per policy.
- Reconcile user mappings, token issuance, audits, and delayed events.
- Document root cause, timeline, impact, and follow-up actions.

## 12. Provider Migration Runbook

Planned migrations require a dedicated checklist:

1. Confirm goals, owners, deadlines, rollback criteria, and user/client scope.
2. Freeze unrelated client registration or claim edits during cutover.
3. Provision new issuer trust config and verify metadata/JWKS.
4. Register clients, redirect URIs, post-logout redirect URIs, and client authentication.
5. Test Authorization Code + PKCE, OIDC `nonce`, issuer validation, token audience, and logout.
6. Test `(iss, sub)` mapping, tenants, groups, roles, and account collision paths.
7. Pilot a small cohort of users/clients/tenants; monitor logins, refreshes, API authorization, and support tickets.
8. Expand migration in waves; keep dual-issuer trust strictly within approved deadlines.
9. Stop minting tokens at the old issuer; handle remaining old sessions/tokens per policy.
10. Remove old trust/clients/keys once zero dependencies remain; archive audits and completion evidence.

### 12.1. Rollback Does Not Mean Accepting All Old Tokens Blindly

Rollback restores configuration to a pre-tested version. If migration already created users, consents, or grants on the new provider, account for that state before reverting. Never blanket-accept tokens from both old and new issuers on all RSs merely to avoid downtime.

If the new issuer already minted tokens and linked accounts, rollback may demand reauthentication or controlled reverse mapping. Follow the identity plan rather than flipping a single environment variable.

## 13. Provider Outage Drills

Run drills in safe environments with explicit owners, traffic bounds, and abort triggers. Never induce unplanned production outages.

### 13.1. Recommended Scenarios

| Scenario | Simulation Method | What to Prove |
| --- | --- | --- |
| Authorization endpoint unavailable | Block or simulate timeouts in test environment | New logins fail safely; existing sessions follow policy. |
| Token endpoint `5xx`/timeout | Fault injection at test gateway | Backoff and circuit breakers engage; no blind code/refresh retries. |
| JWKS unavailable with cached keys | Block JWKS after warming cache | Tokens using trusted cached keys still process per policy. |
| JWKS unavailable with new `kid` | Sign with uncached test key and block JWKS | RS rejects unverifiable tokens; signature checks stay enabled. |
| Introspection timeout | Simulate slow/unreachable AS | Cache TTLs and fail-closed/approved degradation match design. |
| Revocation endpoint unavailable | Break endpoint then restore | Local logout still works; pending revocations track and retry safely. |
| Regional outage | Block primary region endpoint | Failover routes solely to preapproved same-issuer region. |
| Refresh storm | Fire concurrent requests in test | Single-flight, rotation, and reuse handling behave properly. |
| Clock skew | Shift test clocks within controlled bounds | `exp`/`nbf`/`iat` checks and skew policies behave accurately. |
| Provider migration | Run issuers A and B in staging | Issuer allowlists, subject mappings, audiences, and rollback avoid mix-ups. |

### 13.2. Success Criteria

- Zero expired or unverified tokens accepted.
- Zero auto-trust of unconfigured issuers or endpoints.
- Zero authorization codes, access tokens, refresh tokens, ID tokens, or secrets leaked in logs.
- Zero cross-issuer or cross-tenant identity confusion.
- Retries trigger neither refresh storms nor code replays.
- Local logout still terminates RP sessions.
- Pending revocation states are surfaced accurately.
- Failover/failback retain audit trails, config versions, and accountable owners.
- RTO/RPO or recovery targets are empirically measured.

## 14. SLIs, SLOs, and Operational Observability

Do not track only aggregate provider uptime. Monitor each dependency and user journey:

| Metric | Meaning |
| --- | --- |
| Authorization success rate | Share of logins/authorizations completing successfully. |
| Token endpoint latency/error rate | Ability to exchange codes and refresh tokens. |
| JWKS refresh success / unknown-`kid` rate | Ability to fetch and apply trusted signing keys. |
| Introspection availability/latency | Ability to validate opaque tokens/statuses. |
| Refresh failure / reuse detection | Refresh errors and token reuse indicators. |
| Logout/revocation pending age | Age of unconfirmed logout/revocation operations. |
| Failover activation / failback duration | Time required to switch regions and revert. |
| Issuer mismatch / invalid audience counts | Misconfigurations or trust-confusion signals. |
| Login/step-up completion by client/tenant | Isolates affected cohorts. |

Logs must carry issuer identifier, client ID, endpoint category, config version, region, correlation ID, and error class—never raw tokens, codes, verifiers, secrets, or cookies.

### 14.1. RTO and RPO

- **RTO (Recovery Time Objective):** target duration to restore capability after an incident.
- **RPO (Recovery Point Objective):** acceptable data/state loss threshold when grants, sessions, or audits require replication.

For OAuth/OIDC, define separate RTOs for login, token issuance, introspection, and logout/revocation. RPO may cover grants, consents, refresh token families, user mappings, and audits. Never infer application resilience solely from a provider's headline uptime SLA.

## 15. Common Operational Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Treating all provider endpoints as one dependency | Unable to identify which capabilities still work. | Build dependency matrices and per-endpoint health checks. |
| Switching to another issuer when an endpoint errors | Risk trusting tokens from an untrusted authority. | Regional failover stays within one issuer; issuer migration is a separate process. |
| Disabling signature/audience validation during outages | Forged tokens or tokens for other APIs may be accepted. | Keep validation intact; fail closed when trust material is missing. |
| Caching JWKS without control | JWKS outages break token validation broadly. | Design and drill TTLs, refreshes, and key overlap. |
| Caching JWKS too long without emergency plans | Compromised keys stay trusted excessively. | Maintain emergency key removal and cache invalidation runbooks. |
| Treating introspection timeouts as active | Unverified tokens gain access. | Enforce clear cache TTLs and fail-closed/approved degradation. |
| Retrying token endpoints aggressively | Creates retry storms and crushes recovering providers. | Apply backoff, jitter, circuit breakers, and rate limits. |
| Blindly retrying authorization code exchanges | Replays consumed codes, triggering errors or security alerts. | Handle indeterminate timeouts properly and start fresh transactions when needed. |
| Concurrent tabs refreshing simultaneously | Rotation flags reuse and revokes token families. | Serialize/single-flight and update atomically. |
| Relying solely on OP endpoint for logout | Users keep active local RP sessions if OP errors. | Decouple local logout; indicate clearly when OP logout is incomplete. |
| Reporting complete success when revocation fails | Users wrongly assume tokens are blocked. | Distinguish local session termination from pending revocation. |
| Merging accounts by email alone | Identity mix-ups or account takeovers. | Map issuer/subject pairs and verify ownership. |
| Indefinite dual-issuer configurations | Expands trust surface and complicates audits. | Enforce deadlines, allowlists, metrics, and decommission gates. |
| Accepting discovery URLs from clients/users | SSRF or trusting arbitrary issuers. | Pin issuers and lock down metadata/JWKS fetches. |
| Unaudited manual production config edits | Unreproducible state and risky rollbacks. | Use config-as-code/versioning, reviews, and approvals. |

## 16. Drill and Migration Checklist

**Before Drills**

- [ ] Dependency matrix covers authorization, token, JWKS, introspection, UserInfo, revocation, and logout.
- [ ] Owners, incident commander, escalation, and communication plans assigned.
- [ ] Safe environment, traffic scope, and abort criteria chosen.
- [ ] Baseline latency/error rates, RTO/RPO, and SLOs established.
- [ ] Dashboards, log redaction, alerts, and rollback configs verified.

**During Outages**

- [ ] Affected endpoints, regions, and issuers classified.
- [ ] DNS, TLS, metadata, JWKS, and clocks verified before concluding root cause.
- [ ] Signature, issuer, audience, expiry, and authorization checks kept intact.
- [ ] Timeouts, backoff, jitter, circuit breakers, and refresh single-flight active.
- [ ] Failover restricted strictly to preapproved same-issuer regions.
- [ ] Local logout, OP logout, and revocation states tracked transparently.

**During Provider Migration**

- [ ] Clients, redirect URIs, scopes, grants, keys, sessions, tenants, and RSs inventoried.
- [ ] New metadata, issuer, JWKS, TLS, and signing algorithms verified.
- [ ] `(iss, sub)` mapping and verified account-linking implemented.
- [ ] Users never merged solely by email.
- [ ] Client registrations, PKCE, `nonce`, audience, consent, refresh, and logout tested.
- [ ] Dual-issuer window has allowlists, separate mappings, a deadline, and decommission criteria.
- [ ] Pilot, canary, rollback, and support plans in place.

**After Drills / Migrations**

- [ ] Logins, token issuance, refreshes, introspection, logouts, and revocations reconciled.
- [ ] Pending operations and delayed events drained.
- [ ] Zero traffic left on old issuer/grants prior to decommissioning.
- [ ] Timeline, config versions, test results, and action items archived.
- [ ] Runbooks, owners, and next drill schedules updated.

## 17. Conclusion

Provider outages must be handled per endpoint and per token type. JWTs can continue verifying offline via cached JWKS while keys remain trusted and tokens remain unexpired; opaque tokens depend on introspection; new logins and refreshes still need their respective endpoints. When dependencies prevent policy-compliant token or status verification, never skip signature, issuer, audience, lifetime, or authorization checks.

Regional failover applies only when backup regions share the exact issuer/trust domain and have been tested. Moving to a new provider/issuer is an identity and trust migration requiring `(iss, sub)` mapping, client registrations, redirect URIs, signing keys, scopes, consent, sessions, and time-bounded dual trust. Rehearse outages, retries, JWKS/introspection failures, refresh concurrency, and migrations in controlled environments; measure RTO/RPO, preserve audits, and verify every capability recovers before closing an incident.
