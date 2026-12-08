# Using Sequential IDs Without Checking Object Authorization

An API commonly accepts an object ID in the path, query, or request body to read, modify, delete, or perform a business action. If the server only checks that the caller is logged in, then loads the object by ID and returns the result, the caller can replace their own ID with someone else's ID to access unauthorized data. This is Broken Object Level Authorization (BOLA), often referred to as IDOR (Insecure Direct Object Reference).

Sequential IDs such as 1001, 1002, and 1003 make guessing and enumerating objects easier, because an attacker can try neighboring or incrementing values. However, the core security root cause is that the server fails to check whether the caller has permission on that specific object. Switching to random UUIDs, ULIDs, or hard-to-guess IDs only reduces enumeration risk; it does not grant permission and does not replace object authorization.

**Every object access must verify permission on the server based on actor, object, action, and tenant/relationship context.** Checks must apply to read, update, delete, export, download, nested resources, batch requests, GraphQL resolvers, and background jobs. Authentication answers "who is calling"; object authorization answers "what is that actor allowed to do on this object."

## 1. Sequential IDs and object authorization are two separate issues

Sequential IDs are predictable identifiers, typically coming from database auto-increment columns or counters. For example:

~~~text
/api/v1/invoices/1001
/api/v1/invoices/1002
/api/v1/invoices/1003
~~~

If a user can read invoice 1001, they can try 1002, 1003, or a range of IDs. When the API returns data without checking authorization, guessing IDs becomes a pathway to access another user's objects.

Two concepts must be separated:

| Concept | Meaning | Security role |
|---|---|---|
| Identifier | Value used to reference an object | Helps the server locate the object |
| Object authorization | Decision on whether an actor may perform an action on the object | Prevents unauthorized access |

An ID is not a credential, capability, or proof of ownership. A random ID can still leak through URLs, logs, emails, browser history, referrers, analytics, or responses from other endpoints. If the server does not check permissions, an attacker only needs to obtain the ID by any means.

## 2. Why do sequential IDs increase risk?

Sequential IDs can expose or enable inference of:

- Whether an object exists via differing responses.
- Approximate object counts or object creation rates.
- Record creation order and activity of other tenants.
- The ability to find the next object by incrementing/decrementing the ID.
- Which endpoints can be crawled automatically.

An attacker can automate requests, iterate over a sequence of IDs, and harvest data if an endpoint has BOLA. Even if the server returns 404 for nonexistent IDs and 403 for forbidden objects, that difference can still aid enumeration.

However, sequential IDs do not cause BOLA by themselves. If the server always enforces proper object authorization, knowing another object's ID does not let an attacker read or modify that object. Conversely, hard-to-guess UUIDs will not save an API if an endpoint returns the object to anyone who supplies the ID.

## 3. Anti-pattern: authenticating and looking up the object by ID alone

Insecure example:

~~~java
@GetMapping("/api/v1/orders/{orderId}")
public OrderEntity getOrder(@PathVariable Long orderId) {
    return orderRepository.findById(orderId)
        .orElseThrow(() -> new NotFoundException());
}
~~~

If the endpoint is only protected by login, the server only knows the caller is authenticated. The code does not verify which user/tenant owns the order, or whether the caller has membership or shared access to the object. Returning a JPA entity directly can also leak additional internal fields and relationships.

An equally dangerous variant:

~~~java
if (jwt != null) {
    return orderRepository.findById(orderId).orElseThrow();
}
~~~

Checking "has JWT" is only authentication. It does not prove that the JWT subject owns the order or has permission to read it.

## 4. Anti-pattern: checking permissions in the UI

Hiding an Edit button, omitting a link, or only sending IDs from a filtered list is not authorization. An attacker can:

- Call the API directly with curl, Postman, or a script.
- Modify path/query/body parameters in browser developer tools.
- Use IDs obtained from emails, logs, file exports, or other endpoints.
- Call the endpoint from a custom client without the application's UI.

The frontend can hide actions to improve UX, but the server must check permissions on every incoming request. Never rely on the client "not having the button" or "not knowing the ID."

## 5. Where object IDs can appear

It is not only path parameters that require object authorization checks:

| Location | Example | What must be verified |
|---|---|---|
| Path | /orders/1001 | Is the actor allowed to read/modify order 1001? |
| Query | ?invoiceId=1001 | Does the invoice fall within the actor's scope? |
| Request body | { "ownerId": 1001 } | Does the caller have permission to select that owner? |
| Header | X-Account-ID: 1001 | Is the value verified and does the caller have membership? |
| Nested object | /orders/1001/items/55 | Does item 55 actually belong to order 1001? |
| Batch | { "ids": [1001, 1002, 1003] } | Does the caller have permission on each object? |
| GraphQL | node(id: "...") | Does the resolver check permissions for the node/action? |
| File/object storage | /download/1001 or storage key | Is the caller authorized to download that exact file? |
| Async job | /exports/1001 | Is the caller authorized to view the job results and source data? |

Inventory every endpoint that accepts an object reference and enforce checks across every access path to the object, including internal endpoints and asynchronous flows.

## 6. Principles for checking object authorization

An authorization decision should be based on:

- **Actor:** authenticated user, service principal, or workload.
- **Action:** read, create, update, delete, approve, export, share, or a specific action.
- **Object:** the actual resource loaded from a trusted data source.
- **Relationship:** owner, member, collaborator, assignee, project role, or ACL.
- **Tenant context:** the tenant verified server-side for the request.
- **Environment/context:** object state, purpose, delegation, expiration, and business conditions.

Do not just ask whether the actor has the ADMIN role. A broad role might permit inappropriate actions across all objects. Check the relationship between the actor and the object along with the specific action.

Rules should deny by default: if there is no explicit policy/grant for the action on the object, deny. Never infer "allowed" merely because no deny rule was found.

## 7. Do not trust client-supplied object IDs, user IDs, or tenant IDs

The client can send IDs to select a resource, but the server must verify:

- Does the ID match the expected format and resource type?
- Does the object exist within the actor's access scope?
- Which tenant does the object belong to according to authoritative metadata?
- Does the actor hold the required membership/relationship/grant?
- Is the current action permitted in the object's current state?

Do not take ownerId, createdBy, tenantId, or role from the request body to make authorization decisions. These values must come from the authenticated principal, the resolved tenant context, or trusted domain data.

If an API has a path such as /tenants/{tenantId}/orders/{orderId}, the tenantId in the path is only a tenant selector. The server must verify that the actor is a member of or delegated to that tenant before establishing the tenant context. Never treat a path tenant as proof of membership.

## 8. Scope queries by tenant and object

For resources belonging to a single tenant, scope directly at the repository query:

~~~java
public interface OrderRepository extends JpaRepository<OrderEntity, UUID> {
    Optional<OrderEntity> findByIdAndTenantId(
        UUID orderId,
        UUID tenantId
    );
}
~~~

The service uses the verified tenant context:

~~~java
OrderEntity order = orderRepository
    .findByIdAndTenantId(orderId, tenantContext.requireTenantId())
    .orElseThrow(ResourceNotFoundException::new);
~~~

Queries with a tenant predicate prevent out-of-tenant objects from being loaded via normal access paths. This reduces the risk of forgetting a tenant check in the controller and limits response differences between nonexistent objects and objects belonging to another tenant.

Tenant scoping does not replace all object-level policies. Within the same tenant, user A might be allowed to view project A but not project B. After loading a resource within the valid scope, the service must still check owner, membership, ACL, or business relationships.

For resources shared across tenants, use queries/policies representing verified grants. Never widen access to an unrestricted findById just to support sharing.

## 9. Check permissions by relationship rather than role alone

Consider a project with owner, member, and viewer:

| Relationship | Read | Update | Delete | Manage members |
|---|---:|---:|---:|---:|
| Owner | Yes | Yes | Yes | Yes |
| Editor | Yes | Yes within scope | No | No |
| Viewer | Yes | No | No | No |
| No membership | No | No | No | No |

Roles can be part of a policy, but it must be clear whether a role is scoped to a tenant, a project, or the entire platform. A user who is an ADMIN of tenant A does not automatically become an ADMIN of tenant B.

Policy example:

~~~java
public void requireCanRead(Actor actor, Project project) {
    boolean sameTenant = actor.tenantId().equals(project.tenantId());
    boolean owner = project.ownerId().equals(actor.userId());
    boolean member = membershipRepository
        .existsByProjectIdAndUserId(project.getId(), actor.userId());
    boolean publicRead = project.isPublic();
    boolean allowed = publicRead || (sameTenant && (owner || member));

    if (!allowed) {
        throw new AccessDeniedException("Access denied");
    }
}
~~~

This is only a simplified example for the read action. Public read may permit reads from another tenant if public policy specifies so; owner/member should only be evaluated within the verified tenant. Updates/deletes must have separate policies. Never let public read imply update/delete permissions or expose internal fields.

## 10. Check action-specific policies for each operation

Read permission does not automatically include update, delete, approve, or export permissions:

| Action | Example policy checks |
|---|---|
| Read | Can view the object and the returned properties? |
| Update | Can modify specific fields in the current state? |
| Delete | Has delete permission and is the object protected/locked? |
| Approve | Has the required role/relationship and separation-of-duties conditions? |
| Export | Authorized to extract the dataset and export volume? |
| Share | Authorized to grant permissions to another principal? |
| Download | Authorized to retrieve the file attached to the object? |

An endpoint sharing /orders/{id} across multiple methods must enforce policies per method/action. Avoid an overly broad "canAccessOrder" check if different actions carry different risks.

## 11. Spring Boot example: checking before returning an object

A service can combine tenant-scoped lookup with an object policy:

~~~java
@Service
public class OrderQueryService {
    private final OrderRepository orders;
    private final TenantContext tenantContext;
    private final OrderAuthorization authorization;
    private final OrderMapper mapper;

    public OrderQueryService(
            OrderRepository orders,
            TenantContext tenantContext,
            OrderAuthorization authorization,
            OrderMapper mapper) {
        this.orders = orders;
        this.tenantContext = tenantContext;
        this.authorization = authorization;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public OrderResponse get(UUID orderId, Actor actor) {
        UUID tenantId = tenantContext.requireTenantId();
        OrderEntity order = orders
            .findByIdAndTenantId(orderId, tenantId)
            .orElseThrow(ResourceNotFoundException::new);

        authorization.requireCanRead(actor, order);
        return mapper.toResponse(order);
    }
}
~~~

The controller obtains the actor from the security context:

~~~java
@RestController
@RequestMapping("/api/v1/orders")
public class OrderController {
    private final OrderQueryService service;
    private final ActorFactory actorFactory;

    public OrderController(
            OrderQueryService service,
            ActorFactory actorFactory) {
        this.service = service;
        this.actorFactory = actorFactory;
    }

    @GetMapping("/{orderId}")
    public OrderResponse get(
            @PathVariable UUID orderId,
            @AuthenticationPrincipal Jwt jwt) {
        Actor actor = actorFactory.fromAuthenticatedJwt(jwt);
        return service.get(orderId, actor);
    }
}
~~~

This is an illustrative example; add imports, security configuration, and implementations for the abstractions. ActorFactory must obtain the subject from a JWT verified by Spring Security; TenantContext must be built after verifying membership. For resources supporting sharing/delegation, the repository and authorization policy must support the corresponding grants.

The key point is that the controller does not decide permission by comparing client-supplied IDs. The service loads the resource within the right scope, checks the policy on the actual object, and only then maps the response.

## 12. Do not enforce checks only in controllers

A controller is one entry point, but a service can also be called from:

- Another REST controller.
- A GraphQL resolver.
- A message consumer.
- A scheduled job.
- An admin tool.
- A service-to-service endpoint.
- Batch import/export.

If object authorization only lives in one controller, another call path can bypass it. Place policies at the shared application service/domain boundary, or create an authorization component required before any operation. Method security can supplement this, provided every entry point goes through the protected methods.

Annotations such as @PreAuthorize("hasAuthority('order:read')") usually check functional permissions. They do not necessarily check whether the actor has access to a specific orderId. You can use expressions invoking an authorization bean by object ID, but the bean must resolve the resource securely, check the exact action, and never rely on unverified client data.

## 13. Object lists must be filtered before pagination

A list endpoint may not take a specific ID yet still leak objects:

~~~java
Page<OrderEntity> findAll(Pageable pageable);
~~~

If the query is not scoped by tenant/membership, users can receive other people's objects in paginated results. Filtering in the frontend after the server returns the data is too late.

The query must apply authorization scoping before pagination and aggregation:

~~~sql
SELECT o.id, o.reference, o.status
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND EXISTS (
      SELECT 1
      FROM project_memberships pm
      WHERE pm.project_id = o.project_id
        AND pm.user_id = :authenticated_user_id
  )
ORDER BY o.created_at DESC
LIMIT :page_size OFFSET :offset;
~~~

If policies are complex, create dedicated repository queries/projections or an authorization-aware query service. Do not fetch all data and filter in Java after consuming memory and risking accidental logging/serialization.

Counts, facets, autocomplete, search suggestions, and exports also need the same authorization scope. Even total object counts or project names can be sensitive information.

## 14. Nested resources must verify parent-child relationships

Example endpoint:

~~~text
GET /api/v1/orders/{orderId}/items/{itemId}
~~~

The server must verify:

1. Does the actor have permission on the order?
2. Does the item actually belong to that order?
3. Does the actor have permission to read the item?

Do not only check that itemId exists. If item 55 belongs to order 200 but the caller sends orderId 100 and itemId 55, the API must not return the item simply because the item ID is valid.

The repository can query both conditions:

~~~java
Optional<OrderItemEntity> findByIdAndOrderId(
    UUID itemId,
    UUID orderId
);
~~~

Then check permissions on the parent order and the specific action. With multi-level nested resources, every significant relationship must be verified against the domain model; never trust a path hierarchy assembled by the client.

## 15. Batch APIs must authorize every object

A batch endpoint such as:

~~~json
{
  "orderIds": ["1001", "1002", "1003"]
}
~~~

must not check permission on only the first object and process all of them. Each object may belong to a different tenant or owner.

Secure design:

- Cap the number of IDs per batch and deduplicate them.
- Resolve all objects within the actor's allowed scope.
- Check the action on each individual object.
- Explicitly define all-or-nothing versus partial success semantics.
- Do not return details about unauthorized objects if the threat model requires hiding existence.
- Log audit events for bulk operations and counts of succeeded/failed objects.
- Prevent batch endpoints from becoming a way to bypass rate limits or enumerate objects.

For sensitive operations such as funds transfers, bulk deletions, or permission changes, all-or-nothing transactions or explicit preview/approval workflows are usually preferable. If partial success is permitted, the response must disclose only information within the caller's authorized scope.

## 16. Do not trust owner/tenant in update requests

Insecure example:

~~~java
@PatchMapping("/api/v1/documents/{id}")
public DocumentEntity update(
        @PathVariable UUID id,
        @RequestBody DocumentEntity body) {
    DocumentEntity entity = repository.findById(id).orElseThrow();
    BeanUtils.copyProperties(body, entity);
    return repository.save(entity);
}
~~~

A client can try to overwrite ownerId, tenantId, createdBy, or visibility. This is both mass assignment and a way to break future object authorization checks.

Use a request DTO containing only editable fields:

~~~java
public record UpdateDocumentRequest(
    @NotBlank @Size(max = 120) String title,
    @Size(max = 2000) String description
) {}
~~~

The service loads the object, checks update permission, and explicitly maps the title/description fields. Owner, tenant, audit fields, and ACLs are managed through separate use cases with dedicated permissions.

## 17. Check property-level authorization

Permission to read an object does not mean permission to read every field. A user may view order details while not being allowed to view internal risk notes, payment token references, or another person's personal data.

Permission to update an object also does not mean permission to update every attribute. For example:

- A user can update the shipping address but cannot update the price.
- An editor can modify content but cannot change the owner.
- A support agent can view status but cannot read payment secrets.
- A tenant admin can invite members but cannot assign platform roles.

Response DTOs should contain only fields permitted for viewing; request DTOs should contain only fields permitted for editing. For fields dependent on actor/object, check property-level permissions before mapping. Never return the full object and hide fields in JavaScript.

## 18. IDs in GraphQL and node-style APIs

GraphQL often has resolvers that load objects by ID, such as node(id), order(id), or nested fields. If a resolver just calls repository.findById, GraphQL can introduce the exact same BOLA as REST.

Enforce permissions in resolvers/services for every object and action. DataLoader batches queries to avoid N+1 problems, but DataLoader caches must be scoped per request/principal whenever data depends on authorization. Never share a global loader cache across users if it can serve authorized objects to another caller.

For mutations, check permissions on the target object and all related objects. A mutation accepting sourceId and targetId must verify permissions on both, as well as rules for moving data between tenants/projects.

Do not assume Base64-encoded global IDs are secret. Encoding only changes representation; it does not make IDs unguessable or confer authorization.

## 19. File downloads, object storage, and signed URLs

Files often have predictable object keys or storage paths. Do not allow callers to pass a storage key directly and have the backend fetch the file without object authorization.

Appropriate workflow:

1. Caller submits a document ID through the API.
2. Server verifies identity, tenant, and download permission on the document.
3. Server retrieves the storage key from trusted metadata.
4. Server issues a short-lived signed URL scoped to the exact object and HTTP method if supported by the provider.
5. Audit URL issuance and downloads per policy.

A signed URL is a bearer capability during its validity window: anyone holding the URL can use it according to the URL's privileges. Do not log full URLs, keep TTLs short, and never issue URLs before authorization checks. When rapid revocation is needed, use proxied downloads or appropriate revocation/versioning mechanisms instead of relying on long-lived URLs.

## 20. Async jobs and exports must preserve authorization context

A user can trigger an export job and download the result later. Permissions must be checked at both stages:

- When creating the job: is the actor authorized to export the data and within quota?
- When the worker executes: is the job still valid, and are the tenant/resource scope and grants still active?
- When reading status/results: is the caller the requester or a principal permitted to view the job?
- When downloading the file: are permissions on the data and file still valid under policy?

A message/job envelope is not a trusted source merely because it contains userId or tenantId fields. Record the actor, verified tenant context, purpose, resource scope, and correlation ID server-side. The worker validates producer/service identity and enforces defined policies; for revocable permissions, re-check before sensitive operations.

Do not use a random job ID in place of authorization. A hard-to-guess job ID only reduces enumeration; status/download endpoints must still check permissions.

## 21. Caches must respect object authorization

Caching can cause cross-user leaks if the key relies solely on the object ID:

~~~text
cache key: order:1001
~~~

If a response is cached after user A was authorized, user B might receive the same content without running policy checks.

Controls:

- Authorize before serving a cached entry, unless the cache key/partition and policy are proven safe by design.
- Include tenant/principal or authorization scope in cache keys when responses depend on the caller.
- Never store private responses in shared public caches.
- Separate domain object caches from permission-filtered response caches.
- Invalidate entries when owner, membership, ACL, or tenant relationships change.
- Test cache hits across two different users/tenants.

Adding tenantId alone to the cache key is insufficient if permissions differ among users within the same tenant. The cache must reflect the exact authorization scope or always run policy checks prior to use.

## 22. Return 403 or 404 when an object is unauthorized?

HTTP semantics typically distinguish:

- **403 Forbidden:** the server recognizes the resource, but the caller is not permitted to perform the action.
- **404 Not Found:** the resource does not exist, or the server intentionally withholds existence from the caller.

For sensitive objects, returning 404 consistently for both nonexistent and out-of-scope resources reduces enumeration. For internal/administrative APIs, 403 may be useful for support workflows. The choice depends on the threat model and contract; what matters is avoiding accidental discrepancies that disclose object existence.

Do not look only at status codes. Body, error code, response size, headers, and timing can also create side channels. Messages should be minimal and avoid naming other owners/tenants. Whether returning 404 or 403, the server must still genuinely deny access.

## 23. UUIDs, ULIDs, and opaque IDs are only defense in depth

Random or hard-to-guess IDs can reduce enumeration:

| ID type | Characteristics | Notes |
|---|---|---|
| Auto-increment integer | Predictable, allows inferring order/creation rate | Requires strict object authorization |
| Random UUID | Harder to guess when generated properly | Not an authorization token |
| ULID/time-sortable ID | Sortable by time; some metadata can be inferred | Can still be leaked or harvested |
| Opaque external ID | Decouples public IDs from internal keys | Still requires secure mapping and normal authorization |

Even if you replace sequential IDs with UUIDs, you must still check permissions on the object. Do not design endpoints under the assumption "anyone who knows the UUID can read it." If an ID is intentionally used as a capability, it must be explicitly designed for entropy, scope, expiry, revocation, method, and leakage; that is a token-based authorization mechanism, not an ordinary object identifier.

## 24. Rate limiting and monitoring against enumeration

Rate limiting helps slow down attempts across many IDs, but it does not fix BOLA. An attacker can probe a few IDs per day, rotate across multiple IPs, or use multiple accounts. Combine it with:

- Rate limits per principal, tenant, API key, and endpoint.
- Caps on batch size, page size, and export volume.
- Tracking distinct object IDs probed within a time window.
- Monitoring 403/404 rates and out-of-scope object access attempts.
- Detecting sequential IDs or unusual incrementing/decrementing patterns.
- Alerting when an actor probes objects across multiple tenants/projects.
- Auditing read/update/delete/export operations on sensitive data.
- Keeping raw secrets/tokens out of logs; protecting object references according to data policy.

A single unauthorized successful read is a more severe signal than a string of denied requests. Monitoring should differentiate denied attempts from successful cross-object access to prioritize incidents appropriately.

## 25. Defense in depth at database and service boundaries

Object authorization must be enforced in the application, but can be reinforced with:

- Tenant-scoped repository queries.
- Database Row-Level Security (RLS) if supported by the DB and session context is set securely.
- Views/projections returning only required fields.
- Stored procedures or service boundaries with explicit policies.
- Least-privilege database accounts.
- Schema/database isolation per tenant when required by architecture.
- Query/access auditing for sensitive data.

RLS is a supplemental defense layer, not an excuse to omit application authorization. Ensure tenant context is set from server-side identity, connection pools do not retain stale context across requests, and session state is reset at transaction completion. Using a shared DB user while letting the client set tenant variables allows RLS to be bypassed.

In service-to-service flows, the receiving service must verify caller/workload identity and resource permissions. Never assume internal requests are inherently trustworthy or have already been fully authorized by an upstream service.

## 26. Testing BOLA with two users and two tenants

Tests should provision at least:

- Tenant A with users A1 and A2.
- Tenant B with user B1.
- Objects owned exclusively by A1, objects shared within tenant A, and objects belonging to tenant B.
- Different roles/relationships: owner, editor, viewer, non-member.
- Adjacent sequential IDs to test enumeration.

Test matrix:

| Scenario | Expected result |
|---|---|
| A1 reads A1's object | ALLOW per policy |
| A2 reads A1's private object in the same tenant | DENY if no relationship/grant exists |
| A2 reads an object shared with A2 | ALLOW within share scope |
| A1 reads tenant B's object | DENY/404 per contract |
| A1 updates or deletes tenant B's object | DENY, no state change |
| A1 changes ownerId/tenantId in body | Field rejected/ignored per contract, ownership unchanged |
| A1 reads next ID in sequence | Out-of-scope objects are not exposed |
| A1 accesses nested item belonging to another order | DENY/404 |
| A1 sends batch mixing allowed and forbidden objects | All-or-nothing/partial semantics match contract, no leaks |
| A1 accesses B1's job/export | DENY |
| A1 hits cache key populated by A2 | Does not receive unauthorized response |
| GraphQL node ID belonging to B1 | DENY |
| Signed URL for document B | Not issued |
| Expired/revoked cross-tenant grant | DENY |
| List/search/count | Includes only objects authorized for the actor |

Tests must assert more than HTTP status codes. Verify the database remained unchanged, the response contains no unauthorized fields/objects, audit events reflect the decision, and caches do not serve another principal's data.

MockMvc example testing a cross-tenant object:

~~~java
mockMvc.perform(get("/api/v1/orders/{id}", orderOwnedByTenantB)
        .with(jwt().jwt(jwt -> jwt.subject(userAId.toString()))))
    .andExpect(status().isNotFound());

verify(orderMapper, never()).toResponse(any());
~~~

This is an abbreviated example; configure the test tenant context for user A and verify the repository query uses tenant A. If the API contract returns 403, adjust the status assertion while still confirming no data is mapped/serialized.

## 27. Common anti-patterns

| Anti-pattern | Why it is dangerous | Remediation |
|---|---|---|
| Checking only that a JWT exists | Authentication is not object authorization | Verify actor-object-action |
| findById then return object | Does not check owner/tenant/ACL | Scoped queries and policies |
| Using UUIDs instead of authorization | IDs can leak or come from other endpoints | Enforce permissions on every access |
| Hiding buttons only in the frontend | APIs can be called directly | Server-side enforcement |
| Checking only the ADMIN role | Role does not capture per-object relationships | Relationships/ACLs/policies |
| Trusting tenantId/ownerId in body | Caller can switch scope or owner | Derive context from server and domain |
| Checking in only one controller | Service may have other entry paths | Policy at service/domain boundary |
| Filtering lists after querying | Can leak data/counts and waste resources | Scope query before pagination |
| Checking parent without checking child | Nested ID can point to a different parent object | Verify parent-child relationship |
| Batch checking only one ID | Remaining objects may be out of scope | Authorize each object |
| Caching only by object ID | One user's response can reach another user | Cache by auth scope or authorize first |
| Treating random job IDs as secret | IDs can leak; status/download endpoints stay open | Check requester/resource permissions |
| Logging all object IDs and responses | Creates a new sensitive data store | Minimal audit with access controls and retention |

## 28. Anti-IDOR/BOLA checklist

- [ ] Identify every endpoint/flow accepting an object ID or object reference.
- [ ] Do not treat sequential IDs, UUIDs, ULIDs, or opaque IDs as proof of authorization.
- [ ] Check object authorization on every read/update/delete/export/download/action.
- [ ] Base decisions on authenticated actor, actual object, action, and relationship.
- [ ] Resolve and verify tenant context server-side.
- [ ] Scope queries by tenant/access scope before returning objects or paginating.
- [ ] Check intra-tenant permissions by owner, membership, ACL, or relationship.
- [ ] Verify parent-child relationships on nested resources.
- [ ] Authorize every object in batch requests with explicit semantics.
- [ ] Apply the same authorization scope to list/search/count/export.
- [ ] Ensure request DTOs disallow modifying owner, tenant, role, or audit fields outside policy.
- [ ] Enforce property-level permissions for sensitive fields.
- [ ] Apply equivalent checks across GraphQL resolvers, async jobs, caches, and object storage.
- [ ] Use appropriately scoped and short-lived signed URLs; never log full URLs.
- [ ] Ensure 403/404 and error bodies do not disclose existence outside the threat model.
- [ ] Use rate limits and monitoring to detect enumeration without replacing authorization.
- [ ] Test with two users, two tenants, private/shared objects, sequential IDs, and all actions.
- [ ] Configure audit logging and database defense in depth appropriately.

## Conclusion

Sequential IDs make it easier for attackers to probe and enumerate objects, but the actual flaw is an API assuming that knowing an ID means having permission. UUIDs or unguessable IDs are only defense in depth. Every read, update, delete, export, download, or action must verify that the actor is authorized on the specific object within the proper tenant and relationship. Scope queries directly at the repository, place policies at the service/domain boundary, filter lists before pagination, authorize every object in batches, and keep checks consistent across GraphQL, caches, file storage, and background jobs. By testing with multiple users/tenants and adjacent IDs, development teams can catch BOLA before endpoints become tools for enumeration or data leakage.
