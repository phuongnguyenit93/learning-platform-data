# Distinguishing Permission-Based Filtering from Accepting User-Supplied Identifiers

A SQL statement with `WHERE id = #{id}` only identifies which record the caller wants to act on. It does not prove the caller is authorized to read, edit, or delete that record.

In MyBatis, `#{...}` passes values through parameter binding. This is a SQL parameter-handling mechanism, not an object-level authorization mechanism. A request free of SQL injection can still access someone else's data if the application blindly trusts the submitted ID.

This article distinguishes data-selection filters from authorized access scopes, and integrates those conditions consistently across mappers and business workflows.

## 1. Which question does an ID answer?

Consider an API:

```text
GET /orders/812
```

The value `812` answers: "which order is the caller requesting?". It does not answer:

- Who is the caller?
- Which tenant does the order belong to?
- Is the caller still a valid member?
- Does the caller have permission to read this order?
- Does read permission include permission to cancel or edit the order?

The following mapper filters solely by identifier:

```java
@Select("SELECT id, status, total_amount FROM orders WHERE id = #{id}")
OrderRow findById(@Param("id") long id);
```

If a service uses that method directly to return data without proper access control, a caller can change the ID and retrieve an object outside their scope. This is an object-level authorization flaw, commonly known as IDOR or BOLA in API contexts.

Switching from sequential IDs to UUIDs may make ID guessing harder, but it does not replace authorization checks. An ID can appear in links, logs, shared data, or another legitimate flow.

## 2. Separate four categories of information

| Category | Source and meaning | Directly trusted as authorization? |
|---|---|---|
| Requested identifier | Path, query, or body, e.g., `orderId` | No; merely the target object requested |
| User-selected filters | Status, date range, customer | No; only narrows search criteria |
| Authenticated identity | Server-side auth context | Input to permission evaluation, not a replacement for all policies |
| Verified permission scope | Valid tenant, ownership, membership, grant, role | Used per checked policy and permission freshness requirements |

For example, a body containing:

```json
{
  "orderId": 812,
  "userId": 45,
  "tenantId": 7,
  "isAdmin": true
}
```

does not prove the caller is user 45 or an administrator of tenant 7. These values remain untrusted request data until authenticated and authorized by policy.

A system may let users choose their active tenant. That choice must still be converted into a context whose membership or permission is verified; never copy a `tenantId` header straight into SQL and consider authorization complete.

## 3. User filters must intersect with permission scope

Think of the result set as:

```text
Returned results
    = valid tenant scope
    ∩ scope permitted for the operation
    ∩ user-requested filters
    ∩ relevant business conditions.
```

If a user supplies `ownerId=99`, that choice does not expand access to user 99's data. It can only narrow down data the caller is already permitted to view.

Similarly, `includeAll=true` in a request does not grant permission to bypass owner filters. If administrators can view the entire tenant, that capability must be determined server-side from policy, not from a request flag passed straight into `<if>`.

### Tenant does not equal object-level permission

The predicate:

```sql
WHERE tenant_id = ?
  AND id = ?
```

can prevent cross-tenant access yet still allow any member to view every order within the same tenant. If policy requires ownership or shared grants, those conditions must be added.

Conversely, filtering solely by `owner_id = ?` may not reflect the proper tenant scope or active membership rules. Predicates must reflect the complete policy the application commits to enforcing.

## 4. Define the concrete policy before writing the mapper

Examples in this article use a simple policy:

- User is authenticated.
- User is still an active member of the operating tenant.
- Reading an order: is the owner or holds a `can_read` grant.
- Canceling an order: is the owner or holds a `can_cancel` grant, and the order status is `CREATED`.

Illustrative data structure:

```text
orders
    tenant_id, id, owner_id, status, total_amount

tenant_member
    tenant_id, user_id, active

order_permission
    tenant_id, order_id, user_id, can_read, can_cancel
```

These tables and columns are illustrative representations of policy, not a mandatory schema for all systems. They require appropriate constraints and indexes for real workloads.

Read permission and cancel permission are evaluated separately. Never assume that because a user retrieved an object on a prior screen, a subsequent cancel request is automatically permitted.

## 5. Read mappers with explicit permission predicates

```java
package com.example.order.persistence.mybatis;

import org.apache.ibatis.annotations.Param;

public interface OrderAccessMapper {
    OrderSummaryRow findVisible(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );

    int cancelAccessible(
        @Param("tenantId") long tenantId,
        @Param("actorId") long actorId,
        @Param("orderId") long orderId
    );
}
```

Read SQL, illustrated for PostgreSQL:

```xml
<mapper namespace="com.example.order.persistence.mybatis.OrderAccessMapper">
  <resultMap id="summary"
             type="com.example.order.persistence.mybatis.OrderSummaryRow">
    <id property="id" column="id"/>
    <result property="status" column="status"/>
    <result property="totalAmount" column="total_amount"/>
  </resultMap>

  <select id="findVisible" resultMap="summary">
    SELECT o.id, o.status, o.total_amount
    FROM orders o
    WHERE o.tenant_id = #{tenantId}
      AND o.id = #{orderId}
      AND EXISTS (
        SELECT 1
        FROM tenant_member tm
        WHERE tm.tenant_id = o.tenant_id
          AND tm.user_id = #{actorId}
          AND tm.active = TRUE
      )
      AND (
        o.owner_id = #{actorId}
        OR EXISTS (
          SELECT 1
          FROM order_permission p
          WHERE p.tenant_id = o.tenant_id
            AND p.order_id = o.id
            AND p.user_id = #{actorId}
            AND p.can_read = TRUE
        )
      )
  </select>
</mapper>
```

`OrderSummaryRow` is a DTO with properties matching the `resultMap`. The mapper returns null when no row satisfies all conditions.

Meaningful details:

- `orderId` still comes from the user's request.
- `actorId` comes from the server-side authenticated identity.
- `tenantId` comes from the policy-verified tenant context.
- Membership and grants are matched against the order's exact tenant.
- Owner and grant conditions are parenthesized together, jointly constrained by the outer tenant and membership conditions.

If grouped incorrectly:

```sql
WHERE tenant_condition
  AND owner_condition
  OR grant_condition
```

the `OR` branch may escape the constraints the author intended. With permission predicates, review `AND`/`OR` combinations as part of security policy.

## 6. Services must not take `actorId` from the request body as caller identity

A service design might look like:

```java
@Service
public class OrderQueryService {
    private final CurrentActor currentActor;
    private final OrderAccessMapper mapper;

    public OrderQueryService(
            CurrentActor currentActor,
            OrderAccessMapper mapper) {
        this.currentActor = currentActor;
        this.mapper = mapper;
    }

    @Transactional(readOnly = true)
    public OrderSummaryRow getOrder(long requestedOrderId) {
        if (requestedOrderId <= 0) {
            throw new IllegalArgumentException("Invalid order id");
        }

        Actor actor = currentActor.requireAuthenticated();
        OrderSummaryRow result = mapper.findVisible(
            actor.activeTenantId(),
            actor.userId(),
            requestedOrderId
        );

        if (result == null) {
            throw new OrderUnavailableException();
        }
        return result;
    }
}
```

In this example, `CurrentActor` is an application-provided abstraction to read trusted authentication context; it is not a built-in MyBatis API. `Actor` holds the server-determined user and active tenant. The SQL still checks active membership per the illustrative policy.

`OrderUnavailableException` is an application contract exception. The HTTP layer can map it to an appropriate response, such as not disclosing the difference between not-found and forbidden if the product chooses that policy.

`@Transactional(readOnly = true)` does not grant permissions and does not automatically add SQL conditions. It pertains to transaction boundaries under Spring configuration. The mapper must still be invoked inside a flow enforcing proper access policies.

Caller context should be per-request data. Never store the current user or tenant in a mutable field of a singleton service. If using `ThreadLocal`, ensure cleanup and proper context propagation across all application execution mechanisms to avoid identity mix-ups.

## 7. Write operations also need filtering by permissions for that exact action

Do not implement:

```text
1. Client previously viewed the order.
2. Client submits orderId to cancel.
3. UPDATE orders SET status = 'CANCELLED' WHERE id = orderId.
```

Permissions may have changed, status may have changed, or the client may never have viewed the order through a valid flow.

Cancel statement for the example policy:

```xml
<update id="cancelAccessible">
  UPDATE orders AS o
  SET status = 'CANCELLED'
  WHERE o.tenant_id = #{tenantId}
    AND o.id = #{orderId}
    AND o.status = 'CREATED'
    AND EXISTS (
      SELECT 1
      FROM tenant_member tm
      WHERE tm.tenant_id = o.tenant_id
        AND tm.user_id = #{actorId}
        AND tm.active = TRUE
    )
    AND (
      o.owner_id = #{actorId}
      OR EXISTS (
        SELECT 1
        FROM order_permission p
        WHERE p.tenant_id = o.tenant_id
          AND p.order_id = o.id
          AND p.user_id = #{actorId}
          AND p.can_cancel = TRUE
      )
    )
</update>
```

This `UPDATE` uses PostgreSQL alias syntax. Projects using other databases must adapt syntax while preserving identical permission semantics and status conditions.

With an immediate executor, an updated row count of 0 can have several causes:

- The order does not exist in the tenant.
- The caller no longer holds active membership or the required grant.
- The caller is not the owner.
- The order status no longer permits cancellation.

Never conclude "0 means it does not exist". Nor should you run an unauthorized broad query merely to return more detail to the client without weighing the risk of disclosing record existence.

If using a batch executor, the return value before flushing is not an equivalent basis for immediately determining updated row counts. Write and response contracts must match actual execution behavior.

## 8. Check-then-update leaves a window for change

A flow might do:

```text
SELECT permission check
    → business processing
    → UPDATE by id only
```

Between `SELECT` and `UPDATE`, permissions, membership, or state can change. If the write statement no longer expresses the protected conditions, the result of the prior check may no longer hold at write time.

Putting appropriate predicates into the write statement ties row selection to the update operation and shrinks the window compared to a separate check. However, transaction isolation levels and ordering of concurrent changes still determine what state the statement observes.

If business rules strictly demand that permission revocation must win against concurrent running operations, design additional isolation, locking, or coordination mechanisms accordingly. Never promise that merely adding `EXISTS` provides every ordering guarantee across concurrent transactions.

Optimistic locking protects against concurrent state or version changes on an object. It does not replace evaluating the actor's permissions to perform the operation.

## 9. A list of IDs is not a list of authorized IDs

An API receiving:

```json
{ "orderIds": [812, 813, 999] }
```

does not prove all three orders are permitted for action.

Batch queries must combine ID filters with the same permission scope:

```text
WHERE tenant_scope
  AND valid_membership
  AND action_permission
  AND id IN requested_ids
```

In MyBatis, `<foreach>` only builds the parameter list portion. It does not check ownership or permissions.

### Empty lists must not drop conditions

A dangerous pattern is placing `id IN (...)` inside `<if>` and omitting it when the list is empty. In an `UPDATE` or `DELETE`, scope can become wider than intended.

The application should reject null/empty lists when the operation contract requires IDs, cap list size, and handle duplicates intentionally. In SQL, add defensive protection via a branch matching no rows:

```xml
AND
<choose>
  <when test="ids != null and ids.size() > 0">
    o.id IN
    <foreach collection="ids" item="id" open="(" separator="," close=")">
      #{id}
    </foreach>
  </when>
  <otherwise>
    1 = 0
  </otherwise>
</choose>
```

Tenant and permission predicates must remain mandatory outside this block.

### All-or-nothing vs. partial is a business decision

If the requirement is "execute only when all IDs are valid and authorized", establish a suitable atomic contract handling state edge cases and concurrent contention inside the transaction.

If partial processing is allowed, design responses so out-of-scope details are not leaked. Never report detailed denial reasons for an object simply because its ID appeared in a user-submitted list.

Comparing updated row counts against list length is insufficient if the list has duplicate IDs, states prevent some rows from updating, or the driver reports row counts with different semantics than expected.

## 10. Lists, total counts, and data exports must share scope

A common bug is an authorized list `SELECT` paired with a `COUNT(*)` query missing the same conditions. The API may withhold sensitive rows yet still expose out-of-scope totals or produce broken pagination.

Review related data paths together:

- Lists and details.
- Total count queries.
- Exports and reports.
- Background cursors or batch reads.
- Attachment download endpoints.
- Nested queries fetching associations or collections.

Even when an order is authorized, child data must still link properly to the order and tenant. A nested query accepting only a user-supplied line-item ID can reopen the flaw at another layer.

Object access permission also does not grant access to every attribute of that object. Returned SQL columns and DTOs must match field-level permissions if the product requires them.

## 11. Caches can make stale permissions outlive revocation

Clear permission conditions in SQL are insufficient if results come from cache without re-evaluating those conditions.

Distinguish two issues:

### Failing to isolate caller context

If SQL and parameters participating in cache keys do not reflect the relevant actor or tenant, two contexts can mistakenly share results. Pay special attention to plugins adding permission checks too late after keys are computed.

In our examples, actor and tenant are parameters present in the SQL from the beginning, enabling standard query identity to distinguish parameter tuples.

### Permissions change while parameters stay identical

The same actor, tenant, and orderId might have had access yesterday yet had it revoked today. Identical cache keys do not mean the authorization decision remains valid.

Updating `order_permission` through a different namespace does not automatically invalidate caches holding order queries. MyBatis does not track all tables and permission predicates across SQL to manage cross-system invalidation.

Design options may include:

- Avoiding second-level cache for queries involving time-sensitive authorization decisions.
- Keeping sessions short and choosing appropriate local cache scopes.
- Designing consistent invalidation or permission versioning if permission-sensitive results truly must be cached.
- Explicitly defining acceptable permission-revocation latency with the product.

`useCache=false` is not equivalent to disabling all local caches. Turning off one cache layer does not solve the remaining layers. Verify how configurations behave under the actual session and transaction patterns used by the application.

## 12. Administrators and system jobs need explicit authorization paths

A system may have use cases permitted to read across a tenant or run background processing across multiple tenants. Those privileges must be modeled as server-side capabilities:

```text
Policy verifies actor has tenant-admin permission
    → choose appropriate tenant-wide read operation.
```

Never use:

```text
Request sends isAdmin=true
    → skip permission conditions.
```

A broad-scope mapper method may be necessary for admin tasks, but should have clear naming, call sites, and access controls. Do not let it become the default shortcut used by every service simply because it takes fewer parameters.

Tenant, soft-delete, or external utility interceptors do not automatically know all application object-level permissions. When using such mechanisms, declare the exact scope they guarantee and audit statements or actors falling outside that scope.

## 13. Test with pairs of identities and objects

Test fixtures should contain at least:

- Two tenants.
- Two users in the same tenant with different ownership.
- One user holding a read grant but lacking cancel permission.
- One deactivated membership.
- One recently revoked permission.
- Objects in both actionable and non-actionable states.

Example matrix:

| Scenario | Outcome per illustrative policy |
|---|---|
| Active owner reads own order | Read succeeds |
| Other member, no grant | Read denied |
| Holds read grant | Read succeeds |
| Holds read grant without cancel permission | Cannot cancel based solely on read grant |
| Inactive membership even if owner | Access denied |
| Submitting order ID from another tenant | Access denied |
| Modifying `userId` or `tenantId` in request | Cannot spoof authenticated identity or bypass policy |
| Authorized but order is no longer `CREATED` | Cannot cancel via this flow |
| Batch mixing authorized and unauthorized IDs | Matches published all-or-nothing or partial contract |

Valuable verifications include:

- Requests travel through real authentication and services, not just invoking SQL directly with a valid actor.
- Cannot read or write out-of-scope objects merely by altering IDs.
- `COUNT` and exports enforce identical permission predicates.
- Permission revocation takes effect within cache and transaction contracts.
- Concurrent calls never leak actor/tenant contexts across threads.
- Denial responses do not leak data or existence details outside the contract.

Mocking a mapper to always return a row does not prove SQL filtered by permissions. Integration tests must verify both selected rows and rows that must be excluded.

## 14. Questions to ask when reviewing a mapper that accepts an ID

1. Is this ID the user's requested target or already-authorized data?
2. Where does the actor come from, and is there any path for requests to spoof actor?
3. Which tenant, membership, ownership, and grant checks are mandatory for the operation?
4. Do all `OR` branches remain bounded inside tenant scope?
5. Do `UPDATE`/`DELETE` statements enforce protected conditions at write time?
6. Do lists, total counts, exports, and child data share the exact same scope?
7. How do caches and permission changes interact?

A valid identifier is merely an input for locating an object. Authorization is the decision of whether the actor may perform a specific action on that object in the current context. With MyBatis, keep that decision in the service flow and inside appropriate query predicates, rather than treating parameter binding or knowledge of an ID as sufficient proof of permission.