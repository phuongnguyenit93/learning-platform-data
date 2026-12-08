# Tenant to tenant boundary

## 1. A valid request can still hit the wrong organization

In the **Trust Boundaries** chapter of the **Business Logic Security** (`SECURITY_APPLICATION_SECURITY_BUSINESS_LOGIC_SECURITY`) module, the boundary between tenants defines which organization's data, permissions, and business effects may be involved in a request.

A **tenant** is a business scope managed separately by the system, such as a company, store, or customer organization. A user can belong to multiple tenants; a tenant can have multiple users and services performing work.

Suppose a user belonging to tenant A calls:

```text
POST /orders/order-of-tenant-B/approve
```

The request may carry a valid token, well-formed JSON, and the user holds the approver role in tenant A. If the application loads the order solely by `orderId` and checks a generic role, that user could approve tenant B's order.

No SQL syntax exploit or stolen tenant B account is needed. The flaw lies in a valid permission in scope A being exercised in scope B.

The objective to protect is:

> Every operation must use identity, permissions, data, and resources belonging to the exact permitted tenant; all linkages between objects must preserve that scope, except for separately defined cross-tenant sharing or administration flows.

This boundary applies to **reads**, **writes**, **calculations**, **returned results**, and **external effects**.

## 2. Tenant boundary is a business guarantee

### 2.1. Do not equate tenant with user account

One person may hold:

```text
In tenant A:
    role = APPROVER
    scope = branch X

In tenant B:
    role = VIEWER
    scope = department Y
```

Being allowed to select tenant B does not carry tenant A's approver permission along with it.

Distinguish between:

| Component | Meaning |
| --- | --- |
| Principal | Authenticated identity |
| Membership | Membership relationship with a tenant |
| Active tenant | Tenant within whose scope the request or command is operating |
| Permission in tenant | Action permitted within that scope |
| Object-level permission | Ability to perform an action on a specific resource |
| Owning tenant of resource | True business scope of the data |

A token or login session can prove identity. Tenant selection rights and resource permissions still must be checked per the authorization contract.

### 2.2. Shared infrastructure does not mean shared permissions

Multiple tenants may share applications, databases, caches, queues, or object stores. Logical data isolation must be maintained across all relevant access paths.

Conversely, using a separate database per tenant does not solve the entire problem. A router picking the wrong database, a reused connection with stale context, or a job sending results to the wrong recipient can still cross the boundary.

Physical layout affects enforcement mechanisms, but does not replace permission models and resource mapping.

### 2.3. What scopes need protection?

| Asset category | Boundary violation example |
| --- | --- |
| Read data | Displaying orders, balances, or profiles of another tenant |
| Business state | Approving, cancelling, or confirming out-of-scope orders |
| Permissions and membership | Assigning roles or inviting users into another tenant |
| Pricing and policies | Applying price lists or limits of another tenant |
| File resources | Downloading attachments, reports, or invoices of another tenant |
| Inferred data | Total revenue, order counts, search suggestions containing cross-tenant data |
| External effects | Sending emails, webhooks, refunds, or reservations under the wrong tenant config |
| Evidence | Attaching tenant A's approval or payment outcome to tenant B's object |

Even when the response returns no sensitive data, an out-of-scope effect is still a violation.

## 3. Stating tenant invariants

Let `T` be the active tenant authorized for a command.

### 3.1. Identity and permission invariant

```text
Command accepted
⇒ principal is permitted to operate in T
   ∧ permission is evaluated in T
   ∧ principal is permitted to perform action on the specific resource
```

Membership is a necessary condition in many models, yet insufficient for every action.

### 3.2. Root object invariant

```text
resource.tenantId = T
```

Check against the object from an authoritative source. A `tenantId` in the body cannot verify that the object belongs to that tenant.

### 3.3. Linked objects invariant

For a flow that disallows cross-tenant linking:

```text
order.tenantId
= orderLine.tenantId
= approval.tenantId
= paymentIntent.tenantId
= T
```

Checking only the order's tenant and then fetching payments or files by an unscoped ID can still leave another door open.

Not all data in a system belongs to a tenant. A shared public catalog might be global data. Clearly classify global data versus tenant data, avoiding arbitrarily skipping scope under the excuse of "shared data."

### 3.4. Result and effect invariant

```text
Returned results, caches, exported files,
messages, notifications, and webhooks
must be bound to the exact T and permitted recipients.
```

A correct query can be undermined at the last step if results are cached or sent under a key omitting tenant.

### 3.5. Shared-flow invariant

If the business genuinely allows two tenants to exchange data, an explicit sharing or delegation relationship is required:

```text
sourceTenant
targetTenant
shared resource or dataset
permitted actions
conditions and expiration
authoritative source
```

"Able to use each other's IDs" is not a sharing model. Exceptions require their own conditions and must not strip normal endpoints of their boundaries.

## 4. From which source is tenant determined?

### 4.1. Distinguish scope preference from permitted evidence

Tenant may appear in a URL, subdomain, header, or UI selection. Those values may only be a **scope selection request**.

An illustrative flow:

```text
1. Authenticate principal.
2. Read the tenant the request wants to select.
3. Verify principal is allowed to operate in that tenant.
4. Construct trusted tenant context.
5. Load object and check action permission in this context.
```

Do not skip step 3 just because the header is named `X-Tenant-Id`, or because the UI only shows a list of valid tenants.

### 4.2. Token claims also need the right semantics

If tenant is a claim inside an accepted token, the system still needs to know what that claim asserts:

- Is the token bound to a single tenant?
- Does the claim represent the active tenant or merely a membership list?
- Which receiving service is the token intended for?
- Under what policy are changed or revoked permissions reflected?

A token valid for another service or a claim not designed to grant authority must not be interpreted as full rights across a tenant.

### 4.3. If multiple tenant sources exist, check consistency

For example:

```text
URL selects tenant A.
Token or context only allows tenant A.
Body sends tenantId = B.
```

The server must not arbitrarily use the URL for authorization while using the body for writing data.

It can omit tenant from the body of some commands, or require it to match context if the contract requires the field. In all cases, there must be one authoritative source and one conflict-handling rule.

Do not fall back to a default tenant when scope is missing in a tenant-requiring operation. A convenient default can turn a context error into an operation on the wrong organization.

### 4.4. A gateway does not make external headers automatically trustworthy

If an intermediary generates internal headers, ingress paths and internal authentication must prevent clients from spoofing those headers or bypassing directly to the backend.

The receiving service still needs to authenticate the context source and interpret scope correctly. Simply naming a header "internal" does not create a trust boundary.

## 5. In-tenant authorization must go with object-level authorization

The following example is insufficient:

```text
actor has role APPROVER
→ loadOrder(orderId)
→ approve()
```

A clearer flow:

```text
context = authenticateAndAuthorizeTenantSelection(request)

order = repository.load(context.tenantId, orderId)

policy.require(
    actor = context.principal,
    tenant = context.tenantId,
    action = APPROVE_ORDER,
    resource = order
)

order.approve(expectedContentRevision)
saveWithinConsistencyBoundary(order)
```

Conditions may also include branch, creator, limits, state, and content revision.

When creating new records, the record's tenant must come from the verified context or from an authoritative special workflow. Callers must not specify another tenant to "have" the backend write on someone else's behalf.

For batch operations, determine whether all IDs lie within scope. Policy may reject the whole batch or process permitted items, provided results do not disclose information about unauthorized objects.

For updates and deletes, the tenant condition must be in the mutating statement or equivalent guard, not solely in an unprotected prior read.

## 6. Data models must preserve linkage scope

### 6.1. Tenant-keyed identifiers express full identity

Suppose order IDs are unique only within each tenant. The same `order-100` can exist in A and B.

Then the full identity is:

```text
(tenantId, orderId)
```

Even when using globally unique IDs, they still do not replace authorization. An unpredictable ID reduces random guessing, yet users can learn IDs via logs, links, documents, or other authorized flows.

### 6.2. Use composite foreign keys to protect same-tenant relationships

The example below uses three tables all holding tenant-owned data:

```sql
CREATE TABLE tenant_product (
    tenant_id   VARCHAR(64) NOT NULL,
    product_id  VARCHAR(64) NOT NULL,
    name        VARCHAR(255) NOT NULL,
    PRIMARY KEY (tenant_id, product_id)
);

CREATE TABLE purchase_order (
    tenant_id         VARCHAR(64) NOT NULL,
    order_id          VARCHAR(64) NOT NULL,
    status            VARCHAR(32) NOT NULL,
    content_revision  BIGINT NOT NULL,
    row_version       BIGINT NOT NULL,
    PRIMARY KEY (tenant_id, order_id)
);

CREATE TABLE order_line (
    tenant_id   VARCHAR(64) NOT NULL,
    line_id     VARCHAR(64) NOT NULL,
    order_id    VARCHAR(64) NOT NULL,
    product_id  VARCHAR(64) NOT NULL,
    quantity    INTEGER NOT NULL CHECK (quantity > 0),

    PRIMARY KEY (tenant_id, line_id),

    FOREIGN KEY (tenant_id, order_id)
        REFERENCES purchase_order (tenant_id, order_id),

    FOREIGN KEY (tenant_id, product_id)
        REFERENCES tenant_product (tenant_id, product_id)
);
```

Composite foreign keys prevent a line belonging to tenant A from referencing an order or product that exists only in tenant B.

However, constraints do not determine which tenant the caller is allowed to act on. If the application assigns the wrong tenant to the entire record, the data can satisfy foreign keys while the request is still unauthorized. Application-layer authorization remains necessary.

### 6.3. JOINs must preserve tenant across every relation

An error-prone query:

```sql
SELECT o.order_id, l.line_id, l.quantity
FROM purchase_order o
JOIN order_line l
  ON l.order_id = o.order_id
WHERE o.tenant_id = :tenant_id
  AND o.order_id = :order_id;
```

If both A and B have `order-100`, the JOIN condition does not distinguish line items of the two tenants. Records may completely satisfy each tenant's constraints, yet the query still mixes them.

Scope must be maintained across relationships:

```sql
SELECT o.order_id, l.line_id, l.quantity, p.name
FROM purchase_order o
JOIN order_line l
  ON l.tenant_id = o.tenant_id
 AND l.order_id = o.order_id
JOIN tenant_product p
  ON p.tenant_id = l.tenant_id
 AND p.product_id = l.product_id
WHERE o.tenant_id = :tenant_id
  AND o.order_id = :order_id;
```

This principle applies to JOINs, subqueries, existence checks, aggregate queries, and update conditions.

### 6.4. Writes also require scope

Part of a confirmation command might be:

```sql
UPDATE purchase_order
SET status = 'CONFIRMED',
    row_version = row_version + 1
WHERE tenant_id = :tenant_id
  AND order_id = :order_id
  AND row_version = :expected_row_version
  AND status = 'APPROVED';
```

The application must check affected row count and add necessary business conditions, such as approving the exact contentRevision. The SQL sample illustrates only scope, source state, and version.

Do not omit tenant from updates merely because an earlier query read the right order. Mechanisms must preserve the link from authorization to the data actually modified.

### 6.5. Database-level defenses

Depending on the DBMS and deployment, options include:

- Schema- or database-level permissions.
- Row-level policies, commonly called row-level security.
- Restricted runtime roles.
- Tenant-scoped constraints and foreign keys.

These complement the application, yet must be tested under the exact runtime role the application uses. A policy-bypassing role or broad administrative account can make testing with a restricted role unrepresentative.

The tenant context used by the database must also come from an authorized source. A policy reading a session variable does not stop the application from setting that session variable to an arbitrary tenant.

## 7. Java repository design forcing callers to carry scope

A repository API like `findOrder(orderId)` is easily reused where tenant is forgotten. Full identity can be expressed with a dedicated type.

```java
import java.sql.Connection;
import java.sql.PreparedStatement;
import java.sql.ResultSet;
import java.sql.SQLException;
import java.util.Objects;
import java.util.Optional;

record ScopedOrderKey(String tenantId, String orderId) {
    ScopedOrderKey {
        Objects.requireNonNull(tenantId);
        Objects.requireNonNull(orderId);
        if (tenantId.isBlank() || orderId.isBlank()) {
            throw new IllegalArgumentException("MISSING_ORDER_SCOPE");
        }
    }
}

record OrderSnapshot(
        String tenantId,
        String orderId,
        String status,
        long contentRevision,
        long rowVersion) {}

final class OrderQueries {
    static Optional<OrderSnapshot> find(
            Connection connection,
            ScopedOrderKey key) throws SQLException {
        String sql = """
                SELECT tenant_id, order_id, status,
                       content_revision, row_version
                FROM purchase_order
                WHERE tenant_id = ?
                  AND order_id = ?
                """;

        try (PreparedStatement statement =
                     connection.prepareStatement(sql)) {
            statement.setString(1, key.tenantId());
            statement.setString(2, key.orderId());

            try (ResultSet result = statement.executeQuery()) {
                if (!result.next()) {
                    return Optional.empty();
                }
                return Optional.of(new OrderSnapshot(
                        result.getString("tenant_id"),
                        result.getString("order_id"),
                        result.getString("status"),
                        result.getLong("content_revision"),
                        result.getLong("row_version")));
            }
        }
    }
}
```

Usage at the application layer:

```text
trustedContext = check identity and tenant selection permission
key = ScopedOrderKey(trustedContext.tenantId, request.orderId)
order = OrderQueries.find(connection, key)
evaluate action permission on order
execute command within appropriate transaction
```

Limitations to understand accurately:

- `ScopedOrderKey` forces passing tenant, yet does not prove that tenant is permitted. The application layer must construct it from trusted context.
- Prepared statements prevent parameter data from being interpreted as SQL syntax; they do not replace authorization.
- This query only reads a snapshot. It does not provide locking, TOCTOU protection, or state-transition protection.
- A properly scoped repository cannot fix unscoped caches, messages, or exported files in later layers.

Consistency checks can be added in the domain or service as defense-in-depth, without using them to drop tenant conditions from queries.

## 8. Tenant context must not leak across requests, threads, or connections

### 8.1. Avoid mutable global tenant variables

A shared variable like `currentTenant` can be overwritten by request B while request A is running.

In multi-tab UI sessions, switching tenants in one tab must not silently alter the scope of an in-flight request in another tab.

Each command needs an explicit, immutable scope context for its execution lifetime, checked for permissions. Switching tenants is a newly authenticated selection, not mutating a variable read by all work.

### 8.2. Thread-locals do not automatically propagate cleanly to async tasks

If using thread-bound context:

- Set and clear along the request lifecycle, including on exceptions.
- Do not assume a thread pool runs only one tenant.
- Do not assume new threads or callbacks automatically receive the right context.
- Do not treat leftover values as a default tenant.

Passing an explicit immutable context to the work that needs it usually makes scope provenance visible. If a framework provides context propagation, still test it under actual async execution.

### 8.3. Connection pools have lifecycles distinct from requests

If database permissions or policies depend on session variables, a reused connection may carry stale tenant context.

Ensure setting, using, and clearing context aligns with the designed transaction or scope. Mechanisms scoped locally to a transaction, if supported by the DBMS, help bound lifetime; still verify rollback and connection-pool return paths.

Every access path via ORM, direct JDBC, migrations, or jobs must be examined. A tenant-filter configuration on one query style does not automatically apply to all other SQL statements.

## 9. Caches, search, and aggregated data are also access doors

### 9.1. Cache keys must express exact scope

Error-prone keys:

```text
order:{orderId}
price:{productId}
permissions:{principalId}
```

Those keys can mix data or permissions across tenants if IDs or permissions are tenant-scoped.

A design might start with:

```text
tenant:{tenantId}:order:{orderId}
tenant:{tenantId}:product:{productId}:pricing:{pricingVersion}
tenant:{tenantId}:principal:{principalId}:permissions:{permissionVersion}
```

Tenant is often a necessary condition, not necessarily sufficient. If responses also depend on viewer, field permissions, currency, or policy, the cache must reflect the relevant dimensions or continue checking permissions before returning data.

Do not stuff secrets or tokens into keys merely to make them "distinct enough."

### 9.2. Cache hits still require right permissions

Cached data does not become public. A user holding tenant membership who is not authorized to view a specific order must still be denied.

Negative caches also need scope. A "not found" result in A must not mask a valid object in B sharing the same ID.

Invalidation must target the exact tenant and object. Deleting or updating the wrong key can cause correctness bugs while exposing stale data.

### 9.3. Search and analytics must not filter only the detail screen

A detail API may be well protected while these paths still leak:

```text
search suggestions
result counts
facets or category buckets
total revenue
recent lists
ID-existence check endpoints
```

Tenant and permission filters must be applied when constructing observable datasets, not only after computing a system-wide total.

For search indexes or projections, documents must retain tenant and necessary permission data per design. Verify querying, updating, and removing from the index.

A result omitting customer names while revealing the exact revenue of another tenant is still cross-boundary data leakage.

## 10. Preserving scope across services and queues

### 10.1. Do not lose tenant after the first API

A flow may traverse multiple components:

```mermaid
flowchart LR
    C[Client selects tenant] --> A[API authenticates and checks scope]
    A --> S[Application service]
    S --> D[Database]
    S --> O[Outbox]
    O --> Q[Queue]
    Q --> W[Worker checks context]
    W --> P[Effect in exact tenant]
    S --> K[Scoped cache]
```

Each step must preserve the relationship between command, tenant, and resource. Do not rely on the assumption that "once inside the internal network, every message is valid."

### 10.2. Messages need context and an authoritative source

Depending on the flow, a message may carry:

```text
commandId or eventId
producer
tenantId
resourceId
resourceRevision
action or event type
initiating actor and authority reference if needed
correlationId
versioned business payload
```

The presence of `tenantId` does not prove the emitting source is authorized to create commands for that tenant.

The receiving service must verify the producer, message type, permitted emit scope, and resource mapping. An integration belonging to tenant A must not arbitrarily pick tenant B simply by altering the payload.

If using internal signatures or tokens, verify the source, recipient, and permission meaning of the evidence per the chosen protocol. Source authentication at transport does not replace command business authorization.

### 10.3. Distinguish service identity from business actor

A worker may hold technical privileges to access multiple tenants to do its job. That does not turn every message into authority to use the worker's full capabilities.

For example, a report-exporting service can read multiple tenants. If it accepts `tenantId = B` from a request originating in A without checking authority, it becomes a **confused deputy**: a broad-privilege component used to act beyond the initiator's authority.

Each execution must be bounded by the command's verified scope. Original actor, tenant, and decision evidence must be kept separate from the worker's identity.

### 10.4. Establish fresh context per message

Do not use leftover tenant from a previous message. Messages missing or conflicting in scope must be handled as errors, not fallen back to a default tenant.

If a worker processes a list of tenants for a valid administrative task, each item needs its own scope and outcome. An error in a prior tenant must not leak context to the next tenant.

For long-queued commands, follow policy on checking permissions at intake time versus execution time. An `authorized` boolean inside a message does not explain which permissions, for whom, or until when they remain valid.

### 10.5. Deduplication and idempotency are also scoped

Example idempotency scope:

```text
(tenantId, actorId, operation, idempotencyKey)
```

The command fingerprint must include the resource and material content. The same key string in two tenants must not cause tenant B to receive tenant A's stored response.

Event identifiers also need a clear uniqueness contract. If `eventId` is unique only per tenant or producer, the deduplication key must include the corresponding scope. If `eventId` is globally unique, still match tenant and object before applying.

Do not allow an authenticated event from A to update an object in B merely because `resourceId` collides or the handler loads objects without tenant.

## 11. Files, reports, and notifications must reach the right recipient

### 11.1. Prefixed object storage does not automatically provide authorization

A path such as:

```text
tenants/A/orders/100/invoice.pdf
```

helps organize data, yet is insufficient to prevent a user from requesting B's path.

Before serving a file or issuing download access, the server must check:

```text
which tenant owns the file
which business resource it is attached to
whether the caller is allowed to view that resource or file
what the download scope and expiration are
```

Do not take an arbitrary object key and generate a download URL using broad service credentials.

If using signed access URLs, treat them as a scoped, time-limited capability; whoever holds the URL can use it under that mechanism's conditions. Initial URL issuance must go through authorization checks, and its lifecycle must align with access policy.

### 11.2. Asynchronous reports have at least three check points

An export flow typically consists of:

```text
Create request
→ worker reads data
→ generate file
→ user downloads file
```

Protect:

1. **On request creation:** actor is allowed to export the chosen data type and scope.
2. **On execution:** worker uses the exact tenant and authority policy for the pending command.
3. **On download:** recipient is allowed to fetch the exact file per current policy or defined grant mechanism.

The export job must persist its immutable scope. Do not take a new tenant currently selected by the user in the UI to process an old job.

The output file must be linked to the job, tenant, and appropriate access permissions. A download endpoint needing only `exportId` without checking scope can undermine the entire preceding properly scoped query flow.

### 11.3. Emails and webhooks are tenant-scoped effects

Recipients or target endpoints must be pulled from authoritative configuration and data within the corresponding tenant.

Wrong example:

```text
Read exact invoice of tenant A.
Fetch email config using unscoped customerId.
Send invoice to tenant B's recipient.
```

Similarly, picking the wrong credential, webhook endpoint, or payment account of another tenant can cause data leaks or erroneous financial effects.

Verify the mapping of integration configurations to tenant, not only the tenant of the business object.

### 11.4. Logs and lookup tools are also data output channels

Recording tenant in logs helps investigation, yet log-viewing or audit tools need corresponding read access restrictions. Having a tenant field does not mean an access-filtering mechanism is in place.

Do not let error responses, task notifications, or log paths accidentally return resource details of another tenant. Diagnostic data may be necessary for authorized operators, yet not every user is allowed to see it.

## 12. Cross-tenant exceptions must have dedicated contracts

### 12.1. Intentional business sharing

A supplier-and-customer model may need to share orders, invoices, or progress. In that case, define:

| Component | Example questions |
| --- | --- |
| Owner | Which tenant owns the source record? |
| Shared party | Which tenant or partner is allowed to view? |
| Permitted data | Entire order or only a subset of fields? |
| Actions | View only, respond, confirm, or modify? |
| Validity | When does it start, expire, or get revoked? |
| Evidence | Who or which workflow created the sharing relationship? |
| Copies | How are exported data or caches handled upon revocation? |

A dedicated view or exchange object with permitted fields can be used. Viewing progress should not become direct access to all of the other party's source tables.

Being "a partner" is not blanket permission. A handoff flow also needs an allow policy on the source side and acceptance on the target side per the business model.

### 12.2. Platform administration and support

Administering tenant A does not grant rights over B. A platform staff member may be granted multi-tenant support scope, yet this must be a separate controlled capability.

A support session can bind:

```text
staff principal
targetTenant
resourceScope
allowedActions
reason or case
expiration
granting source
```

Do not use `isAdmin = true` to drop tenant conditions across all repositories.

Even when an actor is permitted to operate across multiple tenants, each command must specify which tenant it is acting on. Audits must retain the original identity and target tenant; do not impersonate a tenant user in a way that erases traces of support actions.

### 12.3. System-wide tasks

A reconciliation or admin job may need to scan multiple tenants. There should be an explicitly identified API or execution path for that job, with appropriate permissions and outputs.

Do not expose an `ignoreTenantFilter=true` parameter to arbitrary callers merely for repository reuse convenience.

System-wide aggregated results are also data with their own access scope. They should not be returned through a regular tenant endpoint.

### 12.4. Moving data between tenants

Moving an order or record from A to B should not be treated as updating a single `tenant_id` column.

Consider related associations:

```text
owners and permissions
line items, payments, and approval evidence
files
pending messages and jobs
caches and search indexes
history and reconciliation data
integration configurations
```

If the business does not support ownership transfer, preserve that invariant instead of allowing a generic admin action. If supported, a workflow with explicit states, preconditions, and migrated data is required.

## 13. Testing tenant boundaries with symmetric data

### 13.1. Datasets should intentionally have colliding IDs per scope

Prepare two tenants A and B, each with:

```text
orderId = order-100
productId = product-10
customerId = customer-20
```

Keep concrete contents distinct so mixing is immediately recognizable. This uncovers queries or caches missing tenant that datasets with globally unique IDs might not reveal.

Add one user:

```text
Has approve permission in A.
Has only view permission in B.
```

And another user belonging only to B. That tests both membership and permission leakage between two memberships.

### 13.2. Scenario matrix

| Scenario | Outcome to prove |
| --- | --- |
| Actor A sends orderId belonging only to B | Neither reads nor modifies out-of-scope object |
| URL selects A while body sends B | Does not use two different tenant sources for authz and data write |
| Header selects B when actor lacks permission to select B | Does not create trusted context from header |
| Actor is approver in A, viewer in B | Cannot approve B using A's role |
| Same order ID in A and B | Returns exact object and does not join cross-tenant line items |
| Attach B's payment, file, or approval to A's order | Relationship rejected at the appropriate layer |
| Batch mixes in-scope and out-of-scope IDs | Behavior matches contract, neither exposes nor edits unauthorized objects |
| List filtered by tenant while count or facet is unfiltered | Aggregated results contain no data from B |
| Cache populated by A then B requests same ID | Does not receive A's response or permissions |
| Negative cache from A then B queries | Does not hide B's valid object |
| Two requests for different tenants run concurrently | Do not share mutable context |
| Request A fails then connection or thread is reused for B | No leftover context or policy from A |
| Message missing tenant or tenant conflicts with resource | Does not use default or previous message's context |
| Producer permitted only for A sends payload selecting B | Service does not use broad privileges to act on its behalf |
| Two tenants use same local-scoped idempotencyKey or eventId | Does not mix results or wrongly skip valid effects |
| Export created in A then user switches UI to B | Job and file retain A's permitted scope |
| Out-of-scope user guesses exportId or object key | Not granted content or download access |
| Notification configs share colliding IDs across tenants | Emails, webhooks, and credentials go to exact tenant |
| Expired support session or wrong target tenant | Cannot bypass permissions via admin flag |
| Sharing relationship revoked | Read paths and copies handle per validity policy |
| Repair or reconciliation job runs across multiple tenants | Does not mix objects, aggregates, or effects across items |

### 13.3. Verify post-commit and at final outputs

Do not check only the endpoint response. For a write command, re-read data of both A and B, along with outbox, audit, and related effects.

For exports or notifications, check actual files and actual recipients in the test environment. A correct query does not prove the final output was delivered properly.

Concurrency and connection-reuse cases must run on realistic mechanisms or a representative integration environment. Mock repositories cannot catch a leftover database session variable.

For unauthorized attempts, responses should follow policy to avoid revealing whether a resource exists. Do not return details of tenant B's state merely to explain why actor A was rejected.

### 13.4. Use scope-mutation testing

A useful technique is keeping a valid command and mutating one component at a time:

```text
keep tenant A, change resourceId to B
keep resourceId A, change childId to B
keep actor, change active tenant
keep key, change tenant
keep tenant, change role scope
keep message, change producer or resource mapping
```

After each mutation, verify not only rejection, but also that no effect occurred on the unauthorized tenant.

For legitimately shared data or valid sharing, create dedicated tests proving the exception policy works properly, avoiding fixing bugs by blocking interactions the business truly needs.

## 14. Tenant boundary profile for a business flow

For each flow such as order confirmation, refund, or report export, document:

| Component | Question to answer |
| --- | --- |
| Entry point | Where is tenant proposed and which source is authoritative? |
| Identity | Who initiates and who executes? |
| Tenant selection right | Which membership or delegation permits choosing the scope? |
| Action permission | What permissions does the actor have on objects within that scope? |
| Data | Which tables, relationships, files, and projections belong to the tenant? |
| Constraints | Which keys, foreign keys, data policies, and guards enforce scope? |
| Propagation | How does context travel across services, queues, and workers? |
| Copies | Which keys, filters, and invalidations do caches and indexes use? |
| Effects | According to which tenant are credentials, recipients, and external endpoints chosen? |
| Exceptions | How are sharing, support, or system-wide jobs authorized? |
| Lifecycle | How are permission revocation, scope changes, and pending data handled? |
| Evidence | Which tests and audits demonstrate two tenants cannot be mixed? |

The tenant boundary is preserved when every step maintains the exact same meaning of scope. A `tenant_id` condition at the start of a request holds value only when permissions, data relationships, copies, and final effects continue to respect that scope.
