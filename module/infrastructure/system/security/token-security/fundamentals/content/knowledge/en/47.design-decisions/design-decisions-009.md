# Choosing token exchange vs. relay

When a service receives a request with an access token and then calls another service, the development team must decide whether to **relay the existing token** or **exchange it for a new token intended for the target service**. Both approaches can be valid, yet they address different trust boundaries. Relay preserves the original token's credential and permission context; token exchange asks the Authorization Server to issue a new credential governed by the call flow's audience, scope, and delegation policy.

This lesson belongs to the **Design decisions** chapter of the **SECURITY_TOKEN_SECURITY_FUNDAMENTALS** module. The content helps you choose how to pass identity and permissions between services in OAuth 2.0/OIDC, reduce excessive permissions, avoid confused deputy issues, protect access tokens, and preserve user or workload context across multiple tiers.

## 1. Context: service calling service

Suppose a user calls `orders-api` to view an order. To assemble the order details, `orders-api` needs to call `inventory-api` to retrieve stock status.

There are two primary options:

- **Token relay:** `orders-api` forwards the access token received from the client to `inventory-api`. The target service verifies that same token and decides whether to accept it.
- **Token exchange:** `orders-api` sends the current access token to the Authorization Server under the Token Exchange grant. The Authorization Server checks exchange authorization and issues a new access token intended for `inventory-api` with permissions constrained by policy.

Token relay is simpler with fewer per-call dependencies on the Authorization Server. Token exchange establishes clearer permission boundaries for the target service, though it adds a token-issuance step, latency, a dependency, and cache/lifetime management requirements.

## 2. Distinguishing the two models

| Criterion | Token relay | Token exchange |
| --- | --- | --- |
| Token sent to target service | Original token, kept unchanged | New token issued by the Authorization Server |
| Audience | Must include the target service per token contract | Can request a specific audience/resource |
| Scope | Retains the original token's scope | Can downscope to permitted scopes |
| Subject | Retains subject | Can retain subject or map per policy |
| Actor/service calling on behalf of user | Usually not explicitly expressed as a separate token | Can be expressed via actor token/claim per RFC 8693 and issuer policy |
| Authorization Server dependency at call time | No exchange needed per call | Needs exchange when no matching token is cached |
| Complexity | Lower | Higher: grant, policy, caching, audit, and failure handling |
| Primary risk | Overly broad token propagates across many services | Misconfigured exchange policy can grant excessive permissions or wrong subject/actor |

Key point: token exchange does not automatically make a system secure. It is only effective when the Authorization Server genuinely checks who is permitted to exchange which token, for which audience, and with which permissions. If the exchange endpoint issues tokens indiscriminately or preserves all permissions, the benefit of exchanging tokens drops substantially.

## 3. How does token relay work?

In the relay model, the intermediary service retrieves the access token from the verified security context and sends the unmodified token in the `Authorization` header to the target service:

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders-api
    participant Inventory as inventory-api
    Client->>Orders: HTTPS + Bearer access token
    Orders->>Orders: Verify token and permissions on orders
    Orders->>Inventory: HTTPS + same access token
    Inventory->>Inventory: Verify issuer, audience, scope, and permissions
    Inventory-->>Orders: Stock result
    Orders-->>Client: Order result
~~~

Relay is suitable when:

- The issued access token has an audience that includes the target service, or resource servers are designed to accept that token.
- The token contains only scopes needed for both the intermediary service and target service.
- The intermediary service is permitted to forward the token per the security contract.
- The target service can verify the token independently and check permissions on its own resources.
- The system accepts passing the same credential across tiers within a defined trust boundary.

Relay does not mean the intermediary service skips permission checks. `orders-api` must still verify the token and permissions on orders; `inventory-api` continues verifying the token and permissions on inventory data. Each service remains responsible for its own resources.

### HTTP relay example

~~~http
GET /internal/inventory/items/sku-42 HTTP/1.1
Host: inventory.internal.example
Authorization: Bearer <the-same-access-token>
Accept: application/json
~~~

The token in the example must be an access token intended for `inventory-api` per the issuer contract. Never relay ID tokens, refresh tokens, authorization codes, or browser session cookies as if they were API access tokens. Never pass tokens in query strings or URLs.

## 4. How does token exchange work?

OAuth 2.0 Token Exchange is described in RFC 8693. A client authorized by the Authorization Server can send a subject token, an optional actor token, and desired token parameters to request a new token.

In the example:

- `subject_token` represents the user being delegated for.
- `actor_token` can represent the service acting on behalf of the subject.
- `audience` or `resource` specifies where the new token will be used per issuer capabilities.
- `scope` requests the permissions needed for the operation at the target service.
- The Authorization Server decides whether to grant the token and issues it according to policy.

~~~mermaid
sequenceDiagram
    participant Client
    participant Orders as orders-api
    participant AS as Authorization Server
    participant Inventory as inventory-api
    Client->>Orders: HTTPS + access token A
    Orders->>Orders: Verify token A and permissions
    Orders->>AS: Token Exchange: subject token A, actor orders-api, audience inventory-api
    AS->>AS: Check subject, actor, audience, scope, and policy
    AS-->>Orders: Access token B for inventory-api
    Orders->>Inventory: HTTPS + access token B
    Inventory->>Inventory: Verify token B and permissions
    Inventory-->>Orders: Stock result
    Orders-->>Client: Order result
~~~

### Token Exchange request example

Illustrative request per RFC 8693:

~~~http
POST /oauth2/token HTTP/1.1
Host: identity.example.test
Authorization: Basic <orders-api-client-credentials>
Content-Type: application/x-www-form-urlencoded

grant_type=urn:ietf:params:oauth:grant-type:token-exchange&
subject_token=<user-access-token>&
subject_token_type=urn:ietf:params:oauth:token-type:access_token&
requested_token_type=urn:ietf:params:oauth:token-type:access_token&
audience=inventory-api&
scope=inventory:read
~~~

This is an illustrative example; client authentication method, audience/resource naming, scope, and whether an actor token is needed depend on Authorization Server configuration. Never send client secrets in URLs or logs. The subject token must be sent over HTTPS and must not be logged in plaintext.

The response can contain the new access token, token type, expiration, and issued token type:

~~~json
{
  "access_token": "<new-access-token-for-inventory>",
  "issued_token_type": "urn:ietf:params:oauth:token-type:access_token",
  "token_type": "Bearer",
  "expires_in": 300,
  "scope": "inventory:read"
}
~~~

The new token must have an audience matching `inventory-api`. The Resource Server must still verify signature or introspection, issuer, audience, expiration, token type, and permissions. Clients must never alter claims themselves or mint new tokens from old payloads.

## 5. Expressing subject and actor

In user-context service-to-service flows, distinguish:

- **Subject:** the user or principal on whose behalf the action is being performed.
- **Actor:** the service/client actually making the request at the current step.
- **Client:** the OAuth client authenticated with the Authorization Server.
- **Resource server:** the service receiving the token and deciding whether to serve the request.

For example, `user-123` calls `orders-api`, then `orders-api` calls `inventory-api` on behalf of the user. The subject remains `user-123`; the actor can be `orders-api`. If you only relay the token, the target service may know the subject, yet not always have standardized proof of which service is acting. Network identity, mTLS, or custom metadata can supplement this information, provided they are verified.

RFC 8693 defines the concepts of subject tokens and actor tokens. The issuer can issue tokens carrying an actor claim per the corresponding profile/policy. Do not assume every access token contains an actor claim, or that every Authorization Server implements all features of RFC 8693.

If a service calls an API using its own workload identity without needing to represent a user, consider the Client Credentials grant instead of token exchange. If both user context and acting service context must be preserved, token exchange may be more appropriate, with policies explicitly verifying subject and actor.

## 6. Deciding based on audience and scope

Audience is a critical boundary. A token with an audience intended for `orders-api` is not automatically valid for `inventory-api` merely because both services are in the same system or share an issuer.

| Situation | Typically suitable decision |
| --- | --- |
| Token already issued for both orders and inventory, scope just enough, same trust boundary | Relay can be used |
| Token is only for orders; inventory requires its own audience | Token exchange or obtain a separate token for inventory |
| Token has much broader scope than the downstream operation | Exchange to request narrower scope |
| Target service needs to distinguish user and acting service | Exchange with subject/actor context if policy supports |
| Service only needs workload identity, no user context | Client Credentials grant |
| Target API does not trust the incoming token's issuer | Exchange via an issuer/trust broker trusted by target API, if policy permits |
| Target API accepts opaque tokens and token is introspected per resource | Relay can be used if audience/delegation align |

Do not solve an audience mismatch by skipping audience validation or adding every service to every token's audience. That weakens resource-scoped token confinement and increases blast radius if a token is stolen.

If using RFC 8707 Resource Indicators, clients can specify the target resource in token requests. Support and interaction with token exchange depend on the Authorization Server. Clearly define `audience` and `resource` per the issuer contract, avoiding treating them as interchangeable names without checking semantics.

## 7. Decision matrix: when to choose which?

| Question | If the answer is Yes | Recommended direction |
| --- | --- | --- |
| Is the incoming token already intended for the target service? | Yes | Relay may suffice |
| Is the current scope just right for downstream? | Yes | Relay may suffice |
| Need to reduce permissions or confine token per resource? | Yes | Token exchange |
| Need to preserve subject while explicitly recording acting service? | Yes | Token exchange with actor context |
| Does target service belong to another trust boundary/issuer? | Yes | Exchange or explicitly designed federation |
| Does Authorization Server support trusted exchange policy? | No | Cannot assume exchange; revisit architecture/trust model |
| Does downstream only need workload identity? | Yes | Client Credentials is usually suitable |
| Do multiple services need a shared token for the same resource and permissions? | Yes | Relay can reduce complexity |

A practical rule:

- **Relay** when the token already targets the right resource, has just-enough permissions, and the intermediary service is authorized to forward it.
- **Exchange** when a new token is needed with a different audience, narrower scope, shorter lifetime, different issuer, or explicit actor context.
- **Client Credentials** when downstream only needs workload identity and does not need delegation on behalf of a user.

If both relay and exchange are feasible, weigh operational cost against actual privilege reduction. Do not choose exchange just because it seems more modern; equally, do not choose relay just to save one network call if it spreads overly broad tokens across many services.

## 8. Threat model and common design mistakes

### 8.1. Relaying overly broad tokens

Tokens issued to a gateway or frontend carry large scopes and multi-API audiences. When relayed across services, every service can exercise the token's full permissions. If one service is compromised, an attacker can use that token to call other APIs within the same audience.

Mitigate by using specific audiences/resources, minimal scopes, short lifetimes, network policies, and exchange when downstream needs narrower permissions.

### 8.2. Confused deputy in token exchange

An intermediary service has permission to call the exchange endpoint and request tokens for arbitrary audiences. If the Authorization Server fails to verify whether that service is permitted to exchange the subject token for the target resource, an attacker can exploit the service as a deputy to acquire excessive permissions.

The Authorization Server must check at least:

- Client/actor is authenticated and authorized to use the grant.
- Subject token is valid, with an accepted issuer and token type.
- Actor is authorized to act on behalf of the subject in the requested context.
- Target audience/resource belongs to the permitted resource set.
- Requested scope is a subset of permissions grantable under policy.
- Tenant, delegation, consent relationships, and other bounds remain valid.

### 8.3. Exchanging without narrowing permissions

If the new token keeps the same broad scopes, broad audience, and long lifetime, exchange merely adds an extra step without reducing blast radius. Verify that the issued token genuinely differs in audience/scope/lifetime/actor context and is constrained by policy.

### 8.4. Using the wrong token type

Never relay ID tokens or refresh tokens to Resource Servers. For token exchange, use a subject token type supported by the Authorization Server and verify its exact type. The new token must be an access token intended for the target API if that is the request's purpose.

### 8.5. Trusting self-asserted claims from intermediary services

Never accept subject, tenant, actor, or roles sent by a service in headers/bodies as authorization proof. Those details must come from a verified token, trusted mTLS/workload identity, or an authoritative policy store. Internal headers can be spoofed if ingress does not strip client-supplied values.

### 8.6. Logging or tracing tokens

Both relay and exchange pass bearer credentials through multiple components. Never write raw Authorization headers, subject tokens, actor tokens, exchanged tokens, or refresh tokens into logs, tracing baggage, exceptions, or analytics. Use request IDs and controlled HMAC fingerprints if correlation is needed.

## 9. Lifetime, caching, and revocation

### With relay

The token's lifetime and expiration timestamp are determined by the issuer. The intermediary service cannot extend the token itself. If the token is close to expiring, downstream requests may fail; do not retry indefinitely or continue using expired tokens.

Caching tokens at an intermediary service is unnecessary when simply relaying a token per request. If temporarily held, confine to memory, avoid persistence, and never log. Never reuse a prior request's token for another request without proving identical subject, client, audience, tenant, and permissions.

### With exchange

The new token can have a shorter lifetime than the subject token. Caching exchanged tokens reduces Authorization Server calls, but the cache key must include all factors governing permissions:

- Subject token fingerprint or verified session/subject.
- Actor/client identity.
- Target audience/resource.
- Granted scope set.
- Tenant/authorization context if applicable.
- Token type, issuer, and proof-of-possession bindings.

Never cache solely by client ID or audience if the token depends on subject/tenant. Never return an exchanged token for a request with a different subject or permissions.

When the original refresh token or session is revoked, exchanged tokens may remain valid until their expiration if the Authorization Server and Resource Server lack linked revocation mechanisms. Decide how to propagate revocation status: introspection, token family linkage, denylist, authorization versioning, or short lifetimes. Set cache TTL no longer than the token's remaining lifetime and revocation policy.

## 10. Operating when the Authorization Server is unavailable

Relay does not need to call the Token Exchange Endpoint on every request path, which can reduce runtime dependence on the Authorization Server during downstream calls. Nevertheless, Resource Servers still need to verify tokens per their mechanism: offline JWT validation can continue when JWKS is validly cached, whereas opaque token introspection may depend on the Authorization Server.

Token exchange depends on the Authorization Server when a new token is needed. When the exchange endpoint fails:

- Do not automatically fall back to relay if the original token lacks the appropriate audience or scope.
- Valid exchanged tokens already in cache can be used if the cache key and policy remain valid.
- Return a temporary error when an appropriate token cannot be obtained; never grant broader permissions to maintain availability.
- Use timeouts, circuit breakers, and bulkheads for exchange calls.
- Monitor exchange latency, failure rates, cache hit ratios, and remaining cached tokens.

If the design permits relay fallback, fallback conditions must be pre-defined—for example, the original token was already issued for the downstream with equivalent permissions. Never decide to fall back just because the exchange endpoint is failing.

## 11. Testing relay/exchange decisions

A test suite must verify both allow and deny paths:

| Scenario | Expected result |
| --- | --- |
| Relay token with right audience and scope for target API | Target API verifies token and processes per permissions |
| Relay token having only intermediary service's audience | Target API rejects, typically `401 invalid_token` |
| Relay ID token or refresh token to API | Rejected |
| Token exchange with valid subject token, allowed actor, valid audience and scope | Authorization Server issues target token per policy |
| Exchange requesting audience outside allowlist | Rejected |
| Exchange requesting scope broader than subject/actor rights | Rejected or grants only allowed subset per policy |
| Subject token expired or revoked | Exchange rejected |
| Actor token/client not permitted to exchange | Rejected |
| Subject belongs to tenant A but request asks token for tenant B | Rejected without valid delegation |
| Exchanged token sent to API with wrong audience | API rejects |
| Cache key omits subject or tenant | Test must catch another principal's token being reused |
| Authorization Server unavailable and relay token unsuitable | No fallback to broad token; return temporary error |
| Token revoked after exchange | Verify propagation/revocation behavior per policy |

Integration tests should verify:

1. Incoming tokens are authenticated before relay or exchange.
2. Token exchange requests authenticate the client and are sent over HTTPS.
3. The Authorization Server enforces audience/scope/delegation policies.
4. The target service verifies the new token as an independent Resource Server.
5. Logs, traces, and error responses do not leak tokens.

## 12. Architecture decision checklist

- [ ] Identified subject, actor, OAuth client, and resource server at each hop.
- [ ] Token relay uses only access tokens intended for the right downstream audience.
- [ ] Relayed token scopes are just sufficient for all services receiving the token.
- [ ] Never relay ID tokens, refresh tokens, or authorization codes.
- [ ] Token exchange endpoint authenticates clients/actors and checks delegation.
- [ ] Audience/resource and scope of exchanged tokens are constrained by policy.
- [ ] Never trust self-asserted subject, actor, tenant, or role from requests.
- [ ] New tokens have appropriate lifetimes and no broader permissions than needed.
- [ ] Cache keys distinguish subject, actor, audience, scope, and tenant where applicable.
- [ ] Revocation/propagation policy exists for exchanged tokens.
- [ ] Timeouts, circuit breakers, and clear behavior exist when Authorization Server fails.
- [ ] No fallback to relay if the original token is unsuitable.
- [ ] Audit events capture subject, actor, client, audience, scope, and exchange decision.
- [ ] Raw tokens or Authorization headers are never logged.
- [ ] Integration tests cover audience mismatch, scope escalation, tenant mismatch, and token replay.

## 13. Synthesis scenario

`orders-api` receives an access token with `aud=orders-api` and `scope=orders:read`. When it needs stock data, the service calls `inventory-api`. The initial token lacks inventory's audience.

**Do not relay that token as if inventory were already authorized.** There are two design paths:

1. Modify the initial authorization request so the issuer grants a token with appropriate audience and scope for both resources, if the trust model and permissions permit; relay can then work.
2. Use Token Exchange: `orders-api` authenticates to the Authorization Server, submits the subject token and actor context, and requests audience `inventory-api` with scope `inventory:read`. The Authorization Server verifies that the user may read inventory in that tenant and `orders-api` is permitted to act on the user's behalf. The new token grants only the approved permissions.

If inventory only needs to know `orders-api` is calling as a workload and needs no user context, Client Credentials with appropriate workload scope can be used. The choice depends on whether the target API requires authorization by user, by service, or both.

**Key takeaway:** relay preserves the token, so it is valid only when the original token already targets downstream with just-enough permissions. Token exchange mints a new token, so it fits when changing audience, narrowing scope, or expressing delegation/actor is required. Decisions must stem from trust boundaries, actual permissions, and Authorization Server policy.

## 14. Standard reference documents

- [RFC 8693 — OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693.html): subject token, actor token, requested token type, audience, and token exchange grant.
- [RFC 8707 — Resource Indicators for OAuth 2.0](https://www.rfc-editor.org/rfc/rfc8707.html): specifying target resources when requesting access tokens.
- [RFC 6750 — The OAuth 2.0 Authorization Framework: Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750.html): usage and protection of Bearer access tokens.
- [RFC 9700 — Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700.html): modern OAuth 2.0 security recommendations.
- [RFC 9068 — JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068.html): profile for verifying JWT access tokens at Resource Servers.
