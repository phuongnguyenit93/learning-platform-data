# JWT at the API Gateway and at the Resource Service

In a multi-service architecture, the API gateway is typically the entry point that receives requests from clients, while resource services are where business data is read or modified. Both the gateway and the services can participate in access control, but they sit at different trust boundaries. If only the gateway verifies JWTs and downstream services trust every internal request, a path that bypasses the gateway or a compromised service can undermine the entire system.

This lesson belongs to the **Service Boundaries** chapter of the **Security – JSON Web Token (JWT)** module. It explains how to divide JWT verification and authorization responsibilities between the gateway and resource servers, choose between forwarding tokens or creating service-specific tokens, protect internal identity contexts, and test trust boundaries. Its scope applies across all platforms, languages, and frameworks.

## 1. Where do the gateway and resource service sit?

The API gateway is the component that receives requests from clients, routes them to the appropriate API, and typically performs edge controls such as TLS termination, rate limiting, format validation, preliminary authentication, and API-level access policies.

A resource service is a service that owns or provides a business resource. For example:

- A billing service manages invoices.
- An order service manages orders.
- A profile service manages user profiles.
- A payment service executes payment transactions.

A resource service must protect the data and actions it directly controls. Therefore, the service needs a way to determine which workload a request comes from, which principal it represents, and whether that principal has permissions on the specific resource.

~~~mermaid
flowchart LR
    C["Client"] -->|"Access token"| G["API Gateway"]
    G -->|"Internal request"| O["Order Service"]
    G -->|"Internal request"| B["Billing Service"]
    G -->|"Internal request"| P["Profile Service"]
    O --> D1[("Order DB")]
    B --> D2[("Billing DB")]
    P --> D3[("Profile DB")]
    I["Authorization Server / IdP"] -. "Issuer, keys, metadata" .-> G
    I -. "Issuer, keys, metadata" .-> O
    I -. "Issuer, keys, metadata" .-> B
    I -. "Issuer, keys, metadata" .-> P
~~~

The gateway is a useful protection layer, but it is not inherently the sole component responsible for protecting all resources. If a service can be called directly, it must verify credentials and permissions itself. If a service only accepts requests from an authenticated gateway and receives a trusted internal security context, the architecture must enforce that boundary through workload identity, transport channels, and network policies.

## 2. Distinguishing token authentication from resource authorization

Two decisions are frequently conflated:

- **Authentication / token validation:** Is the token valid according to the accepted issuer, signature, audience, expiration, and profile?
- **Authorization:** Is the subject or workload allowed to perform the action on the specific resource?

The gateway can verify the token and check permission to call a route, for example requiring the `orders:read` scope for an order-reading endpoint. However, the gateway usually does not own sufficient business state to know whether the user is allowed to read order number 42 or which tenant that order belongs to.

The resource service needs to check permissions at the resource level:

- Does the subject have permission to read or modify this record?
- Does the resource belong to the tenant in the verified context?
- Is the order in a state that permits cancellation?
- Does the user have a valid relationship with this account or profile?
- Does the request exceed the permission limits granted to the token?

A valid token only proves that the credential is accepted according to the profile. It does not imply that every action or every resource ID is permitted.

### 2.1. Example of two-layer checking

The client sends a request:

~~~http
GET /api/orders/order-42 HTTP/1.1
Host: api.example.org
Authorization: Bearer <access-token>
~~~

The gateway can check:

1. The token has a valid signature and the issuer is in the trusted configuration.
2. The audience matches the API or the designed gateway model.
3. The token is not expired and is the correct access token type.
4. The token has the `orders:read` scope.
5. The route is permitted to be accessed from this client/application.

The order service then checks:

1. The request comes from a workload/gateway trusted by the architecture.
2. The identity context or access token is verified according to the internal contract.
3. The subject has permission to read `order-42`.
4. The order belongs to a tenant that the subject is permitted to access.
5. No business rule prohibits the action.

If the gateway only checks the scope while the service does not check permissions on `order-42`, the system can suffer from Broken Object Level Authorization (BOLA), also commonly referred to as IDOR in some contexts.

## 3. What should the gateway check?

The gateway is a policy enforcement point at the edge. Checks typically suited to this position include:

| Check | Purpose |
| --- | --- |
| TLS and client connection | Protect the transport channel and authenticate endpoints per configuration |
| Token structure and size | Reject malformed or oversized requests |
| Signature/MAC and algorithm | Accept only tokens verified under allowed algorithms |
| Issuer | Accept only registered issuing authorities |
| Audience or resource | Avoid accepting tokens intended for another API |
| Expiration and validity timestamps | Reject expired or not-yet-valid tokens |
| Token type/profile | Distinguish access tokens from ID tokens or other token types |
| Scope/route policy | Control access at the API/operation level |
| Rate limit and quota | Throttle abuse per verified client, subject, or workload |
| Request size/schema | Reduce attack surface and input errors |
| Audit metadata | Record decisions without storing raw tokens |

The gateway should not infer the issuer, key, or algorithm from arbitrary data supplied by the token. Trust configuration, algorithm allowlists, JWKS sources, and route mappings must be governed outside the token.

### 3.1. The gateway does not replace verification at the resource service

If a resource service receives a bearer token directly, the service must verify the token against the audience and profile it accepts. Headers such as `X-User`, `X-Role`, or `X-Authenticated-Subject` sent with a request should not be treated as proof of identity.

There are two main patterns:

1. **Token passthrough:** The gateway forwards the access token to the service; the service independently verifies the token and permissions.
2. **Gateway edge authentication termination:** The gateway verifies the external token and constructs an internal security context; the service trusts this context only when the request comes from an authenticated gateway/workload and clients cannot spoof the path.

The second pattern can be appropriate, but a clear trust boundary must be designed. Merely stripping the `Authorization` header and adding `X-User` is not enough.

## 4. Pattern A: forwarding the access token to the resource service

In the token passthrough pattern, the client sends the access token to the gateway; the gateway can perform preliminary verification and then forward the original token to the resource service. The service verifies the token itself and enforces resource permissions.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant AS as Authorization Server
    participant S as Resource Service
    C->>G: Request + Bearer access token
    G->>G: Validate token and edge policy
    G->>S: Forward request + access token
    S->>S: Verify token against audience/profile
    S->>S: Check permissions on resource
    S-->>G: Business result
    G-->>C: Response
    Note over G,S: The service remains responsible for protecting its own resources
~~~

### 4.1. Advantages

- The resource service can verify independently and does not need to trust the gateway as the sole JWT checker.
- The service can be called through multiple valid paths as long as each path complies with the same profile.
- User claims and scopes remain in the original token, reducing the need to invent custom identity headers.
- The gateway can reject invalid requests early to reduce load on the service.

### 4.2. Conditions and limitations

- The audience must allow the resource service to receive that token.
- The token must only be forwarded to services matching its audience and granted permissions.
- Each service must manage issuers, keys, algorithms, JWKS caching, and rotation according to policy.
- Multiple services verifying the same token does not grant the token broader permissions; each service still checks its own scopes and resources.
- If a token has an overly broad audience, a token leaked at one service can be used at many other services.
- The gateway and services need to align on profile, clock skew, token type, and error handling.

### 4.3. When should the original token NOT be forwarded?

Do not forward the original token just because the target service resides in the same internal network. If a token was issued for the Billing API but the gateway sends it to the Payment API, the Payment API must reject it due to an audience mismatch.

When a service needs to call another service on behalf of a user, use delegation or token exchange to obtain a credential dedicated to the target resource. If the request is purely background work by the service and does not represent a user, use the service's workload identity/credential instead of reusing a user token.

## 5. Pattern B: gateway verifies and passes an internal security context

In this pattern, the gateway verifies the external access token and creates an authenticated context for downstream services to consume. The context may contain the subject, issuer, client, scope, tenant, and request ID according to an internal contract.

This pattern is only secure if the resource service can authenticate that the context genuinely comes from a trusted gateway and requests cannot bypass the gateway via a weaker path.

### 5.1. Processing flow

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as API Gateway
    participant S as Resource Service
    C->>G: Request + access JWT
    G->>G: Verify signature, iss, aud, exp, typ, scope
    G->>G: Build internal identity context
    G->>S: Request + context over mTLS
    S->>S: Authenticate gateway workload
    S->>S: Validate context schema and origin
    S->>S: Authorize on resource
    S-->>G: Result
    G-->>C: Response
~~~

### 5.2. Do not trust client-supplied identity headers

A malicious request can add:

~~~http
X-Authenticated-User: admin
X-Authenticated-Role: superuser
X-Tenant-ID: company-7
~~~

If the gateway preserves those headers and the downstream service trusts them, the client can spoof identities or tenants.

The gateway must:

1. Strip or overwrite all internal identity headers that could be sent by an external client.
2. Construct the context exclusively from the verified token and trusted policies.
3. Send the context over an authenticated channel, typically TLS/mTLS between the gateway and the service.
4. Allow only registered gateway workloads to call the endpoint that accepts the context.
5. Never expose the same endpoint on the public network or an unauthenticated path.

The resource service must:

- Authenticate the calling workload's identity, not merely check an IP address or header name.
- Accept headers/context only according to a defined schema.
- Reject contexts missing required fields, having wrong types, or coming from an invalid source.
- Disallow direct client access to internal endpoints with spoofed headers.
- Log the context origin and request ID for investigation.

### 5.3. mTLS authenticates the workload, not the user

mTLS can prove that a connection comes from a gateway workload issued an appropriate certificate. It does not by itself prove that the end user has permission to read an invoice or modify an order.

The service still needs an identity context from a trusted origin and must check resource permissions. The two layers answer two different questions:

- mTLS/workload identity: **which service is calling me?**
- user/delegation context: **who is the service acting on behalf of, and within what scope?**

Do not infer that the user is an admin just because the request came from the gateway.

### 5.4. When is a signed internal assertion needed?

If the context must traverse multiple hops, queues, or operational domains where mTLS is insufficient to protect origin end-to-end, a signed, short-lived internal assertion with an audience dedicated to the receiving service can be used.

An internal assertion must have:

- An identified and trusted issuing issuer/workload.
- An audience specifying the exact receiving service.
- Distinguished subject and actor.
- Minimal scopes/permissions for the task.
- Short lifetime, with replay protection if required.
- Separately managed signing keys and rotation procedures.

Do not invent a secret header format or an internal token without a schema, lifecycle, and verification procedure. When a token representing a user is needed for a target service, OAuth Token Exchange is usually a more standardized choice.

## 6. Pattern C: Token Exchange or delegation for downstream services

OAuth 2.0 Token Exchange (RFC 8693) enables a client or service to exchange one security token for another token suitable for the next resource, audience, or permission scope.

For example:

- A client has an access token intended for the API gateway or an aggregator API.
- The gateway/service needs to call the Billing service on behalf of the user.
- The gateway/service sends the subject token to the Authorization Server under a permitted policy.
- The Authorization Server issues a new token with the Billing service as the audience and a narrower scope.
- The Billing service verifies the new token and checks permissions on the invoice.

~~~mermaid
sequenceDiagram
    participant C as Client
    participant G as Gateway / Aggregator
    participant AS as Authorization Server
    participant B as Billing Service
    C->>G: Request + token for entry API
    G->>AS: Token Exchange: subject token + resource/audience
    AS->>AS: Validate delegation rights and policy
    AS-->>G: Access token for Billing
    G->>B: Request + token audience=Billing
    B->>B: Verify token and resource permissions
    B-->>G: Result
    G-->>C: Response
~~~

### 6.1. Why is token exchange useful?

- Downstream tokens have a specific audience, reducing misuse of tokens at other services.
- Scopes can be narrowed to the task.
- The Authorization Server controls which services are allowed to act on behalf of a user.
- Subject/actor or delegation relationships can be represented according to the profile.
- The entry token does not need to be shared across all services.

### 6.2. Distinguishing subject and actor

In delegation, it is necessary to distinguish:

- **Subject:** the user or principal to whom the permissions/task pertain.
- **Actor:** the service/client executing the request on behalf of the subject.

For example, the subject is `user-42` while the actor is `order-orchestrator`. Audits must reflect both to know on whose behalf the action was performed and which service performed it.

Do not replace the subject with the service identity and drop the user context if business policy requires knowing the end user. Conversely, do not assume every service-to-service request has a user subject; background tasks may only represent a workload.

### 6.3. Do not turn token exchange into arbitrary privilege

The Authorization Server must verify:

- Whether the client/service requesting the exchange is permitted to act as an actor.
- Whether the subject token is valid and active.
- Whether the target resource/audience is permitted to receive a token.
- Whether the requested scopes fall within delegable permissions.
- Whether tenant, user, client, and grant-type policies allow it.

Token exchange is not a way for a service to escalate privileges or obtain a token for any arbitrary API.

## 7. Audience and scope must align with service boundaries

### 7.1. Audience identifies the recipient

The `aud` claim identifies one or more intended recipients for which the token was issued. A resource service must check that the token has an audience matching the service itself or its configured resource identifier.

Example:

~~~json
{
  "iss": "https://identity.example.org",
  "sub": "user-42",
  "aud": "https://billing-api.example.org",
  "scope": "invoice:read",
  "exp": 2000000000
}
~~~

The Billing service can accept this token if the issuer, signature, lifetime, token type, and policy are all valid. The Order service should not accept it merely because the token was signed by the same issuer.

### 7.2. Broad audiences increase blast radius

A token with an audience covering multiple services can be convenient for forwarding, but if the token is leaked at one service, many other services may accept the same credential.

Prefer:

- Audiences scoped per resource server or well-bounded resource set.
- Separate tokens for downstream services when delegation is required.
- Minimal scopes for the specific operation.
- Avoiding generic audiences like "all internal APIs" unless justified with proper controls.

### 7.3. Scope does not replace object-level permissions

Scope typically describes a group of permissions or operations granted to a client/token, such as `invoice:read`. It does not necessarily mean the user is allowed to read all invoices.

The Billing service must still check:

- Which subject or tenant the invoice belongs to.
- Whether the subject has the appropriate role for that invoice.
- Whether the invoice is restricted by state or business rules.
- Whether special permissions require additional confirmation.

Scope is a necessary condition in many models, not sole proof allowing access to all resources.

## 8. Service-to-service: distinguishing user tokens and workload identities

A request from service A to service B can run in two contexts:

1. **On behalf of a user:** service A is executing a task on behalf of an authenticated user.
2. **Workload-to-workload:** service A is performing the workload's own work, with no end user involved.

The two cases should not share the same credential model.

| Context | Appropriate credential | Information to preserve |
| --- | --- | --- |
| Service calling on behalf of a user | Delegated/exchanged token for the target service | Subject, actor, audience, scope |
| Periodic background job | Workload identity or client credential per policy | Workload principal and task permissions |
| Service calling another service with its own authority | Access token for the target workload/service | Client/workload identity, audience, and scope |
| Gateway forwarding a user request | Token passthrough or protected identity context | User subject and authentication origin |

Do not take an active user's access token to use as the credential for all background jobs. Likewise, do not use a service's token to assume the permissions of an end user.

### 8.1. Controlling confused deputy

A confused deputy occurs when a service with broad permissions is tricked by a caller into using the service's own privileges for an action the caller is not authorized to perform.

Example: The Order service has a credential to call the Payment service to issue refunds. A user who only has permission to view orders sends a request that causes the Order service to use its internal credential to issue a refund.

To prevent this:

- Preserve subject/actor and delegation context when tasks act on behalf of a user.
- Check user permissions before exercising workload privileges.
- Narrow the scopes of workload credentials.
- Never let the client decide which privilege the service will use.
- Have the Payment service enforce its own policy rather than trusting every request from the Order service.
- Audit both the user subject and the workload actor.

## 9. Protecting internal paths

Even when tokens are verified properly, the internal network and hops between services still require controls.

### 9.1. TLS/mTLS between workloads

- Use TLS for internal requests carrying tokens, identity contexts, or sensitive data.
- Consider mTLS for mutual workload authentication.
- Manage issuance, rotation, and revocation of certificates and workload identities.
- Do not treat a private network/VPC as sufficient to trust every request.
- Block unauthorized direct access paths to services.

### 9.2. Network policy and service exposure

A resource service should expose endpoints only to necessary callers. Network policies, firewalls, private endpoints, or service meshes can be used to restrict paths. However, network controls do not replace workload verification or authorization at the service.

If the gateway is considered the sole entry point:

- Only permitted gateways/workloads may access endpoints accepting identity contexts.
- Do not expose those same endpoints to the Internet.
- Test direct-to-service call paths.
- Test scenarios where the gateway is compromised; do not assume the gateway is always safe.

### 9.3. Do not trust headers just because they arrive from the internal network

Headers such as `X-User`, `X-Role`, `X-Tenant`, `X-Forwarded-User`, or `X-Authenticated-Client` can be spoofed if a service receives requests from an untrusted source or a proxy fails to strip client-supplied headers.

Specify:

- Who is allowed to create headers/contexts.
- Which hops are allowed to forward them.
- How the sending workload is authenticated.
- Which headers must be stripped at the edge.
- The schema, data types, and version of the context.
- How replay is prevented if a context can be captured and replayed.

## 10. Choosing a pattern by architecture

| Situation | Typically appropriate pattern | Control points |
| --- | --- | --- |
| Both gateway and service can receive direct requests | Token passthrough; each resource service verifies independently | Correct audience, consistent issuer/keys, resource permissions at service |
| Only the gateway may call the service; service does not accept external tokens | Gateway verifies and passes internal context | mTLS/workload identity, header stripping, no bypass paths |
| One service calls another service on behalf of a user | OAuth Token Exchange/delegation | Subject/actor, downstream audience, and scope |
| Background job calls an API | Workload identity/client credential | Minimal workload permissions, no user impersonation |
| Multiple APIs have very different revocation/permission requirements | Per-resource tokens or opaque/introspection depending on requirements | Revocation state, cache, SLA, and audience boundaries |
| Service handles sensitive data/operations | Service verifies context and resource authorization independently | Do not rely solely on gateway route policies |

There is no single pattern right for every system. Choose based on direct reachability, number of services, delegation requirements, revocation SLAs, and the independence of each resource server.

## 11. Design and implementation workflow

1. **Map trust boundaries:** identify client, edge, gateway, services, authorization server, and internal hops.
2. **List access paths:** through which gateway, service mesh, job, admin tool, or internal endpoint can requests reach the resource service?
3. **Identify resource owners:** which service owns the data and bears ultimate responsibility for access decisions?
4. **Select the token pattern:** passthrough, internal context, or token exchange per flow.
5. **Define audiences:** for which resource server or resource set is each token issued?
6. **Define scopes:** which scopes permit calling an operation; where are object/tenant permissions checked?
7. **Define workload trust:** how does a service authenticate the gateway/caller using TLS, mTLS, or workload identity?
8. **Standardize context:** if passing an identity context, specify issuer, subject, actor, tenant, scope, request ID, data types, and lifetime.
9. **Block spoofing/bypass:** strip external headers, lock down internal endpoints, and restrict network paths.
10. **Design error handling:** define 401/403 responses, downstream token failures, introspection timeouts, and behavior when key sources are unavailable.
11. **Design auditing:** log subject, actor, client, audience, operation, and outcome; never log raw tokens.
12. **Test each boundary:** wrong-audience tokens, direct service calls, header spoofing, calls from untrusted workloads, and object-level permissions.

## 12. Real-world scenarios

### Scenario A — Gateway verifies, but the service does not

The gateway checks the signature and scope and forwards the request. An internal endpoint of the Billing service is accidentally exposed on another network. An attacker calls that endpoint directly with the header `X-Role: admin`.

**Lesson:** if a service accepts bearer tokens, it must verify them itself. If a service accepts context from the gateway, it must authenticate the workload and block all bypass paths.

### Scenario B — Token has Billing's audience but is forwarded to Payment

The gateway receives a token intended for the Billing API and forwards the exact token to the Payment service. The Payment service verifies the signature but ignores the audience.

**Lesson:** a valid signature does not make a token suitable for every resource. Payment must verify its own audience and reject tokens intended for another recipient.

### Scenario C — Gateway adds headers without stripping client-sent headers

A client sends `X-Authenticated-User: admin`. The gateway appends another header or leaves the old one intact; the downstream service picks the untrusted value.

**Lesson:** the edge must strip/overwrite client-supplied identity headers; services must only accept context from an authenticated gateway.

### Scenario D — Valid scope, but cross-tenant access

A token has the `invoice:read` scope. A user changes the invoice ID in the URL to an invoice belonging to another tenant. The gateway permits the route because the scope is valid.

**Lesson:** the Billing service checks tenant and permissions on each invoice; scope does not replace object-level authorization.

### Scenario E — Service uses its own credential to act beyond user permissions

The Order service has permission to call the Payment API to issue refunds. A user who is only permitted to view orders exploits an endpoint to make the Order service call refund using its workload privilege.

**Lesson:** preserve delegation context, check user permissions before exercising workload privileges, and let the Payment service enforce its own policies.

### Scenario F — Sharing a single token across all microservices

The issuer issues tokens with a shared audience for all internal APIs and broad scopes. A compromised service leaks the token, and the attacker uses it to call multiple services.

**Lesson:** narrow audience and scopes, use dedicated downstream tokens or appropriate workload identities, and limit blast radius.

## 13. Service boundary security checklist

### Gateway

- [ ] Verify signature/MAC, issuer, audience, expiration, and token profile.
- [ ] Accept only algorithms and issuers in trusted configuration.
- [ ] Enforce scope/route policies at the API level.
- [ ] Do not use unverified claims for routing or granting permissions.
- [ ] Strip/overwrite client-sent identity headers.
- [ ] Do not log raw tokens.

### Resource service

- [ ] If accepting bearer tokens, independently verify against the service's audience/profile.
- [ ] If accepting an identity context, authenticate the sending workload and validate the context schema.
- [ ] Ensure no unprotected gateway bypass paths exist.
- [ ] Check permissions on object, tenant, and business state.
- [ ] Do not trust role/tenant headers from unauthenticated callers.
- [ ] Reject tokens with wrong audience or wrong type.

### Service-to-service

- [ ] Distinguish user delegation from workload identity.
- [ ] Use token exchange when a dedicated token for a downstream resource is needed.
- [ ] Preserve subject and actor in audits/contexts when acting on behalf of a user.
- [ ] Limit scope and audience of downstream tokens.
- [ ] Use appropriate TLS/mTLS and network policies.
- [ ] Do not forward original tokens to services outside the audience.

### Operations

- [ ] Maintain a consistent issuer/JWKS/rotation management process.
- [ ] Maintain SLAs and revocation mechanisms appropriate for each service.
- [ ] Emit audit events linking request, subject, actor, and service.
- [ ] Test wrong-audience tokens, spoofed headers, and direct-service access.
- [ ] Maintain an incident procedure for when the gateway or a resource service is compromised.

## 14. Testing gateway and resource service boundaries

| Scenario | Expected result |
| --- | --- |
| Invalid token signature at gateway | Gateway rejects |
| Wrong issuer or audience token at gateway | Gateway rejects per policy |
| Token valid at gateway but wrong audience for target service | Service rejects |
| Direct call to resource service with valid token of matching audience | Processed only if direct access is an allowed path and the service verifies independently |
| Direct call to service with spoofed `X-User` header | Rejected |
| Gateway forwards token to an API not in the audience | Forwarding not performed or target service rejects |
| Token has valid scope but user does not own the object | Service rejects |
| User in tenant A accesses tenant B data | Service rejects |
| Non-gateway workload calls endpoint accepting internal context | Rejected |
| Gateway sends context missing subject/actor or with wrong types | Service rejects |
| Client sends fake identity header alongside legitimate flow | Edge strips/overwrites; service sees only trusted context |
| Service calls downstream on behalf of user without delegation | Authorization Server or downstream rejects |
| Workload token used in place of user token | User permissions not granted unless policy allows |
| Gateway times out calling Authorization Server/introspection | Handled per fail-closed policy and defined SLA |
| Raw token appears in logs of any hop | Test fails; redaction must be fixed |

## 15. Self-check

| Question | Answer |
| --- | --- |
| Does gateway JWT verification automatically allow resource services to trust requests? | **No.** Services must independently verify tokens or authenticate an internal security context across a clear trust boundary. |
| Does a resource service need to check audience if the gateway already checked it? | If the service receives the token and is a resource server, **yes**; the audience must match the service per profile. |
| Does mTLS between gateway and service prove the end user is permitted to read data? | **No.** mTLS authenticates the workload/channel; the service still needs user context and resource authorization. |
| Does the `invoice:read` scope allow reading all invoices? | **No.** The service must still check tenant, ownership, and policy on the specific invoice. |
| Should a token intended for Billing be forwarded to Payment? | **No.** A token with an appropriate audience is required, typically via token exchange/delegation. |
| Should `X-Authenticated-User` from an external request be trusted? | **No.** The edge must strip/overwrite headers and the service must authenticate the context origin. |
| When a service calls an API on behalf of a user, what information must be preserved? | Subject, actor, audience, and appropriate scope/delegation. |
| Does a background job always need a user's access token? | **No.** Typically it uses a workload identity with minimal task permissions. |
| Can the gateway replace object-level permission checks at the service? | Usually **no**; the resource owner needs to check permissions on the data it manages. |

## 16. Takeaways

- The gateway and resource service sit at different trust boundaries; the gateway does not inherently replace a service's responsibility to protect its resources.
- If a service accepts bearer tokens, it must verify them against its accepted audience and profile.
- If the gateway terminates authentication and passes an identity context, it must authenticate workloads, strip spoofed headers, and block bypass paths.
- mTLS authenticates the workload/channel; it does not prove that a user has permissions on a resource.
- Audience restricts the recipient; do not forward tokens to services outside the audience.
- Scope controls operations at the token level; resource services must still check object, tenant, and business rules.
- Distinguish user delegation from workload identity; use token exchange when a separate downstream credential is needed.
- Preserve subject and actor to audit actions performed on behalf of a user.
- Test direct-service access, spoofed headers, wrong audiences, cross-tenant access, and confused deputy scenarios.

### Standards and references

- [RFC 6750 – OAuth 2.0 Bearer Token Usage](https://www.rfc-editor.org/rfc/rfc6750)
- [RFC 7519 – JSON Web Token (JWT)](https://www.rfc-editor.org/rfc/rfc7519)
- [RFC 8725 – JSON Web Token Best Current Practices](https://www.rfc-editor.org/rfc/rfc8725)
- [RFC 9068 – JWT Profile for OAuth 2.0 Access Tokens](https://www.rfc-editor.org/rfc/rfc9068)
- [RFC 8693 – OAuth 2.0 Token Exchange](https://www.rfc-editor.org/rfc/rfc8693)
- [RFC 8705 – OAuth 2.0 Mutual-TLS Client Authentication and Certificate-Bound Access Tokens](https://www.rfc-editor.org/rfc/rfc8705)
- [RFC 9700 – Best Current Practice for OAuth 2.0 Security](https://www.rfc-editor.org/rfc/rfc9700)
- [OWASP API Security Top 10 – Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/)
- [OWASP Microservices Security Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Microservices_Security_Cheat_Sheet.html)
