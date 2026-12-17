# Valid token, yet API returns 401 or 403

An access token may be issued successfully, pass JWT signature verification, and still be unexpired, yet the API still returns HTTP 401 or 403. This does not necessarily mean the Authorization Server (AS) issued the wrong token. The Resource Server (RS), API Gateway, or authorization layer may be enforcing a condition different from what the client assumed: audience, issuer, token type, scope, tenant, object-level permissions, or sender constraints.

When diagnosing, separate three questions: was the token issued by a trusted issuer; is the token intended for the API receiving the request; and does the subject/client have permission to perform that exact operation on that specific resource? A valid signature answers only part of the first question. An unexpired token does not prove the request is authorized.

## 1. Distinguishing 401 and 403

In HTTP semantics, the two status codes indicate two distinct categories of failure:

| HTTP status | Common meaning | First check |
|---|---|---|
| 401 Unauthorized | Request lacks valid authentication credentials or credentials were rejected. The server should send a `WWW-Authenticate` challenge. | `Authorization` header, scheme, token type, signature, issuer, audience, expiration, and sender proof. |
| 403 Forbidden | The server understood the request but refuses to authorize it due to insufficient permissions or policy restrictions. | Scopes, roles, tenant membership, ownership, resource policy, and business rules. |

The name "Unauthorized" for 401 is notoriously misleading: in practice it usually indicates credential authentication failure. 403 typically occurs after the system has identified the principal, yet the principal lacks permission to perform the action.

For OAuth Bearer Tokens per RFC 6750, common errors are:

| OAuth error | Typical status | Interpretation |
|---|---|---|
| `invalid_request` | 400 | Request submits the token with malformed syntax or uses multiple disallowed token transmission methods. |
| `invalid_token` | 401 | Token is expired, revoked, has an invalid signature, or is otherwise invalid or unacceptable. |
| `insufficient_scope` | 403 | Token is valid, but lacks sufficient scopes for the resource/action. |

A gateway or reverse proxy can also return 401/403 before the request reaches the application. Therefore, do not jump to conclusions from the status code alone; inspect response headers, error codes, and logs from the exact component that generated the response.

## 2. End-to-end diagnostic workflow

Move from the outermost layer inward, keeping the failing request constant and changing one variable at a time:

~~~text
Client request
     |
     v
Gateway / reverse proxy
     |
     v
Token extraction and scheme
     |
     v
Token validation
  - issuer / signature / time
  - audience / token type
  - introspection state
     |
     v
Sender constraint
  - DPoP / mTLS
     |
     v
Authorization
  - scope / role / tenant
  - object ownership / policy
     |
     v
API handler
~~~

Execution order:

1. Record method, path, timestamp, status, response headers, and correlation ID.
2. Identify the component returning the error: CDN/WAF, gateway, service mesh, or API.
3. Verify the client actually sends the expected access token and the right `Authorization` scheme.
4. Validate the token against the profile accepted by the API.
5. Check audience, scopes, tenant, and object-level permissions.
6. Check DPoP or mTLS if the token is sender-constrained.
7. Compare outcomes between the gateway and backend to locate the policy layer causing denial.
8. Modify configuration only after identifying the exact validation or authorization check that failed.

Never paste real tokens into tickets, chats, screenshots, or online JWT decoders. When sharing evidence, use redacted tokens or one-way fingerprints generated through a secure process.

## 3. Confirm the request actually sends the right token

A simple yet frequent bug is that the client sends the wrong token, a stale cached token, or a token meant for another API. Before analyzing claims, confirm:

- Is the `Authorization` header actually sent?
- Is there exactly one credential using the scheme required by the API?
- Did the client send an ID token instead of an access token?
- Was the token truncated, mis-URL-decoded, or wrapped in extra quotes or whitespace?
- Did any proxy strip, overwrite, or duplicate the `Authorization` header?
- Is the request hitting the right environment, host, API version, and route?
- Is the client using a token from another login session or another account?

Example with a Bearer token:

~~~http
GET /v1/orders/42 HTTP/1.1
Host: api.example.net
Authorization: Bearer <access-token>
~~~

Never send access tokens in the query string. URLs frequently end up in browser history, proxy logs, analytics, and `Referer` headers. Always use the `Authorization` header over TLS.

If the application handles multiple token types, verify where the token came from. An ID token is for the OIDC client to verify sign-in; an access token is for calling protected resources. Having the same issuer sign both does not make them interchangeable.

## 4. Reading response challenges and error codes

For Bearer tokens, `WWW-Authenticate` often provides the scheme and OAuth error. Example:

~~~http
HTTP/1.1 401 Unauthorized
WWW-Authenticate: Bearer realm="orders", error="invalid_token",
                  error_description="The access token expired"
~~~

Or:

~~~http
HTTP/1.1 403 Forbidden
WWW-Authenticate: Bearer error="insufficient_scope",
                  scope="orders.read"
~~~

Production responses may omit `error_description` or scope hints to avoid leaking policy details. Use internal error codes and correlation IDs to inspect server-side logs.

If the response lacks a challenge or uses a different format, the request may have been rejected by a gateway, WAF, or application middleware before OAuth handling. Inspect headers such as `Server`, gateway request IDs, and traces to pinpoint the response source; treat those headers as clues, not absolute proof.

## 5. Verifying issuer and signature

For JWT access tokens, the RS must fetch public keys from the JWKS bound to a trusted issuer, verify the signature with an allowed algorithm, and then validate claims. Being able to decode a JWT does not mean its signature is valid.

Check:

1. Does `iss` match the exact issuer configured for the API?
2. Does `kid` exist in the right issuer's JWKS?
3. Are key type, `use`, `alg`, and signing algorithm permitted by policy?
4. Does signature verification succeed?
5. Does the token match the profile/type accepted by the endpoint?
6. Is the RS accidentally using a JWKS cache from another issuer or environment?

Common failures:

- Client obtains a staging token and calls the production API.
- API still trusts an old issuer after configuration switched to a new issuer.
- JWKS cache has not updated with new keys after key rotation.
- `kid` collides across two issuers because the cache is keyed only by `kid`.
- API rejects an algorithm or key type not on its allowlist.
- A service accidentally uses an ID token validator for access tokens.

For opaque access tokens, do not decode the token looking for claims. The RS needs introspection per RFC 7662 or the system's defined state-verification mechanism.

## 6. Checking audience: is the token meant for this API?

Audience mismatch is a frequent reason a validly signed token receives a 401. The `aud` claim specifies the intended token recipient; the API must verify that `aud` contains the resource server identifier it represents.

Example:

~~~text
Access token:
  iss = https://identity.example.net
  aud = profile-api
  scope = profile.read

Request:
  GET https://api.example.net/orders/42

Orders API expects:
  aud = orders-api
~~~

The Orders API must reject a token meant for `profile-api`, even when the token is unexpired and validly signed. Never skip audience checks merely because two APIs trust the same issuer or because the request originates from an internal network.

Also check:

- Did the client request the right `resource`/audience in the authorization or token request?
- Does the AS map resource URIs to audience identifiers as expected?
- Does a gateway forward a token issued for the gateway down to a backend API?
- Does the token carry multiple audiences, and does the API policy accept that exact set?
- Does the API match audience exactly or use overly broad wildcards/substrings?

If multiple APIs must be called, request tokens scoped to each resource or use Token Exchange per AS policy. Never modify `aud` claims inside a JWT on the client.

## 7. Checking token timing and state

A token may be valid when the client receives it yet expire before the API processes the call. Compare the RS's current clock against these claims:

| Claim / state | What to verify |
|---|---|
| `exp` | Expiration timestamp; reject after this time, accounting for small policy-defined clock skew. |
| `nbf` | Token must not be accepted before this timestamp. |
| `iat` | Issuance timestamp; detect anomalous timestamps or tokens older than policy allows. |
| Introspection `active` | Whether the token is still active according to the AS. |
| Revocation/session state | Whether the token or grant was revoked or the session disabled. |

Clocks on the client, gateway, RS, and AS can drift apart. Synchronize server clocks against trusted time sources and configure bounded clock skew. Never widen clock skew excessively to mask broken NTP synchronization.

For opaque tokens or systems requiring rapid revocation, check the introspection cache:

- Is the cached positive response still fresh?
- Does the TTL exceed the revocation latency budget?
- Was the token revoked after the cache entry was populated?
- Were invalidation events dropped or delayed?
- Is the cache key namespaced by issuer, RS, and token type?

Introspection `active=true` only confirms the token is active in the context returned by the AS. The RS must still verify audience, scopes, and resource permissions.

## 8. Checking token type and profile

An API may reject a properly signed token because it is the wrong token type:

- An ID token sent to an API instead of an access token.
- An opaque access token treated as a JWT, or vice versa.
- A JWT access token whose `typ` header does not match the profile required by the API.
- A DPoP-bound token sent using the `Bearer` scheme.
- A token issued for a different protocol flow or resource.

The RS must explicitly define accepted token types/profiles. For JWT access tokens per RFC 9068, validators should follow the JWT access token profile rather than generic JWT rules. Never rely solely on the three-segment JWT shape to infer token type.

Do not use an ID token to call APIs merely because it contains `sub`, `email`, or role claims. APIs must receive access tokens with appropriate audiences and permissions.

## 9. Checking scopes and functional permissions

If the token passes authentication/validation yet the API returns 403, inspect granted permissions:

- Does the token contain the scope required by the endpoint?
- Is the scope represented via `scope`, `scp`, or a provider-specific claim?
- Does the API map scopes to internal permissions properly?
- Did the client request the right scope and did the AS actually grant it?
- Are scopes case-sensitive or prefixed with resource names?
- Does the endpoint require additional roles, permissions, or authorization details?

Example:

~~~text
Token scope:
  orders.read

Request:
  POST /orders/42/cancel

API requires:
  orders.cancel

Expected:
  403 Forbidden (insufficient authorization)
~~~

Do not confuse scopes requested in the authorization request with scopes actually granted in the token/response. The RS must rely strictly on verified permissions inside the credential. If the AS down-scoped the grant, the client must adapt to what was actually issued.

Scopes typically describe functional capabilities; they do not automatically authorize every record. `orders.read` does not mean a user can read orders belonging to every customer or every tenant.

## 10. Checking roles, tenants, and object-level permissions

A token with the right audience and scope can still receive 403 due to business-layer authorization policies:

- User lacks membership in the target tenant.
- Membership was revoked while the token still carries stale claims.
- Role is insufficient for an administrative action.
- User is not the owner of the target object.
- The order belongs to another organization.
- The resource is in a state that forbids the operation.
- An ABAC policy requires attributes such as region, risk level, time window, or approval state.

Verification workflow:

1. Extract the principal from the verified token.
2. Determine the tenant from an authoritative source; never trust a caller-asserted tenant ID.
3. Load current membership/roles if required by policy.
4. Identify the specific resource and its tenant/owner.
5. Evaluate scopes, roles, relationships, and business rules.
6. Log the denial reason in audit logs with minimal necessary data.

Example token:

~~~json
{
  "iss": "https://identity.example.net",
  "sub": "user-42",
  "aud": "orders-api",
  "tenant_id": "tenant-acme",
  "scope": "orders.read"
}
~~~

If a request tries to read an order belonging to `tenant-northwind`, the API must deny it unless a verified policy allows cross-tenant access. A tenant claim never replaces per-object authorization checks.

## 11. Checking DPoP or mTLS sender constraints

An access token may be bound to a DPoP key or an mTLS client certificate. In that case, a valid signature and audience are not enough; the request must prove it is sent by the sender holding the bound key/certificate.

### DPoP

Check:

- Client sends `Authorization: DPoP <token>` as required, not `Bearer`.
- The `DPoP` header contains a fresh proof JWT for the request.
- Proof signature verifies against its embedded public JWK.
- Access token `cnf.jkt` matches the thumbprint of the public key in the proof.
- `htm` matches the HTTP method.
- `htu` matches the normalized target URI.
- `iat`, `jti`, and `nonce` satisfy anti-replay policies.
- `ath` matches the hash of the access token.

A stale proof or a proof generated for another URI can cause the API to reject the request even when the token is unexpired. When the server returns `use_dpop_nonce`, the client must generate a new proof with the current nonce and a new `jti`.

### Mutual TLS

For mTLS-bound access tokens, the RS/gateway must verify the client certificate in the TLS connection and match it against the token's certificate confirmation claim per profile. If TLS terminates at a proxy, a secure trust-boundary mechanism must forward the certificate identity; never trust certificate headers sent directly by Internet clients.

Never automatically downgrade sender-constrained tokens to `Bearer` when a proof or certificate is missing. Falling back defeats sender binding.

## 12. Checking gateways, reverse proxies, and service meshes

Requests can be rejected before reaching the API:

- Gateway expects a different audience than the backend.
- Gateway validates the token successfully but fails to forward the `Authorization` header.
- Proxy strips headers missing from an allowlist.
- Gateway rewrites the `Bearer`/`DPoP` scheme improperly.
- Service mesh requires mTLS workload identity while the client calls directly.
- Route mapping sends the request to a different service or environment.
- Policies at the gateway and backend disagree.

Compare traces at every hop:

| Hop | What to record |
|---|---|
| Edge/WAF | Status, rule ID, request ID, whether blocked before authentication. |
| API Gateway | Token validator result, issuer/audience decision, route, header forwarding result. |
| Service mesh | Workload identity, mTLS status, authorization policy. |
| Resource Server | Token profile, principal, scope/permission decision, resource policy. |

Do not log raw tokens at any hop. Use securely generated token fingerprints, issuer IDs, `kid`, correlation IDs, and coded validation reasons.

If the gateway verifies the token yet downstream never receives the `Authorization` header, the backend may return 401. If the gateway skips audience checks while the backend enforces them properly, the request can pass the gateway and fail at the backend. Pinpoint the exact layer emitting the status code.

## 13. JWKS cache and key rotation

JWT validation can start failing after the AS rotates signing keys:

- New tokens use a `kid` absent from the JWKS cache.
- RS retains a stale JWKS too long.
- AS removes an old public key before tokens signed with it expire.
- Cache is namespaced under the wrong issuer.
- JWKS fetch fails and the application overwrites a good cache with an empty response.

Check:

1. Does `kid` in the JWT exist in the verified issuer's JWKS?
2. What are the cache age and timestamp of the last successful refresh?
3. What `Cache-Control`, `ETag`, or `Last-Modified` headers did the JWKS response include?
4. Was there a key rotation event or announcement?
5. Does an unknown `kid` trigger a controlled refresh?
6. Do the public key's type, `use`, and algorithm match?

If `kid` is unknown, perform a single controlled JWKS refresh from the trusted source; if still not found, reject the token. Never fetch keys from URLs supplied by an unverified JWT and never brute-force all keys ignoring `kid`.

## 14. Introspection and token status caching

For opaque tokens or tokens requiring centralized status checks, the API may call an introspection endpoint. If introspection returns `active=false`, the token must be rejected. If the endpoint times out, never treat a timeout as `active=true`.

If a token was recently revoked yet the API still accepts it, check:

- Positive introspection cache TTL.
- Remaining `exp` relative to TTL.
- Whether invalidation events are emitted and received.
- Whether the cache key properly includes issuer, RS, and token fingerprint.
- Whether the API reuses cache entries across different clients/resources.
- Whether the RS falls back to local validation when introspection fails without a policy allowing it.

A positive cache TTL establishes a practical lower bound on revocation latency. If rapid revocation is required, lower the TTL or use event-driven invalidation/online checks. Never cache positive responses longer than the revocation SLA.

## 15. Common error classification table

| Symptom | Likely cause | Remediation |
|---|---|---|
| 401, no `Authorization` header | Client did not send token or proxy stripped header. | Check client request and header forwarding. |
| 401, `invalid_token` | Expired token, invalid signature, wrong issuer/audience, or revoked. | Check each validation condition and token status. |
| 401 only in production | Different issuer/audience/environment or JWKS. | Compare production config against redacted token claims. |
| 401 after key rotation | Stale JWKS cache or unknown `kid`. | Perform controlled JWKS refresh; check overlap window. |
| 401 with DPoP token | Wrong scheme, missing/invalid proof, `ath`/`htu`/`htm`/`nonce` mismatch. | Generate a fresh proof and verify key binding. |
| 401 at gateway with no backend logs | Rejected by gateway/WAF. | Check gateway request ID and policy logs. |
| 403 with `insufficient_scope` | Insufficient granted scopes. | Identify scopes required by endpoint vs. permissions in token. |
| 403 for one tenant only | Wrong membership, tenant mapping, or resource data. | Check tenant context and current membership. |
| 403 for one object only | Ownership/relationship or business state. | Check object-level authorization. |
| 403 despite right scope | Role, ABAC policy, client permission, or sender constraint. | Inspect authorization engine decision logs. |
| Intermittent 401/403 | Stale caches, instance drift, clock skew, or inconsistent policies. | Compare nodes, cache versions, clocks, and configuration. |
| Token active yet API rejects | Active does not imply right audience/scope/resource. | Continue checking token claims and authorization. |

## 16. Scenario-based diagnostic examples

### Scenario A: valid JWT with wrong audience

Token passes signature validation and is unexpired:

~~~json
{
  "iss": "https://identity.example.net",
  "aud": "profile-api",
  "scope": "profile.read",
  "exp": 1796400000
}
~~~

The request calls the Orders API. This is an audience failure, not a scope failure. The Orders API returns 401 `invalid_token` per policy because the token was not issued for it. The fix is to request a token for the right resource/audience, never to add `orders.read` on the client side to a wrong-audience token.

### Scenario B: right audience, missing scope

~~~json
{
  "iss": "https://identity.example.net",
  "aud": "orders-api",
  "scope": "orders.read",
  "exp": 1796400000
}
~~~

The client calls `POST /orders/42/cancel`, which requires `orders.cancel`. The token targets the right API yet lacks functional permission; the API returns 403. Verify whether the client is allowed to request that scope, whether the user holds the right consent/role, and whether the AS actually grants that scope.

### Scenario C: right scope, wrong tenant

The token has `aud=orders-api` and `scope=orders.read`, yet the token's tenant is `tenant-acme` while the order belongs to `tenant-northwind`. The API rejects with 403 per tenant/object policy. Never alter the tenant ID in the request or token to bypass the check.

### Scenario D: DPoP-bound token sent as Bearer

The access token has confirmation `cnf.jkt`, yet the client sends:

~~~http
Authorization: Bearer <access-token>
~~~

The API requires the `DPoP` scheme and corresponding proof. The request is rejected even though the access token is unexpired. The client must send `Authorization: DPoP` together with a fresh DPoP proof signed by the token-bound key.

### Scenario E: revoked opaque token still cached as active

The AS revoked the grant, yet the RS serves from a positive introspection cache whose TTL has not expired. Requests may still be accepted during the cache window. Inspect revocation SLA, cache invalidation, and TTL; for sensitive APIs, use short cache TTLs or online status checks per policy.

## 17. Collecting logs and evidence safely

To diagnose without exposing credentials, logs should record:

- UTC timestamp and node clock offset.
- Correlation ID/trace ID and gateway request ID.
- HTTP method, route template, and status.
- Component producing the response.
- Configured issuer ID, expected audience, and match outcome.
- `kid`, token type/profile, and validation error code.
- Scope/role/tenant/object authorization outcome as a decision code.
- DPoP/mTLS validation result if applicable.
- JWKS/introspection cache hit, age, and version.
- Active policy/configuration version.

Do not log:

- Raw access tokens, refresh tokens, or ID tokens.
- Full `Authorization` headers.
- Private keys, client secrets, or certificate private material.
- Complete DPoP proofs or introspection requests containing tokens.
- Unnecessary PII in error descriptions.

When correlating a token across logs, use an HMAC fingerprint keyed with a dedicated logging secret rotated per policy. Never use unkeyed hashes if tokens have low entropy or could be guessed.

## 18. Incident handling procedure

When an API returns 401/403 in production:

1. Record timestamp, endpoint, method, status, request ID, and resolved tenant.
2. Determine whether the response came from edge, gateway, service mesh, or RS.
3. Verify the client sends the right access token and scheme.
4. Verify issuer, signature, audience, token type, and timing.
5. Check introspection/revocation state if used by the system.
6. Check DPoP/mTLS binding if tokens are sender-constrained.
7. If the token is valid for the API, check scopes, roles, tenant membership, and object permissions.
8. Compare policy/configuration across instances for drift.
9. Apply the minimal necessary fix and retest with redacted requests.
10. Document root cause, impact, remediation, and regression tests.

Never broaden scopes or disable audience validation as a blanket hotfix. Never open access to all tenants or all clients just to make requests succeed. If new permissions are needed, changes must go through proper authorization/consent workflows.

## 19. Regression testing

After remediation, test both allowed and denied cases:

| Test | Expected result |
|---|---|
| Access token with right issuer, audience, lifetime, and scope | Request succeeds if object policy permits. |
| No token sent | 401 with appropriate challenge. |
| ID token sent to API | 401; API does not treat ID tokens as access tokens. |
| Access token with wrong audience | 401. |
| Expired or not-yet-valid token | 401. |
| Revoked/inactive token | 401 per policy. |
| Token with right audience, missing scope | 403. |
| Token with right scope, wrong tenant | 403. |
| Subject lacks permission on object | 403, or response hiding object existence per policy. |
| DPoP-bound token missing proof/wrong key | Rejected; no fallback to Bearer. |
| mTLS-bound token with different certificate | Rejected. |
| JWKS cache missing new key | Bounded refresh; accepted only after verifying trusted key. |
| Introspection timeout with expired cache | Never treated as active. |
| Gateway drops `Authorization` forwarding | Caught in trace and fixed in header config. |

Tests should exercise both the full path through gateways/proxies and direct RS calls in authorized test environments. Never use real production tokens in test fixtures.

## 20. Common diagnostic mistakes

| Wrong fix | Why it is dangerous | Right approach |
|---|---|---|
| Decoding JWT and concluding it is valid | Does not verify signature or issuer. | Verify signature and all claims per profile. |
| Seeing `exp` is valid and letting it pass | Token may have wrong audience, type, or be revoked. | Verify issuer, audience, type, state, and authorization. |
| Widening clock skew to clear 401s | Extends acceptance window for invalid tokens. | Fix time synchronization and keep skew small and bounded. |
| Adding broad scopes to all tokens | Over-privileges tokens and hides policy bugs. | Determine least-privilege permissions for the endpoint. |
| Disabling audience validation | Lets tokens for other APIs cross boundaries. | Fix resource/audience in token issuance flow. |
| Trusting tenant ID from request | Enables cross-tenant access. | Use verified tenant context and membership. |
| Falling back from DPoP/mTLS to Bearer | Bypasses sender constraints. | Reject request and fix client proof/certificate. |
| Logging tokens to debug | Credentials can leak through logs/monitoring. | Use fingerprints and redacted error codes. |
| Fixing only the gateway, ignoring RS | Downstream may still be called directly or drift out of sync. | Verify at every RS and trust boundary. |
| Failing open on introspection errors | Tokens in unknown state may gain access. | Apply approved outage policy; prefer fail-closed for sensitive APIs. |

## 21. Quick on-call checklist

When handling a "valid token, yet API returns 401/403" ticket, confirm:

- [ ] Identified the component returning the status code.
- [ ] Captured method, route, timestamp, request ID, and `WWW-Authenticate`.
- [ ] Client sends the right access token and right scheme.
- [ ] Token is not an ID token or token from another flow.
- [ ] Issuer and signature verified against trust configuration.
- [ ] Audience matches the API/resource exactly.
- [ ] Token type/profile matches expectations.
- [ ] `exp`, `nbf`, clock skew, and revocation status are valid.
- [ ] JWKS cache/`kid`/key rotation is not causing errors.
- [ ] Introspection cache does not retain stale state beyond revocation budget.
- [ ] DPoP or mTLS proof/certificate matches token if applicable.
- [ ] Scopes/roles/permissions suffice for the endpoint.
- [ ] Tenant membership and object-level permissions are valid.
- [ ] Gateway/proxy/service mesh does not strip headers or enforce conflicting policies.
- [ ] Logs contain no tokens or secrets.
- [ ] Regression tests ran for both passing and failing cases.

## 22. Principles to remember

1. 401 usually means unacceptable credentials; 403 usually means insufficient permissions. Identify the component returning the error before changing anything.
2. A valid signature and unexpired token do not prove the token was issued for the current API.
3. The RS must verify issuer, audience, token type/profile, and timing.
4. ID tokens are for OIDC clients; access tokens are for protected resources.
5. `insufficient_scope` typically leads to 403; requested scopes do not equal granted scopes.
6. The right scope is still insufficient if role, tenant membership, ownership, or object policy denies access.
7. DPoP/mTLS-bound tokens require matching proofs or certificates; never fall back to Bearer.
8. JWKS and introspection caches can cause intermittent errors or revocation lag.
9. Gateways, proxies, and service meshes can emit 401/403 before requests reach the API.
10. Diagnose with correlation IDs, error codes, and redacted logs; never put real tokens into tickets or logs.

An access token is truly suitable only when issued by a trusted issuer, targeted at the right resource, currently valid, of the right credential type, and satisfying any sender-binding requirements. Even then, the API must evaluate scopes, roles, tenants, and per-object permissions. Separating these verification layers pinpoints the exact cause of 401/403 responses without weakening security policies to mask errors.
