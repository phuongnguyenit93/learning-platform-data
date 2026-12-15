# Token Exchange in the Gateway

## 1. Why does an API Gateway need token exchange?

In a microservices architecture, clients typically send an access token to the **API Gateway**. The Gateway authenticates the request, selects a route, and calls an internal service. However, the incoming access token is not necessarily suitable for the target service:

- The token may be issued for the public API or Gateway, with an `aud` that does not include the internal service.
- The token may have broader scopes than a given route requires.
- The target service needs to know on whose behalf the request is being executed and that the Gateway is the actor.
- Organizations want each resource server to accept only tokens specifically intended for it, rather than trusting one token forwarded across the entire system.

**Token exchange in the Gateway** is the process where the Gateway, acting as an authorized OAuth client, sends an incoming token to an Authorization Server or Security Token Service (STS) to request a new token intended for a downstream service. The Gateway forwards the new token to the right service according to route policy.

For example: Alice calls `GET /api/orders/42` with token `T_in`. The Gateway resolves the route to `orders-api` and asks the STS to exchange `T_in` for `T_orders` with `aud=orders-api` and `scope=orders:read`. The Gateway calls the Orders Service using `T_orders`. The Orders Service then validates the token and checks whether Alice is permitted to view order 42.

The standard mechanism for this flow is **OAuth 2.0 Token Exchange — RFC 8693**. Token exchange is not string manipulation, decoding a JWT and editing `aud`, nor merely enabling a filter that forwards the Authorization header.

## 2. Roles in the Gateway → STS → Service flow

| Component | Role |
|---|---|
| **Client** | Sends the incoming access token to the public API |
| **API Gateway** | Authenticates the request, selects route policy, authenticates with the STS, and requests a token for the target service |
| **Authorization Server / STS** | Authenticates the OAuth client, verifies the subject token, actor, and policy; decides whether to issue or deny the token |
| **Downstream Resource Server** | Verifies the output token and authorizes endpoint/resource access |
| **Policy configuration** | Maps route → target audience/resource → maximum scopes and delegation requirements |

```mermaid
sequenceDiagram
    autonumber
    participant C as Client
    participant G as API Gateway
    participant S as Authorization Server / STS
    participant R as Orders API
    C->>G: Request + Bearer T_in
    G->>G: Authenticate ingress, resolve route policy
    G->>G: Strip self-asserted client identity headers
    G->>S: Token exchange (T_in, aud=orders-api, scope=orders:read)
    Note over G,S: Gateway authenticates as an OAuth client
    S->>S: Verify T_in, actor, audience, and policy
    S-->>G: T_out intended for orders-api
    G->>R: Request + Bearer T_out
    R->>R: Verify issuer, signature/introspection, aud, exp, scope
    R-->>G: Response
    G-->>C: Response with internal headers filtered
```

There are two independent security decisions:

1. **Is the Gateway permitted to request a token?** The STS authenticates the Gateway and evaluates whether the Gateway has permission to exchange tokens for that subject/target.
2. **Does the Service accept the token?** The Resource Server independently verifies the output token and checks the subject's permissions on the resource.

The fact that a request arrives from the Gateway or internal network does not replace these two checks.

## 3. Distinguishing token relay, client credentials, and token exchange

| Mechanism | What does the Gateway do? | Token sent downstream |
|---|---|---|
| **Token relay** | Forwards the incoming token | `T_in` itself |
| **Client credentials** | Gateway requests a token under the Gateway's client identity | Token representing the Gateway/service client; does not represent the user by default |
| **Token exchange** | Gateway sends the subject token (and optionally actor token) to the STS to request a new token | `T_out` issued per subject, actor, target, and policy |
| **Introspection** | Gateway queries token status/attributes | Does not issue a new token |
| **Refresh token grant** | OAuth client uses a refresh token to obtain a new access token per session/grant | New access token for the client; not synonymous with token exchange |

Use **token relay** when the incoming token is already intended for the exact downstream, has appropriate scopes, and the service verifies the token itself. Use **client credentials** when the service calls on behalf of the workload itself without needing user identity. Use **token exchange** when transferring a token/delegation across a different resource or trust boundary, bounding audience/scope, or expressing delegation.

Never use an OIDC ID token as an API access token. An ID token proves an authentication event for an OIDC client with the corresponding audience. Likewise, never send a refresh token to downstream business APIs. The STS must explicitly publish which subject token types it accepts.

## 4. What must the Gateway validate before exchange?

Because the Gateway receives requests from clients, it must determine whether a request is allowed to enter that route. A typical pipeline includes:

1. Receive the request over TLS; control proxy hops and host headers.
2. Validate the incoming access token. For JWTs, check signature, allowed algorithms, `iss`, `aud`, `exp`, and `nbf` when present. For opaque tokens, use introspection or a configured mechanism.
3. Verify token type and permissions required to invoke the route.
4. Extract subject, tenant, client, and authorization context from verified data.
5. Resolve the route to a trusted configured target policy.
6. Strip self-asserted identity/role/tenant headers sent by the client.
7. Call the STS using the Gateway's credentials and the valid subject token.

**Gateway validation does not replace STS validation.** The STS must still independently verify the subject token, issuer, audience, status, and exchange permissions. Clients must never be allowed to force the Gateway to request a token for an arbitrary audience via query parameters or headers like `X-Target-Audience`.

The Gateway must also never pull `sub` from a merely decoded JWT. Payloads can be read without a valid signature; all information used to make authorization decisions must come from a verified token or trusted source.

## 5. Configuring route policy: targets are not client-chosen

The Gateway needs an explicit mapping between routes and downstream permissions. Logical example:

```yaml
# Illustrative pseudoconfig, not a default schema
# of Spring Cloud Gateway.
tokenExchange:
  routes:
    orders-read:
      path: /api/orders/**
      methods: [GET]
      targetAudience: orders-api
      outboundScopes: [orders:read]
      inboundScopes: [orders:read]
      subjectTokenType: access_token
      enabled: true

    inventory-reserve:
      path: /api/inventory/reservations
      methods: [POST]
      targetAudience: inventory-api
      outboundScopes: [stock:reserve]
      inboundScopes: [orders:write]
      subjectTokenType: access_token
      enabled: true
```

This is a conceptual configuration to illustrate policy. Real applications need schema definitions, startup validation, and a mechanism to bind policies to routes.

Principles:

- `targetAudience` comes from controlled route configuration, never directly from the request.
- Outbound scopes represent the **maximum set of permissions** allowed by policy; never automatically copy all scopes from the incoming token.
- Distinguish inbound scope from outbound scope. A client authorized to call a public route does not automatically hold every internal permission.
- If a route calls multiple downstreams, define explicit per-service tokens and avoid issuing a multi-audience token purely for convenience.
- Policies need to support tenant and actor when delegation is used; never let a client-asserted namespace or tenant decide authorization.
- Disable exchange on routes that do not need it; token relay or service identity may be more appropriate.

## 6. Calling OAuth 2.0 Token Exchange per RFC 8693

The Gateway sends an HTTP POST to the STS token endpoint with content type `application/x-www-form-urlencoded`. The grant type is:

```text
urn:ietf:params:oauth:grant-type:token-exchange
```

Key parameters:

| Parameter | Meaning |
|---|---|
| `grant_type` | Required; identifies the Token Exchange grant |
| `subject_token` | Token describing the subject on whose behalf the Gateway wants to act |
| `subject_token_type` | Required; token type of `subject_token` |
| `requested_token_type` | Desired output token type; may be supported or restricted by the STS |
| `audience` | Logical audience of the token recipient |
| `resource` | Requested resource URI, if the STS supports Resource Indicators |
| `scope` | Requested scope for the output token |
| `actor_token` | Token describing the actor in a delegation model, if needed |
| `actor_token_type` | Actor token type; required when sending `actor_token` |

Illustrative request example:

```bash
curl --request POST "https://auth.example.com/oauth2/token" \
  --user "gateway-client:<client-secret>" \
  --header "Content-Type: application/x-www-form-urlencoded" \
  --data-urlencode "grant_type=urn:ietf:params:oauth:grant-type:token-exchange" \
  --data-urlencode "subject_token=<incoming-access-token>" \
  --data-urlencode "subject_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "requested_token_type=urn:ietf:params:oauth:token-type:access_token" \
  --data-urlencode "audience=orders-api" \
  --data-urlencode "scope=orders:read"
```

The URLs, client, and token above are examples. Production should use STS-supported client authentication such as mTLS or `private_key_jwt` where appropriate. Never record secrets/tokens in shell history, CI output, debug logs, or source control. The Gateway must call a fixed endpoint over TLS, enforce an egress allowlist, and never take the token endpoint from client input to avoid SSRF.

**Gateway authentication and actor tokens are two different things.** OAuth client authentication proves the Gateway is calling the token endpoint with client credentials. `actor_token` (if used) carries proof of the actor in delegation semantics. Some STS implementations can map the actor from client identity per policy; do not assume every deployment requires an actor token.

### 6.1. Subject token type and requested token type

If the subject token is an OAuth access token, `subject_token_type` typically uses the URN:

```text
urn:ietf:params:oauth:token-type:access_token
```

This URN describes the protocol-level token type; it does not assert that the access token is a JWT. The token may be opaque. If the STS accepts a JWT assertion under another profile, declare the exact type per the STS contract; do not infer token type merely because a string has three dot-separated segments.

### 6.2. Response from the STS

An illustrative successful response:

```json
{
  "access_token": "<token-for-orders-api>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "orders:read"
}
```

The Gateway must check the response structure, token type, lifetime, granted scope, and contract constraints. The actual `scope` may be narrowed by the STS compared to the request. Never assume the STS granted every permission simply because the HTTP status is 200.

RFC 8693 specifies that a successful response contains `access_token`, `issued_token_type`, and `token_type`; `expires_in` and `scope` may appear conditionally per contract. The Gateway must reject responses missing required fields or returning unsuitable tokens.

## 7. Delegation and impersonation in the Gateway

The Gateway typically receives requests from end users. When calling a service on a user's behalf, distinguish:

- **Subject:** principal represented by the token, e.g., Alice.
- **Actor:** component performing the action on behalf of the subject, e.g., the Gateway or a backend service.
- **OAuth client:** application registered at the Authorization Server, e.g., `gateway-client`. Client identity is used to authenticate at the token endpoint; it is not necessarily synonymous with the actor in every model.
- **Resource/audience:** API that will accept the token, e.g., `orders-api`.

**Impersonation** typically presents the downstream request under the subject's identity; **delegation** expresses that the actor is acting on behalf of the subject. In JWTs per RFC 8693, the `act` claim can represent the actor when the STS issues tokens with those semantics.

Illustrative claim example:

```json
{
  "iss": "https://auth.example.com/",
  "sub": "alice",
  "aud": "orders-api",
  "scope": "orders:read",
  "act": {
    "sub": "gateway-client"
  },
  "exp": 1730000300
}
```

These claims are illustrative only, not a valid usable token. Services must understand the STS contract and validate the token thoroughly. Never inject `act` into a source token yourself or trust a client-supplied `X-Actor` header.

When a request continues from Orders to Payments, a token with `aud=orders-api` is not automatically valid at `payments-api`. Orders must use an authorized mechanism to obtain a new token intended for Payments, with an appropriate subject/actor chain and scope. Never turn the Gateway into a **confused deputy** capable of exchanging any user's token for any service.

## 8. Replacing the Authorization header properly

Once the Gateway receives `T_out`, the outbound request must use the new token accurately. Logical sequence:

1. Hold the incoming token in the internal authentication context only long enough to perform exchange.
2. Strip self-asserted internal identity headers from the client, e.g., `X-Authenticated-User`, `X-User-Roles`, `X-Tenant-Id`.
3. Remove or replace `Authorization` on the outbound request according to the route model.
4. Attach a single `Authorization: Bearer T_out` if downstream uses Bearer tokens.
5. Never forward refresh tokens, ID tokens, actor assertions, or client secrets to business APIs.
6. Never place tokens in query strings, unnecessary request bodies, retry queues, or trace attributes.

```http
GET /orders/42 HTTP/1.1
Host: orders.internal
Authorization: Bearer <T_out_for_orders_api>
```

Never send two Authorization headers simultaneously or keep `T_in` in a secondary header. If upstream needs to know the actor, use a token claim issued by the STS or a contract-protected assertion; never trust client-supplied headers.

### 8.1. Responses also need filtering

The Gateway should strip internal or debug headers from responses before returning them to the client, such as `X-Internal-Debug` or `X-Backend-Token`. Preserve required protocol headers such as `WWW-Authenticate`, `Cache-Control`, or `Set-Cookie` per the API contract. Avoid stripping response headers indiscriminately, as doing so can break authentication, caching, or browser security.

## 9. Integration pattern with Spring Cloud Gateway

Spring Cloud Gateway is built on WebFlux. A token exchange implementation needs a dedicated component, such as `TokenExchangeClient`, performing asynchronous HTTP calls to the STS. A Gateway filter is responsible for retrieving the route policy and verified context, invoking exchange, and replacing Authorization prior to routing.

The code below is **illustrative flow pseudocode**, not a complete class to copy and run verbatim:

```java
Mono<Void> filter(ServerWebExchange exchange,
                  GatewayFilterChain chain) {
    AuthenticatedPrincipal principal = requireAuthenticated(exchange);
    RoutePolicy policy = trustedPolicyFor(exchange);

    requireInboundPermission(principal, policy);
    stripUntrustedIdentityHeaders(exchange);

    return tokenExchangeClient.exchange(
            principal.subjectToken(),
            policy.targetAudience(),
            policy.outboundScopes(),
            gatewayClientAuthentication())
        .flatMap(token -> {
            requireAccessToken(token);
            requireExpectedAudienceContract(token, policy);
            requireAllowedScopes(token, policy);
            requireSufficientLifetime(token);

            ServerWebExchange outbound = exchange.mutate()
                .request(request -> request.headers(headers -> {
                    headers.remove("Authorization");
                    headers.setBearerAuth(token.accessToken());
                }))
                .build();

            return chain.filter(outbound);
        });
}
```

In real code:

- `AuthenticatedPrincipal` must contain verified data; never take a raw Bearer header and treat it as a principal.
- `trustedPolicyFor` only looks up configured policy for the resolved route; never accept an arbitrary target from the client.
- `TokenExchangeClient` must use TLS, client authentication, and proper form encoding; configure timeouts, connection pooling, and OAuth error handling.
- `requireExpectedAudienceContract` only verifies audience if the Gateway can validate token/metadata per contract. For opaque tokens, use metadata/introspection or rely on verified STS guarantees; never decode an opaque string.
- Header replacement must occur before the request is dispatched upstream, and no subsequent filter may re-attach `T_in`.
- Never use blocking calls like `.block()` on the reactive request path.

### 9.1. Do not confuse TokenRelay with RFC 8693

Spring Cloud Gateway provides a **TokenRelay** mechanism to forward an authorized client's access token downstream. TokenRelay does not perform OAuth Token Exchange by default. If RFC 8693 is required, you need a custom filter/client or explicit integration supported by your Authorization Server and framework.

### 9.2. Do not treat illustrative YAML as executable configuration

Merely declaring `targetAudience` in route configuration does not mint new tokens. You need a filter with logic to call the STS, process the response, swap tokens, and integration tests proving upstream actually receives `T_out`. Determine the exact ordering among Spring Security authentication, global filters, route filters, and the routing filter for your deployed version.

## 10. Caching output tokens safely

Performing token exchange on every request can increase latency and STS load. The Gateway can cache `T_out`, but must accurately isolate **subject, actor, tenant, target, and permissions**.

A cache key can be based on a keyed fingerprint of the subject token combined with policy fields:

```text
cacheKey = HMAC(serverKey,
    issuer
  + subjectTokenFingerprint
  + actorClientId / actorIdentity
  + tenant
  + targetAudience
  + resource
  + normalizedScope
  + policyVersion
  + senderBinding
)
```

This is a design direction, not a complete caching algorithm. Never use raw tokens as keys appearing in logs/metrics; fingerprints should use HMAC with a server-side key to reduce brute-force/reversal exposure.

Mandatory conditions:

- Never serve Alice's token to Bob merely because the audience and scope match.
- Never serve tenant A's token to tenant B.
- If a token is mTLS/DPoP-bound, the cache must distinguish exact certificate/key bindings; never pass a key-bound token to a different sender.
- Cache TTL must not exceed the output token's lifetime and should include a safety margin for clock skew/latency.
- If the subject token is revoked or policy changes, define an invalidation strategy or cap TTL per revocation requirements.
- Use single-flight deduplication so concurrent requests with identical context do not stampede the STS.
- Never cache authentication/authorization errors as if they were valid tokens.

**Never cache DPoP proofs.** Proofs are bound to individual requests and must be generated fresh per method/URI, timestamp, `jti`, and nonce if applicable. Access tokens can be cached per contract, whereas proofs must be generated for each specific call.

## 11. Token lifecycle and STS errors

The Gateway must track `T_out`'s lifetime. A token may expire while queued or during slow downstream processing. For JWTs, the service checks `exp`; for opaque tokens, the service uses introspection or an agreed mechanism.

| Scenario | Gateway behavior |
|---|---|
| Invalid/expired subject token | Reject; do not exchange using an unrelated token |
| `invalid_target` | Reject route/target per policy; alert on configuration if needed |
| `invalid_grant` | Do not blind-retry; inspect source token, status, and policy |
| `invalid_client` | Gateway authentication failure with STS; treat as config/infrastructure failure |
| `invalid_scope` | Do not self-expand scope; return an appropriate error |
| STS timeout/`5xx` | Fail closed; do not relay wrong-audience source token |
| Response missing access token or wrong token type | Do not dispatch downstream request |
| `T_out` expired before request | Request a new token per policy if subject/actor remain valid |
| Downstream `401` | Check audience/issuer/lifetime; do not refresh infinitely |
| Downstream `403` | Stop; do not automatically request higher scopes |

Token exchange **does not automatically revoke the source token**. `T_in` and `T_out` have separate lifecycles. Self-contained JWTs can be verified offline until expiration unless revocation checks exist; opaque tokens typically rely on introspection. The Gateway must understand the system's revocation, session, and caching requirements.

Never log tokens or raw OAuth responses when diagnosing STS errors. Log only the route ID, configured target audience, sanitized OAuth error code, status, latency, and trace ID. Because the token endpoint can receive `subject_token`, `actor_token`, client assertions, and client credentials, scrub both request bodies and exceptions.

## 12. Preventing SSRF, redirects, and token leakage at the Gateway

Because the Gateway is privileged to call multiple services, it can easily become a **confused deputy** if targets or token endpoints are request-controlled.

- Call only a trusted, statically configured STS endpoint; never take the token endpoint URL from headers/query/body.
- Target audience/resource must belong to an allowlist and be bound to route policy.
- Block or control redirects from the STS and downstream; never automatically forward Bearer tokens to a different origin.
- Verify TLS certificates and hostnames; use mTLS if required by policy.
- Block egress to link-local/private metadata addresses outside permitted destinations to mitigate SSRF.
- Never log `Authorization`, `Cookie`, token endpoint bodies, client secrets, private keys, or access tokens.
- Never place tokens in URLs, metric labels, trace baggage, exception messages, or unprotected distributed caches.
- Limit timeouts, request sizes, rates, and concurrency to the STS.

If the Gateway uses token exchange to call upstream, the STS should not allow the Gateway to request tokens for every service simply because the Gateway holds a powerful client credential. Gateway permissions must be constrained by route, tenant, subject, and delegated scope.

## 13. End-to-end testing

Tests must prove **which token actually reaches downstream**, not just verify that the Gateway returns HTTP 200.

| Test case | Expected outcome |
|---|---|
| Valid incoming token, permitted Orders route | STS issues `T_out` with right audience/scope; Orders verifies and accepts |
| Client sends `X-Target-Audience: admin-api` | Gateway ignores it; target comes from route policy |
| Client sends `X-User-Roles: ADMIN` | Header is stripped; no privilege escalation |
| Incoming token has wrong `iss`, `aud`, signature, or is expired | Gateway/STS rejects; upstream is not called as a valid principal |
| Opaque token | Gateway/STS uses introspection or matching contract; no assumed decoding |
| `T_out` has wrong audience | Gateway/STS contract or Resource Server rejects |
| STS grants narrower scope than requested | Gateway handles per policy; does not assume full scope was granted |
| STS returns `invalid_target`/`invalid_scope` | No infinite retry, no fallback to `T_in` |
| STS timeout/5xx | Fail closed; incoming token is not sent to wrong-audience service |
| Downstream Orders token sent to Payments | Payments rejects audience mismatch |
| Two users/tenants call the same route concurrently | Cache does not mix tokens |
| Token endpoint redirects to another host | Credentials/tokens are not forwarded to unfamiliar origin |
| Upstream response includes debug/secret headers | Gateway strips them per response policy |
| Debug logs, traces, metrics, and exceptions | Contain no tokens, secrets, Authorization headers, or raw OAuth bodies |
| Calling upstream directly bypassing Gateway | Blocked at network layer or still requires full authentication/authorization |

In test environments, a fake STS and an internal echo service can be used to observe the headers upstream receives. Use only canary tokens with no real privileges; after tests, scan logs/traces for the canary token and confirm it never appears.

## 14. Combined scenario: Gateway calling Orders and Inventory

Suppose Alice sends a request to create an order:

```http
POST /api/orders HTTP/1.1
Host: api.example.com
Authorization: Bearer <T_in_for_public_api>
Content-Type: application/json

{"sku":"A-123","quantity":1}
```

The Gateway processes according to route:

1. Verify `T_in`, identifying Alice and her permission to create an order.
2. Strip self-asserted identity headers from the client.
3. Look up route policy: Orders API receives `orders:write`.
4. Exchange `T_in` for `T_orders` with `aud=orders-api`.
5. Call Orders using `T_orders`. Orders verifies the token and executes business checks.
6. If Orders needs to reserve stock, it uses workload identity or performs a subsequent token exchange for `T_inventory` with `aud=inventory-api` and `scope=stock:reserve`.
7. Inventory verifies `T_inventory` and permissions on the SKU/tenant.
8. Response returns to the Gateway; the Gateway filters internal headers before returning to the client.

Never use `T_orders` to call Inventory simply because both are internal services. Every resource server must receive a token issued for its exact audience and scope. If a service calls on Alice's behalf, preserve subject/actor semantics; if performing system background work, a service identity may be more appropriate.

## 15. Production rollout checklist

1. **Choose the right mechanism:** token relay if the incoming token fits; client credentials if calling under service identity; token exchange if shifting subject/actor to another resource.
2. **Ingress authentication:** JWT/opaque tokens are validated for issuer, audience, lifetime, and status.
3. **Route-based policy:** audience/resource/scope are configured reliably, never client-chosen.
4. **STS protects exchange:** authenticate the OAuth client, verify subject/actor, tenant, and max permissions; restrict targets.
5. **Outbound headers:** strip spoofed headers, swap in a single Authorization with `T_out`; never forward refresh/ID tokens to APIs.
6. **Self-protecting Resource Servers:** verify `T_out` and check object permissions; never blindly trust the Gateway or internal network.
7. **Context-aware caching:** subject, actor, tenant, audience, scope, policy version, and sender binding; short TTL, single-flight.
8. **Fail closed:** on STS failure, bad token, or invalid scope, halt; never fall back to the source token.
9. **Operational hardening:** TLS/mTLS, egress allowlist, timeouts, rate limits, log/trace redaction, and secure auditing.
10. **End-to-end testing:** audience mismatch, cross-tenant, spoofed headers, STS outage, token leakage, and upstream bypass.

**Core principle:** The Gateway should only dispatch downstream requests after the STS issues a token for **the right subject/actor, right resource, right scope, and right lifetime**. The Gateway manages token translation; the Resource Server remains the authority that verifies the token and decides permissions on its own data.

### Reference standards

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693): grant type, subject/actor tokens, audience/resource, responses, and errors.
- [RFC 6749 — The OAuth 2.0 Authorization Framework](https://www.rfc-editor.org/rfc/rfc6749): OAuth clients, token endpoint, and client authentication.
- [RFC 6750 — OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750): transmitting and protecting Bearer access tokens.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707): the resource parameter and scoping tokens per resource.
- [RFC 8725 — JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725): verifying JWTs, issuer/audience, and preventing token confusion.
- [RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705): mTLS client authentication and certificate-bound tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700): modern OAuth 2.0 security recommendations.
