# Authenticating Only at the Gateway and Skipping the Service

An API Gateway is often the common entry point of a system. The gateway can verify access tokens, check issuer/audience/expiry, apply rate limits, filter requests, and route traffic to the backend. These controls are very useful, but they become an anti-pattern if the downstream service assumes a request is already safe simply because it passed through the gateway.

The service is where data and business logic are processed. It must know who is calling, on whose behalf the caller is acting, which tenant is selected, what permissions are required, and whether the specific object is within the access scope. If the service skips these checks, a direct call path, a misconfigured gateway, a compromised internal service, or another entry point can bypass the perimeter protection.

The right principle is **the gateway authenticates and filters requests at the perimeter; the service verifies its own trust boundary and enforces authorization where business context lives**. Depending on the architecture, the service can verify the original access token, an internal token with a dedicated audience, or an identity assertion protected by mTLS/signature. However, the service must never trust plain-text identity headers or assume every internal request is trustworthy.

## 1. What does this anti-pattern look like?

An architecture often starts with a public API Gateway:

```mermaid
flowchart LR
    C[Client] --> G[API Gateway\nValidate access token]
    G --> S[Order Service\nAssume request is authenticated]
    S --> D[(Order database)]
```

The gateway verifies the token and forwards the request to the Order Service. The service has no security filter, does not verify the caller, or merely reads a header such as `X-User-Id` and queries the data.

Example of a dangerous configuration:

```text
Gateway:
  validate JWT signature and expiration
  allow /api/orders/**
  forward X-User-Id from token.sub

Order Service:
  trust X-User-Id
  load order by orderId
  return order
```

This design may work in normal operation, but the trust boundary is not protected at the backend. If an attacker calls the Order Service directly or spoofs the header through another entry path, the service may process the request as a legitimate user.

## 2. Why is gateway-only authentication not enough?

The gateway is only one of the places that can send requests to a service. A real-world system may have multiple call paths:

- Public gateway for web/mobile clients.
- Partner gateway for external integrations.
- Internal gateway for service-to-service traffic.
- A dedicated ingress or load balancer for a service.
- Kubernetes service, NodePort, port-forward, or private load balancer.
- A BFF or another backend calling directly via an HTTP client.
- Queue consumers, scheduled jobs, and workers that do not go through the HTTP gateway.
- Webhook handlers or management endpoints with their own listeners.

If a service is only safe when every request is forced through a specific gateway, then the gateway becomes the sole security boundary. Just a single misconfigured route, an exposed secondary hostname, or a compromised workload can cause a loss of control.

In addition, the gateway often lacks sufficient context to decide every business permission. It may verify the token and the `orders:read` scope, but it does not necessarily know which tenant a specific order belongs to, whether the caller is the owner or has been granted access, or whether the order's state allows reading. These decisions must be enforced at the service/domain layer.

## 3. Distinguishing authentication at the gateway and the service

The two layers have different responsibilities:

| Layer | Primary question | Responsibility |
|---|---|---|
| Gateway authentication | Does the external client have valid credentials to enter the system? | Verify token/API key, issuer, audience, expiry, route, and client policy |
| Service caller authentication | Which component is connecting to this service? | Verify gateway/workload identity, mTLS, or trusted internal credential |
| End-user identity propagation | On behalf of which user is the request being executed? | Verify the token/assertion issued and bound to the right audience/context |
| Function authorization | Is the actor allowed to invoke this action? | Check business permission/scope/role |
| Object authorization | Does the actor have permission on the specific object? | Check owner, relationship, ACL, and tenant scope |
| Business authorization | Does the current state allow the action? | Check workflow, approval, limit, and invariants |

The service does not necessarily have to re-verify the exact original bearer token in every architecture. However, it must verify the credential or identity assertion permitted on its trust boundary. A common pattern is for the gateway to verify the external token, then exchange it for a short-lived internal token whose `aud` is the target service. The service verifies that internal token and then enforces business policies.

What is unacceptable is for a service to accept an `X-Authenticated: true` or `X-User-Id: alice` header without any mechanism to verify origin and integrity.

## 4. Gateway bypass scenario

Suppose a system has a public gateway at `api.example.test` and the Order Service runs at `orders.internal.test`. The gateway verifies JWTs, but the backend is also exposed through a legacy ingress.

Normal request:

```http
GET /api/orders/ORD-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <valid-access-token>
```

The gateway verifies the token and forwards:

```http
GET /internal/orders/ORD-1001 HTTP/1.1
Host: orders.internal.test
X-User-Id: alice
X-Tenant-Id: tenant-A
```

If the backend trusts these two headers, an attacker can try calling the secondary ingress:

```http
GET /internal/orders/ORD-9001 HTTP/1.1
Host: orders.internal.test
X-User-Id: admin
X-Tenant-Id: tenant-B
```

Without service authentication and object authorization, the backend may return data according to the self-asserted identity supplied by the attacker. This is a trust-boundary failure; it can also lead to Broken Object Level Authorization (BOLA) and cross-tenant data exposure.

A public ingress is not even required for this vulnerability to occur. A compromised internal service, an SSRF in another service, or a workload with broad network access can also call the backend and spoof headers if the backend does not verify the caller.

## 5. Do not trust identity headers sent by the client

Headers such as the following are not credentials if they are only plain text:

```http
X-User-Id: alice
X-Tenant-Id: tenant-A
X-User-Roles: ADMIN
X-Authenticated: true
X-Forwarded-User: alice
```

Clients can craft these headers themselves. If the gateway only appends new values without stripping client-supplied headers of the same name, or if the backend can be reached via another path, an attacker can exploit the spoofed values.

The gateway must:

- Strip client-supplied identity/security headers before creating a new context.
- Add identity context only after verifying credentials.
- Not forward unapproved raw headers from internet clients.
- Use a header allowlist and normalize once at the edge.
- Keep gateway-to-service connections within a controlled network path.

The service must:

- Accept identity context only from a verified source.
- Verify mTLS/workload identity or the signature of the assertion/token.
- Validate audience, expiry, issuer, and request binding if supported by the protocol.
- Not use `X-Tenant-Id` from external requests as the authoritative tenant context.
- Reject requests lacking a valid identity assertion instead of defaulting to anonymous or internal trusted.

Header stripping is a necessary condition, but not sufficient on its own. If the backend can be called directly, a caller can still send forged headers. Service authentication and authorization must exist at the backend.

## 6. Secure trust propagation models

There are several ways to propagate identity from the gateway to a service. Choose according to the trust model and ensure the service can verify it:

| Model | How it works | Security conditions |
|---|---|---|
| Service verifies original access token | The gateway forwards the original bearer token to the resource service | The service checks signature, issuer, audience, expiry, token type, and permissions; the token must be intended for that service |
| Token exchange/internal JWT | The gateway exchanges the external token for an internal token with the target service as audience | The internal issuer is trusted; the token is short-lived, narrowly scoped, has a specific audience, and clear actor/delegation |
| mTLS + signed identity assertion | The gateway authenticates the client and sends a signed assertion over an mTLS channel | The service verifies the workload certificate and assertion signature/audience/expiry; the assertion is not a plain header |
| Direct workload identity | The caller service obtains identity from the platform/mesh and calls the resource service | The resource service verifies workload identity and policy for the service/action |

Do not use a single internal token with audience `*` or broad scopes across all services. A token intended for the Order Service should not be reusable as a credential for the Billing Service without an appropriate audience/scope.

If a request acts on behalf of an end user, the identity context must distinguish:

- `sub` or actor: the user performing the action.
- `client_id`/workload identity: the calling service or application.
- `aud`: the receiving service permitted to process the token.
- `scope`/permission: functionally permitted actions.
- tenant/delegation context: the scope within which the user is allowed to operate, verified against policy.

The service must validate both the calling service and the user/delegation context. Do not elevate a user's privileges just because the request passes through a broadly privileged service account.

## 7. The service must enforce function and object authorization

Authentication establishes identity; authorization decides what that identity is allowed to do. Even after verifying the caller, the service must check permissions for the action and object.

Example endpoints:

```http
GET /api/orders/{orderId}
POST /api/orders/{orderId}/cancel
POST /api/orders/{orderId}/refund
```

The actions require different permissions:

| Action | Function permission | Object/business conditions |
|---|---|---|
| Read order | `orders:read` | The order belongs to the tenant and the user is the owner/authorized member |
| Cancel order | `orders:cancel` | The order has not shipped, the caller has the appropriate relationship, and it is not locked |
| Refund | `payments:refund` | The payment is still eligible, amount/approval are valid, and idempotency is ensured |

Do not infer refund permission from order read permission. Do not infer object permission just because the user has the route-level scope. For list/search/export operations, tenant and object filters must be applied inside the query, not just by filtering the response after reading out-of-scope data.

## 8. Spring Security example: service as resource server

An independent service can verify its own JWTs using Spring Security OAuth2 Resource Server. Configuration example:

```java
@Configuration
@EnableWebSecurity
class OrderSecurityConfiguration {

    @Bean
    SecurityFilterChain orderSecurity(HttpSecurity http)
            throws Exception {
        return http
                .authorizeHttpRequests(auth -> auth
                        .requestMatchers("/actuator/health").permitAll()
                        .requestMatchers(HttpMethod.GET, "/api/orders/**")
                            .hasAuthority("SCOPE_orders:read")
                        .requestMatchers(HttpMethod.POST, "/api/orders/*/cancel")
                            .hasAuthority("SCOPE_orders:cancel")
                        .anyRequest().authenticated())
                .oauth2ResourceServer(oauth -> oauth.jwt(
                        Customizer.withDefaults()))
                .build();
    }
}
```

This example assumes the service receives an access token with a preconfigured issuer/JWK and that the audience is checked per service. In production, configure the `JwtDecoder`/validator to verify issuer, audience, timestamps, and token profile against the identity provider. Do not just enable the default JWT decoder and assume every token from the same issuer is meant for the service.

Route-level rules only check functional permissions. The controller/service still needs object authorization. If the service uses an internal token instead of the original token, the resource server configuration must verify the internal issuer and the audience specific to the Order Service.

## 9. Example of checking object authorization in a service

The controller obtains identity from the verified principal rather than reading subject/tenant from the request body:

```java
@RestController
@RequestMapping("/api/orders")
@RequiredArgsConstructor
class OrderController {
    private final OrderService orderService;

    @GetMapping("/{orderId}")
    @PreAuthorize("hasAuthority('SCOPE_orders:read')")
    OrderResponse get(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {

        return orderService.getVisibleOrder(
                jwt.getSubject(),
                jwt.getClaimAsString("tenant_id"),
                orderId);
    }
}
```

The service scopes the query by tenant and actor:

```java
@Service
@RequiredArgsConstructor
class OrderService {
    private final OrderRepository orderRepository;

    @Transactional(readOnly = true)
    OrderResponse getVisibleOrder(
            String subject, String tenantId, UUID orderId) {

        Order order = orderRepository
                .findVisibleTo(subject, tenantId, orderId)
                .orElseThrow(OrderNotFoundException::new);

        return OrderResponse.from(order);
    }
}
```

The repository can enforce the condition directly in the query:

```sql
SELECT o.*
FROM orders o
WHERE o.public_id = :order_id
  AND o.tenant_id = :tenant_id
  AND (
      o.owner_subject = :subject
      OR EXISTS (
          SELECT 1
          FROM order_access_grant g
          WHERE g.order_id = o.id
            AND g.tenant_id = o.tenant_id
            AND g.subject = :subject
            AND g.permission = 'READ'
            AND g.revoked_at IS NULL
            AND g.expires_at > CURRENT_TIMESTAMP
      )
  );
```

This is an illustrative example; adjust it according to your actual schema and permission model. `@PreAuthorize` requires method security to be enabled with `@EnableMethodSecurity`. If `tenant_id` in the JWT only represents the active tenant at issuance time, the service must verify current membership/tenant per policy when risk requires it. Never accept tenant from a client-supplied header.

## 10. When the gateway issues an internal token

Some architectures do not forward the original access token to every service. The gateway or token broker may exchange the token for an internal JWT:

```json
{
  "iss": "https://identity.internal.example.test",
  "sub": "user-123",
  "aud": ["orders-service"],
  "client_id": "public-api-gateway",
  "scope": "orders:read",
  "tenant_id": "tenant-A",
  "iat": 1794992400,
  "exp": 1794992700,
  "jti": "int-token-9c31"
}
```

The illustrative token must be signed by the internal issuer. The Order Service must verify:

- The signature using the trusted internal issuer's key.
- `iss` matches the configured issuer.
- `aud` includes `orders-service` and rejects audiences for other services.
- `exp`, `nbf`, and `iat` are valid according to policy.
- `client_id` or the calling workload is allowed to invoke this operation.
- `sub`/delegation context makes sense for the on-behalf-of flow.
- Scope/permission is sufficiently narrow for the action.
- Tenant context matches membership and object policy.

Internal tokens need short TTLs, key rotation, an appropriate revocation/deny strategy, and must never be logged. Do not issue an internal token with `admin:*` privileges merely to save mapping effort.

## 11. Service-to-service calls without user context still need identity

Not every request acts on behalf of a user. For example, the Billing Service calls the Pricing Service to fetch prices, or a Scheduler calls the Report Service to generate periodic reports. In those cases, the calling service has its own workload identity.

The design should establish:

- Which service is calling? For example, `billing-service`.
- Which operations is the service permitted to call? For example, `pricing:quote`.
- Is there a tenant context? If so, from which trusted source is the tenant obtained?
- Is the service allowed to act on behalf of a user? If so, how is delegation granted and verified?
- Which objects are permitted to be accessed? Are they scoped by tenant/account?

Workload identity can be verified via mTLS, SPIFFE/SPIRE, cloud workload identity, or short-lived service tokens. Network location/IP alone is not an identity. A compromised service must not automatically gain permissions over every other service on the private network.

## 12. Async workers and message queues must also verify

Queue consumers generally do not receive requests through the API Gateway. If the system only enforces authentication at the gateway, a worker could execute messages without trust validation.

A message should carry metadata with a trusted origin:

```json
{
  "messageId": "msg-8f31",
  "eventType": "order.cancel.requested",
  "tenantId": "tenant-A",
  "actor": "user-123",
  "requestedByService": "order-api",
  "correlationId": "req-123"
}
```

These fields do not automatically become credentials simply by residing in a queue. The consumer must verify producer identity through broker ACL/workload identity, validate schema/version, check tenant/object, and decide execution permission under the defined model. For delegated actions, you can store a signed authorization snapshot with an expiry, or re-check current entitlements before side effects. Do not trust `actor` or `tenantId` if producers can write arbitrary messages.

Ensure queue topics/partitions have appropriate ACLs, encryption, and retention. Idempotency keys and event IDs must be checked to prevent duplicate processing.

## 13. The gateway still needs to handle authentication and coarse-grained controls

Service-side security does not mean removing gateway authentication. The gateway remains the right layer to:

- Verify external credentials early.
- Block invalid clients before consuming backend resources.
- Check routes, methods, coarse-grained scopes, and client registrations.
- Apply rate limits per client/tenant/route.
- Enforce body size limits, timeouts, and concurrency limits.
- Block unexposed hosts/paths and apply WAF policies.
- Strip client-sent sensitive headers and generate request IDs/identity context according to contract.
- Record edge audit logs and telemetry.

The service continues by verifying the caller and deciding permissions on the action/object. This is defense in depth: the gateway can reject requests early; if the gateway lets a request through, the service still enforces its own policies.

## 14. Network segmentation is a supplemental layer, not authorization

Placing the backend in a private subnet, restricting security groups, or using a service mesh helps reduce direct accessibility. However, "internal network" does not mean "trusted user." SSRF, compromised workloads, misconfigured peering, or leaked credentials can create internal call paths.

Apply:

- Expose only necessary gateways/listeners to the internet.
- Ensure backends accept traffic only from authorized workload/gateway identities.
- Use mTLS or an authenticated service mesh between workloads.
- Restrict ingress/egress by service and port.
- Separate management ports from application ports.
- Disable unnecessary routes/debug listeners.
- Audit DNS, load balancers, NodePorts, private links, and legacy hostnames.
- Maintain authentication/authorization inside the service even when network policies are restrictive.

Do not use an IP allowlist as the sole layer to identify a calling service. IPs can change, be shared, or pass through proxies/NAT.

## 15. Do not let caching and header forwarding break identity

Some bugs emerge at intermediate layers:

- The gateway caches responses solely by URL, causing one user/tenant's data to be returned to another user.
- A proxy overwrites or appends multiple `X-User-Id` headers, causing the backend to pick a different value.
- The service reads `X-Forwarded-For` or `X-Forwarded-User` from an untrusted source.
- The gateway validates a token without restricting audience, allowing a token meant for a different API to be forwarded.
- Token exchange retains broader scopes than the original user consent.
- Cached authorization decisions omit tenant/object/policy versions or fail to invalidate upon revocation.

Use a header allowlist, a single canonicalization rule, and a signed/authenticated identity context. Response caches must be partitioned by principal/tenant/security context or cache only public data. For sensitive operations, check current entitlements before side effects rather than relying on long-lived caches.

## 16. Testing to prove the service does not depend on the gateway

Both the path through the gateway and direct calls to the service must be tested in test environments. At a minimum, include these cases:

| Scenario | Expected result |
|---|---|
| Request through gateway with valid token | Gateway verifies; service verifies token/assertion per trust contract |
| Direct backend request without credentials | Service rejects |
| Direct request with spoofed `X-User-Id: admin` | Service rejects or ignores spoofed header; grants no privileges |
| Gateway forwards client-supplied header | Gateway strips it and builds new context; backend does not trust original value |
| Token with valid issuer but wrong audience | Service rejects |
| Expired or invalidly signed internal token | Service rejects |
| Calling service not on workload allowlist | Service rejects |
| Token with `orders:read` scope calls cancel | Service denies function authorization |
| Token with valid scope but order belongs to another user | Service denies object authorization |
| Token with valid scope but order belongs to another tenant | Service denies and returns no data |
| Service account calls out-of-scope operation | Service denies |
| Queue message from invalid producer | Consumer does not execute event |
| Permission revoked prior to worker execution | Worker re-checks or enforces snapshot/expiry per policy; does not use stale permissions indefinitely |
| Cached response shared between two tenants | Does not return one tenant's response to another |
| Gateway policy disabled in tests | Service still protects authentication context and objects |
| Secondary backend hostname/port called | Same security policy is enforced or network layer blocks |

### Spring integration test example

The test below illustrates that the service does not accept requests without a valid principal:

```java
@SpringBootTest
@AutoConfigureMockMvc
class OrderServiceAuthenticationIT {
    @Autowired
    MockMvc mockMvc;

    @Test
    void directRequestWithoutCredentialIsRejected() throws Exception {
        mockMvc.perform(get("/api/orders/{id}", UUID.randomUUID()))
                .andExpect(status().isUnauthorized());
    }

    @Test
    void spoofedIdentityHeaderDoesNotAuthenticateCaller()
            throws Exception {
        mockMvc.perform(get("/api/orders/{id}", UUID.randomUUID())
                        .header("X-User-Id", "admin")
                        .header("X-Tenant-Id", "tenant-B"))
                .andExpect(status().isUnauthorized());
    }
}
```

This example assumes the service uses a bearer token resource server and has no custom filter turning the above headers into a principal. Add tests with a valid token that has the wrong audience, wrong scope, an object owned by another user, and another tenant. `MockMvc` tests prove in-process filter/controller behavior; they do not by themselves prove the backend is not publicly exposed on the network. Inspect ingresses/load balancers/security groups or run network integration tests in staging.

## 17. Testing the gateway and service independently

Do not run only a single end-to-end test through the gateway. Split tests into two groups:

**Gateway tests** verify:

- Missing/invalid tokens are blocked.
- Issuer, audience, expiry, and client policies are checked.
- Client-sent identity headers are stripped.
- The gateway forwards only headers/tokens conforming to the contract.
- Route/method/scope/rate/body limits work.

**Service tests** verify:

- The service verifies tokens/internal assertions/workload identities.
- The service does not trust unsigned plain-text headers.
- Audience and caller identity are restricted to the target service.
- Function/object/tenant authorization is enforced.
- Direct backend access cannot bypass policies.
- Async workers verify producer/delegation context.
- Caches and downstream calls preserve tenant/security context.

End-to-end tests prove the layers work together. Independent tests prove that one layer does not rely completely on another layer to enforce its own responsibilities.

## 18. Logging, monitoring, and detecting gateway bypass

The gateway and service should emit separate events so they can be correlated:

| Layer | Useful metadata |
|---|---|
| Gateway | Request ID, route template, client ID, auth result, token issuer/audience class, rate decision |
| Service | Calling workload, actor reference, audience, policy version, action, tenant reference, object decision |
| Worker | Producer identity, message ID, actor/delegation reference, tenant scope, authorization result |
| Network/mesh | Source workload, destination service/port, mTLS identity, and deny events |

Do not log bearer tokens, refresh tokens, cookies, private keys, or raw identity assertions. Avoid putting raw user/object/tenant IDs into high-cardinality metric labels; use appropriate references and access-controlled audit stores.

Detect indicators such as:

- Backend receiving requests without a valid gateway/workload identity.
- Identity headers appearing with multiple values or from unexpected sources.
- Service receiving audiences not intended for it.
- A workload invoking operations outside its allowlist.
- Direct ingress/hostname receiving traffic without corresponding edge requests.
- Sudden spikes in authorization denials or cross-tenant attempts.
- Gateway and service recording inconsistent policy decisions/versions.

Correlation IDs help link requests across the gateway and backend, but they are not credentials. Clients can send their own request IDs; the gateway should generate or normalize IDs per policy, and the service should use them strictly for telemetry correlation.

## 19. Migration path to fix the anti-pattern

If a system currently authenticates only at the gateway, do not enable an unprepared service-side policy and roll it out all at once. Migrate step by step:

1. **Inventory entry points:** locate public/internal gateways, secondary ingresses, service listeners, queue consumers, workers, and legacy hostnames.
2. **Define the trust contract:** decide whether services receive original tokens, internal tokens, signed assertions, or workload identities.
3. **Design audience/scope:** each service accepts only tokens/assertions intended for it with the minimum necessary permissions.
4. **Strip forged headers:** configure the gateway to remove client-supplied identity/security headers; ensure the backend does not trust unverified headers.
5. **Add service authentication:** deploy a resource server, mTLS/workload identity, or appropriate verifier on the service.
6. **Add authorization:** implement function permissions, object/tenant query filters, and business-state checks close to where data is processed.
7. **Audit async/cache:** update workers, queue ACLs, cache keys, and downstream propagation.
8. **Shadow/observe:** compare new decisions against old behavior using test/synthetic traffic; do not automatically grant permissions based on legacy results.
9. **Canary:** enable for small service/tenant cohorts while monitoring 401/403 rates, cross-tenant decisions, latency, and audit logs.
10. **Enforce and retire bypasses:** block unnecessary direct paths, revoke legacy header trust, and remove insecure authentication fallbacks.

During transition, if both legacy tokens and new internal assertions must be accepted, precedence rules must be explicit and have a firm deadline. Never let requests with undetermined identity fall into an "internal trusted" branch. When the trust source is invalid, sensitive operations must fail closed.

## 20. Common implementation mistakes

- **Locking down only the public gateway:** the backend remains publicly reachable via another ingress/port.
- **Trusting `X-User-Id` or `X-Roles`:** headers can be spoofed by clients if not stripped and protected.
- **Using one internal token across all services:** broad audience/scope increases the blast radius.
- **Checking JWTs only at the gateway:** the service fails to verify the trust context of incoming requests.
- **Having authentication without object authorization:** valid users can swap IDs to read other objects.
- **Trusting the private network:** compromised internal workloads or SSRF can still call the service.
- **Leaving workers unprotected:** queue messages are executed simply because they were enqueued.
- **Caching by URL alone:** private responses are shared across users/tenants.
- **Falling back when the identity provider errors:** the service permits requests because it could not verify the caller.
- **Testing only through the gateway:** direct backend paths and header spoofing go undetected.

## 21. Design checklist

- [ ] The gateway verifies external credentials and applies coarse-grained route/scope/rate policies.
- [ ] The service has a clear trust contract: original token, internal token, signed assertion, or workload identity.
- [ ] The service verifies issuer, audience, expiry, signature, and caller identity according to contract.
- [ ] The gateway strips client-supplied identity/security headers before building a trusted context.
- [ ] The backend does not use plain-text headers as proof of authentication.
- [ ] Internal tokens have dedicated audiences, short TTLs, and least-privilege scopes.
- [ ] The service checks function permissions, object permissions, tenant scope, and business state.
- [ ] Service-to-service identity is verified via workload credentials/mTLS rather than relying solely on IP.
- [ ] Queues/workers verify producer, actor/delegation, tenant, and object prior to side effects.
- [ ] Network segmentation and ingress restrictions are used as supplemental layers.
- [ ] Caches and downstream calls do not drop principal/tenant context or share out-of-scope responses.
- [ ] Independent gateway tests, service tests, direct backend tests, spoofed header tests, wrong audience tests, and cross-tenant tests exist.
- [ ] Monitoring detects requests lacking trust identity or anomalous direct paths.
- [ ] Migration includes canary rollout, stop conditions, and a plan to retire legacy fallbacks.

## Conclusion

Authenticating only at the gateway and skipping the service creates a single point of trust and leaves the backend vulnerable to bypass via secondary ingresses, internal services, workers, or misconfigurations. The gateway should authenticate clients and enforce coarse-grained policies; the service must verify caller/identity context at its own trust boundary and enforce function, object, tenant, and business authorization. You may use original access tokens, dedicated-audience internal tokens, signed assertions, or workload identities, provided the backend verifies origin, scope, and validity. Combining header stripping, network segmentation, service-side policies, async validation, direct access testing, and monitoring reduces the risk that an alternate call path turns into a bypass around security.
