# Token Introspection and the Active State

A resource server needs to know whether an access token sent by a client is still accepted by the authorization server. Checking signatures and expiration may be sufficient for some JWTs, but it does not always reflect the latest revocation status. Token introspection provides a way for a resource server to ask the authorization server about a token's current state.

In OAuth 2.0, introspection is especially useful for opaque tokens because the resource server cannot read and verify the token itself. It can also be used with JWTs when the system requires centralized state checks, such as after a user logs out or a token is revoked. This lesson focuses on the introspection protocol per RFC 7662 and the meaning of the `active` field in responses.

## 1. What Problem Does Token Introspection Solve?

An access token is a credential sent by a client to a resource server to access resources. The resource server must determine whether the token was issued by a trusted issuer, is still valid, is intended for the current API, and carries sufficient permissions for the operation.

For signed JWTs, the resource server can verify the signature and claims such as `iss`, `aud`, and `exp` using trusted public keys. This reduces network calls and continues working if the authorization server is temporarily unreachable. However, a signed JWT can still be within its `exp` window after a user logs out, an administrator locks the account, or the authorization server revokes the token. If the resource server only verifies locally, that state change may not yet be reflected.

For opaque tokens, the resource server has no claim structure to verify on its own. It must ask the authorization server or a trusted state service. Introspection standardizes how a token is submitted and how its state response is returned. The authorization server can check its token store, revocation status, expiration, and issuance policy before replying.

Introspection does not replace API authorization checks. An `active: true` status indicates that the authorization server currently considers the token active under its policy. The resource server must still determine whether the token is intended for that API, has the required scopes, and satisfies business rules.

## 2. Introspection Endpoint per RFC 7662

The authorization server publishes an introspection endpoint. Authorized resource servers call this endpoint and authenticate themselves using a method supported by the authorization server, such as client authentication via a secret or configured key/certificate mechanism. The endpoint must be protected with TLS and should not be open for arbitrary clients to query token state.

According to RFC 7662, the resource server sends an HTTP POST request with `application/x-www-form-urlencoded` content. The `token` parameter is required; `token_type_hint` is optional and only hints at the token type to help the authorization server look it up faster.

Illustrative request example:

```http
POST /oauth2/introspect HTTP/1.1
Host: identity.example.com
Authorization: Basic <resource-server-credentials>
Content-Type: application/x-www-form-urlencoded

token=opaque-or-jwt-token-value&token_type_hint=access_token
```

`token_type_hint` is not proof of token type and must not be used to bypass verification. The authorization server may use this hint to choose where to look up the token; if not found via the hint, it must still handle the token appropriately across supported token types. Do not send access tokens in query strings because URLs frequently appear in logs, browser history, and monitoring systems.

The resource server must be identified and authorized by the authorization server to introspect. Client authentication of a resource server differs from end-user authentication: the resource server is proving its service identity as an authorized caller asking about token state. These credentials must be managed as service secrets or keys and must never be shared with ordinary client applications.

## 3. Reading the `active` Field

An introspection response is a JSON object. The `active` field is required and is a boolean:

```json
{
  "active": true,
  "scope": "orders:read orders:cancel",
  "client_id": "web-storefront",
  "token_type": "Bearer",
  "exp": 1796386600,
  "iat": 1796383000,
  "sub": "user-8f31a2",
  "aud": ["https://api.example.com/orders"],
  "iss": "https://identity.example.com/",
  "jti": "9b2b1f7d-2b8d-4a36-a0c7-5d37b49f19a2"
}
```

In this example, `active: true` means the authorization server currently considers the token active. The remaining fields are additional information that may be returned when the token is active and the authorization server's policy permits disclosure. They may include:

| Field | Meaning | How the Resource Server Uses It |
|---|---|---|
| `scope` | Granted scopes, typically a space-delimited string | Check required permissions for the operation |
| `client_id` | OAuth client that requested the token | Apply policies per calling application |
| `token_type` | Token type, e.g., `Bearer` | Determine how the token is used |
| `exp` | Expiration time in Unix time, in seconds | Limit token acceptance window |
| `iat` | Issuance time in Unix time, in seconds | Check freshness and support tracing |
| `nbf` | Time before which the token is not valid, if returned | Reject token before this time |
| `sub` | Subject represented by the token | Identify principal and check resource ownership |
| `aud` | Resource server or audiences granted the token | Confirm the token is intended for the current API |
| `iss` | Authorization server that issued the token | Confirm expected issuing source |
| `jti` | Token identifier | Support reconciliation or status checks per policy |

Additional fields do not override `active`. For example, having a future `exp` in the response is not sufficient to conclude the token is active if `active` is `false`. Conversely, `active: true` does not automatically grant access to every API. The resource server must check audience, scope, and its own policies after confirming status.

If the token is inactive, unknown, expired, or revoked, the response typically takes a minimal form:

```json
{
  "active": false
}
```

The authorization server does not need to disclose a specific reason, because details such as whether a token existed or was revoked could be useful to an attacker. The resource server normally only needs to know that the token is not accepted.

## 4. What Exactly Does `active` Mean?

RFC 7662 requires the authorization server to report whether the token is currently active. The exact determination depends on the implementation and data managed by the authorization server. A reasonable interpretation is that the token was issued by this authorization server, has not been revoked, and is still within its validity window.

The authorization server may return `active: false` in cases such as:

- The token is not found or was not issued by this issuer.
- The token has expired or has not yet reached its valid start time.
- The token was revoked at the request of the user, client, or administrator.
- The associated session, grant, or state was disabled per authorization server policy.
- The token no longer meets conditions for use in the current introspection context.

The active state is the authorization server's evaluation at the time the request is processed. It does not necessarily mean the user is actively interacting with the app, the browser is still open, or the account is permanently logged in. For instance, an access token may remain active even after the user closes their browser if closing the browser does not alter token state at the authorization server.

Some systems may apply policies based on the calling resource server. Therefore, the resource server must be accurately authenticated and the authorization server needs to know which service is requesting introspection. If a token is not permitted for the current API, the authorization server may return inactive per policy or return audience details for the resource server to check itself. Both sides must agree on this behavior in their integration contract.

## 5. How Resource Servers Use the Result

A typical processing flow can proceed as follows:

1. The client sends the access token to the API over HTTPS, typically in the `Authorization: Bearer` header.
2. The API extracts the token from the request and calls the introspection endpoint using its authorized service identity.
3. The authorization server authenticates the resource server, looks up the token, and returns a JSON response.
4. The API requires `active` to be boolean `true`. If `false`, the API rejects the request as invalid credentials.
5. If the token is active, the API checks audience, scope, subject, tenant, and required claims per contract.
6. The API proceeds to check resource-level and business-level permissions before executing the operation.

For example, an orders API requires scope `orders:cancel` to cancel an order. If introspection returns `active: true` but `scope` only contains `orders:read`, the token still lacks sufficient permissions. The API should return 403 for requests denied due to missing permissions. If `active: false`, the token is not accepted and the API typically returns 401.

Do not simply check `active` and ignore other claims. When the response includes `aud`, the resource server must confirm the audience includes its own API. If the system requires a specific issuer, verify `iss`. Scopes must be parsed according to the agreed format; tenant and subject claims must be used consistently when accessing data. Checking token status and making authorization decisions are two consecutive parts of protecting an API.

A successful introspection endpoint response is typically HTTP 200 with JSON containing `active`. `active: false` is a valid query result, not a resource server authentication error. If the resource server fails to authenticate with the endpoint or is not authorized to introspect, the authorization server may return HTTP errors such as 401 or 403. If the endpoint is unreachable due to a network error or timeout, the resource server has no status result and must act according to a predefined availability policy.

## 6. Introspection for JWT vs. Opaque Tokens

Introspection can apply to both opaque tokens and JWTs, though the benefits and costs differ:

| Criterion | Local JWT Verification | Introspection |
|---|---|---|
| Token data | Resource server reads claims after verifying signature | Authorization server looks up and returns status plus permitted metadata |
| Opaque tokens | Cannot be self-verified without another lookup mechanism | Well suited because the resource server needs no knowledge of token structure |
| Per-request latency | Lower; no call to issuer on every request | Adds a network round-trip unless cached |
| Revocation state | Typically reflected only after expiration unless denylist or extra mechanism exists | Can reflect the latest state managed by the authorization server |
| Service dependency | Can operate when issuer is temporarily unreachable if valid keys are already cached | Depends on availability of introspection endpoint or valid cached results |

For JWTs, introspection is useful when the system needs centralized revocation state or wants to apply a single verification interface across multiple token formats. If a resource server only verifies JWTs locally, token revocation typically requires short TTLs, a `jti` denylist, session state checks, or another mechanism. A JWT signature does not automatically update when the authorization server revokes a token.

For opaque tokens, introspection is a common way for resource servers to determine whether a token is still valid and obtain information needed for authorization. Opaque tokens are not less secure; they simply do not expose a structure that the resource server can decode itself.

## 7. Caching Results and Revocation Latency

Calling introspection on every request gives the resource server the freshest state the authorization server can provide, but increases latency and endpoint load. Many systems cache results for a short period. Caching reduces call volume but introduces a delay between when a token is revoked and when every resource server stops accepting that token.

For example, if an API caches an `active: true` result for 60 seconds, a token revoked immediately after a successful introspection call can still be accepted by the API for the remainder of the cache window. Therefore, cache TTL must be based on risk level and the maximum revocation window committed by the system.

Common implementation principles:

- Limit active result cache time to the permitted revocation window; do not cache longer than the remaining time until `exp` if the response provides that expiration.
- Consider not caching or caching very briefly for sensitive operations such as credential changes, payments, or permission administration.
- If caching inactive results, use an appropriate TTL to avoid holding stale negative state too long after a new token or valid recovery scenario.
- Use a hash of the token as the cache key rather than storing raw tokens. Do not write tokens to logs, metric labels, or traces.
- Delete or invalidate related caches when receiving trusted revocation events if the system has a state-push mechanism.
- Monitor cache hit rates, introspection latency, timeouts, resource server authentication errors, and inactive token counts without exposing token values.

Caching must not turn a stale result into an indefinitely valid decision. If the system requires near-immediate revocation, reduce cache TTL or use a mechanism to propagate revocation events to resource servers. Clearly define the maximum window for accepting a token after revocation in the operational design.

## 8. Availability and Handling Introspection Failures

Introspection introduces a network dependency between the resource server and the authorization server. When the endpoint fails, the API must decide whether to continue processing requests. This decision must be based on resource sensitivity and token revocation commitments.

For sensitive APIs, a fail-closed policy is generally appropriate: if token status cannot be confirmed and no valid cached result exists, the API temporarily rejects the request. This can reduce availability during an authorization server outage, but avoids accepting tokens whose current state cannot be verified.

Fail-open allows the API to fall back to stale results or another verification mechanism when introspection fails. This increases service availability but risks accepting revoked tokens. If fail-open is considered, bound its duration, restrict the types of operations allowed, and explicitly document the risk; never use it as a default fallback for every API.

To reduce outage impact, use short timeouts, connection pooling, circuit breakers, rate limits, and TTL-bounded caches. These mechanisms must not create a situation where endpoint errors cause the API to accept unverified tokens. When a circuit breaker opens, the system must still follow its fail-closed policy or an approved fallback.

## 9. Protecting the Introspection Endpoint

The introspection endpoint is a sensitive interface because callers can submit tokens to discover state and receive related metadata. If exposed to unauthorized parties, attackers can use it to test stolen tokens or gather information about users and clients.

Required safeguards:

- Only allow registered and authorized resource servers to call the endpoint; use strong client authentication supported by the system.
- Enforce HTTPS, verify server certificates, and never pass tokens in URLs or unencrypted channels.
- Apply least privilege: each resource server should only be allowed to introspect tokens or audiences it needs to process.
- Rate-limit and monitor anomalous behavior to mitigate token probing and endpoint abuse.
- Return the minimum metadata required. For inactive tokens, avoid disclosing detailed reasons or subject information.
- Protect resource server credentials, rotate secrets/keys per procedure, and never share credentials across environments.
- Do not log tokens or full responses containing personal data. If correlation is needed, use correlation IDs or appropriate hashes.

## 10. Distinguishing Introspection from Revocation

Introspection and revocation are related but perform two different tasks:

| Mechanism | Question Answered | Primary Action |
|---|---|---|
| Introspection (RFC 7662) | Is the token currently active? | Read token state and metadata |
| Revocation (RFC 7009) | Can this token be invalidated? | Send a request to the authorization server to revoke the token |

Resource servers typically call introspection to decide whether to accept a token for the current request. Clients or authorized components call the revocation endpoint to ask the authorization server to revoke a token. Calling introspection does not revoke a token; sending a revocation request does not automatically clear existing status caches across every resource server. The system must coordinate cache TTLs, authorization server state, and cache update mechanisms to achieve the desired revocation time.

## 11. Integration Checklist

Before putting introspection into production, verify:

- [ ] The introspection endpoint comes from a trusted issuer and is accessed exclusively over HTTPS.
- [ ] The resource server has its own identity, authenticated by the authorization server and authorized to introspect.
- [ ] Requests use POST with `application/x-www-form-urlencoded`; tokens never appear in URLs or logs.
- [ ] `token` is sent properly; `token_type_hint` is treated only as a hint, never as proof.
- [ ] The resource server requires `active` to be boolean `true` before using metadata.
- [ ] Audience, scope, issuer, subject, and business policies are checked after confirming the token is active.
- [ ] Inactive responses are treated as invalid tokens; endpoint errors and resource server authentication errors are distinguished.
- [ ] Cache TTL reflects the permitted revocation window and does not exceed token expiration.
- [ ] Fail-closed/fail-open policies, timeouts, circuit breakers, and behavior during endpoint outages are defined.
- [ ] Logs, metrics, and traces do not leak tokens or sensitive metadata.

Introspection establishes a centralized status-checking point between the authorization server and resource servers. When `active` is properly interpreted, results are validated alongside audience and permissions, and caching and network failures are governed by clear policies, the system can reflect token revocation with latency matching security requirements.
