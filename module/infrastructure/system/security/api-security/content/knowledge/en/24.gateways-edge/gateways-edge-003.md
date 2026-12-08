# The gateway does not replace object authorization in the service

An API Gateway is an essential control layer at the system edge. The gateway can verify tokens, enforce rate limits, filter requests, route to services, apply route-level policies, and record operational metadata. However, the gateway typically lacks sufficient business context to decide whether a caller is permitted to read or modify a specific object.

Object authorization must be enforced inside the service responsible for the data and business logic. The service knows which tenant owns the object, who the owner is, what sharing relationships the caller holds, whether the current state permits the action, and what side effects the operation will trigger. Relying solely on the gateway may protect a route at the "allowed to call the API" level while still allowing users to access someone else's data simply by swapping an ID.

In API Security, the gateway and the service are complementary layers. The gateway guards the entry point and enforces shared policies; the service verifies functional permissions, object permissions, and business conditions before reading or modifying data. Never treat the fact that a request passed through the gateway or carried a valid token as proof that the caller has access to every object.

## 1. What does the gateway do well?

Sitting between clients and backends, the gateway typically handles cross-cutting concerns shared across APIs:

- TLS termination or managing TLS/mTLS connections per architecture.
- Token verification at the signature, issuer, audience, expiry, and basic claim level.
- API key, client identity, or coarse scope checks.
- Routing by host, path, method, version, or trusted headers.
- Rate limiting, quotas, burst control, and request size limits.
- WAF filtering of certain malicious payloads and request normalization.
- CORS policies, request IDs, logging, and edge telemetry.
- Blocking unexposed endpoints and restricting network access to backends.

These controls offload work from services and establish a consistent protective layer. For example, the gateway can reject requests lacking the `invoices:read` scope before the request ever reaches the Invoice Service.

However, the `invoices:read` scope only indicates that the caller may use the invoice-reading capability within the token's scope. It does not answer whether the caller is permitted to read invoice `INV-9001` belonging to another tenant.

## 2. Object authorization answers a different question

Object authorization determines which action a principal can perform on a specific resource. Policies typically depend on multiple facts:

| Component | Examples |
|---|---|
| Principal/actor | `user-123`, service identity, or delegated user |
| Action | `READ`, `UPDATE`, `DELETE`, `EXPORT`, `REFUND` |
| Object | Invoice `INV-9001`, Order `ORD-1002`, or attached file |
| Tenant/context | `tenant-A`, workspace, project, or account |
| Relationship | Owner, member, assigned agent, explicit share grant |
| Attributes | Data classification, object state, amount, or region |
| Business state | Shipped order, locked invoice, refunded payment |

For example, Alice holds the `invoices:read` scope, yet can only read her own invoices or validly shared invoices. Bob holds the same scope, yet can only read data within Bob's tenant. Both requests pass gateway authentication and function-scope checks, yet the service must still decide per object.

An illustrative policy expression:

```text
ALLOW when:
  principal is authenticated
  AND principal has permission invoices:read
  AND invoice belongs to the principal's active tenant
  AND principal is owner or has a valid READ grant
  AND invoice state permits reading
```

The gateway typically neither owns nor queries the authoritative data needed for these conditions. Attempting to push all business policies into the gateway fragments and duplicates rules, causing them to drift out of sync with the service and database.

## 3. A BOLA example when gateway authentication succeeds

Suppose the API Gateway verifies a JWT and requires the `invoices:read` scope. Alice sends:

```http
GET /api/invoices/INV-1001 HTTP/1.1
Authorization: Bearer <alice-access-token>
```

The gateway confirms the token is valid and the scope matches, then forwards the request to the Invoice Service. Alice swaps the ID to Bob's invoice:

```http
GET /api/invoices/INV-9001 HTTP/1.1
Authorization: Bearer <alice-access-token>
```

If the service merely queries `findById("INV-9001")` and returns the data, the system suffers from Broken Object Level Authorization (BOLA), even though the gateway validated the token accurately.

At minimum, the service must bind its query to the principal/tenant or evaluate an equivalent policy before returning data. Turning on stricter JWT validation at the gateway cannot fix this bug.

## 4. Dividing responsibilities between gateway and service

A practical division of responsibilities:

| Control | Gateway/edge | Service/domain |
|---|---|---|
| TLS, connections, host, and route | Primary | May verify mTLS/service identity on internal hops |
| Token signature/issuer/audience/expiry | Early verification possible | Re-verify when the service is an independent resource server or requires a separate trust boundary |
| API/route-level scope/permission | Coarse-grained enforcement possible | Authoritative functional permission enforcement for business logic |
| Object ownership/ACL/relationship | Typically lacks sufficient data | Mandatory enforcement |
| Tenant/object query filtering | Should not rely on gateway | Mandatory enforcement in query/service/data layer |
| Business state and workflow | Not primary responsibility | Mandatory check before side effects |
| Rate limits/body size/IP policy | Well-suited edge layer | Supplement with per-tenant/operation/cost quotas |
| Data masking/field-level response | Can assist with generic rules | Service knows schema and data, so it decides authoritatively |
| Audit | Record edge requests | Record object/action decisions and business side effects |
| Async jobs/queues | No full control after leaving gateway | Workers must verify identity, tenant, object, and execution permissions |

The gateway can reject early to conserve resources. The service must still remain secure if requests arrive via another entry point, an internal service, or a misconfigured gateway policy.

## 5. Why the gateway lacks sufficient object context

Several architectural reasons explain why the gateway should not be the sole enforcer of object authorization:

1. **Data changes continuously:** ownership, ACLs, memberships, tenant states, and business states can change after the gateway cached a token or claim.
2. **Objects live in domain services:** the Invoice Service knows which customer owns an invoice; the gateway should not understand every domain's schema and relationships.
3. **Policies depend on complex relationships:** a user might be shared on a file, assigned a ticket, or granted temporary project access.
4. **Endpoints touch multiple objects:** bulk requests, nested resources, exports, and searches must authorize every object or constrain the result set.
5. **Multiple entry points exist:** REST, GraphQL, gRPC, queue consumers, scheduled jobs, and service-to-service calls can all access the same data.
6. **The gateway is not the only boundary:** backends may be reached directly through network rules, ingresses, port-forwards, or internal paths.

If the gateway queries services for permissions on every request, it creates a heavy business dependency, adds latency, introduces tight coupling, and still cannot replace checks close to where data is read or written. The service owning the data is the right place to enforce final policy.

## 6. Never trust client-supplied identity headers

Some gateways pass context to backends using headers such as:

```http
X-Authenticated-User: user-123
X-Tenant-Id: tenant-A
X-User-Roles: FINANCE
```

These headers are trustworthy only if the gateway strips any client-sent headers with the same names and regenerates them from verified identities, while the backend accepts traffic exclusively through trusted channels/gateways. If the backend is reachable directly or client headers pass through intact, an attacker can send:

```http
X-Authenticated-User: admin
X-Tenant-Id: tenant-B
X-User-Roles: SUPER_ADMIN
```

Services must never use self-declared headers from internet clients as an authorization source. Choose one of these patterns:

- The service independently verifies the signed access token and validates issuer/audience/expiry.
- The gateway propagates an internal token with a dedicated audience, short lifetime, and signature from a trusted issuer.
- Use mTLS/workload identity between gateway and service alongside verified identity propagation.
- Use signed context carrying a signature, audience, expiry, and request binding; never plain unsigned headers.

At the gateway, strip client-provided identity/authorization headers before attaching trusted context. At the service, verify the calling source and token/context. Network allowlists are only supplemental; never treat unsigned headers as credentials.

## 7. Gateway JWT validation does not mean the service should trust every claim

JWTs carry signed data, yet claims are trustworthy only when the token is verified against the right trust configuration. The service must know who the token was issued for and for what purpose.

Key checks:

- Valid signature under permitted keys/algorithms.
- `iss` matches a trusted issuer.
- `aud` contains the receiving service's audience.
- `exp`, `nbf`, and time claims are valid.
- Token type and client match the API category.
- Scopes/roles map according to contract; do not confuse `SCOPE_` with `ROLE_`.
- Tenant claims or memberships are verified per policy and cannot be overridden by the client.

If the gateway verifies a token and forwards the original bearer token to the service, the service may re-verify it to protect its trust boundary. If the gateway exchanges the token for an internal token, that token needs a dedicated audience and must carry no broader permissions than necessary. Avoid forwarding end-user tokens to every downstream service by default.

For service-to-service calls, use workload identities and dedicated permissions for the calling service. Do not equate a service account's permissions with an end user's permissions. When a service acts on behalf of a user, pass and validate delegation context in a controlled manner.

## 8. Spring example: enforcing object checks in the service

The gateway can enforce route-level scopes:

```text
GET /api/invoices/** requires scope invoices:read
```

The Invoice Service continues checking permissions and restricts queries by principal/tenant. Example:

```java
@RestController
@RequestMapping("/api/invoices")
@RequiredArgsConstructor
class InvoiceController {
    private final InvoiceService invoiceService;

    @GetMapping("/{invoiceId}")
    @PreAuthorize("hasAuthority('SCOPE_invoices:read')")
    InvoiceResponse getInvoice(
            @PathVariable UUID invoiceId,
            @AuthenticationPrincipal Jwt jwt) {
        UUID tenantId = UUID.fromString(
                jwt.getClaimAsString("tenant_id"));
        String subject = jwt.getSubject();
        return invoiceService.getVisibleInvoice(
                tenantId, subject, invoiceId);
    }
}
```

The service uses the tenant and subject from the verified principal:

```java
@Service
@RequiredArgsConstructor
class InvoiceService {
    private final InvoiceRepository invoiceRepository;
    private final InvoiceMapper invoiceMapper;

    @Transactional(readOnly = true)
    InvoiceResponse getVisibleInvoice(
            UUID tenantId, String subject, UUID invoiceId) {

        Invoice invoice = invoiceRepository
                .findVisibleTo(tenantId, subject, invoiceId)
                .orElseThrow(InvoiceNotFoundException::new);

        return invoiceMapper.toResponse(invoice);
    }
}
```

The repository can constrain data directly inside the query:

```sql
SELECT i.*
FROM invoice i
WHERE i.tenant_id = :tenant_id
  AND i.public_id = :invoice_id
  AND (
      i.owner_subject = :subject
      OR EXISTS (
          SELECT 1
          FROM invoice_access_grant g
          WHERE g.invoice_id = i.id
            AND g.tenant_id = i.tenant_id
            AND g.subject = :subject
            AND g.permission = 'READ'
            AND g.revoked_at IS NULL
            AND g.expires_at > CURRENT_TIMESTAMP
      )
  );
```

This illustrative example must be adapted to your actual schema and policies. Never accept `tenantId` or `subject` from the request body or query string. If the JWT tenant claim can become stale or users belong to multiple tenants, verify membership and active tenant context per system design. `@PreAuthorize` enforces functional permissions; the query/service enforces object permissions.

## 9. Authorize before returning data or creating side effects

The service must complete authorization before:

- Serializing objects or placing data into responses.
- Updating the database, deleting objects, or changing ownership.
- Publishing events, writing outbox records, or enqueueing background jobs.
- Calling payment, email, notification, or downstream services.
- Generating signed URLs, exporting files, or issuing share tokens.
- Updating caches storing principal- or tenant-dependent data.

For example, an order cancellation endpoint must not call Order Service or a Payment Provider simply because the gateway verified the `orders:cancel` scope. The service must verify the caller has permissions on that specific order, the order belongs to a valid tenant, the order state permits cancellation, and refund conditions are met.

If a policy depends on concurrently mutable state, execute the check and update within an appropriate transaction or optimistic locking mechanism. Avoid checking permissions and waiting long before executing side effects, during which relationships or state could change.

## 10. Lists, search, exports, and bulk operations require service policies

Object authorization does not apply only to `GET /resource/{id}` endpoints. Endpoints returning multiple objects must constrain results directly at the query layer.

Examples:

```http
GET /api/invoices?customerId=customer-B
POST /api/invoices/bulk-export
POST /api/reports/generate
```

The service must ensure:

- Tenant/owner/ACL filters are applied server-side before pagination.
- `totalCount`, facets, aggregates, and autocomplete never leak out-of-scope objects.
- Clients cannot alter `tenantId`, `ownerId`, or `customerId` to broaden access.
- Bulk operations verify permissions on each object or query only authorized objects.
- Contracts clearly specify all-or-nothing vs. partial results.
- Exports include only data the caller is authorized to view at creation and/or download time per policy.
- Signed URLs are issued only after authorization, narrowly scoped to the object, and carry short TTLs.

The gateway can cap ID counts or body sizes, but it does not know which IDs belong to the caller. That must be handled by the service/domain/data layer.

## 11. Direct backend access and gateway bypass

A dangerous assumption is "every request comes through the gateway." In practice, backends can be accessed directly via:

- Secondary public load balancers or ingresses.
- Kubernetes `NodePort`/`LoadBalancer` services or port-forwarding.
- Internal DNS, service mesh routes, or network peering.
- Legacy hostnames, direct IPs, or exposed staging environments.
- Another service calling the backend via its own HTTP client.
- Management/debug endpoints on separate listeners.

Reduce risk by:

- Not exposing application services publicly unless required.
- Using private networks, firewalls/security groups, and service mesh policies to restrict call paths.
- Authenticating workload identity/mTLS between gateway and service.
- Ensuring services still enforce authentication/authorization if called directly.
- Never treating an internal source IP as sole proof of identity.
- Testing direct backend access and secondary hostnames/ports.

Network architecture makes gateway bypass harder, yet service-level authorization must still exist as the boundary protecting data.

## 12. Multiple gateways and entry points do not remove object authorization requirements

A system may have a public gateway, partner gateway, internal gateway, BFF, and mobile gateway. Each gateway may enforce different policies. If object authorization is configured on only one gateway, other entry points can leave gaps.

The service is the place to consolidate policies for objects in its domain. All entry points must produce a trusted identity context and invoke the same service policy. Avoid copy-pasting owner/tenant logic across gateways or controllers, as duplicates inevitably diverge.

For GraphQL, the gateway can authenticate `/graphql`, but resolvers/services must check permissions per field, object, and mutation. For gRPC, interceptors can check identity/scopes, while method/domain services still enforce object policies. For WebSockets, handshake authentication does not grant perpetual permission for every message; authorization must be checked per action and resource.

## 13. Service-to-service authorization and acting on behalf of users

When Service A calls Service B, clarify who the actor is:

- Is Service A performing a system operation using its own workload identity?
- Is Service A acting on behalf of Alice for an action Alice initiated?
- Does Service A hold a delegation grant to operate on Bob's objects?

Never assume a service identity has permission to read every object stored by a downstream service. Service permissions must be scoped by operation, tenant, or resource.

When end-user context must be preserved, use token exchange/on-behalf-of flows or delegation tokens with dedicated audiences and scopes. Service B must verify both the calling service and the actor/delegation context before applying object authorization. Never trust an `X-User-Id` header set by Service A without authentication and binding mechanisms.

For background jobs, message queues, or scheduled tasks, the gateway is absent when workers execute. Workers must verify workload identity, tenant/job scope, actor/delegation, and current permission state per policy. Passing through the gateway initially does not grant permanent authorization to asynchronous jobs.

## 14. Caching must not turn gateway authorization into shared access

Even when the gateway allows a route, sharing cached responses solely by URL exposes data whenever responses depend on principal or tenant.

For example, two users call:

```http
GET /api/invoices/INV-9001
```

If the cache key is just the path and Bob's response is cached first, Alice could receive Bob's data if the gateway allows the shared route. The service or cache layer must:

- Perform authorization before returning cached responses.
- Partition caches by tenant/principal/permission context whenever data depends on them.
- Never use public/shared caches for private responses.
- Invalidate caches when owners, grants, tenant states, or object data change.
- Test identical URLs across multiple principals and tenants.

Gateway caching fits only public data or data with explicit caching policies. Never treat the gateway's authentication on the first request as sufficient reason to serve a cached response to subsequent callers.

## 15. Defense in depth: the gateway should still enforce coarse-grained policies

Saying the gateway does not replace object authorization does not mean the gateway skips access controls. The gateway should still enforce shared policies to drop invalid requests before they hit services:

- Block nonexistent or unexposed routes.
- Verify tokens and client identities per trust configuration.
- Enforce coarse-grained scopes/permissions where consistent.
- Rate limit by client, tenant, and route.
- Enforce payload, method, timeout, and concurrency limits.
- Block protocol downgrades, weak TLS, and anomalous requests.
- Strip client-supplied identity headers and generate trusted context.
- Record edge audits and correlation IDs.

The service still enforces domain/object policies. If the gateway rejects a request, the service never receives it. If the gateway allows it through, the service must never interpret that as an allow decision on the object.

## 16. Handling 401, 403, and 404 at the right layer

Typically:

- The gateway returns `401` when credentials are missing or invalid under edge authentication.
- The gateway returns `403` when the caller lacks coarse-grained route scopes/permissions.
- The service returns `403` when the principal is unauthorized to perform the action on the object.
- The service may use `404` for nonexistent or out-of-scope objects if policy requires hiding resource existence.

Exact status codes must align with the API contract. Do not let the gateway rewrite all service errors into `401` or `403`, preventing clients from distinguishing authentication failures, functional authorization, and object authorization.

Responses should not reveal whether an object exists when concealment is required. Internal logs may capture decision layer, permission, policy ID, and correlation ID without returning those details to clients. Never log tokens or sensitive payloads.

## 17. Testing to prove the service does not depend on the gateway

Tests must exercise both the gateway path and direct service calls in test environments to verify both paths. Use at least Alice and Bob in the same tenant, plus Carol in a different tenant.

| Scenario | Expected result |
|---|---|
| Valid token, right scope, caller owns object | Allowed if business state permits |
| Valid token, right scope, object belongs to another user in same tenant | Service denies |
| Valid token, right scope, object belongs to another tenant | Service denies and returns no data |
| Gateway permits, but service finds no grant/owner | Service denies |
| Direct backend call bypassing gateway | Still requires trusted identity and object authorization |
| Client spoofs `X-User-Id` or `X-Tenant-Id` | Does not alter principal/tenant context |
| Valid gateway token, wrong audience for service | Service denies if validating tokens independently |
| Service account requests out-of-scope object | Service denies |
| Bulk request containing IDs from multiple tenants | Processes only authorized objects per contract; leaks nothing forbidden |
| Shared-URL cache between Alice and Bob | Never serves one user's response to the other |
| Queue job runs after permissions were revoked | Worker enforces current permission policy / approved snapshot |
| Object state changes before side effect | Service re-checks state and rejects invalid action |
| Gateway policy disabled in test | Service still protects object data |

Example integration test with Spring Security Test:

```java
@Test
void validScopeDoesNotAllowReadingAnotherUsersInvoice()
        throws Exception {
    Invoice invoiceOfBob = testData.createInvoice(
            "bob", "tenant-A");

    mockMvc.perform(get("/api/invoices/{id}", invoiceOfBob.publicId())
                    .with(jwt().jwt(token -> token
                            .subject("alice")
                            .claim("tenant_id", "tenant-A"))
                            .authorities(new SimpleGrantedAuthority(
                                    "SCOPE_invoices:read"))))
            .andExpect(status().isNotFound());
}
```

This example verifies the controller/service security path inside the Spring application; it does not prove direct network paths are blocked. Dedicated tests must call the service via permitted internal ingresses/ports in test environments and confirm spoofed headers are ignored. `jwt()` mocks a principal without verifying a real JWT signature.

## 18. Testing gateway and service policies independently

Maintain two distinct test suites:

**Gateway tests** verify:

- Missing/invalid tokens are blocked.
- Unexposed routes/methods are rejected.
- Coarse-grained scopes are checked accurately.
- Rate limits, body sizes, timeouts, and header stripping function properly.
- The gateway generates request IDs and trusted identity contexts.

**Service tests** verify:

- Tokens/principals or workload identities are verified at the trust boundary.
- Functional authorization is accurate.
- Object/tenant/relationship policies are accurate.
- Client-declared headers are never trusted.
- Business state is checked prior to side effects.
- List, search, file, bulk, cache, and async paths uphold the same policy.

End-to-end tests through the gateway are valuable but do not replace independent service tests. Testing only the gateway risks leaving the service vulnerable via other entry points. Testing only the service risks gateway misrouting or missing header stripping.

## 19. Layered monitoring and auditing

Gateway and service see different perspectives, so telemetry should complement each other:

| Layer | Events to log |
|---|---|
| Gateway | Host/route template/method, client identity, auth result, scope decision, rate-limit decision, request ID |
| Service | Principal/service identity, tenant context, action, safe object reference, object authorization decision, policy ID |
| Domain workflow | Business-state decision, approvals, side effects, idempotency/job ID |
| Worker | Workload identity, tenant/job scope, execution-time authorization result, retry/cancel outcome |

Never log bearer tokens, refresh tokens, cookies, raw payloads, or full objects. Use route templates and safe references instead of sensitive data. Alert when services receive calls from unexpected paths, when tenant contexts mismatch, when object authorization denials spike, or when gateway and service policy decisions diverge.

Gateway logs show how a request crossed the edge. Service logs show actual object access decisions. You cannot infer the latter solely from a gateway `200` log.

## 20. Design checklist

- [ ] Gateway enforces TLS, routing, authentication, and appropriate coarse-grained scope/rate policies.
- [ ] Data-owning services enforce functional authorization, object authorization, and business rules.
- [ ] A valid token or passing through the gateway is never treated as permission for all objects.
- [ ] Tenant/subject context comes from a verified principal or trusted signed delegation.
- [ ] Gateway strips client-supplied identity headers before adding context.
- [ ] Backends are not publicly exposed unnecessarily; services still protect objects across multiple entry points.
- [ ] JWTs are verified for issuer, audience, signature, expiry, and token type at trust boundaries.
- [ ] List/search/bulk/file queries are restricted by tenant and object permissions in the service/data layer.
- [ ] Authorization completes before returning data, creating jobs, publishing events, or calling downstreams.
- [ ] Service-to-service calls and workers have clear workload identities and delegation scopes.
- [ ] Cache keys and cached responses never share data across principals or tenants.
- [ ] GraphQL, gRPC, WebSocket, webhook, and queue paths enforce the same domain policies.
- [ ] Separate gateway and service tests cover direct backend access, spoofed headers, and cross-tenant access.
- [ ] Audit/monitoring captures gateway and service decisions without logging credentials.

## Conclusion

The gateway protects the system edge via authentication, route policies, coarse-grained scopes, rate limits, and shared controls. It does not replace object authorization because only the service has full context regarding owners, tenants, access relationships, data, and business state. Enforce object policies close to where data is queried or modified, keep identity propagation authenticated, guard direct and asynchronous paths, and test gateway and service independently. When gateway and service each perform their proper role, a valid token or permitted route can never turn into out-of-scope object access.
