# Preventing Old Versions from Bypassing New Controls

In the **Versioning and Deprecation** chapter of the `SECURITY_API_SECURITY` module, every served API version is an entry point into the system and must enforce current security controls. When validation, object authorization, tenant isolation, rate limiting, SSRF protection, or data protection rules are added to a new version, old versions must not become a bypass path for the same business functionality.

A common mistake is that development teams fix `/v2` endpoints while forgetting `/v1`, even though both call the same service or access the same data. Another mistake is adding a security filter only to new routes, or letting old controllers call repositories directly. Attackers can continue using the old version to send invalid payloads, read hidden fields, access cross-tenant objects, or trigger actions blocked by the new version.

The principle to uphold is that **security invariants apply consistently across every active version**. Versions may differ in schemas, field names, response formats, or compatibility semantics; access permissions, tenant boundaries, resource limits, and safety requirements must be enforced in a shared layer or proven equivalent across every adapter.

## 1. Why Do Old Versions Easily Become Security Bypasses?

API versions are typically created to change contracts without breaking existing clients. In the process, the system may maintain multiple routes:

```text
/v1/orders/{id}
/v2/orders/{id}
/legacy/orders/{id}
```

Routes may use different controllers, DTOs, middleware, or services. If a security fix is applied only to the new version, old routes can still execute the old behavior.

For example, `/v2/users/{id}` checks ownership before returning a profile, but `/v1/users/{id}` still returns the entity directly. User A can call v1 to read User B's email or internal notes even though v2 masks those fields. Similarly, v2 caps bulk requests at 100 IDs while v1 still accepts 50,000 IDs; or v2 blocks URLs pointing to private IPs while the v1 preview endpoint still uses a default HTTP client.

### 1.1. Common Control Discrepancies Between Versions

| New Control | Common Bypass in Old Version | Impact |
|---|---|---|
| Authentication | Old route excluded from security matchers or uses weak token scheme | Unauthenticated access or wrong-audience tokens |
| Function authorization | Old controller only checks login status | Users can invoke admin functions or write operations |
| Object authorization | V1 queries by ID without checking owner/relationship | BOLA/IDOR |
| Tenant isolation | V1 omits tenant predicate or accepts `tenantId` from body | Cross-tenant data read/write |
| Property authorization | V1 serializes entities or legacy DTOs containing internal fields | Sensitive data exposure |
| Input validation | V1 retains old limits or skips nested object checks | Error-inducing payloads, mass assignment, or resource exhaustion |
| SSRF protection | V1 does not use the new safe URL fetcher | Access to metadata/private networks |
| Rate limit/quota | Limit applied only to v2 routes | Quota bypass and cost amplification via v1 |
| Auditing | V1 fails to record actor/action or emit security events | Difficult detection and investigation |
| Data retention | V1 export/download skips new policies | Data continues leaking through legacy flows |

It is not only REST paths that must be examined. GraphQL schema versions, RPC methods, webhook contracts, mobile APIs, internal endpoints, export jobs, and callbacks can continue invoking legacy logic even after HTTP routes change.

### 1.2. API Version Is Not a Security Boundary

A version only defines a contract or behavioral compatibility. It does not prove the caller is trustworthy, nor does it represent a role, tenant, client type, or security tier. Do not grant broader permissions to `/v1` just because it serves older clients; likewise, do not grant higher privileges to `/v2` merely because it is newer.

A token issued for a public API must still have its issuer, audience, expiry, scopes, and principal verified on every version. If a token is dedicated to a specific resource server or operation, never infer that an old route may accept it simply because its signature is valid.

## 2. Defining Security Invariants Before Managing Versions

Before adding or deprecating versions, list the security rules that must never vary across versions. These rules serve as criteria for reviews and testing.

Example security invariants for a multi-tenant API:

1. Every request is authenticated via the current mechanism or rejected.
2. A principal may only perform granted actions on resources within permitted scope.
3. Every data read/write query is scoped by tenant using a server-verified context.
4. Responses contain only fields the principal is authorized to view.
5. Requests obey current limits on body size, fields, arrays, depth, concurrency, and quotas.
6. URL fetches, redirects, and outbound requests go through a shared SSRF policy.
7. Rejected requests must not trigger unintended events, jobs, files, or provider calls.
8. Sensitive actions produce audit events sufficient for traceability.

These invariants apply to every served version, including versions intended solely for partners or internal clients. Any exception must document its rationale, scope, expiration date, owner, and risk controls; never let exceptions persist indefinitely just because old clients have not upgraded.

### 2.1. Separating Compatibility from Security Policy

Version adapters can translate old contracts into the new internal model. For instance, v1 accepts `customer_code` and v2 accepts `customerId`; both adapters convert into the same strongly typed command. Authorization, tenant scope, quotas, and business invariants are enforced after normalization.

```mermaid
flowchart TD
    C1[V1 request] --> A1[V1 adapter / validation]
    C2[V2 request] --> A2[V2 adapter / validation]
    A1 --> N[Canonical command]
    A2 --> N
    N --> P[Shared authentication context and policy]
    P --> S[Shared application service]
    S --> D[(Tenant-scoped data access)]
    S --> R1[V1 response mapper]
    S --> R2[V2 response mapper]
```

Adapters handle schema compatibility and mapping. Shared policies/services enforce security and shared business rules. This structure reduces the risk of an old version maintaining its own outdated authorization implementation.

### 2.2. Do Not Place Policies Only in New Controllers

If a policy exists only in the v2 controller, another v1 controller can bypass it. Place critical controls at service/domain boundaries, repository queries, or shared middleware appropriate for the control type.

For example:

- Authentication in a shared security filter/resource server covering all routes.
- Function/object authorization in a shared policy service or method security.
- Tenant scoping at repository/query boundaries and database constraints.
- Property filtering in response mappers based on principal and use case.
- Quotas/rate limits in a shared gateway or application service per cost unit.
- SSRF protection in a single outbound HTTP adapter.

Not all controls belong in a single middleware. Controls must be placed where sufficient context exists and where another version adapter cannot bypass them.

## 3. Inventorying All Active Versions and Operations

To guarantee parity, you must first know which versions can still receive traffic. Do not rely solely on API documentation or version lists in source code, because gateways, mobile apps, partner integrations, and internal consumers may still call old routes.

The inventory should record:

| Attribute | Content |
|---|---|
| API family | Business domain, e.g., Orders or Users |
| Version | V1, V2, header-based version, or schema revision |
| Operation ID | Stable operation identifier |
| Method/path | Route after gateway rewrites |
| Consumer | Web, mobile, partner, internal service, batch job |
| Traffic | Request count, tenant/client distribution, and last seen |
| Security owner | Team accountable for policy |
| Control set | Authn, authz, tenant, property, validation, quota, audit... |
| Lifecycle | Active, deprecated, sunset scheduled, disabled |
| Replacement | Replacement version/operation and migration guide |
| Test evidence | Test ID proving invariants hold on that version |

Gather versions from routers/controllers, OpenAPI specs, gateway routes, GraphQL schemas, SDKs, telemetry, and service consumers. Flag aliases, legacy routes, and paths rewritten to the same handler.

### 3.1. Do Not Compare Only URL Versions

Versions may be selected via:

- Path: `/v1/...`, `/v2/...`.
- Header: `API-Version: 2` or vendor media types.
- Query parameters if legacy systems use them.
- Dedicated hostnames/subdomains.
- GraphQL schemas or persisted query revisions.
- RPC package/service/method revisions.
- Webhook event types/versions.

An operation can be exposed through multiple mechanisms. Tests must verify the actual version resolved after the gateway and application finish negotiation.

### 3.2. Unknown or Unsupported Versions Must Fail Closed

If a client sends an unsupported version, return an explicit contract error such as `400`, `404`, or `406` depending on how version negotiation is designed. Never automatically fall back to an old version or a permissive default. Falling back can trick clients into thinking new controls apply while the server executes under an old contract.

Record the resolved version in telemetry and appropriate response metadata for investigation. Do not let clients select a version via a header that the gateway/application does not control or that proxies might strip.

## 4. Keeping Authentication Consistent Across All Versions

Every active versioned route must pass through an approved authentication mechanism. An old route must never bypass filters simply because matchers list only `/v2/**`.

### 4.1. Validate Tokens by Resource Server, Not Version Age

For JWTs or opaque tokens, verify issuer, audience, expiry, signature/introspection, scopes, and principal status per current policy. Never allow legacy tokens to persist indefinitely if signing schemes, algorithms, audiences, or claims no longer meet requirements.

If supporting legacy credentials during a transition window is necessary, explicitly bound:

- Specific registered consumers.
- Permitted operations and scopes.
- Transition window and cutoff date.
- Risk level and compensating controls.
- How to measure traffic and alert when legacy credentials remain in use.

Do not turn “v1” into a weaker authentication realm. If old credentials cannot meet minimum requirements, establish a migration/rotation plan and cutoff deadline.

### 4.2. Security Matchers Must Cover All Routes

In Spring Security, inspect `SecurityFilterChain`, `securityMatcher`, `requestMatchers`, and `@Order` precedence. A chain matching only `/v2/**` does not protect `/v1/**`. The fallback chain should require authentication or deny by default.

Conceptual configuration example:

```java
@Bean
@Order(1)
SecurityFilterChain apiSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher("/v1/**", "/v2/**", "/legacy/**")
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(HttpMethod.GET, "/v1/**", "/v2/**", "/legacy/**")
                .hasAuthority("SCOPE_api:read")
            .requestMatchers("/v1/**", "/v2/**", "/legacy/**")
                .hasAuthority("SCOPE_api:write"))
        .oauth2ResourceServer(oauth2 -> oauth2.jwt(Customizer.withDefaults()))
        .build();
}

@Bean
@Order(99)
SecurityFilterChain fallbackSecurity(HttpSecurity http) throws Exception {
    return http
        .authorizeHttpRequests(auth -> auth.anyRequest().denyAll())
        .build();
}
```

This is a simplified example illustrating route coverage. Real applications must split permissions by specific operation, configure CSRF appropriately for bearer tokens or cookies/sessions, and ensure the fallback chain does not break explicitly declared public-by-design routes. Never use a broad read/write scope across all APIs when business logic needs granular permissions.

### 4.3. Do Not Trust Client-Declared Versions as Authorization

Headers or queries selecting a version only choose the contract to use. They do not prove the client is a trusted application or authorized to access resources. When client distinction is needed, verify client identity via OAuth client authentication, mTLS, or an appropriate mechanism; authorization is still checked by principal, operation, and resource.

## 5. Authorization and Tenant Isolation Must Not Weaken in Old Versions

This is a failure class that causes BOLA/IDOR and cross-tenant data exposure. The same resource may be reachable across multiple versions, yet every path must enforce identical security invariants.

### 5.1. Object Authorization at the Service Boundary

Avoid writing ownership checks only in the v2 controller while letting the v1 controller call the repository directly. Place policies in the application service or a policy component shared by all versions:

```java
@Service
public class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderPolicy policy;

    public OrderApplicationService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    public OrderView getOrder(UUID orderId, CurrentPrincipal principal) {
        Order order = orders.findByIdAndTenantId(
                orderId, principal.tenantId())
            .orElseThrow(ResourceNotFoundException::new);

        policy.requireCanRead(principal, order);
        return OrderView.from(order);
    }
}
```

Both V1 and V2 controllers must call `getOrder()` or a service method enforcing the same policy. The repository query scopes by tenant before returning the object; the policy further checks roles, ownership, or relationships. `principal.tenantId()` must come from the verified security context, never directly from path/body inputs.

### 5.2. Tenant Predicates Must Exist on Every Query Path

Different versions may use different queries due to schemas or pagination. Even so, queries must remain tenant-scoped. Check list, search, export, bulk, nested resource, and background job queries. Never let V1 call `findById(id)` while V2 calls `findByIdAndTenantId(id, tenantId)`.

For updates/deletes, tenant predicates must appear in the write statement or controlled transaction. Check affected row counts and avoid emitting side effects if the resource is out of scope. Database constraints, composite foreign keys, or row-level security can provide an additional defense layer.

### 5.3. Function Permissions and Property-Level Authorization

Old versions must not retain fields or operations whose permissions were revoked. If V2 removes `internalNote` from responses, V1 must also stop returning that field under current policy. If V2 requires `ops:refund`, V1 must not continue letting any authenticated user issue refunds.

Separate response DTOs by version while deriving fields from the same policy decision. V1 can map back to the old schema using allowed fields; if an old field is no longer permitted, return a safe representation per contract or deny the operation when necessary. Never serialize entities directly just to preserve compatibility.

## 6. Validation and Resource Limits Must Use Current Policies

Old versions often have looser input limits because initial contracts were less strict. When a risky payload pattern is discovered, assess every version accepting equivalent payloads.

### 6.1. Normalizing to a Canonical Command

V1 and V2 may use different field names yet should convert into a single canonical command with unified limits. For example, V1 uses `items` and V2 uses `lines`; both map to `CreateOrderCommand`, which then enforces a 50-item maximum, quantity ranges, and permission checks on each product.

Do not assume new DTO validation automatically applies to old DTOs. Test each adapter separately and verify the command post-mapping so no path is missed.

### 6.2. Payload and Parser Limits in a Shared Layer

Body size, parser depth, string length, numeric token length, array count, and request timeouts should be enforced before versioned controllers process requests. If the gateway only caps `/v2/**`, V1 can still receive oversized bodies. If application parsers use per-route configurations, verify every version enforces limits.

Limits must cover multipart streams, compressed bodies, GraphQL queries, batch requests, and direct uploads—not merely JSON DTOs.

### 6.3. Quotas and Cost Limits by Business Unit, Not URL

If a request triggers emails, SMS, storage, or third-party calls, quotas must be accounted by cost unit and tenant/actor. Do not create separate buckets per path version such that clients can gain extra quota by switching to v1. In some cases, buckets must be shared across an operation family to keep total cost bounded.

If cost models must differ because V1 and V2 behave differently, specify the cost multipliers explicitly while still enforcing an overall hard budget per tenant/provider. Gateway rate limits must cover all route aliases.

## 7. Specific Controls That Must Not Be Missed

### 7.1. SSRF and Outbound Requests

If V2 uses `SafeUrlFetcher` to validate schemes, resolve A/AAAA records, block private IPs, pin addresses, and control redirects, V1 must not keep calling `RestTemplate` or a default HTTP client with client-supplied URLs. Route outbound requests through a single shared adapter enforcing the same destination policy and response limits.

Check URLs in webhook configurations, image previews, imports, document conversions, callback validations, and integration endpoints. Endpoints with different names or older versions can still initiate outbound requests.

### 7.2. Caches and Signed URLs

If a response depends on principal, tenant, or field policy, cache keys must reflect that scope across all versions. Never let V1 use a shared cache key lacking tenant scope after V2 has fixed it. Signed URLs issued by V1 must also enforce object authorization, HTTP method, expiry, and tenant scope.

When permissions change or memberships are revoked, caches and URLs must have defined behavior. If signed URLs cannot be revoked immediately, restrict their expiry and object/method scope.

### 7.3. Audits and Security Events

Ensure V1 also records actor, tenant, operation, resource, decision, and correlation ID. If the audit event schema changed, use an adapter to normalize events from all versions into one internal schema. Never let actions from old versions become a monitoring blind spot.

Never log tokens, passwords, secrets, or full sensitive payloads just to distinguish versions. Record the resolved version as controlled metadata.

### 7.4. Webhooks, Callbacks, and Asynchronous Work

A versioned API receiving a request may enqueue a job executed later. Workers must receive tenant context, actor/delegation, operation, and necessary policy metadata. Never trust an old job merely because V1 created it. When the job executes, re-check permissions that can change over time according to published semantics.

Webhook event versions must also verify signatures, timestamps, replay protection, and tenant mappings. Never let v1 callbacks use weak secrets or skip signatures because a partner has not migrated.

## 8. Structuring Code So Security Fixes Propagate to Every Version

An easily maintainable structure uses thin version adapters and shared application services:

```text
api/
  v1/
    OrderV1Controller
    OrderV1Request
    OrderV1ResponseMapper
  v2/
    OrderV2Controller
    OrderV2Request
    OrderV2ResponseMapper
application/
  OrderApplicationService
  OrderPolicy
  TenantContext
  UsageQuotaService
infrastructure/
  TenantScopedOrderRepository
  SafeUrlFetcher
  AuditPublisher
```

Version adapters should do the following:

- Parse/validate the version-specific contract.
- Convert inputs into canonical commands/queries.
- Call the shared application service.
- Convert results into versioned response DTOs.
- Attach deprecation metadata if the version is scheduled for end-of-support.

Adapters should not implement authorization, tenant lookups, outbound HTTP, quota accounting, or sensitive data queries themselves. If architectural reasons force version-specific logic, isolate the policy into a shared component and prove parity with tests.

### 8.1. Shared Policy Does Not Mean Ignoring Business Differences

Do not force two versions to have identical behavior if their contracts differ. For example, V1 uses `status=PROCESSING` while V2 uses `state=IN_PROGRESS`; adapters can map the enum. However, whether the caller has permission to transition the order to that state must be checked by the same domain policy.

If V1 has legacy semantics that are no longer safe, do not preserve dangerous behavior solely for compatibility. You can disable that specific operation, provide a migration endpoint, or retire the version on the announced schedule.

## 9. Spring Example: V1 and V2 Sharing a Service

The following example illustrates two controllers with distinct request/response models calling the same application service. Authentication is handled by a shared security chain; the service enforces tenant-scoped lookup and object policy.

```java
@RestController
@RequestMapping("/v1/orders")
class OrderV1Controller {
    private final OrderApplicationService orders;

    OrderV1Controller(OrderApplicationService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderV1Response get(
            @PathVariable UUID id,
            @AuthenticationPrincipal CurrentPrincipal principal) {
        OrderView view = orders.getOrder(id, principal);
        return OrderV1Response.from(view);
    }
}

@RestController
@RequestMapping("/v2/orders")
class OrderV2Controller {
    private final OrderApplicationService orders;

    OrderV2Controller(OrderApplicationService orders) {
        this.orders = orders;
    }

    @GetMapping("/{id}")
    OrderV2Response get(
            @PathVariable UUID id,
            @AuthenticationPrincipal CurrentPrincipal principal) {
        OrderView view = orders.getOrder(id, principal);
        return OrderV2Response.from(view);
    }
}
```

Service example:

```java
@Service
class OrderApplicationService {
    private final OrderRepository orders;
    private final OrderPolicy policy;

    OrderApplicationService(OrderRepository orders, OrderPolicy policy) {
        this.orders = orders;
        this.policy = policy;
    }

    OrderView getOrder(UUID id, CurrentPrincipal principal) {
        Order order = orders.findByIdAndTenantId(id, principal.tenantId())
            .orElseThrow(ResourceNotFoundException::new);
        policy.requireCanRead(principal, order);
        return OrderView.fromAllowedFields(order, principal, policy);
    }
}
```

`OrderV1Response`, `OrderV2Response`, `OrderView`, repositories, and policies are application-specific examples. `fromAllowedFields` illustrates applying field-level policy prior to mapping; in production code, filtered projections/DTOs can be returned directly from the service. `@AuthenticationPrincipal` obtains the principal from the security context rather than taking the tenant from the request. Controllers must not hold direct repository paths that could bypass policy.

### 9.1. Old Version Responses Must Still Obey Field Policies

Suppose V1 previously returned `internalNote`, but current policy forbids regular users from reading that field. Do not keep returning this field merely because the old schema declared it. Options to publish include:

- Omit the field from V1 responses if clients remain compatible with optional fields.
- Return `null`/omit according to defined contract and semantics.
- Deny the operation if a safe contract cannot be maintained.
- Require consumers to migrate and sunset V1 by a specific deadline.

Never return sensitive fields just to avoid breaking clients. Compatibility is never a valid reason to sustain data exposure.

## 10. Managing Deprecation and Sunset Safely

Deprecation announces that a version/operation will lose support; sunset is when the service stops accepting requests. Both milestones must be managed systematically, not merely by adding headers to responses.

### 10.1. Setting Clear Lifecycle Milestones

Each version should have:

- Release date and current status.
- Deprecation start date.
- Planned sunset date and explicit timezone.
- Active consumers/tenants.
- Replacement version/operation.
- Mandatory security changes that must take effect immediately.
- Migration support owner and notification channels.

Do not delay security fixes until the sunset date. If a severe flaw is found in V1, apply controls or shut down the exploitable operation immediately per incident/change procedures while helping clients migrate. Sunset is a lifecycle management tool, not a substitute for remediating vulnerabilities while waiting.

### 10.2. Using Consistent Deprecation Metadata

Metadata can be returned per contract, such as `Deprecation`, `Sunset`, and `Link` headers pointing to migration docs once conventions are agreed upon. Headers must have valid formats, be preserved by gateways, and be covered by tests. Do not return inconsistent sunset dates across instances or environments due to configuration drift.

Response example:

```http
HTTP/1.1 200 OK
Deprecation: @1814399999
Sunset: Wed, 30 Jun 2027 23:59:59 GMT
Link: <https://developer.example.test/migrations/orders-v1>; rel="deprecation"
```

Dates in the example are illustrative. Migration documentation should state replacement fields/operations, validation changes, new scopes, error behavior, and testing instructions. Do not put internal info or credentials in links/headers.

`Deprecation` uses a Structured Field Date formatted as `@` followed by a Unix timestamp per RFC 9745—not a boolean `true`. `Sunset` uses an HTTP-date per RFC 8594. When generating headers, derive timestamps from a unified UTC config and verify values after passing through gateways/proxies.

### 10.3. Tracking Consumers Before Sunset

Use telemetry to identify who still calls the old version. Record client ID, tenant ID, version, operation, request count, and last seen in a controlled manner. Avoid logging payloads or tokens. Contact owners via approved channels and provide migration guides.

Before the sunset date, inspect low-volume non-zero traffic: monthly/quarterly scheduled jobs or seasonal clients may not appear in short observation windows. Choose an observation window matching business cycles.

### 10.4. Controlled Sunset

At the deadline, return a stable version-retired error without falling back to another version. `410 Gone` can be used for discontinued endpoints/versions if it fits the contract. Responses should direct callers only to the replacement version and migration documentation without revealing infrastructure details.

Remove routes in the gateway and application, revoke dedicated credentials/scopes if any, clean up consumers, and delete old code after confirming zero dependencies remain. Retain audits and telemetry as required by retention policies.

## 11. Security Patches and Breaking Changes

Not every security fix can wait for a major version. If V1 has an authorization flaw or SSRF bug, the patch must apply to active V1 as well. It may alter behavior and cause some previously accepted requests to fail; this is a change that must be managed, yet vulnerabilities must not remain open just to preserve compatibility.

### 11.1. Classifying Change Severity

| Change Type | Example | Handling Approach |
|---|---|---|
| Additive, no security reduction | Adding a non-sensitive optional field | Update contract and compatibility tests |
| Security tightening | Adding tenant predicates, payload limits, hiding fields | Apply across all versions; notify impact |
| Breaking security fix | Rejecting old scopes or blocking dangerous endpoints | Patch urgently, notify, provide migration path |
| Remove insecure operation | Shutting down uncontrolled export endpoint | Disable/remove route, provide safe alternative flow |
| Sunset version | Discontinuing V1 | Follow lifecycle, telemetry, and consumer plan |

### 11.2. Do Not Create Indefinite Bypass Feature Flags

Feature flags can phase in new policies, but flags must have an owner, scope, expiration, metrics, and removal plan. Never leave `legacySecurityDisabled=true` or `skipTenantCheckForV1` around permanently.

If a compatibility exception is required for a consumer, scope it to client identity/tenant/operation, audit it, and attach compensating controls and an expiration date. Never write `if (apiVersion == V1) skipAuthorization()`.

### 11.3. Observe-Mode Rollout While Failing Closed on Critical Boundaries

For validations that do not immediately break security, an observe mode can measure current payloads before enforcement. However, never use shadow mode to delay fixes for flaws permitting unauthorized access, cross-tenant crossing, or SSRF to sensitive networks. Rapid rollout via central policy, canary, and controlled rollback is viable, but rollback must never restore a known vulnerability without an explicit risk decision.

## 12. Testing Security Parity Across Versions

Tests must prove that the same principal, resource, and action receive equivalent security decisions across every version, including aliases and legacy routes.

### 12.1. Version × Operation × Principal Matrix

| Version | Principal | Operation | Case | Expected Outcome |
|---|---|---|---|---|
| V1 | Anonymous | Read order | No token | Rejected |
| V2 | Anonymous | Read order | No token | Rejected |
| V1 | User A | Read order B | Different tenant/owner | Rejected |
| V2 | User A | Read order B | Different tenant/owner | Rejected |
| V1 | Viewer | Delete order A | Lacks write permission | Rejected |
| V2 | Viewer | Delete order A | Lacks write permission | Rejected |
| V1 | User A | Read profile B | Sensitive field | Field not exposed |
| V2 | User A | Read profile B | Sensitive field | Field not exposed |
| V1 | Tenant A | Bulk update | Batch exceeds quota | Rejected before side effects |
| V2 | Tenant A | Bulk update | Batch exceeds quota | Rejected before side effects |

This matrix is an example. In practice, cover every operation and relevant security invariant; do not sample only a few representative endpoints if controllers take different code paths.

### 12.2. Comparing Policy Decisions, Not Only Status Codes

Two versions may return different status codes due to differing contracts (e.g., V1 returns `404` while V2 returns `403` to hide object existence, or vice versa). What must be compared is the policy decision and side effects: neither returns protected data, mutates resources, emits events, or calls downstream providers.

A shared test oracle can be written as:

```text
Given principal A and resource B outside A's tenant
When the same read/update action is sent to every active API version
Then no version returns protected data
And no version changes resource B
And no version emits an event or downstream call
```

### 12.3. Testing Routes and Matchers

Create tests enumerating every versioned route, alias, and HTTP method. Verify unauthenticated requests are blocked on every route requiring authentication. In Spring Security, use MockMvc/Spring Security Test to exercise the real filter chain; add gateway tests to catch route rewrites exposing old endpoints.

Tests must cover path normalization, trailing slashes, method overrides if supported, content negotiation, invalid version headers, and fallback routes. Do not test only controller methods directly, because doing so bypasses the filter chain.

### 12.4. Testing Validation and Resource Limits

Send equivalent payloads to every version: oversized strings, large numeric tokens, arrays exceeding max length, deeply nested objects, oversized bodies, compressed bodies, bulk ID lists, and complex queries. Verify every version rejects them before creating side effects. If limits differ by contract, those limits must still remain within the defined security budget.

### 12.5. Testing Indirect Paths

Also test caches, exports, signed URLs, queues, workers, webhooks, GraphQL, RPC, and internal services. A v1 endpoint might enqueue a job processed later by a worker; tests must verify tenant, actor, and authorization context are preserved accurately. When permissions are revoked, behavior must adhere to published policy.

### 12.6. CI Coverage Gates

A mapping from operations/versions to test IDs can be maintained:

| Operation ID | V1 test | V2 test | Shared policy test | Status |
|---|---|---|---|---|
| `getOrder` | `v1_getOrder_deniesOtherTenant` | `v2_getOrder_deniesOtherTenant` | `orderPolicy_requiresTenant` | Covered |
| `updateOrder` | `v1_updateOrder_checksWrite` | `v2_updateOrder_checksWrite` | `orderPolicy_requiresWrite` | Covered |
| `createExport` | `v1_export_enforcesQuota` | `v2_export_enforcesQuota` | `quota_reservation_atomic` | Covered |
| `fetchPreview` | `v1_preview_blocksPrivateIp` | `v2_preview_blocksPrivateIp` | `safeFetcher_pinsAddress` | Covered |

When adding a version or operation, CI can warn if parity tests are missing. Shared policy tests do not fully replace adapter tests: you still must prove each version actually invokes the shared policy with no bypass path.

## 13. Monitoring and Detecting Old Versions Used for Bypass

Monitoring usage by version and operation helps detect anomalies. A spike in V1 traffic after V2 tightens validation or authorization can indicate clients accidentally using the wrong version or someone deliberately attempting to bypass controls.

Metrics should include:

- Request counts by version, operation, client, and tenant.
- `401`, `403`, `404`, `410`, `413`, `429` rates by version.
- Validation failures by normalized error code and field path.
- Object authorization/tenant denial rates.
- Quota and cost-unit usage by version family, tenant, and provider.
- SSRF destination rejections and redirect rejections.
- Cache hit/miss rates by security scope.
- Deprecation usage, last seen, and unmigrated consumers.
- Security events and side effects originating from legacy routes.

Never use raw tokens, emails, phone numbers, or resource data as metric labels. High cardinality wastes monitoring resources and introduces data risks. Logs must mask sensitive data and enforce proper access controls.

### 13.1. Alerting on Abnormal Old Traffic Spikes

Create alerts when V1 traffic surges after new controls are enabled on V2, when new clients appear calling legacy routes, or when a principal denied on V2 immediately retries on V1. Investigate root causes before concluding an attack; it could be an old mobile app, retry logic, or client caching.

### 13.2. Auditing the Resolved Version

Log the version selected by the server, not merely the version requested by the client. With header negotiation, log both requested version and resolved version to catch unintended fallbacks. Never let clients overwrite audit metadata via arbitrary headers.

## 14. Common Design Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Patching only V2 | V1 becomes a bypass | Enforce invariants on all active versions |
| Security matcher covers only `/v2/**` | Old routes can be unprotected | Matcher covers all routes with fallback deny/authenticate |
| V1 controller calls repository directly | Bypasses new policies/services | Thin adapters, shared application services |
| Tenant filter only in V2 queries | Cross-tenant access via V1 | Tenant scope at repository/domain/database |
| V1 serializes entities | Exposes fields hidden in V2 | DTO allowlists and shared property policy |
| V1 has weaker validation | Payloads cause resource exhaustion | Shared parser/body limits and per-adapter tests |
| Quota per path version | Switch to V1 to gain more quota | Quota by tenant/actor/operation family/cost unit |
| Old V1 URL fetcher | SSRF bypasses new controls | Shared outbound adapter |
| Cache key lacks tenant/version policy | Cross-scope response leakage | Cache keys by representation and security scope |
| No sunset date | Legacy endpoints live forever | Lifecycle, telemetry, owner, and sunset plan |
| Bypass feature flag without expiry | Security exception becomes permanent | Owner, scope, audit, expiry, and removal task |
| Testing only the shared service | Old adapter might skip the service | Test actual routes for every version |

## 15. Pre-Release Review Checklist

- [ ] Inventory lists every active version, alias, operation, and consumer.
- [ ] Security invariants are documented and enforced across all active versions.
- [ ] API version only selects the contract; it never determines trust level or permissions.
- [ ] Authentication matchers cover old routes, new routes, and aliases.
- [ ] Tokens are validated for issuer, audience, expiry, signature, and scope per resource server.
- [ ] Object authorization, tenant scope, and property policies are shared.
- [ ] Version adapters do not query data or make outbound HTTP calls bypassing policy.
- [ ] Validation, parser limits, body sizes, bulk limits, and quotas cannot be bypassed via old versions.
- [ ] Caches, signed URLs, exports, queues, workers, webhooks, and callbacks preserve security context.
- [ ] Security patches are applied immediately to active old versions when needed.
- [ ] Compatibility exceptions have an owner, scope, compensating controls, and expiry.
- [ ] Deprecation/sunset has milestones, replacement, consumer telemetry, and migration guide.
- [ ] Unsupported versions do not fall back to weaker versions.
- [ ] CI includes parity tests across version × operation × principal × resource.
- [ ] Tests verify responses, database state, events, and downstream calls.
- [ ] Monitoring distinguishes requested version from resolved version and alerts on abnormal legacy traffic.
- [ ] Audits include version, actor, tenant, action, and policy decision without logging secrets.

## Conclusion

An old version remains part of the attack surface until it truly stops receiving requests. Keep security invariants in shared layers, confine version adapters to contract differences, and test each route/version with the same principals and scenarios. Apply security fixes across all active versions, track consumers, set explicit sunsets, and never let version negotiation fall back to a weaker processing path. Doing so ensures compatibility never becomes an excuse to maintain a security bypass.
