# Token Introspection When Required by the Architecture

A resource server must determine whether an access token accompanying an API request is still valid and authorized to access the resource it protects. With opaque tokens, the resource server cannot read token contents directly to verify a signature or claims. In some architectures using JWTs, organizations also need to know whether a token was revoked or had its grant status changed prior to expiration. **Token introspection** allows the resource server to query the authorization server (AS) about a token's current status via a protected endpoint.

RFC 7662 defines the OAuth 2.0 Token Introspection protocol. The resource server sends the token to the introspection endpoint; the AS returns information about the token, including an `active` field indicating whether the token is currently active as evaluated by the AS. The resource server must still validate audience, scope, and business permissions before serving the request. Introspection is an input to access decisions, not a replacement for the API's full authorization logic.

In the `SECURITY_IDENTITY_ACCESS_MANAGEMENT_OAUTH2_OIDC` module, introspection is a useful architectural choice when centralized status checks are needed, opaque tokens are used, or revocation latency must be shortened. It also introduces an extra network call and depends on AS availability. Therefore, the choice must weigh revocation requirements, performance, reliability, and resource sensitivity. These principles apply broadly across web, mobile, and services, independent of Java, Spring, or a specific framework.

## 1. What Problem Does Token Introspection Solve?

An access token represents permissions granted to a client to access a resource server. The resource server must decide whether the token is valid in the current API context.

There are two common token categories:

- **Opaque tokens:** strings without a claim structure that the resource server can read and verify independently. The resource server typically needs to ask the AS or a token management system whether the token is valid.
- **JWT access tokens:** tokens carrying structured claims and a signature; the resource server can verify the signature, issuer, audience, and lifetime using trusted keys. However, local JWT verification does not by itself tell whether a token was revoked after issuance.

Introspection provides centralized status from the AS. It is particularly useful when:

- The AS issues opaque access tokens.
- The organization needs permission revocations to take effect sooner than JWT expiration.
- Permissions or account state may change while the token is still unexpired.
- The resource server needs token metadata managed by the AS, such as scope, subject, client, or audience.
- Multiple APIs must enforce a consistent source of token status.

Not every system needs introspection. If JWTs are short-lived, the risk of accepting a revoked token during its remaining lifetime is low, and the API can verify locally safely, calling the AS on every request may not provide commensurate benefit.

## 2. RFC 7662 and the Introspection Endpoint

RFC 7662 describes an endpoint that a resource server may call to query token status. This endpoint must be protected; the AS should return token details only to appropriately authenticated and authorized resource servers or clients.

The request typically uses HTTP POST with `application/x-www-form-urlencoded` content:

```http
POST /introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=<access-token>&token_type_hint=access_token
```

In this example:

- `token` is the token to inspect.
- `token_type_hint` is a hint regarding token type; this parameter is optional and is not proof of the token's actual type.
- The authentication credentials in the header represent the resource server calling the introspection endpoint. The specific authentication method depends on client registration and AS policy.

Do not send tokens in URL query strings. URLs frequently appear in access logs, proxy logs, browser history, or monitoring systems. Use TLS to protect requests and responses in transit, and configure logging so that tokens and introspection credentials are never recorded.

### The Introspection Endpoint Must Be a Trusted Endpoint

The resource server must obtain the introspection endpoint address from approved AS metadata or configuration. Never take the URL from an unverified token, client-sent headers, or arbitrary request parameters. If a resource server can be tricked into sending a token to an untrusted endpoint, the token can be leaked.

The resource server must also verify the AS identity over TLS and accept responses only from the configured endpoint. A JSON response containing `active: true` from an arbitrary server is not proof of a valid token.

## 3. Reading the Introspection Response

An RFC 7662 response is formatted as JSON. The most critical required field is `active`, a boolean indicating whether the token is currently active according to the AS.

Abbreviated example response for an active token:

```json
{
  "active": true,
  "scope": "orders.read orders.submit",
  "client_id": "orders-portal",
  "username": "user-184",
  "token_type": "Bearer",
  "exp": 1796385600,
  "iat": 1796382000,
  "sub": "user-184",
  "aud": ["https://orders.api.example"],
  "iss": "https://identity.example.com",
  "jti": "token-reference-7f31"
}
```

Fields beyond `active` are optional depending on RFC 7662 and AS capabilities. Common fields include:

| Field | Meaning | How the Resource Server Uses It |
| --- | --- | --- |
| `active` | Token is active as evaluated by the AS. | If `false`, reject the token. If `true`, proceed with remaining checks. |
| `scope` | Scopes bound to the token. | Compare against scopes required by the endpoint/action. |
| `client_id` | Client to which the token was issued. | Apply caller-application policies if needed. |
| `sub` | Subject represented by the token, if present. | Map to the appropriate identity/account. |
| `aud` | Resources or resource servers the token targets. | Confirm the current API is in the permitted audience. |
| `iss` | Issuer that issued the token, if returned. | Match against the configured trusted AS. |
| `exp` | Token expiration timestamp. | Reject expired tokens; handle bounded clock skew. |
| `iat` | Token issuance timestamp. | Support token age checks and investigation. |
| `nbf` | Not-before timestamp, if present. | Reject tokens prior to their effective time. |
| `token_type` | Token type, e.g., `Bearer`. | Enforce proper token usage. |
| `jti` | Token identifier, if present. | Support auditing or denylist checks per design. |

The AS may return additional claims or metadata per policy. The resource server should only use fields agreed upon in the integration contract; never infer permissions from claims with unclear provenance or undefined semantics.

### When `active` Is False

If the token does not exist, has expired, has been revoked, or is not considered valid by the AS for the introspection request, the AS may return `active: false`. The resource server must reject the token and must not attempt to decode or accept it via an unsafe fallback path.

Responses should not expose overly detailed reasons to untrusted callers. Non-existent, expired, or revoked tokens can be handled similarly at the API surface; operational details can be recorded in internal audit logs without logging the token.

## 4. `active: true` Does Not Mean the Request Is Permitted

`active: true` only indicates that the AS considers the token active. The resource server still has to determine whether the token is valid for the API and requested action.

A typical verification flow includes:

1. Verify the response comes from the trusted introspection endpoint over TLS.
2. Verify `active` is the boolean `true`; missing fields or wrong data types must be treated as invalid responses.
3. Verify `iss` if present in the response against the configured issuer.
4. Verify `aud` contains the current resource server identifier.
5. Verify `exp` and `nbf` if returned; apply small, bounded clock skew.
6. Verify token type and binding conditions if the system uses certificate- or key-bound tokens.
7. Verify scope or permissions matching the endpoint/action.
8. Verify business authorization such as resource ownership, tenant, account status, and data relationships.

For example, a token with `active: true` and scope `orders.read` may read orders, but cannot cancel an order if cancellation requires `orders.cancel`. Likewise, a token valid for the inventory API cannot be used at the payments API if the audience does not match.

## 5. Protecting the Introspection Endpoint and Authenticating the Resource Server

The introspection endpoint is a sensitive interface because it receives bearer tokens and can disclose metadata about tokens. The AS must authenticate the resource server calling the endpoint and constrain responses to what that resource server is allowed to inspect.

Key measures:

- **Client authentication:** register each resource server and require an appropriate authentication method, such as a protected client secret, `private_key_jwt`, or mTLS depending on AS capabilities.
- **Authorization:** allow a resource server to query only tokens within its permitted scope; do not allow arbitrary clients to probe tokens.
- **TLS:** protect requests/responses and verify server certificates.
- **Rate limiting:** limit call rates per client, token, and caller source to mitigate token probing or overload.
- **Response minimization:** return only the claims necessary for that resource server.
- **Audit:** record client ID, timestamp, outcome, and request ID; never log raw tokens or secrets.
- **Network controls:** restrict network access to the endpoint where architecture permits, but never treat network allowlists as a replacement for client authentication.

Do not share a single introspection credential across the entire system when per-resource-server credentials can be issued. If one API is compromised, separate credentials limit the blast radius and enable revocation without disrupting every service.

## 6. Introspection Flow Between Resource Server and AS

A typical flow:

```mermaid
sequenceDiagram
    participant C as OAuth client
    participant RS as Resource server
    participant AS as Authorization server
    C->>RS: API request + access token
    RS->>RS: Validate format and input policy
    RS->>AS: POST /introspect + token, resource-server authentication
    AS->>AS: Verify resource server and token status
    AS-->>RS: JSON response (active, scope, aud, exp...)
    RS->>RS: Check active, audience, scope, and business permissions
    RS-->>C: API response or 401/403
```

The resource server typically calls introspection over a backend-to-backend channel. The API-calling client is never allowed to request introspection on behalf of the resource server or dictate introspection outcomes via supplied data.

### Distinguishing 401 and 403

- Return `401 Unauthorized` when the token is missing, invalid, expired, revoked, or cannot be verified under the authentication policy.
- Return `403 Forbidden` when the token is valid but lacks the required scope/permission or fails resource access policies.

Error code selection must align with the API contract and avoid leaking sensitive information. Some systems return generic responses to avoid disclosing whether a resource exists.

## 7. Introspection vs. Local JWT Validation

These two approaches have different trade-offs and costs:

| Criterion | Introspection | JWT Local Validation |
| --- | --- | --- |
| Status check | Queries the AS for current status at introspection time. | Typically checks signature and claims locally; unaware of latest revocation state by default. |
| Request latency | Adds a network round trip unless cached. | Usually lower because the AS is not called per request. |
| AS dependency | Depends on the introspection endpoint and network, unless controlled caching is used. | Depends on periodic JWKS fetching/updates; can verify during temporary AS outages if keys are cached. |
| Opaque tokens | Suitable because the AS looks up status without the client needing to decode the token. | Cannot verify locally if the token lacks a structure/signature understood by the resource server. |
| Early revocation | Can reflect quickly if the AS updates state and caches are not overly long. | Tokens may remain accepted until `exp`, unless a denylist or supplementary status check exists. |
| Scalability | Adds load to the AS; requires caching, scaling, and rate limiting. | Verification load is distributed across resource servers; requires correct key and algorithm management. |

There is no single right choice for every system. Some architectures use local JWT validation for routine requests and introspection for sensitive APIs or opaque tokens. Any hybrid approach must be explicit, consistent, and never create a fallback path allowing invalid tokens to bypass checks.

### When Should You Choose Introspection?

Introspection is worth considering when:

- Opaque tokens are required by the AS.
- The organization requires centralized token status and early revocation reflection.
- Resources are high-risk and tolerate the cost of online status checks.
- User/client permissions or status change frequently.
- Multiple APIs need a single authoritative status decision from the AS.

Local JWT validation fits when low latency and independent operation are needed, access tokens have short TTLs, and the organization accepts the corresponding revocation window. If earlier revocation is needed with JWTs, introspection, a denylist, session versioning, or another status update mechanism can be added.

## 8. Caching Introspection Results

Calling the AS on every API request can introduce high latency and load. A resource server can cache introspection results, though caching delays awareness of revoked tokens.

Cache durations must balance trade-offs:

- Shorter TTLs update revocation status faster but increase requests to the AS.
- Longer TTLs reduce load and latency but may continue accepting tokens after the AS has revoked them.
- Caches must never live longer than the token's remaining lifetime.
- `active: false` results can be cached briefly to reduce repeated lookups of invalid tokens, though risks of false rejections when status changes as supported by the provider should be considered.
- Cache keys must be bound to issuer, resource server, and a secure token fingerprint; never write raw tokens into cache key logs or metrics.

For example, if an API requires a maximum revocation propagation time of around 30 seconds, positive result caches need a TTL and invalidation mechanism meeting that target. Specific numbers must derive from business requirements rather than applying a universal default.

### Never Cache Responses Past Token Expiration

If the introspection response includes `exp`, the cache TTL must not extend past the token's expiration timestamp. The resource server must also inspect `nbf` if present. When system clocks drift, use clock synchronization and bounded clock skew; never extend token lifetimes indefinitely to compensate for clock skew.

If the AS supports push events or back-channel revocation notifications, caches can be invalidated early. However, rely on events only when source authentication, retries, event ordering, and resilience are properly engineered.

## 9. Error Handling and AS Unavailability

Introspection is a network call and can experience timeouts, TLS errors, resource server authentication failures, HTTP 5xx errors, or malformed responses. Distinguish inactive tokens from an inability to verify tokens.

| Situation | Recommended Handling |
| --- | --- |
| `active: false` | Reject the token; require the client to obtain a valid credential via the proper flow. |
| Response missing `active` or wrong data type | Treat response as invalid and reject the request; log operational error. |
| HTTP 401/403 from introspection endpoint | Check resource server credentials/authorization; never interpret as a valid user token. |
| Timeout or AS 5xx | Apply fail-closed policy or use unexpired cache within approved risk boundaries. |
| TLS/certificate validation error | Never bypass TLS checks; abort introspection and report error. |
| Response issuer/audience mismatch | Reject response/token per trust contract. |
| Cache expires while AS is unreachable | Never extend cache indefinitely; decide based on defined sensitivity and availability targets. |

For financial APIs, healthcare data, or administrative operations, fail-closed is usually appropriate: if token status cannot be verified, do not execute sensitive actions. For low-risk content, organizations might permit using a very short recent-cache window if impact is assessed and clear limits exist. There is no universally safe fail-open rule for all resource types.

Never automatically skip verification and accept the token when introspection fails. That is a fail-open bug that turns an AS outage into an authorization bypass.

## 10. Performance and Scalability

Introspection adds a network hop and can become a bottleneck if every API request calls the AS. Measure latency, cache hit rates, endpoint errors, and load per resource server.

Operational practices:

- Use connection pooling and reasonable timeouts.
- Bound retries; use exponential backoff and jitter for transient errors, avoiding thundering-herd retries.
- Use circuit breakers to prevent overloading the AS when a resource server keeps sending requests to a failing endpoint.
- Cache results with TTLs matching revocation requirements.
- Scale the introspection endpoint according to resource server count and request rates.
- Rate-limit per resource server/client and per token fingerprint.
- Separate metrics for `active=false`, resource server auth errors, timeouts, HTTP 5xx, and invalid responses.
- Avoid logging raw tokens in traces, metric labels, or exceptions.

If an API gateway performs introspection on behalf of multiple backends, ensure the gateway does not verify the token once and then pass untrusted privilege headers that a client could spoof. Internal headers must be overwritten by the gateway, gateway-to-backend connections must be authenticated, and backends must trust only authenticated sources.

## 11. Data Protection and Preventing Token Leakage

The introspection request contains the actual access token being validated. Therefore, endpoints, proxies, tracing, and observability systems must be configured to avoid exposing the token.

- Send the token in the POST body per protocol; never put it in the URL.
- Use TLS and verify the AS certificate.
- Do not log request bodies or Authorization headers.
- Do not include tokens in exception messages, metric labels, distributed traces, or crash dumps.
- Minimize response claims to what is strictly required.
- Encrypt caches if they store sensitive data and restrict access permissions.
- Evict cache entries on logout/revocation events or credential revocation where supported.
- Never return raw introspection responses to end API clients; return only necessary business results.

If logs need to correlate across requests, use a request ID or a token fingerprint generated with a secure, practically irreversible mechanism; never use the original token as a correlation ID.

## 12. Example: Orders API Checking an Opaque Access Token

A web application receives an opaque access token from the AS to call the Orders API. Because the API cannot decode the token, it uses introspection.

1. Client sends `GET /orders/123` with the access token in the Authorization header over TLS.
2. Orders API sends the token to the introspection endpoint via POST while authenticating itself as the resource server.
3. The AS checks whether the token was issued, is unexpired, has not been revoked, and satisfies introspection policy.
4. The AS returns `active: true`, audience `https://orders.api.example`, and scope `orders.read`.
5. Orders API verifies that the audience matches, the scope suffices, and the user has permission to view order `123` within their tenant.
6. If all conditions pass, the API returns the data; if the token is inactive, it returns 401; if the token is active but lacks permission to read the order, it returns 403 per the API contract.
7. The user revokes the grant at the OP. The next introspection call after state updates returns `active: false`; the API rejects the token.

If the Orders API caches `active: true` results for 60 seconds, the token may continue to be accepted during the remaining cache lifetime. Therefore, the TTL must be chosen based on revocation targets and the risk level of order data.

## 13. Introspection Implementation Checklist

- [ ] Introspection is chosen due to opaque token requirements, centralized revocation state, or policies needing online checks.
- [ ] The introspection endpoint is obtained from trusted AS metadata/configuration.
- [ ] The resource server authenticates when calling the endpoint; per-service credentials are issued where appropriate.
- [ ] Tokens are sent via POST over TLS; never placed in URLs.
- [ ] Tokens or introspection credentials are never logged in logs, traces, metrics, or exceptions.
- [ ] Responses are checked for a valid boolean `active` field.
- [ ] When active, issuer, audience, lifetime, token type, scope, and business permissions are still checked.
- [ ] `active: true` is never treated as permission for every API operation.
- [ ] Caches use TTLs not exceeding token lifetime and meeting revocation goals.
- [ ] Clear policies exist for timeouts, AS 5xx, TLS errors, and cache expiration; no arbitrary fail-open behavior.
- [ ] Rate limits, retries, connections, and response claims are constrained to protect the AS.
- [ ] Metrics/audits track token status and endpoint health without exposing credentials.
- [ ] Tests cover token revocation, network errors, malformed responses, wrong-audience tokens, and missing scopes.

Token introspection enables a resource server to query the AS for an access token's current status, which is especially valuable for opaque tokens or architectures needing centralized revocation. For safe operation, the endpoint must be protected, responses must be verified and interpreted properly, caches must reflect revocation targets, and the resource server must still validate audience, scope, and business permissions before returning data.
