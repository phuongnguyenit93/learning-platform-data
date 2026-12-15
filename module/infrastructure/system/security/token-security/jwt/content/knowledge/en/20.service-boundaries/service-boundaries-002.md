# Edge Verification and Re-verification at Each Trust Boundary

## 1. Why is verification at the API Gateway not enough?

In a multi-service system, a request often traverses one or more layers before reaching the place where business logic executes: CDN, WAF, API Gateway, reverse proxy, service mesh, and backend services. JWTs can be verified at the API gateway to block invalid requests right at the perimeter.

However, **each trust boundary needs authentication and authorization decisions suited to the responsibility of the receiving component**. A service should not implicitly trust that every request reaching it has been properly verified by the gateway, especially when the service can be invoked from multiple sources or has its own internal access paths.

The gateway can verify tokens and check coarse-grained route access permissions. The business service still needs to know:

- Which service or client the request came from.
- Which user or principal the request represents.
- Which issuer issued the credential and which service it is intended for.
- Whether the claims, audience, expiration, and permission scope are appropriate.
- Whether the principal is permitted to perform the action on this exact resource.

A JWT with a valid signature is only one part of the decision. It does not by itself prove the token is intended for the current service, does not determine permissions on every resource, and does not guarantee the request passed through the intended gateway.

**Principle:** edge verification helps reject invalid requests early; every component receiving data across a trust boundary must establish the identity and permissions it requires based on a verifiable mechanism.

## 2. Where do trust boundaries appear?

A trust boundary is a point where data, identity, or authority moves from one security zone to another zone with a different trust level, administrative owner, or responsibility.

Example:

~~~mermaid
flowchart LR
    U["Browser / Client"] --> E["Edge / WAF"]
    E --> G["API Gateway"]
    G --> O["Orders Service"]
    O --> P["Payments Service"]
    O --> Q["Message Broker"]
    Q --> W["Background Worker"]
    P --> D["Payment Provider"]
~~~

Boundaries may include:

| Boundary | Questions to verify |
| --- | --- |
| Client → Edge | Is the connection protected? Is the request valid and within limits? |
| Edge → Gateway | Is the sending component trusted? Which headers were created by the edge and which were sent by the client? |
| Gateway → Service | Is the gateway permitted to call the service? How is the user/subject identity forwarded? |
| Service → Service | Is the calling service authenticated? Does the token have the right audience and scope for the receiving service? |
| Service → Broker | Which producer did the message come from? Which consumer is allowed to process it? |
| Broker → Worker | Does the message have a valid origin, tenant, expiration, and state? |
| Service → External API | Was the credential issued for the right provider/resource and the right action? |

Not every boundary requires the same token type or the same verification steps. An internal connection might use mTLS to authenticate a service; a JWT might carry user identity; a message might use a signature or broker authentication mechanism. What matters is clearly defining **who is being authenticated, what evidence is checked, and what decision is made**.

## 3. What should the gateway verify?

The gateway is a useful control point to verify credentials before requests travel deeper into the system. For JWT access tokens, a gateway typically checks at a minimum:

1. Token structure and format conform to the profile accepted by the endpoint.
2. The algorithm is on the allowlist and matches the key type.
3. The JWS signature is valid using a key retrieved from a configured trusted source.
4. `iss` matches a trusted issuer.
5. `aud` matches the gateway or resource/API according to the token contract.
6. `exp`, `nbf`, and time bounds are valid, accounting for a defined small clock skew.
7. The token type/profile matches, avoiding confusion between access tokens and ID tokens or assertions meant for other purposes.
8. Claims have data types and structure conforming to the profile.
9. Scopes or coarse permissions are sufficient to enter the requested route.

If the token is a JWE, the gateway must decrypt and verify the authentication tag with the appropriate key before using the plaintext. If the payload is a nested JWT, layers must be processed according to the defined profile and the required signature layer verified.

### The gateway cannot make all permission decisions for the service

The gateway may know that a request is permitted to call `POST /orders`, but it may not know whether the user has permission to modify **the specific order** targeted by the request. That decision can depend on:

- Whether the order belongs to the right user or tenant.
- The current state of the order.
- Whether the user holds a role that manages that order.
- Limits, approval workflows, or business policies.
- The relationship between subject, actor, and resource at processing time.

Therefore, the gateway should perform token verification and route control; the service owning the resource must perform authorization for the specific business action.

## 4. Does a backend service need to re-verify the JWT?

The answer depends on how the service receives identity and on the designed trust model. Two common models exist.

### Model A — The service verifies the access token itself

The gateway forwards the access token to the service. The service independently verifies the signature, issuer, audience, expiration, and claims against the profile the service accepts.

This model fits when:

- The service can be called from multiple gateways or callers.
- The service has internal endpoints where it cannot be guaranteed that every request passes through a single gateway.
- The service needs its own audience and scope controls.
- The service is an independent security boundary or requires defense in depth.

The token must have an audience matching the receiving service. If a token is only for `orders-api`, the Payments Service should not accept it just because the Orders Service verified it successfully. The Payments Service needs a credential intended for itself or a trusted delegation mechanism.

### Model B — The gateway verifies and forwards a trusted identity context

A service may not receive the user's raw JWT. The gateway verifies the external token and then sends a protected identity context over an authenticated service-to-service channel.

The identity context can be:

- A signed internal assertion with a target audience and short lifetime.
- Metadata transmitted over an mTLS connection, where the receiving service authenticates the gateway's identity and trusts only fields generated by the gateway.
- An internal credential issued by the system according to a dedicated delegation profile.

This model is only secure when trust conditions are clearly designed and enforced:

- The service only accepts requests from an authenticated caller, such as a gateway with a service identity via mTLS.
- The backend cannot be reached directly from untrusted networks, or direct paths have equivalent authentication.
- The gateway strips client-sent identity headers and regenerates values only after verification.
- The identity context is protected against tampering and bound to the right receiving service.
- The service knows exactly which issuer/gateway is allowed to issue contexts and which schema is accepted.
- There is a short lifetime, limited permissions, and appropriate replay handling.

**Merely placing a service inside a private network is not enough to trust all identity headers.** Network misconfiguration, SSRF, a compromised service, or an unauthorized internal caller can all bypass this boundary.

## 5. Why must client-supplied identity headers never be trusted?

A common anti-pattern is having a gateway or proxy add headers such as:

~~~http
X-User-Id: user-123
X-User-Roles: admin
X-Tenant-Id: tenant-17
~~~

If the backend accepts these headers without authenticating the sender, a client can add or modify them to impersonate another user or escalate privileges.

Example malicious request:

~~~http
GET /admin/reports HTTP/1.1
Host: api.example
X-User-Id: administrator
X-User-Roles: admin
~~~

If the gateway checks the token but still forwards client-supplied headers, or the backend prioritizes those headers, an attacker can bypass identity checks.

### Identity header handling rules

1. At the edge receiving client requests, strip internal identity headers reserved for the gateway.
2. Regenerate headers only after verifying the credential and mapping subject/claims per policy.
3. Forward only over connections with caller authentication, such as mTLS or equivalent service identity.
4. The backend must verify caller identity and accept identity contexts only from configured sources.
5. If the backend can be called directly, that path must also protect the identity context; do not rely on the assumption that the gateway always sits in front.

A header name does not create trust. Trust comes from the transport channel, caller identity, context integrity, and verification policies at the receiver.

## 6. Audience prevents tokens from being misused across services

The `aud` claim identifies the intended recipient of a token. This is an important mechanism when a system has multiple APIs or independent services.

Suppose an issuer issues a token:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456300
}
~~~

The Orders Service can accept the token if issuer, audience, signature, expiration, and policy are valid. The Payments Service must not automatically accept the same token because it is not the intended audience.

If the Orders Service needs to call the Payments Service, the system should use a credential issued for the Payments Service that expresses the required permissions. Options include:

- A dedicated service-to-service token for the Orders Service.
- Token exchange to trade the inbound token for a token with an audience and scope suited to the Payments Service.
- An internal identity/delegation assertion issued under a clear profile.

Do not use a single token with an overly broad audience for the entire system just to avoid per-service token issuance. That increases the impact if a token is leaked and enables confused deputy vulnerabilities.

## 7. Token exchange and delegation between services

OAuth 2.0 Token Exchange (RFC 8693) provides a standard mechanism to exchange one security token for another according to the context and policy of the Authorization Server.

For example, the Orders Service receives an access token intended for the Orders API. When it needs to call the Payments Service on behalf of the user, the Orders Service can request a new token with an audience/resource and scope for the Payments Service, if the AS allows that delegation.

~~~mermaid
sequenceDiagram
    participant U as Client
    participant O as Orders Service
    participant AS as Authorization Server
    participant P as Payments Service

    U->>O: Access token aud=orders-api
    O->>O: Verify token and permissions on order
    O->>AS: Token exchange: subject token + actor identity + target audience
    AS->>AS: Check trust, delegation, and policy
    AS-->>O: Token aud=payments-api, scope=payments:authorize
    O->>P: Request + token for Payments
    P->>P: Verify issuer, audience, scope, and caller
    P->>P: Authorize payment operation
    P-->>O: Result
~~~

The new token can preserve the user as subject and represent the acting service as actor according to supported profiles. This helps the Payments Service distinguish:

- **Subject:** the principal on whose behalf the action is performed.
- **Actor/client:** the service actually sending the request.
- **Audience/resource:** the receiving service permitted to use the token.
- **Scope/authorization details:** the actions allowed in that context.

Token exchange does not automatically grant delegation. The Authorization Server must determine which clients may exchange tokens, which subjects may be represented, which audiences may be requested, and which permissions may be issued. The receiving service must still verify the new token and check permissions on the resource.

## 8. Service-to-service authentication differs from user authentication

When the Orders Service calls the Payments Service, there are at least two independent questions:

1. **Who is calling?** This is the identity of the service/client sending the request.
2. **Who is the service acting on behalf of, and what is it permitted to do?** This is the subject, delegation context, and business permissions.

mTLS can authenticate the workload or service identity at the connection layer. But mTLS alone does not prove that the end user has permission to pay for the order. Conversely, the user's JWT does not necessarily prove that the calling service is allowed to access an internal endpoint.

A sensitive request may require both:

- Authenticating the caller as the Orders Service via mTLS or a service credential.
- Verifying the access token/delegation token intended for the Payments Service.
- Checking subject, actor, tenant, scope, and resource state.
- Enforcing the Payments Service's policies before executing the action.

Never use one identity to infer the other. Service identity and user identity serve different roles and must be linked under explicit policies.

## 9. Re-checking claims at each service according to its responsibility

"Re-checking" does not mean every service must repeat the exact same steps as the gateway. It means the receiving service must establish sufficient evidence and conditions to make its own decision.

| Check | Gateway | Receiving service |
| --- | --- | --- |
| Credential origin authentication | Verify issuer/key and token profile | Verify token itself or verify identity context from a trusted caller |
| Audience | Check token is intended for API/gateway per profile | Check token/context is intended for the service itself |
| Expiration | Check `exp`, `nbf`, and clock skew | Reject expired context; apply own time policy |
| Coarse scope/permission | Can check permission to call route | Check permissions required for the business operation |
| Tenant/resource ownership | Can check at route level if sufficient data exists | Resource-owning service checks tenant and resource relationship |
| Service caller | Authenticate internal caller when needed | Authenticate calling service via mTLS or internal credential |
| Replay/revocation | Can enforce at perimeter | Enforce based on token type and operation risk |
| Audit | Log decision at gateway | Log actor, subject, and business decision |

A service can trust the gateway's verification result if the identity context is transmitted over a trusted channel and the backend only accepts contexts from an authenticated gateway. However, a service should not trust a boolean flag like `X-Token-Verified: true` from an arbitrary request. The receiver must know who made that assertion and why the assertion cannot be forged.

## 10. Do not turn the gateway into a confused deputy

A **confused deputy** occurs when a component with high privileges is persuaded to exercise its authority for a caller that lacks corresponding permissions.

Example:

- The gateway or service holds a credential to call the Payments Service.
- A user only has permission to read orders.
- A request passes through the Orders Service asking to make a payment.
- The Orders Service uses its own broad credential to call Payments without passing or checking user delegation.

The Payments Service only sees a trusted caller—the Orders Service—and may execute an operation that the original user was not permitted to perform.

To reduce risk:

- Separate service authentication from user authorization.
- Maintain clear subject/actor context when delegation is allowed.
- Use tokens with limited audience and scope for the receiving service.
- Have the Authorization Server govern token exchange and delegation.
- Have the target service check permissions on the resource and business state.
- Do not let a service exercise machine privileges broader than what policy grants to the current request.

A service may have technical authority to call another service, but every action on behalf of a user must still obey delegation policy and authorization at the resource owner.

## 11. Asynchronous boundaries: message brokers and background workers

Not all requests are processed synchronously. A service may place a message onto a queue for a worker to process later. By then, the original access token may have expired before the worker runs.

Do not pass the raw bearer token into the message by default and assume a valid signature is enough to process safely. Determine whether the message represents:

- An event that already occurred, such as `OrderCreated`.
- A command to execute, such as `CapturePayment`.
- A request to continue processing on behalf of a specific subject.

Design options:

- Use broker authentication/authorization to authenticate producers and consumers.
- Sign or protect messages via an agreed mechanism if cross-broker origin verification is needed.
- Carry minimal subject, actor, tenant, and correlation ID when audit/delegation is required.
- Bind the message to the permitted consumer/audience or job type.
- Set processing deadlines, nonce/idempotency keys, and duplicate-processing protection.
- For commands requiring permissions at execution time, re-evaluate policy or obtain a fresh credential per delegation policy; do not blindly rely on stale permissions embedded in the message.
- Limit payload contents and avoid putting long-lived access tokens into queues/logs unnecessarily.

An immutable event recording a confirmed occurrence can be processed under its own event trust model. A command requesting a funds transfer or data mutation needs explicit authorization at the time the worker executes.

## 12. Caching verification results and the risk of trusting stale data

To reduce signature verification overhead, a service may cache verified results or metadata. Caching must not violate time or trust conditions.

Consider:

- Cache entries must not outlive `exp` or the identity context's lifetime.
- Cache keys must be bound to the specific token/context, issuer, and profile; never cache solely by subject.
- When keys are revoked or JWKS changes, have a cache refresh policy.
- When rapid revocation is required, have an appropriate denylist/introspection or invalidation mechanism.
- Do not reuse a verification result from one audience for another service.
- Do not use caching to bypass authorization on resources whose state changes rapidly.

Even when signatures and claims are cached as valid, permissions on a resource can change between two requests. For example, a user may just have had admin privileges revoked, or an order may have transitioned to a non-cancellable state. Authorization must be evaluated against data and policy at the time of the operation.

## 13. Error handling at each boundary

Every component must reject a request when it cannot establish the required identity or permissions. Never "fail open" by skipping verification when a JWKS endpoint errors, a service identity is unclear, or an identity context is invalid.

Rules:

| Situation | Appropriate behavior |
| --- | --- |
| Invalid signature or malformed token | Reject credential |
| Untrusted issuer | Reject |
| Audience not intended for receiving service | Reject |
| Expired or not-yet-valid token | Reject |
| Unauthenticated calling service | Reject connection/request |
| Identity header from client or untrusted caller | Strip/ignore and do not use as identity |
| Valid token but insufficient scope | Reject action due to missing permission |
| Valid subject but does not own resource | Reject per resource policy |
| Unable to fetch keys or verify | Reject or apply defined availability policy; do not trust unverified tokens |
| Duplicate message or reused idempotency key | Return stored result or reject per operation semantics |

In HTTP APIs, `401` typically indicates a missing or invalid credential; `403` indicates identity has been established but permissions are insufficient. Systems may use internal error codes or other protocol-specific responses, but should not leak sensitive details about keys, internal issuers, or policies.

## 14. Example: gateway verifies properly, yet the service must still reject

A user has a token:

~~~json
{
  "iss": "https://identity.example",
  "sub": "user-123",
  "aud": "orders-api",
  "scope": "orders:read",
  "exp": 1893456300
}
~~~

The gateway successfully verifies the signature, issuer, audience, and expiration. The user calls the Orders Service to read an order. The Orders Service checks read permission and confirms the order belongs to the subject's tenant; the request is allowed.

Next, the Orders Service calls the Payments Service to capture payment. If it passes the exact token above to the Payments Service:

- `aud` is only for `orders-api`, not `payments-api`.
- Scope only contains `orders:read`, with no payment permission.
- The token does not prove the Orders Service is permitted to perform the action on behalf of the user.

The Payments Service must reject that token. If business logic permits, the Orders Service needs to use token exchange or a delegation credential with audience `payments-api`, appropriate scope, and actor as Orders Service. The Payments Service verifies the new credential, authenticates the caller, and checks payment/order state before executing.

This example shows that **a single successful verification at the gateway is not a system-wide pass**. Each service only accepts and executes permissions explicitly granted to it.

## 15. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Assuming gateway verification means backend needs no trust checks | Requests via other paths can bypass the gateway | Verify token or identity context at the backend boundary |
| Trusting all requests from a private network | Compromised internal caller can impersonate | Authenticate service identity and restrict network paths |
| Trusting client-sent `X-User-Id` or `X-User-Roles` | User spoofing and privilege escalation | Strip inbound headers, build context after verification, and protect channel |
| Using an Orders-audience token for Payments | Token substitution or confused deputy | Use token exchange/audience intended for Payments |
| Authenticating only the service caller, ignoring subject | Service may use machine privileges on behalf of user | Preserve delegation context and check authorization |
| Checking scope only at the gateway | Missing ownership, tenant, and resource state checks | Resource-owning service checks business permissions |
| Forwarding external tokens to all services | Expands token reach and increases leak impact | Forward only when audience allows; otherwise exchange |
| Trusting `X-Token-Verified: true` header | Callers can self-assert verification results | Use assertions/trusted channels with origin authentication |
| Putting bearer tokens in message queues unnecessarily | Tokens may persist in brokers/logs/backups | Use minimal identity context and message handling policies |
| Caching verification results indefinitely | Continuing to trust expired or revoked tokens/keys | Bound TTL and handle key/revocation invalidation |
| Failing to distinguish 401 and 403 | Difficult operations and incorrect error handling | Distinguish invalid credentials from insufficient permissions |

## 16. Service boundary design checklist

**At edge and gateway**

- Define the token profile and credential types accepted by endpoints.
- Verify signatures/MACs or decrypt JWEs using trusted keys.
- Check issuer, audience, expiration, token type, and claims.
- Check scope at the route level when appropriate.
- Strip client-sent identity headers and regenerate them only after verification.
- Limit request size, prevent replay per profile, and redact tokens from logs.
- Do not treat the gateway as the sole decider of resource permissions.

**At the receiving service**

- Authenticate the calling service via mTLS or an appropriate service identity mechanism.
- Clearly specify whether raw JWTs or trusted identity contexts are accepted.
- If verifying JWTs itself, check audience, issuer, key, expiry, and claims against its own profile.
- If trusting an identity context, authenticate issuer origin, transport channel, audience, and context lifetime.
- Do not trust identity headers from unauthenticated callers.
- Check scope, tenant, ownership, state, and permissions on the resource.
- Keep subject and actor distinct when delegation is used.
- Apply replay, revocation, and cache policies according to risk level.

**When calling other services or processing asynchronously**

- Use tokens with an audience intended for the receiving service.
- Use token exchange/delegation when acting on behalf of a user is required.
- Limit scope and lifetime to the action.
- Authenticate service identity independently of user identity.
- Do not forward bearer tokens more broadly than necessary.
- Protect messages, verify producers/consumers, and handle idempotency.
- Re-evaluate permissions when workers execute if policy requires.

**Takeaway:** Gateway token verification helps protect the perimeter, but it does not replace establishing trust and authorization at services. A receiving service must know who the caller is, who the subject is, who the token/context is intended for, and which actions are permitted. It can verify JWTs itself or trust an identity context issued by the gateway, but the latter is only safe when caller, channel, issuing origin, and context integrity are all protected. Audience, token exchange, service identity, and authorization at the resource owner prevent token misuse across services and reduce confused deputy risks.

### Reference standards

- **RFC 7519 — JSON Web Token (JWT):** claims `iss`, `sub`, `aud`, `exp`, `nbf`, `iat`, and `jti`.
- **RFC 8725 — JSON Web Token Best Current Practices:** checking issuer, audience, algorithms, and distinguishing JWT types.
- **RFC 9068 — JSON Web Token (JWT) Profile for OAuth 2.0 Access Tokens:** JWT access token profile and validation at Resource Servers.
- **RFC 8693 — OAuth 2.0 Token Exchange:** exchanging tokens, subject tokens, actor tokens, and delegation between services.
- **RFC 8705 — OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens:** authenticating clients/services via mTLS and binding tokens to certificates.
- **RFC 7662 — OAuth 2.0 Token Introspection:** checking token state at the Authorization Server.
- **RFC 9700 — Best Current Practice for OAuth 2.0 Security:** recommendations for protecting access tokens and limiting privileges.
