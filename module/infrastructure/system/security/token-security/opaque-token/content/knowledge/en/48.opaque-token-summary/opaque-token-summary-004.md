# Security Checklist

## 1. Purpose and How to Use

This checklist helps development teams, security reviewers, and operations evaluate a system using **opaque access tokens in OAuth 2.0** before going to production and during periodic reviews. The scope includes the Authorization Server (AS), OAuth client, Resource Server (RS), introspection, token lifecycle, cache, data, observability, and incident response.

An opaque token does not contain public claims for the RS to self-verify like a JWT. The RS must rely on introspection or a verification mechanism authorized and clearly defined by the AS. Although the token string is unreadable, it is still a credential. With a Bearer token, whichever party possesses the token string can use it within the scope and timeframe the token remains valid.

The checklist uses three levels:

- **MUST:** mandatory condition before production. If not met, there must be a release-blocking decision or an approved exception with bounded scope and remediation deadline.
- **SHOULD:** strong measure that ought to be implemented. If omitted, the reason and residual risk must be documented.
- **CONTEXTUAL:** depends on client type, data, threat model, or AS capabilities. Choose an approach, state the reason clearly, and test it.

Do not mark an item as passed just because configuration exists. Evidence such as tests, deployment configuration, audit events, runbooks, dashboards, or drill results is required.

### 1.1. Assessment Information

| Field | Value to Fill |
| --- | --- |
| System / API | Service and resource name |
| Environment | Dev / test / staging / production |
| Issuer | Configured issuer URL |
| Resource audience | Expected audience of the API |
| OAuth clients | List of clients and client types |
| Technical owner | Team responsible for AS, client, RS |
| Security reviewer | Approving person/team |
| Assessment date | Execution date |
| Policy version | Commit, release, or policy version |
| Open exceptions | ID, owner, due date, and compensating control |

### 1.2. How to Record Results

Each checklist item must have:

1. Status: **PASS**, **FAIL**, **N/A**, or **EXCEPTION**.
2. Verifiable evidence.
3. Responsible owner.
4. Remediation action and due date if not met.

Do not record access tokens, refresh tokens, session cookies, client secrets, or private keys in evidence. Use synthetic tokens, request IDs, or controlled HMAC fingerprints.

## 2. Release-Blocking Conditions

The following items are security gates. Any FAIL must be resolved before production, unless an authorized approver grants an exception with a clear deadline.

| ID | Mandatory Check | Evidence |
| --- | --- | --- |
| G01 | Tokens are transmitted only over TLS on every hop carrying credentials | TLS configuration, ingress/proxy policy, integration test |
| G02 | RS verifies tokens via introspection of the right issuer | Endpoint configuration and tests with AS |
| G03 | RS authenticates itself to the introspection endpoint | Client authentication/mTLS config and audit |
| G04 | Inactive, expired, or revoked tokens are not accepted | Negative integration tests |
| G05 | RS checks audience intended for the resource itself | Wrong-audience and missing-audience tests |
| G06 | Scope is limited by resource and client; missing permissions are denied | Scope matrix and authorization tests |
| G07 | No fail-open path when introspection fails or cache misses | Fault-injection test |
| G08 | Raw tokens, refresh tokens, cookies, and Authorization headers do not appear in logs/traces | Synthetic secret scan across telemetry |
| G09 | Tokens and client credentials are not hard-coded or committed | Secret scan and deployment config |
| G10 | A procedure exists to revoke tokens/grants/sessions when credentials leak | Incident runbook and drill |
| G11 | Browsers do not store OAuth tokens in Web Storage when the architecture has a BFF | Browser inspection and architecture review |
| G12 | Permission to decrypt stored tokens is granted only to required workloads | KMS/IAM policy and access test |
| G13 | Positive cache has a hard TTL, does not exceed expiry, and meets revocation freshness | Cache config and revoke propagation test |
| G14 | Sensitive request/response bodies of token/introspection endpoints are not logged | Proxy/APM/log redaction tests |
| G15 | Backups, dumps, and snapshots do not expose raw credentials | Backup policy and restore/access review |

If G01–G15 have not been proven, the release status is **NOT READY**. Do not use a single unit test as evidence for the entire transport path and operations.

## 3. Token Design and Issuance Checklist

### 3.1. Token Format and Entropy

- [ ] **MUST** Opaque tokens are generated using the platform's CSPRNG or a standard cryptographic library.
- [ ] **MUST** Tokens have sufficiently high entropy to be practically unguessable; common designs use at least 128 bits of entropy, typically 256 bits for random tokens.
- [ ] **MUST** Do not generate tokens from timestamps, emails, user IDs, database sequences, or predictable values.
- [ ] **MUST** Do not use Base64/encoding as if it were encryption.
- [ ] **SHOULD** Tokens do not contain PII, roles, scopes, or business data in readable form.
- [ ] **SHOULD** Have an internal token identifier or lookup strategy that does not expose raw tokens.
- [ ] **MUST** Tokens are issued only to authenticated and permitted clients and grants.
- [ ] **MUST** Do not write raw tokens into application logs, audit logs, traces, metrics, URLs, or support tickets.

**Evidence:** token generator design, code review, entropy assessment, secret scan, and tests proving tokens cannot be derived from user data.

### 3.2. Access Token Lifetime

- [ ] **MUST** Access token lifetime is defined based on risk, resource, and revocation capability.
- [ ] **MUST** RS checks expiry using trusted introspection data or AS state.
- [ ] **MUST** Positive cache cannot extend validity past expiry.
- [ ] **SHOULD** Short-lived access tokens to reduce the risk window upon theft.
- [ ] **SHOULD** Idle/absolute lifetime limits exist for sessions and refresh grants.
- [ ] **CONTEXTUAL** High-privilege tokens, sensitive data, or hard-to-protect clients may require shorter lifetimes or sender constraints.

Do not choose lifetime solely for client convenience. Revocation latency, AS load capacity, refresh experience, and behavior when AS is unavailable must all be accounted for.

### 3.3. Token Metadata

- [ ] **MUST** Issuer/resource context is defined; the RS knows which AS metadata comes from.
- [ ] **MUST** Clear audience policy exists for each RS/API.
- [ ] **MUST** Scopes are granted according to least privilege.
- [ ] **MUST** Client identity is verified and bound to the token.
- [ ] **SHOULD** Subject, client, grant, and session references are sufficient for audit/revocation without storing unnecessary PII.
- [ ] **SHOULD** AS returns only introspection metadata necessary for the RS caller.
- [ ] **MUST** Extended claims such as tenant, actor, or role have documented origin, semantics, and policy.
- [ ] **MUST** Do not infer role/tenant from the token string or from untrusted request data.

**Evidence:** token metadata schema, scope/audience matrix, introspection contract, and claim tampering/omission tests.

## 4. Authorization Server Checklist

### 4.1. Token Issuance and Grants

- [ ] **MUST** Enable only OAuth grants fitting the use case; remove obsolete flows.
- [ ] **MUST** Authorization Code flow for user sign-in uses PKCE per current best practices.
- [ ] **MUST** Redirect URIs are matched strictly against registration; do not use broad wildcards.
- [ ] **MUST** Confidential clients authenticate using methods supported by the AS and securely configured.
- [ ] **MUST** Public clients must not be assumed capable of holding a client secret.
- [ ] **MUST** Clients may only request scopes in the approved allowlist and policy.
- [ ] **MUST** AS does not issue scopes exceeding consent, grant, or policy.
- [ ] **SHOULD** Distinguish user-delegated tokens and client-credentials tokens in metadata/policy.
- [ ] **SHOULD** Tokens are restricted in audience to specific resources.
- [ ] **CONTEXTUAL** For APIs needing sender constraints, evaluate mTLS or DPoP instead of Bearer-only.

### 4.2. Token Storage at the AS

- [ ] **MUST** Persistent store stores only information needed to introspect, revoke, and audit.
- [ ] **SHOULD** For high-entropy random tokens, store a digest/HMAC lookup instead of the raw token if design allows.
- [ ] **MUST** HMAC lookup key is kept outside the database and managed by KMS/secret manager.
- [ ] **MUST** Have a key version/rotation strategy for digest lookup.
- [ ] **MUST** Database roles permit only required services to read/write token records.
- [ ] **MUST** Backups, snapshots, replicas, and exports follow the same data classification.
- [ ] **SHOULD** Separate tables/token stores by issuer or security boundary when needed.
- [ ] **MUST** Have index/lookup paths meeting introspection load without writing raw tokens into query logs.
- [ ] **MUST** Records have expiry/revocation status and necessary grant/session links.
- [ ] **SHOULD** Have a cleanup/retention policy for expired tokens and audit data.

A digest cannot recover the raw token. Therefore, the AS can look up tokens by digest, while an OAuth client/BFF needing the original token to call APIs must protect the token in a decryptable manner. These two storage requirements must not be conflated.

### 4.3. Introspection Endpoint

- [ ] **MUST** Introspection endpoint is accessible only over TLS.
- [ ] **MUST** RS callers must authenticate per policy, e.g., protected client secret, private_key_jwt, or mTLS.
- [ ] **MUST** Only authorized callers may introspect the corresponding tokens/resources.
- [ ] **MUST** AS verifies that the token exists, is unexpired, is not revoked, and that the grant/session remains valid.
- [ ] **MUST** Invalid tokens return inactive status per contract; do not leak sensitive internal reasons to unauthorized callers.
- [ ] **MUST** Response contains only necessary metadata.
- [ ] **SHOULD** Have timeouts, connection limits, rate limits, and abuse detection.
- [ ] **SHOULD** Audit caller, resource, outcome, and latency without logging raw tokens.
- [ ] **MUST** Internal database, cache, or dependency errors must not turn into an active response.
- [ ] **SHOULD** Have dedicated health checks and alerts for the introspection endpoint.

### 4.4. Revocation at the AS

- [ ] **MUST** Have a way to revoke access tokens and refresh tokens per RFC 7009/provider contract.
- [ ] **MUST** Define whether revoking a single token affects the grant, refresh token family, or session.
- [ ] **MUST** Logout and account/session compromise have clear revocation procedures.
- [ ] **SHOULD** Support revoking all grants/sessions by subject, client, or device when needed.
- [ ] **MUST** Commit revocation to authoritative state before reporting completion.
- [ ] **SHOULD** Emit events/invalidation so RS and gateway update caches early.
- [ ] **MUST** Revoke events include version/sequence, issuer, token/grant reference, and timestamp; no raw tokens.
- [ ] **MUST** Event consumers safely handle duplicates, retries, ordering, and stale events.
- [ ] **SHOULD** Measure end-to-end revoke propagation and set an SLO.

## 5. OAuth Client and BFF Checklist

### 5.1. Browser and SPA

- [ ] **MUST** Use Authorization Code + PKCE for SPA/native public clients per current OAuth architecture.
- [ ] **SHOULD** Prefer BFF to keep access/refresh tokens server-side when appropriate for the product.
- [ ] **MUST** Do not store access tokens/refresh tokens in URLs, query strings, or fragments to pass to APIs.
- [ ] **MUST** Do not put tokens into localStorage or sessionStorage when safer alternatives exist.
- [ ] **MUST** Have CSP, output encoding, dependency hygiene, and appropriate XSS controls.
- [ ] **MUST** Do not return OAuth tokens in HTML bootstrap payloads, browser consoles, or frontend error reports.
- [ ] **CONTEXTUAL** If an SPA holds access tokens in memory, explicitly accept that XSS can still use the token during the active session.
- [ ] **MUST** Explicit CORS allowlist; do not use wildcard origins with credentials.
- [ ] **MUST** Do not treat CORS as authentication or CSRF defense.

### 5.2. BFF Session

- [ ] **MUST** Browser receives only the BFF session identifier, never OAuth access/refresh tokens.
- [ ] **MUST** Session cookies have HttpOnly and Secure.
- [ ] **MUST** SameSite is chosen per login/redirect flow and CSRF threat model.
- [ ] **SHOULD** Use host-only cookies and the narrowest possible Domain/Path scope.
- [ ] **MUST** Session IDs are rotated after login and privilege elevation.
- [ ] **MUST** Have idle timeout and absolute timeout.
- [ ] **MUST** Enable CSRF protection for cookie-authenticated requests.
- [ ] **MUST** Logout invalidates the session server-side and clears the cookie with matching attributes.
- [ ] **SHOULD** Have concurrent session limits or session/device management per risk.
- [ ] **MUST** Do not put session IDs into URLs or logs.

HttpOnly reduces JavaScript's ability to read cookies, but does not stop XSS from sending requests from a compromised origin. SameSite also does not replace complete CSRF design.

### 5.3. Storing OAuth Tokens at BFF/Backend Client

- [ ] **MUST** Tokens needing persistence are encrypted before storage.
- [ ] **SHOULD** Use envelope encryption/AEAD with KMS-managed keys.
- [ ] **MUST** Key material is not co-located in the same database with ciphertext.
- [ ] **MUST** Only required workloads have decrypt permission.
- [ ] **MUST** Do not reuse the same key across encryption, HMAC lookup, signing, and client authentication.
- [ ] **MUST** Nonce/IV adheres to the algorithm's uniqueness requirements.
- [ ] **SHOULD** Decrypt tokens within request-processing scope and minimize plaintext lifetime in memory.
- [ ] **MUST** Do not write tokens to temp files, command lines, uncontrolled heap dumps, or debug outputs.
- [ ] **MUST** Refresh tokens have protection at least equal to access tokens, usually stricter.
- [ ] **SHOULD** Have concurrency control for refresh to avoid multiple requests rotating the same token simultaneously.
- [ ] **MUST** Clean up authorized-client records upon logout/revocation per policy.

### 5.4. Native Mobile and Desktop

- [ ] **MUST** Use OS-provided secure storage such as Keychain/Keystore/credential vault.
- [ ] **MUST** Do not store plaintext tokens in shared preferences, config files, or logs.
- [ ] **SHOULD** Evaluate backups, device migration, reinstall, rooted/jailbroken devices, and screen lock.
- [ ] **MUST** Do not bundle static encryption keys in app binaries assuming users cannot extract them.
- [ ] **SHOULD** Support remote session/token revocation when a device is lost or the user requests all-device logout.

## 6. Resource Server Checklist

### 6.1. Token Reception and Transport

- [ ] **MUST** Accept Bearer tokens via the Authorization header per contract.
- [ ] **MUST** Reject tokens in query parameters/paths.
- [ ] **MUST** TLS is applied up to the trusted boundary; internal proxy hops must also have appropriate protection.
- [ ] **MUST** Do not forward Bearer tokens to unauthorized hosts/redirect targets.
- [ ] **SHOULD** Reject malformed/duplicate Authorization headers per parser/proxy policy.
- [ ] **MUST** Do not accept tokens from arbitrary custom application headers without a contract.
- [ ] **MUST** Do not log tokens in ingress, gateway, or application access logs.

### 6.2. Introspection Client

- [ ] **MUST** Introspection endpoint is trusted configuration, never taken from requests.
- [ ] **MUST** RS authenticates the caller with its own credential; do not use a user access token as client secret.
- [ ] **MUST** Validate TLS certificates and hostnames; do not use trust-all TLS.
- [ ] **SHOULD** Have connect/read timeouts, connection pool, and concurrency limits.
- [ ] **SHOULD** Retry only under safe conditions, with bounded attempts and backoff/jitter.
- [ ] **MUST** Do not retry indefinitely or amplify load on the AS when the AS is failing.
- [ ] **MUST** Introspection failures do not create an active principal.
- [ ] **SHOULD** Have circuit breaker/bulkhead per dependency policy.
- [ ] **MUST** Separate invalid-token metrics from dependency-error metrics.

### 6.3. Introspection Response Validation

- [ ] **MUST** Only trust responses from configured endpoints and caller-authenticated channels.
- [ ] **MUST** Verify active is Boolean true before creating an authenticated principal.
- [ ] **MUST** Check expiry if provided by the AS and required by contract for RS enforcement.
- [ ] **MUST** Check issuer/resource context per policy.
- [ ] **MUST** Check that audience matches the current resource.
- [ ] **MUST** Missing or unrecognized scopes grant no permissions.
- [ ] **MUST** Mistyped claims are handled deny-safe.
- [ ] **SHOULD** Validate response schema and bound response size.
- [ ] **MUST** Do not use cached responses older than the freshness boundary.
- [ ] **MUST** Do not decode opaque tokens into JWTs.

### 6.4. Authorization Policy

- [ ] **MUST** Have a scope matrix by resource, client, and action.
- [ ] **MUST** Map scopes to authorities via an allowlist.
- [ ] **MUST** Scopes do not implicitly include one another unless explicitly specified by policy.
- [ ] **MUST** Distinguish scope, authority, role, and object-level permission.
- [ ] **MUST** Do not map scopes to privileged roles based solely on name.
- [ ] **MUST** Sensitive endpoints require minimum authority.
- [ ] **SHOULD** Use method security for sensitive service operations.
- [ ] **MUST** Check tenant, ownership, and object state at the domain layer.
- [ ] **MUST** Distinguish user-delegated and client-credentials principals when required by business logic.
- [ ] **MUST** Do not take permissions from client-declared request bodies/headers/queries.

## 7. Scope, Audience, and Tenant Checklist

### 7.1. Scope

- [ ] Each scope has a definition, owner, and resource context.
- [ ] Scope names are stable and follow a naming convention.
- [ ] Scopes are granted only to clients/grants that need them.
- [ ] Sensitive scopes have dedicated approval/consent or policy.
- [ ] Tests exist for missing, unknown, duplicate, and lookalike scopes.
- [ ] RS grants no permissions from scopes outside the allowlist.
- [ ] Scope mappings are reviewed as security policy changes.
- [ ] Procedure exists to deprecate/retire old scopes.
- [ ] Scopes contain no personal data or business secrets.

### 7.2. Audience

- [ ] Each API has a clear audience identifier.
- [ ] AS issues the right audience for tokens.
- [ ] RS rejects tokens missing or having the wrong audience per policy.
- [ ] Do not infer audience solely from request hostname or path.
- [ ] Tokens with multiple audiences are accepted only if allowed by resource policy.
- [ ] Introspection cache is partitioned by resource/caller context when responses differ.
- [ ] Tests exist sending API A tokens to API B.
- [ ] Audience is enforced in API gateway and service mesh if those layers also authorize.

### 7.3. Tenant and Object Authorization

- [ ] Tenant identity comes from verified claims/identity, not self-declared input.
- [ ] Tenant claims have documented issuer, semantics, and lifecycle.
- [ ] Data queries have tenant predicates or equivalent row-level policy.
- [ ] IDOR/BOLA is tested by attempting access to another tenant's objects.
- [ ] Background jobs and async consumers also enforce tenant/object boundaries.
- [ ] Admin/support access has separate policy, audit, and limits.
- [ ] Do not treat broad scopes as permission to access all tenants.

## 8. Expiry, Refresh, and Revocation Checklist

### 8.1. Expiry

- [ ] AS issues expiries aligned with risk.
- [ ] RS rejects expired tokens.
- [ ] Positive cache TTL does not exceed the token's remaining lifetime.
- [ ] Clock synchronization is monitored across AS, RS, and cache.
- [ ] Clock-skew allowance is defined, bounded, and tested.
- [ ] Clients are not allowed to extend expiry via request parameters.
- [ ] Policy exists for tokens about to expire while requests are in flight.

### 8.2. Refresh Tokens

- [ ] Refresh tokens are sent only to the AS token endpoint.
- [ ] Refresh tokens are stored securely and never sent to the RS.
- [ ] Rotation is enabled if supported by the AS and required by the threat model.
- [ ] Reuse detection exists for rotated refresh tokens.
- [ ] Reuse response can revoke the token family/grant per policy.
- [ ] Absolute lifetime and inactivity timeout exist.
- [ ] Refresh tokens are bound to the appropriate client/grant/session.
- [ ] Tests exist for concurrent refresh and lost-response/retry cases.
- [ ] Do not log refresh requests/responses.

### 8.3. Revocation

- [ ] Single-token revocation and grant/session revocation exist as needed.
- [ ] Access token, refresh token, and token family revocation have clear semantics.
- [ ] Local logout is not confused with AS revocation.
- [ ] AS commits authoritative revoke state before reporting success.
- [ ] RS cache has a hard TTL and an invalidation path.
- [ ] Tests exist for revoking tokens while positive cache is still valid.
- [ ] Time from revoke to deny is measured across all relevant RSs.
- [ ] Plans exist for lost, delayed, duplicated, or out-of-order revoke events.
- [ ] Runbooks exist for revoke-all/session compromise.

## 9. Introspection Caching Checklist

Caching can reduce AS load and latency, but positive caching also introduces a delay window between revoke and deny.

- [ ] **MUST** Clear justification exists for enabling caching.
- [ ] **MUST** Positive TTL does not exceed token expiry.
- [ ] **MUST** Positive TTL meets the revocation freshness SLO.
- [ ] **MUST** Do not use sliding TTLs to keep tokens active indefinitely.
- [ ] **MUST** Cache keys do not contain raw tokens.
- [ ] **SHOULD** Use an HMAC fingerprint with a dedicated key to construct cache keys.
- [ ] **MUST** Distinguish issuer, audience/resource, and caller context when needed.
- [ ] **MUST** Cache inactive responses with a short, controlled TTL and never turn dependency errors into inactive.
- [ ] **MUST** Do not cache exceptions/timeouts as invalid token results.
- [ ] **SHOULD** Have invalidation events and idempotent event handling.
- [ ] **MUST** Deterministic behavior when the cache is unavailable.
- [ ] **MUST** Cache miss when the AS is unavailable must not create successful authentication.
- [ ] **SHOULD** Monitor hit ratio, stale decisions, evictions, and memory pressure.
- [ ] **MUST** Test races between revoke, cache fill, and concurrent requests.
- [ ] **SHOULD** Have a way to flush/invalidate caches during incident response.

### 9.1. Freshness Formula

If positive cache has a maximum TTL of T and event invalidation can be delayed by D, the time the RS continues accepting a token after revoke can be governed by remaining TTL, event lag, and in-flight requests. The system must measure actual worst-case behavior rather than treating the configured TTL as the guaranteed figure.

A simple objective can be expressed as:

\[
\text{revocation delay} \leq \text{freshness SLO}
\]

The SLO value must derive from risk and be proven via tests/telemetry. For high-risk operations, consider skipping positive caching or using stronger invalidation.

## 10. Replay Protection and Token Binding Checklist

- [ ] Clearly determine whether the system uses Bearer tokens or sender-constrained tokens.
- [ ] For Bearer tokens, acknowledge that stolen tokens can be replayed until expiration/revocation.
- [ ] TLS is used to protect tokens in transit.
- [ ] Access tokens do not appear in URLs or referrers.
- [ ] Clients do not send tokens to origins outside the allowlist.
- [ ] For appropriate risk, evaluate mTLS-bound access tokens.
- [ ] For public clients and appropriate use cases, evaluate DPoP.
- [ ] RS verifies proofs/bindings per the RFC and AS contract if used.
- [ ] DPoP proofs verify method, URI, timestamp, nonce, and replay per profile.
- [ ] mTLS certificate binding is verified at the right TLS termination boundary.
- [ ] Do not claim opaque tokens inherently provide replay protection just because they are unreadable.
- [ ] Tests exist for proof/token replay according to the chosen binding mechanism.
- [ ] Plans exist for certificate/key rotation and lost-key devices.

Sender constraints reduce the ability to use a stolen token independently, but do not replace expiry, scope, audience, revocation, or endpoint authorization.

## 11. Data and Secret Protection Checklist

### 11.1. Data at Rest

- [ ] Databases, caches, backups, and snapshots have data classifications.
- [ ] AS stores digest/HMAC lookup when appropriate.
- [ ] BFF stores token ciphertext if persistence is needed.
- [ ] Encryption uses AEAD and standard libraries.
- [ ] Keys are separated from ciphertext/databases.
- [ ] KMS policies restrict workloads and operations.
- [ ] Key versioning, rotation, and retirement plans exist.
- [ ] Exports, dumps, replicas, and support access are controlled.
- [ ] Retention/deletion policies exist for token metadata and audits.
- [ ] Backup restores are tested in an isolated environment.

### 11.2. Secrets and Workload Identity

- [ ] Client secrets/private keys are not hard-coded in source, images, or repos.
- [ ] Secrets are separated by service and environment.
- [ ] Use workload identity/secret managers when supported by the platform.
- [ ] Secret read permissions follow least privilege.
- [ ] Rotation/revocation processes exist for client credentials.
- [ ] Private keys/certificates have owners, expiry alerts, and rotation windows.
- [ ] Do not pass secrets on command lines or print environment variables to logs.
- [ ] Audit secret access and KMS decrypt operations.
- [ ] Procedures exist for when the secret store/KMS is unavailable.

### 11.3. Data Minimization

- [ ] Introspection responses return only claims needed by the RS.
- [ ] Do not put PII into tokens unless necessary.
- [ ] Subject/tenant references are restricted in logs/dashboards.
- [ ] Audit retention complies with privacy/legal policies.
- [ ] Do not use tokens or fingerprints as analytics identities outside security purposes.

## 12. Logging, Tracing, and Monitoring Checklist

- [ ] Redact Authorization headers at ingress, gateway, service, APM, and trace collectors.
- [ ] Redact access_token, refresh_token, client_secret, and cookies.
- [ ] Redact token endpoint form bodies and introspection request bodies.
- [ ] Verify across success, 4xx, 5xx, timeout, and exception paths.
- [ ] Do not log entire security principals if principals contain sensitive attributes.
- [ ] Have correlation IDs for investigation without needing raw tokens.
- [ ] Use HMAC fingerprints only when truly needed for correlation, with a dedicated key and bounded retention.
- [ ] Do not use tokens/fingerprints/subjects as high-cardinality metric labels.
- [ ] Monitor introspection latency, error rate, timeouts, and active/inactive ratio.
- [ ] Monitor 401, 403, and dependency 5xx separately.
- [ ] Monitor audience mismatches, scope denials, and mapping versions.
- [ ] Monitor cache hit/miss, stale decisions, and revoke propagation.
- [ ] Alert when introspection errors rise, AS latency spikes, or revoke freshness breaches the SLO.
- [ ] Have dashboards distinguishing token errors, authorization errors, and dependency errors.

### 12.1. Safe Log Example

~~~text
event=token_introspection
issuer=company-as
resource=orders-api
client_id=orders-bff
result=active
latency_ms=18
request_id=correlation-123
~~~

Do not log raw tokens, Authorization headers, or full responses. Only include subject references if required by an audit use case and permitted by data policy.

## 13. Resilience and Failure Semantics Checklist

- [ ] AS introspection endpoint has an SLO/availability objective.
- [ ] RS has short timeouts aligned with the request budget.
- [ ] Connection pools/concurrency are bounded to prevent resource exhaustion.
- [ ] Retries are bounded with backoff and jitter; do not unconditionally retry every error.
- [ ] Circuit breakers/bulkheads do not impact overall request processing.
- [ ] AS database/cache failures do not produce active responses.
- [ ] RS cache miss + AS unavailable does not fail open.
- [ ] Cached positive entries are used only within the freshness contract.
- [ ] Dependency unavailable is distinguished from invalid tokens in metrics and logs.
- [ ] API gateways do not turn 5xx introspection dependencies into fake 401s if that distorts operational semantics.
- [ ] Clients receive responses matching the API contract; internal AS details are not exposed.
- [ ] Tests cover AS latency, timeouts, connection resets, malformed responses, and 5xx.
- [ ] Load tests cover introspection with a cold token cache.
- [ ] Capacity plans exist for login bursts, refresh bursts, and revoke storms.
- [ ] Degraded-mode procedures exist and are approved by the security owner.

### 13.1. Error Distinction

| Situation | Meaning | Security Behavior |
| --- | --- | --- |
| Token inactive/invalid | AS confirms token is not active | Do not authenticate; typically returns 401 |
| Active but missing scope | Valid authentication, insufficient permissions | Deny authorization; typically returns 403 |
| Wrong audience | Token is not intended for this resource | Reject token for the resource |
| Introspection timeout/5xx | Unable to determine current state | Do not fail open; report dependency failure per API policy |
| Cache miss when AS unavailable | No fresh evidence to authenticate | Do not create an active principal |
| Positive cache still valid per SLO | Recent decision permitted for use | Accept only within hard freshness bounds |

## 14. Multi-Resource and Multi-Tenant Checklist

- [ ] Each RS has its own audience and policy.
- [ ] RS credentials are not granted broader access than necessary.
- [ ] AS authorizes introspection callers by resource/client context.
- [ ] Tokens intended for API A are not accepted by default at API B.
- [ ] Cache keys distinguish resource and issuer.
- [ ] Do not share authority mappings across resources with different semantics.
- [ ] Tenant context is verified from the AS or a trusted identity service.
- [ ] Repositories/queries enforce tenant boundaries.
- [ ] Cross-tenant access has negative tests.
- [ ] Admin cross-tenant capabilities have separate policy and audit.
- [ ] Revoke events are distributed to all relevant regions/RSs.
- [ ] DR/failover does not lose committed revoke states.
- [ ] Consistency tests exist for replica lag or slow event buses.
- [ ] Clear owners exist for each issuer, client, resource, and tenant policy.

## 15. Security Testing Checklist

### 15.1. Token Issuance and Validation

- [ ] Valid, active token with right audience and scope.
- [ ] Non-existent token.
- [ ] Token modified by one character.
- [ ] Expired token.
- [ ] Revoked token.
- [ ] Token from another issuer.
- [ ] Token with different audience or missing audience.
- [ ] Token missing scope.
- [ ] Token with unknown scope.
- [ ] Token with mistyped metadata or missing required fields.
- [ ] Token used by an unauthorized client.

### 15.2. Cache and Failure

- [ ] Positive cache TTL is less than or equal to the token's remaining lifetime.
- [ ] Revocation while positive cache is still valid.
- [ ] Delayed, duplicate, or out-of-order invalidation events.
- [ ] Cache unavailable.
- [ ] AS timeout, 5xx, connection reset.
- [ ] Cold cache under high load.
- [ ] Race between cache fill and revoke.
- [ ] Clock skew and near-expiry tokens.
- [ ] No fail-open path when exceptions occur.

### 15.3. Authorization and Domain

- [ ] Each endpoint checks minimum authority.
- [ ] Write scope does not implicitly grant read/approve unless specified by policy.
- [ ] Unknown scope grants no permissions.
- [ ] Different tenant is denied.
- [ ] Objects not belonging to the subject/tenant are denied.
- [ ] User tokens and client-credentials tokens follow the right policies.
- [ ] Role claims are not mapped without a contract.
- [ ] Async jobs and background tasks enforce necessary policies.

### 15.4. Leakage and Storage

- [ ] Synthetic tokens do not appear in application logs.
- [ ] Synthetic tokens do not appear in proxy/gateway logs.
- [ ] Tokens do not appear in APM/traces.
- [ ] Tokens do not appear in exception reports.
- [ ] Tokens do not appear in browser history/URLs.
- [ ] Tokens do not appear in localStorage/sessionStorage when using BFF.
- [ ] AS DB dumps do not contain raw tokens.
- [ ] BFF authorized-client dumps contain only ciphertext.
- [ ] Backups/snapshots contain no plaintext credentials.
- [ ] Unauthorized workloads cannot decrypt tokens.
- [ ] KMS rotation does not unexpectedly break handling of live tokens.

## 16. Deployment and Change Checklist

### 16.1. Before Deployment

- [ ] Security review of scope/audience matrix completed.
- [ ] Introspection endpoint, issuer, and RS credentials configured for the right environment.
- [ ] TLS certificate/hostname validation enabled.
- [ ] Secrets provisioned via secret manager/workload identity.
- [ ] Timeouts, pools, retries, and circuit breakers configured.
- [ ] Cache TTL and revocation freshness approved.
- [ ] Log redaction verified across every hop.
- [ ] Dashboards and alerts operational.
- [ ] Rollback plan and owners identified.
- [ ] Synthetic integration tests succeed.

### 16.2. When Changing Scope/Audience

- [ ] Identify affected clients and RSs.
- [ ] Update AS policy first or in a compatible sequence.
- [ ] Update RS mappings and test before issuing new tokens.
- [ ] Do not accidentally grant broader audiences.
- [ ] Check consent/approval for new scopes.
- [ ] Have a deprecation window for old scopes if needed.
- [ ] Monitor old tokens during the transition period.
- [ ] Have a plan to revoke old tokens or let them expire.
- [ ] Record policy version and review decision.

### 16.3. When Changing Keys/Client Credentials

- [ ] Have an overlap window for rotation if needed.
- [ ] Have a way to identify key versions.
- [ ] Test active tokens during rotation.
- [ ] Have a rollback/retirement plan for old keys.
- [ ] Rotate credentials of all affected workloads.
- [ ] Audit last usage of old credentials.
- [ ] Do not write keys/secrets into change tickets.

## 17. Periodic Operations Checklist

### Daily or Per Shift

- [ ] Check introspection availability, latency, and error rates.
- [ ] Check revoke freshness alerts and cache failures.
- [ ] Check abnormal 401/403/5xx errors.
- [ ] Check access log/telemetry redaction after deploys.
- [ ] Check expiring certificates/secrets if alerted.

### Weekly

- [ ] Review new clients, new scopes, and new audiences.
- [ ] Review introspection callers and client credential access.
- [ ] Review cache hit/miss, stale decisions, and AS capacity.
- [ ] Check token leakage findings and incident tickets.
- [ ] Check token/authorized-client cleanup and retention jobs.

### Monthly or Per Policy

- [ ] Review scope grants for least privilege.
- [ ] Review workload identity, KMS policies, and secret access.
- [ ] Review key rotation status and certificate lifecycle.
- [ ] Verify backup/restore and snapshot access permissions.
- [ ] Conduct token/session revocation drills and measure propagation.
- [ ] Review open exceptions/risk acceptances.
- [ ] Confirm operational owners and contacts for AS/RS/clients.

Frequency must be adjusted based on sensitivity, system changes, and compliance obligations.

## 18. Abbreviated Runbook When Token Compromise Is Suspected

1. **Contain:** restrict access to logs/tickets/artifacts containing credentials; stop further dissemination of copies.
2. **Identify:** use safe audit references to determine issuer, client, grant, subject/resource, and timeframe.
3. **Revoke:** revoke the token, refresh family, grant, or session according to blast radius.
4. **Invalidate:** clear BFF sessions and invalidate caches at gateways/RSs per defined mechanisms.
5. **Rotate:** rotate client secrets, private keys, or encryption keys if associated credentials/keys were exposed.
6. **Investigate:** review request/audit history to identify accessed resources and performed actions.
7. **Verify:** confirm relevant RSs reject the token within the freshness SLO.
8. **Recover:** reissue credentials through valid flows; require reauthentication/reauthorization when needed.
9. **Document:** record root cause, blast radius, timeline, owner, and remediation.
10. **Improve:** add tests/alerts/guardrails to prevent recurrence.

Do not copy raw tokens into incident channels. Use controlled token references/fingerprints; if evidence preservation is needed, follow the incident evidence handling policy.

### 18.1. Incident Closure Evidence

- [ ] Related tokens/grants/sessions revoked or expired.
- [ ] Refresh token family handled per policy.
- [ ] Positive caches invalidated or hard TTL expired.
- [ ] All relevant RSs reject the token.
- [ ] Related credentials/keys rotated if needed.
- [ ] Telemetry/tickets restricted or handled per retention/legal hold.
- [ ] No signs of unauthorized usage during the observation window.
- [ ] Root cause and remediation have owners/deadlines.

## 19. Assessment Report Template

~~~text
SYSTEM:
ENVIRONMENT:
ISSUER:
RESOURCE AUDIENCE:
REVIEW DATE:
REVIEWER:
POLICY VERSION:

GATE RESULT:
[ ] READY
[ ] NOT READY
[ ] READY WITH APPROVED EXCEPTIONS

MUST ITEMS:
PASS:
FAIL:
N/A:
EXCEPTION:

TOP RISKS:
1.
2.
3.

REMEDIATION:
- Finding:
  Owner:
  Due date:
  Compensating control:
  Evidence:

APPROVAL:
Security owner:
Service owner:
Operations owner:
Decision date:
~~~

Do not put real tokens or secrets into the template. Link evidence through an access-controlled change/testing management system.

## 20. Assessment Completion Criteria

A system is marked **READY** only when:

- All MUST gates have PASS evidence or validly approved exceptions.
- AS, clients, and RS have clear owners and contracts.
- Token issuance, introspection, audience, scope, expiry, and revocation are tested.
- Cache/failure behavior matches the freshness SLO and does not fail open.
- Tokens are protected in transit, storage, processing, and deletion.
- Browser/sessions and client credentials have appropriate threat models.
- Logs/traces/backups/KMS have been checked for leakage.
- Dashboards, alerts, runbooks, and revocation drills are in place.
- Residual risks have owners, deadlines, and compensating controls.
- Security owner and service owner approve the outcome.

**NOT READY** if any path accepts unverifiable tokens, bypasses audience/scope, extends past expiry, fails open on AS error, or leaks raw credentials without approved controls.

## 21. Standards and Reference Documents

- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): roles, grants, access tokens, and refresh tokens.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): Bearer token usage and security risks.
- [RFC 7009 — OAuth 2.0 Token Revocation](https://www.rfc-editor.org/rfc/rfc7009): revocation endpoint and revocation semantics.
- [RFC 7662 — OAuth 2.0 Token Introspection](https://www.rfc-editor.org/rfc/rfc7662): introspection request/response and active state.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): current OAuth security recommendations.
- [RFC 7636 — Proof Key for Code Exchange (PKCE)](https://www.rfc-editor.org/rfc/rfc7636): protecting the Authorization Code flow.
- [RFC 9449 — OAuth 2.0 Demonstrating Proof of Possession (DPoP)](https://www.rfc-editor.org/rfc/rfc9449): sender-constrained tokens and proof of possession.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [OWASP OAuth 2.0 Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/OAuth2_Cheat_Sheet.html): OAuth security considerations.
- [OWASP Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html): secret lifecycle management.
- [OWASP Cryptographic Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cryptographic_Storage_Cheat_Sheet.html): data encryption and key management.
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): session lifecycle and cookies.
- [Spring Security — OAuth 2.0 Resource Server, Opaque Token](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/opaque-token.html): introspection and opaque token configuration.
- [Spring Security — Authorization](https://docs.spring.io/spring-security/reference/servlet/authorization/index.html): authorities and authorization policies.
