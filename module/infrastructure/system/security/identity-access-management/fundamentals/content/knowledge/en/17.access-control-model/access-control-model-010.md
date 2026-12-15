# Object-level access

## 1. Access permissions must bind to a specific object

A user who logs in successfully, holds the `CUSTOMER` role, and is permitted to call the orders API may still be unauthorized to view order `O-204`. You need to know which tenant owns that order, who owns it, whether it is shared, and what the user is trying to do with it.

**Object-level access** is access control targeting **a specific resource**, such as an order, employee record, document, wallet, or support ticket. In this context, “object” means a protected business entity; it does not necessarily correspond one-to-one with a Java instance or a single database row.

The question to answer is:

> Given the verified identity and context, is this subject permitted to perform this action on this object at the time of evaluation?

A decision can be represented as:

~~~text
authorize(subject, action, resource, context)
    -> ALLOW or DENY
~~~

In an IAM platform, authentication supplies the identity for evaluation. RBAC, ABAC, ownership relationships, and sharing grants supply facts for the decision. Object-level access is where those inputs meet a real resource and a real action.

After this lesson, learners will be able to:

- Distinguish feature access from per-object permissions and per-property permissions.
- Identify BOLA/IDOR vulnerabilities in read, write, and bulk APIs.
- Design policies combining tenant, owner, tenant-wide permissions, and sharing grants.
- Place authorization checks in business flows, data queries, and state-transition updates.
- Build test cases for horizontal access, cross-tenant access, and permission revocation.

## 2. Four layers of questions to keep distinct

Suppose Alice sends a request:

~~~http
GET /api/orders/O-204
Authorization: Bearer <access-token>
~~~

| Control layer | Question | Example |
|---|---|---|
| Authentication | Who is calling? | Token is verified and mapped to Alice |
| Function-level authorization | May Alice use this feature? | Permitted to invoke order-lookup functionality |
| Object-level authorization | May Alice read `O-204` specifically? | Order belongs to active tenant and has a permitting relationship |
| Property-level authorization | Which fields may Alice read or edit? | May read status, not fraud-review notes |

An API can pass the first three layers yet still return excessive sensitive fields. Access to an object does not grant rights to all of its properties; OWASP describes this flaw category in API3:2023. [Source: OWASP — Broken Object Property Level Authorization](https://api-security.owasp.org/editions/2023/en/0xa3-broken-object-property-level-authorization/).

Conversely, returning only a few fields does not fix letting a user access someone else’s object. Order status, customer name, or total amount can still be protected data.

In OAuth, a scope like `orders:read` typically limits the kinds of actions a caller may request. Which specific orders that scope allows reading depends on the system’s contract. If the scope describes only functional capability, the resource server still must evaluate per-order rights. Signing in via SSO or completing MFA also does not create an ownership relationship with an order.

## 3. From object references to BOLA/IDOR

### 3.1. A seemingly valid API missing a critical check

The following code deliberately illustrates an implementation lacking object-level authorization:

~~~java
// UNSAFE: does not check permissions on the retrieved order.
public OrderView getOrder(String requestedId) {
    Order order = repository.findById(requestedId)
        .orElseThrow(NotFoundException::new);

    return toView(order);
}
~~~

If middleware checks only that the caller is authenticated, Bob can invoke this method with Alice’s order ID. Finding the order in the database does not mean Bob is authorized to read it.

OWASP classifies missing object-level API authorization as **Broken Object Level Authorization — BOLA**. Swapping a client-supplied reference to reach unauthorized objects is commonly called **Insecure Direct Object Reference — IDOR**. References can appear in path, query, headers, or body—not solely as numeric URL IDs. [Source: OWASP — API1:2023](https://api-security.owasp.org/editions/2023/en/0xa1-broken-object-level-authorization/).

Example in a test application controlled by the development team:

~~~http
GET /api/orders/O-101
GET /api/orders/O-204
~~~

Both requests are syntactically valid. However, if `O-101` belongs to Alice and `O-204` belongs to Bob, changing the order ID must trigger a fresh authorization evaluation.

### 3.2. Unpredictable IDs limit enumeration, not authorization needs

Switching sequential integers to UUIDs makes guessing IDs harder. Yet IDs can still appear in browser history, emails, logs, or forwarded links. Once a user knows an ID, the server still must check permissions. OWASP treats identifier complexity as defense in depth while recommending querying within datasets the subject is authorized to access. [Source: OWASP — IDOR Prevention](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html).

An identifier answers “which object?”. Policy answers “who may do what to that object?”. Designs must never implicitly collapse those two questions.

Encrypting or obfuscating a storage path or primary key also does not remove the need for authorization checks. If a system intentionally uses a link as a capability, the link’s rights must be designed explicitly: resource, action, lifetime, and usage constraints must be clear.

## 4. Building an end-to-end business policy

The following sections use a **hypothetical ordering system** with rules defined for this lesson. This is an illustrative design, not a mandatory policy for every business.

### 4.1. Data and subjects

Each order has:

~~~text
Order
    id
    tenantId
    ownerId
    state
    version
~~~

Each server-verified subject context has:

~~~text
SubjectContext
    subjectId
    activeTenantId
    activeMembership
    tenantPermissions
~~~

A read-sharing grant has:

~~~text
ReadGrant
    tenantId
    orderId
    subjectId
    expiresAt
    revoked
~~~

`ownerId` identifies the order owner under this example’s domain model. Never assume creator, payer, assignee, and owner are always the same person.

`tenantPermissions` holds permissions resolved for the active tenant. A management permission in tenant A does not apply to tenant B.

### 4.2. Read and cancel rules

To perform an action, first require:

1. A valid subject.
2. Active membership in the active tenant.
3. The order’s tenant matches the verified tenant in request context.

Then apply action-specific rules:

| Action | Additional condition to allow |
|---|---|
| `READ` | Is owner, or holds `READ_ALL_ORDERS` in tenant, or holds a valid active read grant for this exact order |
| `CANCEL` | Order is `DRAFT` and subject is owner or holds `CANCEL_ALL_ORDERS` in tenant |
| `SHARE` | Undefined in this example; default deny |
| `TRANSFER` | Undefined in this example; default deny |

Under this policy:

- A read-sharing grant does not permit canceling.
- `READ_ALL_ORDERS` does not permit canceling.
- `CANCEL_ALL_ORDERS` does not automatically permit reading all orders.
- Owners cannot cancel orders already `PAID`.
- Owners cannot automatically grant shares or transfer ownership.
- Once tenant membership is lost, ownership or legacy grants no longer suffice for continued access.

Businesses may pick different rules, such as letting owners share documents. What matters is defining and verifying every right explicitly instead of inferring it from words like “owner” or “admin”.

### 4.3. Formalizing rules to catch gaps

~~~text
base =
    valid_subject
    AND active_membership
    AND subject.activeTenantId = order.tenantId

can_read =
    base
    AND (
        order.ownerId = subject.id
        OR has_tenant_permission(READ_ALL_ORDERS)
        OR active_read_grant(subject, order, now)
    )

can_cancel =
    base
    AND order.state = DRAFT
    AND (
        order.ownerId = subject.id
        OR has_tenant_permission(CANCEL_ALL_ORDERS)
    )
~~~

Parentheses around `OR` branches are security-critical. The expression:

~~~text
same_tenant AND is_owner OR has_read_grant
~~~

could allow a grant to bypass the tenant condition under standard operator precedence. This example’s rule keeps all allow branches inside the `base` boundary.

## 5. Where must authorization facts come from?

A correct policy still produces wrong outcomes when inputs are caller-supplied.

| Data | Appropriate source in example | Insufficient as proof |
|---|---|---|
| `subjectId` | Server-verified authentication context | `userId` in JSON |
| Active tenant | Selected tenant matched against subject membership | Reading `X-Tenant-Id` raw |
| `ownerId`, `state` | Server-managed order record | Corresponding fields in update body |
| Tenant permissions | Permission store resolved for the exact tenant | Client-sent `isAdmin=true` flag |
| Sharing grant | Permission store checked for object, subject, tenant, and validity | Client claiming the order “was shared” |
| Evaluation time | Server clock and time rules | `currentTime` in request |

Clients can select a tenant or pass an order ID; those are request parameters, not proof that authority exists.

A validly signed token protects only the authenticity and integrity of its claims under the corresponding verification flow. If membership was just revoked yet the app relies solely on claims from an older token, access can persist for as long as the app accepts stale data. Define a freshness policy for authorization facts rather than relying solely on token non-expiration.

If a system trusts multiple identity providers, normalize subject identifiers to avoid cross-issuer collisions. Comparing only a display username or an issuer-less `sub` can misidentify people.

## 6. Placing enforcement in the business flow

A controllable structure places policy in the service/use-case layer and routes all business entry points through it. Controllers handle protocol; policies decide permissions; repositories scope data and enforce query constraints.

~~~mermaid
flowchart TD
    A[Receive request and object ID] --> B[Verify subject and tenant]
    B --> C[Load metadata within tenant scope]
    C --> D[Evaluate permission by action and object]
    D -->|DENY| E[Deny response per API contract]
    D -->|ALLOW| F[Read data or write with consistent conditions]
    F --> G[Select returned fields and record audit]
    G --> H[Return result]
~~~

For read APIs, load minimal metadata and check authorization before loading sensitive payloads. Never transmit data to the client upfront expecting the UI to hide it.

For write APIs, keep decisions consistent with the state actually mutated; checking permissions and leaving an arbitrary gap before writing is unsafe.

OWASP recommends least privilege, default deny, per-request authorization checks, and placing checks at proper enforcement points. These principles motivate controllable enforcement flows rather than merely hiding UI buttons. [Source: OWASP — Authorization Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authorization_Cheat_Sheet.html).

An API gateway can verify tokens or scopes, yet usually lacks order ownership, state, and grant data. When authorization decisions happen in the service, the service must enforce them across HTTP, internal calls, and other paths sharing the same semantics.

## 7. Java example: expressing policy explicitly

The Java snippet below illustrates decision logic for the order policy. Records are built by server code from verified data; naming a type “Context” does not make its inputs trustworthy on its own.

The example uses Java 17 syntax with no framework dependencies. It excludes token verification, repositories, transaction handling, and HTTP error mapping.

~~~java
import java.time.Instant;
import java.util.Objects;
import java.util.Set;

final class OrderAccess {
    enum Action {
        READ, CANCEL, SHARE, TRANSFER
    }

    enum Permission {
        READ_ALL_ORDERS, CANCEL_ALL_ORDERS
    }

    enum State {
        DRAFT, PAID, CANCELLED
    }

    record SubjectContext(
        String subjectId,
        String activeTenantId,
        boolean activeMembership,
        Set<Permission> tenantPermissions
    ) {
        SubjectContext {
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(activeTenantId);
            tenantPermissions = Set.copyOf(tenantPermissions);
        }
    }

    record Order(
        String id,
        String tenantId,
        String ownerId,
        State state,
        long version
    ) {
        Order {
            Objects.requireNonNull(id);
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(ownerId);
            Objects.requireNonNull(state);
        }
    }

    record ReadGrant(
        String tenantId,
        String orderId,
        String subjectId,
        Instant expiresAt,
        boolean revoked
    ) {
        ReadGrant {
            Objects.requireNonNull(tenantId);
            Objects.requireNonNull(orderId);
            Objects.requireNonNull(subjectId);
            Objects.requireNonNull(expiresAt);
        }

        boolean matches(
            SubjectContext subject,
            Order order,
            Instant now
        ) {
            return !revoked
                && now.isBefore(expiresAt)
                && tenantId.equals(order.tenantId())
                && orderId.equals(order.id())
                && subjectId.equals(subject.subjectId());
        }
    }

    record Decision(boolean allowed, String reason) {
        static Decision allow(String reason) {
            return new Decision(true, reason);
        }

        static Decision deny(String reason) {
            return new Decision(false, reason);
        }
    }

    static Decision decide(
        SubjectContext subject,
        Action action,
        Order order,
        ReadGrant readGrant,
        Instant now
    ) {
        if (subject == null || action == null
                || order == null || now == null) {
            return Decision.deny("MISSING_INPUT");
        }

        if (!subject.activeMembership()) {
            return Decision.deny("INACTIVE_MEMBERSHIP");
        }

        if (!subject.activeTenantId().equals(order.tenantId())) {
            return Decision.deny("TENANT_MISMATCH");
        }

        boolean owner =
            subject.subjectId().equals(order.ownerId());

        return switch (action) {
            case READ -> {
                boolean readAll = subject.tenantPermissions()
                    .contains(Permission.READ_ALL_ORDERS);

                boolean shared = readGrant != null
                    && readGrant.matches(subject, order, now);

                yield owner || readAll || shared
                    ? Decision.allow("READ_PERMITTED")
                    : Decision.deny("NO_READ_RELATION");
            }

            case CANCEL -> {
                boolean cancelAll = subject.tenantPermissions()
                    .contains(Permission.CANCEL_ALL_ORDERS);

                yield order.state() == State.DRAFT
                        && (owner || cancelAll)
                    ? Decision.allow("CANCEL_PERMITTED")
                    : Decision.deny("CANCEL_NOT_PERMITTED");
            }

            default -> Decision.deny("ACTION_NOT_CONFIGURED");
        };
    }
}
~~~

Notable design choices:

- Membership and tenant checks run before any action branch.
- Grants match recipient, order, tenant, and lifetime simultaneously.
- At exact `expiresAt`, the grant is no longer accepted because the check uses `isBefore`.
- Read grants do not appear in the `CANCEL` branch.
- `SHARE` and `TRANSFER` are named in the model yet have no permit rules.
- `reason` is for internal handling; do not expose it verbatim to callers unnecessarily.

The `Decision` type distinguishes business denials from infrastructure failures. If the permission store fails, callers need defined error behavior; never catch exceptions and turn them into `ALLOW`.

This example evaluates point-in-time input snapshots. If ownership or membership can change concurrently, the service must add consistency controls at execution time. A pure policy function neither locks data nor invalidates caches.

## 8. Querying within permitted scope

### 8.1. Simple case: owner-only reads

When policy genuinely permits only owners to read orders within their tenant, queries can bind all three properties:

~~~sql
SELECT id, state, created_at
FROM orders
WHERE tenant_id = :verified_tenant_id
  AND id = :requested_order_id
  AND owner_id = :verified_subject_id;
~~~

`requested_order_id` is client-supplied. Both `verified_*` values are produced server-side after authentication and membership checks.

This query illustrates strictly the **owner-only branch**. It does not represent policies including tenant-wide read or sharing grants. If the business supports those branches, add corresponding predicates rather than accidentally breaking valid features while fixing an authorization bug.

### 8.2. Read query for this article’s policy

Suppose the system stores memberships in `tenant_memberships` and read grants in `order_read_grants`; the read policy can be written in parameterized SQL:

~~~sql
SELECT o.id, o.state, o.created_at
FROM orders o
WHERE o.tenant_id = :verified_tenant_id
  AND o.id = :requested_order_id
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships m
      WHERE m.tenant_id = o.tenant_id
        AND m.subject_id = :verified_subject_id
        AND m.status = 'ACTIVE'
  )
  AND (
      o.owner_id = :verified_subject_id
      OR :server_can_read_all = TRUE
      OR EXISTS (
          SELECT 1
          FROM order_read_grants g
          WHERE g.tenant_id = o.tenant_id
            AND g.order_id = o.id
            AND g.subject_id = :verified_subject_id
            AND g.revoked = FALSE
            AND g.expires_at > :authorization_time
      )
  );
~~~

This is a logical template; boolean bind syntax and timestamp types must match your driver and database.

`server_can_read_all` must be resolved server-side for the exact tenant. Never bind it directly from query parameters or body. `authorization_time` must also come from the server.

Using `EXISTS` for grants avoids duplicating an order row when multiple matching grants exist. Additional data constraints such as unique keys, foreign keys, and indexes must fit the real schema.

When policy exists in both Java and SQL, the two representations can drift. Test both against identical scenarios or generate predicates from one source of truth. “Centralized policy” works only when every execution path enforces identical semantics.

### 8.3. Loading the object then checking can also be valid

Not every policy reduces cleanly to simple SQL. A service can:

~~~text
1. Obtain verified subject and tenant.
2. Load order metadata within that tenant.
3. Load necessary grant data.
4. Invoke policy for the exact action.
5. If DENY, halt before returning content or triggering side effects.
6. If ALLOW, execute the use case under chosen consistency controls.
7. Build DTO per field permissions and return result.
~~~

The critical invariant is that data is neither disclosed nor mutated before authorization succeeds. Beware `toString()`, debug logs, events, or file fetches exposing contents immediately after loading the object.

## 9. Multi-object constraints and parent–child relationships

Permission on a parent object does not prove every client-supplied child ID belongs to that parent.

Consider the endpoint:

~~~http
GET /api/projects/P-10/documents/D-88
~~~

If the server verifies only that the user can read `P-10` and then fetches `D-88` by global ID, a document from another project can leak into the response.

Verify:

~~~text
subject is allowed to read P-10
AND D-88 actually belongs to P-10
AND tenants of both objects match
AND D-88's policy allows the requested action
~~~

The final condition depends on your permission-inheritance model. If all documents inherit project rights, apply that rule accurately. If documents can carry stricter overrides, check those overrides too.

Similarly, creating a new object still involves existing objects that need protection:

~~~http
POST /api/projects/P-10/documents
Content-Type: application/json

{
  "folderId": "F-27",
  "title": "Report"
}
~~~

Lacking a document ID does not remove the need for object-level authorization. Check create permission under `P-10`, permission to use `F-27`, and the folder-to-project relationship. Server policy should set defaults for fields like tenant and owner.

Moving a document between two folders may require permission to remove from the source and insert into the destination. Checking only the source folder misses the affected target resource.

## 10. Distinguish object permissions from property modification

Suppose Alice may update the shipping address on her own order. That does not allow requests to overwrite the owner arbitrarily:

~~~json
{
  "shippingAddress": "New address",
  "ownerId": "another-user",
  "tenantId": "another-tenant",
  "state": "PAID"
}
~~~

If a framework binds all JSON fields onto the entity and calls `save`, object access turns into unauthorized edits of authorization-governing fields or business state.

A tighter design uses a DTO tailored to the use case:

~~~java
record UpdateShippingAddressRequest(String shippingAddress) {}
~~~

After verifying `UPDATE_SHIPPING_ADDRESS` per real policy, the service updates only allowed fields. Transferring owner, switching tenant, and marking paid are separate use cases with dedicated permissions and preconditions.

On responses, likewise select DTOs/projections per requirements. Never serialize entire entities holding internal fields solely because the caller may read the order.

In the earlier Java example, no `UPDATE_SHIPPING_ADDRESS` rule existed yet. This section’s action name illustrates extending use cases; add corresponding policy before production deployment.

## 11. Listings, search, counts, and batch operations

### 11.1. Permission filters must participate in list queries

A secure detail API paired with a listing API returning the entire tenant still leaks data.

Under the example policy, Alice’s order list must include exactly the orders Alice can read: owned orders, orders with active grants, and orders covered by `READ_ALL_ORDERS` if held.

Logically:

~~~text
visible_orders = filter(all_orders, can_read(subject, order))

result = paginate(sort(visible_orders))
total  = count(visible_orders)
~~~

If the app paginates all rows first and strips unauthorized items afterward, users see empty pages, wrong totals, or hints about out-of-scope data. For search, facets, and aggregations, counts must obey authorized visibility too.

If complex policies force post-filtering, design pagination algorithms and metadata accordingly rather than assuming `LIMIT` over the global dataset stays accurate.

### 11.2. Never apply one item’s permission to a whole batch

Consider a request:

~~~json
{
  "orderIds": ["O-101", "O-204", "O-309"]
}
~~~

The server must validate the ID set, load each target object, and check the action per item. Never check the first item and update all of them.

Two contracts can be chosen:

| Batch contract | Behavior |
|---|---|
| All-or-nothing | One unauthorized item fails the entire batch with no persisted changes |
| Per-item outcome | Executes only valid items and returns results per defined public contract |

For all-or-nothing, never write orders one-by-one and fail midway when hitting a denied order. Use a transaction or equivalent mechanism to guarantee atomicity.

For per-item outcomes, messages like “order exists but belongs to someone else” leak existence. APIs may return one generic public error for not-found or unauthorized objects while recording accurate internal reasons in audits.

Also specify handling for duplicate IDs, non-existent IDs, batch size limits, and retries so authorization aligns with actually affected objects.

## 12. State changes between check time and execution time

### 12.1. The TOCTOU gap

Consider this sequence:

~~~text
T1: Alice owns O-101, order is DRAFT.
T2: Service checks CANCEL -> ALLOW.
T3: Another transaction transitions order to PAID.
T4: Service writes state = CANCELLED without rechecking conditions.
~~~

The `T2` decision matched the stale snapshot, yet `T4` violates policy. This is a **time of check to time of use — TOCTOU** gap.

Similar races arise when ownership changes, grants are revoked, or memberships are disabled.

### 12.2. Bind preconditions to write operations

For the owner-cancels-draft branch specifically, a conditional update can enforce:

~~~sql
UPDATE orders
SET state = 'CANCELLED',
    version = version + 1
WHERE tenant_id = :verified_tenant_id
  AND id = :requested_order_id
  AND owner_id = :verified_subject_id
  AND state = 'DRAFT'
  AND version = :expected_version
  AND EXISTS (
      SELECT 1
      FROM tenant_memberships m
      WHERE m.tenant_id = orders.tenant_id
        AND m.subject_id = :verified_subject_id
        AND m.status = 'ACTIVE'
  );
~~~

This pattern intentionally covers only the owner branch of `CANCEL`. Supporting `CANCEL_ALL_ORDERS` requires folding that branch into enforcement and sourcing that permission reliably.

The service must inspect affected row counts. Zero rows updated is not success; the order may have left scope, bumped version, or changed state.

`version` catches only mutations participating in the same versioning scheme. Updating `ownerId` without incrementing `version` defeats version protection.

### 12.3. Transactions alone do not solve all concurrent revocations

An `EXISTS` membership check still obeys database snapshot and concurrency rules. It does not guarantee a concurrent membership revocation in another transaction always beats an in-flight operation.

Define business semantics explicitly, such as:

- Can a request permitted prior to revocation still complete?
- Or must every uncommitted operation abort if revocation commits first?
- What instant defines when a permission change takes effect?

Stronger guarantees require coordinating locks or permission-version checks, transaction ordering, and retries suited to the database. Adding `@Transactional` alone without evaluating isolation levels and revocation flows does not eliminate race conditions.

For external side effects such as payment commands, bind authorization to controlled command creation. Database rollbacks cannot undo requests already dispatched to external systems.

## 13. Caching and access lifecycle

Data caches and decision caches serve different goals.

Applications can cache order contents keyed sufficiently by tenant and order, yet every access still requires subject authorization. An object cached by Alice’s read must never automatically become readable by Bob.

For decision caches, keying solely by `orderId` is incomplete. Depending on model, include subject, tenant, action, policy version, authorization-data version, and relevant context.

Examples of events to account for:

| Event | Where stale decisions fail |
|---|---|
| Sharing grant revoked | Cached `READ = ALLOW` persists |
| Owner changed | Former owner keeps reading or canceling |
| Member removed from tenant | Stale membership remains accepted |
| Order moves from `DRAFT` to `PAID` | Cached cancel permission still allows |
| Policy updated | Outcomes cached under older policy stay active |

In this article’s example, grants carry an expiration timestamp. Cached permits from a grant must not outlive expiration. However, capping TTL to `expiresAt` handles only scheduled expiration, not early revocation.

Set clear targets for revocation latency and mechanisms to meet them. Sensitive operations may require reading fresh authorization state at execution time rather than accepting stale cache entries.

No cache prevents users from keeping copies already downloaded while authorized. Revocation governs future accesses and operations within system control.

## 14. Background jobs, workload identity, and file downloads

### 14.1. Background tasks do not implicitly inherit requester rights

Suppose Alice was permitted to export a report when creating a job. By the time the worker executes, Alice lost membership. If business policy requires active rights at export time, checking only at job creation is insufficient.

For jobs running on a user’s behalf, record minimal request metadata such as:

~~~text
requestedBy
tenantId
requestedAction
resourceSelection
requestedAt
~~~

These fields must be server-written, protected from tampering, and verified per design at execution time.

Workers carry workload identities to connect to datastores. That identity proves which worker runs; it does not prove Alice may read every record the worker can reach.

Two job categories can be designed distinctly:

- User-delegated jobs: enforce the requester’s permissions per published timing and rules.
- System jobs: enforce dedicated policies for workload, tenant, and delegated job scope.

Never convert the first into the second merely because the service account holds broad database privileges.

Exported files are resources needing protection too. Download APIs must check permissions on the job or file; guessing `jobId` must never let one user download another’s report.

### 14.2. Signed download links need an explicit contract

When issuing a signed URL for a file, the issuing endpoint must check permissions on that exact file. After issuance, URL usability depends on the file-serving mechanism.

In many designs, anyone holding an unexpired URL can download within its constraints. Therefore, specify lifetime, HTTP methods, target resource, and actual revocation support. Never claim a URL automatically invalidates immediately when an application grant is revoked.

If policy requires live checks on every download, route downloads through an enforcement point or another verification mechanism meeting that requirement.

Also check thumbnails, previews, and attachments. Guarding metadata APIs while leaving underlying blobs public defeats object-level access.

## 15. Error responses and auditing

### 15.1. Choose public responses deliberately

For APIs requiring authentication:

- Missing or invalid credentials typically follow authentication handling, such as `401`.
- Authenticated callers lacking authorization may receive `403`.
- When hiding existence of unauthorized resources, servers may return `404` per API contract.

RFC 9110 allows `404` to conceal the existence of forbidden resources. It does not mandate `404` for every authorization failure. [Source: RFC 9110, Sections 15.5.4–15.5.5](https://www.rfc-editor.org/rfc/rfc9110.html#name-403-forbidden).

When concealing existence, examine response bodies, headers, metadata, and related endpoints. Returning `404` with “order belongs to Bob” in the body still leaks information.

Sensitive responses and denials also need proper HTTP cache headers. Shared caches must never serve Alice’s response to Bob merely because they requested the same URL.

### 15.2. Internal audits preserve full decision context

An audit event may include:

~~~text
actorSubjectId
callingWorkloadId
tenantId
resourceType
resourceId
action
decision
internalReason
policyVersion
requestId
occurredAt
~~~

`actorSubjectId` and `callingWorkloadId` distinguish the human requester from the service executing on their behalf.

You do not need to log entire orders, tokens, or file contents to prove checks occurred. Resource IDs and identifiers in audit logs also require access control, retention bounds, and purpose restrictions.

Repeated denials for an account across varying IDs can help operations detect enumeration attempts. This is supplementary observability; it never replaces blocking unauthorized requests at the enforcement point.

## 16. Test matrix for the example policy

Prepare test fixtures in an authorized test environment:

~~~text
Tenant A:
    Alice: active member, no tenant-wide permissions
    Bob: active member, no tenant-wide permissions
    Reader: active member, holds READ_ALL_ORDERS
    Operator: active member, holds CANCEL_ALL_ORDERS

Tenant B:
    Carol: active member

O-101: tenant A, owner Alice, DRAFT
O-102: tenant A, owner Alice, PAID
O-204: tenant A, owner Bob, DRAFT
O-309: tenant B, owner Carol, DRAFT
~~~

Under the defined policy:

| Subject and conditions | Object | Action | Expectation |
|---|---|---|---|
| Alice | `O-101` | `READ` | Allow |
| Alice | `O-101` | `CANCEL` | Allow |
| Alice | `O-102` | `CANCEL` | Deny due to state |
| Alice, unshared | `O-204` | `READ` | Deny |
| Alice, active read grant | `O-204` | `READ` | Allow |
| Alice, read grant only | `O-204` | `CANCEL` | Deny |
| Alice, just-expired grant | `O-204` | `READ` | Deny |
| Alice, revoked grant | `O-204` | `READ` | Deny |
| Reader in tenant A | `O-204` | `READ` | Allow |
| Reader in tenant A | `O-204` | `CANCEL` | Deny |
| Operator in tenant A, no read grant | `O-204` | `READ` | Deny |
| Operator in tenant A | `O-204` | `CANCEL` | Allow |
| Reader in tenant A | `O-309` | `READ` | Deny due to tenant |
| Alice, inactive membership | `O-101` | `READ` | Deny |
| Alice | `O-101` | `SHARE` | Deny (unconfigured action) |

Beyond unit-testing policy functions, write integration tests proving real endpoints and data flows enforce them:

1. Swapping order IDs in path, query, or body must re-run authorization.
2. Sending another `ownerId` or tenant in the body must not alter object permissions.
3. Listing APIs and total counts must exclude out-of-scope data.
4. Batch requests mixing authorized and unauthorized orders must follow the chosen contract.
5. Linking a valid parent to a child from another parent must be blocked.
6. Downloading another subject’s export file must be denied.
7. Grants expiring right at the boundary timestamp must yield defined outcomes.
8. Concurrent owner, state, or membership changes must obey chosen consistency guarantees.
9. Caches warmed by user A must never grant extra access to user B.
10. No side effects may succeed when an action is denied.

Negative tests must inspect persisted state and side effects, not only HTTP status codes. An endpoint returning an error after already updating the order still fails requirements.

This matrix is design material for learners to apply. It does not report execution results from a real application.

## 17. Common misconceptions

| Misconception | More accurate framing |
|---|---|
| A valid token lets you view orders | Tokens identify subjects; per-order rights must still be evaluated |
| `orders:read` grants reading every order | Object scope depends on the system’s authorization contract |
| UUIDs prevent IDOR | Policy is still required once a caller learns an ID |
| Same tenant is enough | Ownership, sharing, and action constraints still apply within a tenant |
| Owners hold every right | Owner privileges are business rules that must be defined |
| Reading implies editing or sharing | Every action needs matching conditions |
| Controller checks let background jobs skip checks | Each execution path needs policies fitting its identity and task |
| Stripping sensitive fields from JSON is enough | Accessed objects and writable fields must also be constrained |
| Transactions eliminate all races | Consistency mechanisms must cover the right data and permission changes |
| Returning `404` guarantees security | Payloads, metadata, caches, and alternate endpoints must still enforce permissions |

## 18. Practice exercise

A document management system has owners, shared groups, and tenant administrators. Documents can be in `DRAFT` or `LOCKED` state.

Define policies for four actions: `READ`, `EDIT`, `SHARE`, and `MOVE`. For each action, determine:

- Which facts come from verified identity?
- Which attributes and relationships come from server data sources?
- Which actions are affected by the `LOCKED` state?
- Do administrator privileges cross tenant boundaries?
- When moving a document, how must permissions on source and destination folders be checked?
- If a sharing grant is revoked while an export job is queued, how must the system handle it?

A strong answer contains more than role names. It defines subject, action, object, tenant boundaries, active relationships, and check timing—and translates those conditions into verifiable allow and deny test cases.
