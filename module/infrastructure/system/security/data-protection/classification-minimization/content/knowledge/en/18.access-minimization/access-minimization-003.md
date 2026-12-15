# Row-Level Access — Restricting Access Down to Individual Data Rows

## 1. What Is Row-Level Access?

**Row-level access** (row/record-level access control) is a mechanism that restricts a subject to **reading or modifying only rows within their authorized scope**, rather than viewing all records in a table or dataset by default.

Within the **Access Minimization** chapter of the data classification and minimization module, row-level access aims to reduce **the number of records each person, service, and recipient can access**. It complements sensitivity labeling, masking, processing purpose limitation, retention, and data copy controls.

For example, a multi-tenant commerce application stores orders for tenant A and tenant B in the same `orders` table. Agent A1 belonging to tenant A may view orders assigned to them, and must not view orders of tenant B **even if they know the exact `order_id`**. Someone within the same tenant A is also not inherently allowed to view all of a colleague's orders if the task requires assignment-based access.

~~~text
Tenant A:
  ORD-A-001 -> Agent A1 is assigned -> allow
  ORD-A-002 -> Agent A2 is assigned -> A1 deny

Tenant B:
  ORD-B-001 -> Agent B1 is assigned -> A1 deny

Platform admin:
  Not permitted by default to view all customer contents.
~~~

**Row-level access is a general security requirement; PostgreSQL Row-Level Security (RLS) is just one implementation approach.** The mechanism may also be enforced in services, APIs, views, data warehouses, or search indexes. Systems must evaluate and verify data paths exiting the database as well.

### Learning Objectives

After this lesson, learners can:

1. Distinguish access by row, table, column, actor, purpose, and recipient.
2. Build policies based on tenant, owner, assignee, team, status, and data labels.
3. Prevent **IDOR/BOLA**, cross-tenant access, and out-of-scope bulk exports.
4. Write and explain PostgreSQL RLS examples using `USING`, `WITH CHECK`, and non-bypass roles.
5. Recognize security limits of custom DB session contexts, connection pooling, views, and administrative roles.
6. Combine row-level access with field minimization, masking, purpose limitation, data lineage, and retention.
7. Test CRUD, lists, search, exports, backups, and derived data using real principals/roles.
8. Design accountable auditing and exception mechanisms.

## 2. Positioning Row-Level Access in Data Control Systems

| Layer | Question | Example | Limitation |
|---|---|---|---|
| **Authentication** | Who is calling? | Logged-in user | Does not prove which orders they may view |
| **API/action authorization** | What action is allowed? | `orders.read` permission | Does not define row scope |
| **Table/dataset permission** | Which dataset may be queried? | `SELECT` on view | May contain multiple tenants |
| **Row-level access** | Which rows may be viewed/edited? | Valid tenant and assignment | Does not mask sensitive fields |
| **Field/column access** | Which attributes may be seen? | Agent only sees `status` | Does not verify record ownership |
| **Purpose/recipient constraints** | For what purpose and to whom may it be used/shared? | `order_support` | Must be checked separately from tenant permissions |
| **Lifecycle** | How is data retained and deleted? | Purpose-based retention | Does not replace access-time authorization |
| **Monitoring/audit** | Who requested and what happened? | `denied` event | Alerting does not replace blocking at source |

For example, an API returning only three status columns yet returning orders from another tenant has **correct field minimization, wrong row authorization**. Conversely, returning the right order to an authorized person along with unneeded addresses, phone numbers, and tokens has **correct row scope, wrong field minimization**.

### 2.1. Relationship with Classification

Classification labels help determine sensitivity, but **do not grant permission to view all records bearing the same label**:

- **Public:** content approved for public release; metadata about accessors and activity history may still need protection.
- **Internal:** not all employees may view every row by default.
- **Confidential:** usually requires restrictions by task, tenant, partner, and transformed output.
- **Restricted:** may require additional access conditions, masking, approval, and auditing.

This is an **organizational policy reference scale**, not a fixed legal standard. Infrastructure administrators do not automatically gain permission to read personal data solely by holding an admin role, whereas a delivery courier may be authorized to read the address for the **exact order currently being delivered**.

## 3. Access Decision Model: Subject, Resource, Action, and Context

A record access decision can use the following attributes:

| Group | Illustrative attributes | Question |
|---|---|---|
| Subject | `user_id`, `tenant_id`, role, team, service identity | Who is requesting? |
| Data row (`resource`) | `row_id`, `tenant_id`, `owner_id`, label, status | Which record is being accessed? |
| Action | `read`, `insert`, `update`, `delete`, `export` | What is permitted? |
| Relationship | Owner, assignee, membership, contract | Does the actor have a valid relationship with the row? |
| Purpose | `order_support`, `order_delivery`, `financial_reporting` | Is the task approved? |
| Context | Time, ticket state, session, environment | Is the permission still valid? |
| Recipient | API client, carrier, data mart, SaaS | Where will the result be sent? |

A mental rule:

~~~text
allow(actor, action, record, context)
  = authenticated(actor)
    AND allowed_to_perform(actor, action)
    AND record_within_scope(actor, record)
    AND purpose_is_permitted(actor, record, context)
    AND other_required_controls_hold(record, context)
~~~

Critical point: **never take client-supplied `tenant_id`, `user_id`, role, or purpose as trusted authorization sources**. Those values must be authenticated and cross-checked against memberships, assignments, and policies from a trusted backend.

### 3.1. How Should Missing Information Be Handled?

If required tenant, identity, assignment, or policy cannot be determined, sensitive actions should **deny or route to a review workflow**, rather than defaulting to "allow because metadata is missing." Distinguish `missing`, `expired`, `unknown`, and `confirmed` to avoid over-inferring from unclear data.

## 4. Common Record-Scoping Patterns

### 4.1. Tenant Isolation

Data from multiple organizations may share a table; an actor may only access records belonging to their verified tenant:

~~~text
actor.active_tenant_id == record.tenant_id
~~~

This is typically a **baseline boundary**, not the complete policy of a multi-tenant SaaS.

### 4.2. Ownership

The record owner is permitted to operate on it in certain workflows:

~~~text
record.owner_id == actor.user_id
~~~

`created_by` does not necessarily equal the current owner. A ticket may be reassigned to another employee; permission checks must bind to the **currently active relationship**, not merely the original creator.

### 4.3. Assignment and Team

~~~text
record.tenant_id == actor.active_tenant_id
AND (
  record.assignee_id == actor.user_id
  OR record.team_id IN actor.authorized_team_ids
)
~~~

`authorized_team_ids` must come from a trusted membership source, updated when staff transfer teams or leave the organization.

### 4.4. Attribute-Based Access Control (ABAC)

Labels and other attributes can be evaluated:

~~~text
actor_is_assigned
AND classification_is_allowed_for_task
AND action_matches_purpose
AND record_is_in_approved_state
~~~

A `Restricted` level does not mean everyone permitted to view Restricted data may view **every Restricted row**. The label is only one condition in the decision.

### 4.5. Temporary Incident/Case Access

~~~text
record.case_id IN actor.approved_case_ids
AND grant.is_active_at(now)
AND request.purpose == incident_investigation
~~~

Investigation permissions must have scope, duration, approver, and audit; they should not turn into unbounded full-table read privileges.

### 4.6. Partner Integration Access

A delivery service may only view shipments assigned to that carrier, not transaction histories of every customer:

~~~text
record.shipment_provider_id == authenticated_provider.id
AND record.status IN allowed_delivery_states
AND request.purpose == order_delivery
~~~

Send only fields needed to deliver the specific order, without purchase history, negotiated discounts, or unrelated customer info.

## 5. Threat Model: Ways Row-Level Access Restrictions Are Bypassed

| Risk | Example | Control |
|---|---|---|
| **IDOR/BOLA** | Changing `/orders/A` to `/orders/B` to read others' data | Record authorization, not just authentication |
| **Cross-tenant JOIN** | Joining by ID without checking tenant on the relation | Scope all sources and verify join keys |
| **Unfiltered list endpoint** | Single view is scoped, but `GET /orders` returns all | Shared query/row policy across all read paths |
| **Unbounded bulk export** | BI exports `SELECT *` to CSV | Row scope, field allowlist, recipient review |
| **DB role bypass** | Runtime uses superuser or `BYPASSRLS` | Separate runtime/migration/admin, test with real role |
| **Context spoofing** | Client asserts another business's tenant | Tenant derived from verified identity |
| **Context bleed across pool** | DB session retains tenant from prior request | Transaction-scoped context, test connection pool |
| **Privileged view/function** | View runs under owner context broader than caller | Review view/definer privileges and behavior |
| **Shared cache key** | Cached response from tenant A served to tenant B | Scoped keys and permission checks on read |
| **Out-of-scope search index** | Vector search returns chunks from another tenant | Pre-retrieval filtering and result testing |
| **Replica/QA backup** | Snapshot contains Restricted data with broad QA access | Inventory copies and restrict permissions |
| **Statistical inference** | Counting groups with a single individual | Disclosure review and query limits |

### 5.1. Random UUIDs Do Not Replace Authorization

Even if `order_id` is hard to guess, IDs can appear in emails, logs, screenshots, or shared links. Someone who knows an ID **still has no right to view the record** unless policy is satisfied. Unpredictability only reduces discovery probability; it does not establish valid authorization.

### 5.2. Check All Secondary Paths

A GET endpoint may be secure while CSV exports, search APIs, webhooks, direct SQL, ETL jobs, or dashboards lack scope. Testing must cover **every way data is read, transformed, downloaded, and transmitted**, not just the order detail screen.

## 6. Multi-Layered Architecture for Row-Level Access

~~~mermaid
flowchart TD
    A["Authenticated user/service"] --> B["API authentication<br/>trusted principal"]
    B --> C["Application policy<br/>action, purpose, assignment"]
    C --> D{"Authorized?"}
    D -->|"No"| X["Deny + audit metadata"]
    D -->|"Yes"| E["Database RLS / row predicates<br/>per trusted scope"]
    E --> F["Field projection + masking"]
    F --> G["Recipient + output policy"]
    G --> H["API / approved export"]
    C -. "trusted membership" .-> P["Identity + assignment store"]
    E -. "decision metadata" .-> J["Audit without raw PII"]
    G -. "export metadata" .-> J
~~~

Each layer has a responsibility:

1. **API** authenticates, understands the task, and determines business purpose.
2. **Authorization/policy layer** checks actor–row–action.
3. **Database/RLS** protects queries via policy-bound roles/tables.
4. **Projection/masking** removes unnecessary data fields.
5. **Outbound policy** verifies recipient, purpose, and output file.
6. **Audit** logs references and outcomes without creating unnecessary copies of PII.

Do not expect the database alone to understand every workflow, nor expect the frontend to filter data properly after the DB returns it.

## 7. PostgreSQL Row-Level Security — An Implementation Example

PostgreSQL supports **Row-Level Security (RLS)** for `SELECT`, `INSERT`, `UPDATE`, and `DELETE` operations. The examples below are for **learning the mechanism** and must be adapted to the actual DB version, privileges, and application.

### 7.1. Table and Non-Bypass Role

~~~sql
CREATE TABLE orders (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    customer_id UUID NOT NULL,
    created_by UUID NOT NULL,
    status TEXT NOT NULL,
    order_total NUMERIC(14, 2) NOT NULL,
    placed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- app_runtime is strictly an application privilege role,
-- not a login role, table owner, or superuser.
CREATE ROLE app_runtime NOLOGIN;

GRANT SELECT, INSERT, UPDATE, DELETE
ON orders TO app_runtime;

ALTER TABLE orders ENABLE ROW LEVEL SECURITY;
ALTER TABLE orders FORCE ROW LEVEL SECURITY;
~~~

In PostgreSQL:

- When RLS is enabled with no matching policy for a role/action, the standard behavior is **no rows accessible** per RLS's default-deny mechanism.
- **Superusers** and roles with the `BYPASSRLS` attribute can bypass RLS policies.
- **Table owners** normally bypass RLS unless `FORCE ROW LEVEL SECURITY` is enabled; `FORCE` does not disable bypass capabilities of superusers or `BYPASSRLS` roles.
- `GRANT` governs table-level operation privileges; RLS restricts **which rows** may undergo those operations.
- Runtime APIs should not use owner/migration accounts or accounts with bypass privileges.

### 7.2. Basic Tenant Policy

Suppose the backend has authenticated the actor and verified permission to operate within the tenant. The backend sets `app.tenant_id` for the controlled transaction. Sample comparison:

~~~sql
tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
~~~

When the setting does not exist, `current_setting(..., true)` returns `NULL`; standard equality comparison does not yield `TRUE`. If the supplied value is not a valid UUID, the query may error: the backend must validate formatting and never accept arbitrary input.

~~~sql
CREATE POLICY orders_select_by_tenant
ON orders FOR SELECT TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_insert_by_tenant
ON orders FOR INSERT TO app_runtime
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_update_by_tenant
ON orders FOR UPDATE TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
)
WITH CHECK (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);

CREATE POLICY orders_delete_by_tenant
ON orders FOR DELETE TO app_runtime
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

### 7.3. How Do `USING` and `WITH CHECK` Differ?

| Operation | Expression | Meaning |
|---|---|---|
| `SELECT` | `USING` | Which rows are visible when reading |
| `DELETE` | `USING` | Which rows can be deleted |
| `UPDATE` | `USING` | Which **existing** rows may be modified |
| `UPDATE` | `WITH CHECK` | **Post-update** row must be valid |
| `INSERT` | `WITH CHECK` | **New** row must be valid |

If only the existing row is checked without checking the post-update state, a user could try modifying `tenant_id` to move the row into another tenant. `WITH CHECK` prevents that scenario in the illustrated policy. Beyond RLS, restrict which columns are updatable via API/DB permissions.

In PostgreSQL, `UPDATE`/`DELETE` may also be affected by `SELECT` privileges or policies in related access patterns. When testing, distinguish between no visible rows, insufficient operation privileges, and `WITH CHECK` violations.

### 7.4. Transaction-Scoped Context and Trust Boundary

~~~sql
BEGIN;

-- $1 is a tenant UUID verified and authorized by the backend,
-- not an untrusted user-supplied value.
SELECT set_config('app.tenant_id', $1, true);

SELECT id, status, placed_at
FROM orders
WHERE id = $2;

COMMIT;
~~~

The `true` argument makes the setting exist at **transaction scope**. However:

- Context must be set from **trusted identity and membership** prior to querying.
- Every query in the request must use the transaction/connection with the proper context set.
- Connection pools, ORMs, and transaction pools must not bleed context across requests.
- Verify behavior of background jobs and other DB access paths.
- Untrusted clients must never execute raw SQL directly under this role.

**Crucial:** `app.tenant_id` is just a custom setting; PostgreSQL **does not independently authenticate that it represents the user's tenant**. Any actor with SQL privileges under this role can set the GUC themselves. This is only an appropriate guardrail when the backend holds exclusive SQL connections and sets context properly. If untrusted direct SQL access exists, use stricter DB authentication/authorization models rather than caller-asserted GUCs.

### 7.5. Tenant-Level RLS Is Not Enough for Assignments

The policy above only isolates **tenants**; it does not restrict employee A1 to reading only assigned orders within tenant A. Business rules must add:

~~~text
same_tenant
AND (
  actor_is_customer_owner
  OR active_support_assignment
  OR approved_team_scope
)
AND purpose_allows_action
~~~

This can be enforced in the service/authorization layer or by extending DB policies with controlled assignment relations. When referencing other tables inside RLS, check **referenced table privileges, performance, recursion, and assignment state**. Never treat an `is_agent=true` flag passed from the frontend as evidence.

### 7.6. Risks When Adding Multiple RLS Policies

In PostgreSQL, matching permissive policies combine with **OR**, while restrictive policies follow a different mechanism. For example:

~~~text
Policy A: tenant_id == trusted_tenant
Policy B: status == 'SHIPPED'

If B is also a general permissive policy, OR
may allow reading SHIPPED orders of other tenants.
~~~

Never add `USING (true)` or a "temporary view-all" policy to resolve permission errors. Inspect all effective policies, role configurations, and test across multiple tenants before deploying.

## 8. Limitations of Database RLS

RLS is a strong guardrail for policy-governed query paths, yet **does not automatically protect**:

- Exported CSV/JSON files.
- Data marts, replicas, or indexes accessed with different privileges.
- Caches served from the application layer.
- Data sent to AI/OCR providers or partners.
- Queries executed as superuser, `BYPASSRLS`, or views/functions with different privilege contexts.
- Sensitive fields inside an authorized row.
- Small-group statistics or queries causing inference.
- Valid row-scoped data used for an unauthorized purpose.

### 8.1. Views and `SECURITY DEFINER` Require Separate Review

Views and functions can alter privilege context. In PostgreSQL, inspect view ownership, underlying table policies, the `security_invoker` property when supported by version, and `SECURITY DEFINER` functions. A function with elevated definer privileges can read differently than the caller; manage execution privileges, parameters, and `search_path`.

Do not assume **every view automatically applies RLS per calling user**. Test actual query paths with the application role.

### 8.2. RLS Does Not Mask Data Fields

An agent authorized to view the right order can still receive `delivery_address` and `phone` if the query selects all columns. Projections/views/column privileges and masking **before the API response** are required, not just UI hiding.

### 8.3. Inference and Side Channels

Statistical queries, tiny group counts, differing results after a filter condition, or certain constraint error messages can leak unintended information. RLS is not a complete solution for every **inference risk**. Disclosure reviews and checks on aggregated outputs are needed.

## 9. API Design: Query by Scope Before Returning Data

An anti-pattern:

~~~text
order = repository.findById(request.orderId)
if order.tenantId != trustedTenant:
    return DENY
return order
~~~

This checks authorization before returning, yet still **loads out-of-scope rows into the application**, where ORMs, debug logs, caches, or traces can touch them. Push scope predicates into trusted queries whenever possible while keeping business checks in the service.

### 9.1. Reading the Right Tenant

~~~sql
SELECT id, status, placed_at
FROM orders
WHERE id = :requested_order_id
  AND tenant_id = :trusted_tenant_id;
~~~

`trusted_tenant_id` comes from an authenticated/authorized context, not an arbitrary query string. When DB RLS exists, this predicate serves as an **additional layer**, not a replacement for DB policies.

### 9.2. Reading by Active Assignment

Suppose there is `support_assignments(tenant_id, order_id, agent_id, assignment_status)`:

~~~sql
SELECT o.id, o.status, o.placed_at
FROM orders AS o
WHERE o.id = :requested_order_id
  AND o.tenant_id = :trusted_tenant_id
  AND EXISTS (
      SELECT 1
      FROM support_assignments AS a
      WHERE a.order_id = o.id
        AND a.tenant_id = o.tenant_id
        AND a.agent_id = :trusted_actor_id
        AND a.assignment_status = 'ACTIVE'
  );
~~~

This is just one way to represent the relation; role, purpose, ticket state, and export eligibility must still be checked. The backend never takes `trusted_actor_id` from the request body to grant access.

### 9.3. Listing, Filtering, and Pagination

~~~sql
SELECT id, status, placed_at
FROM orders
WHERE tenant_id = :trusted_tenant_id
  AND status = :requested_status
ORDER BY placed_at DESC, id
LIMIT :page_size
OFFSET :page_offset;
~~~

If the application requires assignments, list queries must include the corresponding condition as well. **Never** load everything and filter in Java after pagination: it processes excess data, produces wrong counts/pages, and increases leakage risk. Cap `page_size` so users authorized for some rows cannot unnecessarily scrape in bulk.

## 10. Controlling CRUD and Sensitive Operations

| Action | What must be protected | Common mistake |
|---|---|---|
| SELECT | Authorized rows + required fields | Missing tenant/assignment |
| INSERT | New row belongs to valid tenant and relationship | Client chooses another tenant |
| UPDATE | Old row authorized, new state remains valid | Changing tenant/owner to hijack access |
| DELETE | Authorized row and permitted by retention workflow | Allowing deleting all due to support role |
| EXPORT | Row scope, field scope, purpose, recipient | Export uses unchecked separate query |
| SHARE | Approved recipient and onward transfer | Sharing link to full dataset instead of subset |

### 10.1. Changing Owner, Tenant, and Labels

Someone permitted to update `status` is not inherently allowed to modify `tenant_id`, `created_by`, `owner_id`, or `classification`. Provide dedicated endpoints, field allowlists, before/after state checks, authorized roles, and auditing. Authorization-impacting changes may require a separate reviewer.

### 10.2. DELETE Does Not Bypass Retention

Holding DELETE permissions does not mean data may be deleted immediately in every circumstance. Evaluate valid retention obligations, legal holds where present, copies/backups, deletion requests, and lifecycle disposition evidence. Neither arbitrarily delete mandatory records nor keep data indefinitely simply because downstream deletion is hard.

**Central rule of the foundations:** Row-level restrictions must be enforced together with field-level and purpose controls; once data leaves the source DB, each destination requires independent control.

## 11. Combining Row Scope with Field Minimization, Labels, and Purpose

Being allowed to read a record **does not mean every field in that record is necessary**. Three separate decisions are needed:

1. **Row scope:** Does the actor have permission for this record?
2. **Field scope:** Which fields does the task need; which must be omitted or masked?
3. **Purpose and recipient:** Who may use/receive the output, and for which purpose?

### 11.1. Example Policy for a Delivery Service

~~~yaml
contract_id: active-shipment-lookup
source: commerce.orders
recipient: approved_shipping_provider
purpose: order_delivery
row_scope:
  provider_assignment: required
  tenant_isolation: required
  shipment_status_in: [READY_FOR_DISPATCH, IN_TRANSIT]
allowed_output_fields:
  - shipment_ref
  - delivery_contact
  - delivery_address
  - delivery_instructions_if_needed
prohibited_fields:
  - full_order_history
  - payment_reference
  - negotiated_discount
  - unrelated_customer_profile
classification:
  effective_output: restricted
controls:
  row_scope_before_projection: required
  recipient_authorization: required
  raw_payload_logging: prohibited
  onward_transfer_review: required
lifecycle:
  retention_ref: policies/delivery-provider
  deletion_or_restriction_review: after_delivery_purpose
~~~

This is an **illustrative data contract**, not a ready-made policy engine. `provider_assignment` must be verified from a trusted database or authorization system, not merely by comparing a string sent in the request.

If an order has been reassigned to another provider, old permissions may need to be revoked. Likewise, a provider authorized to view the address of a specific shipment **must not reuse that data for marketing or retain it forever** after the delivery purpose ends.

### 11.2. Masking Before Data Transmission

A customer support agent may view order status while needing only the trailing digits of a contact number, e.g., `***0321`. Masking must occur in the appropriate service/API or data source **before plaintext reaches the client**, never just via CSS in the UI.

### 11.3. Derived Data Also Requires Separate Classification

An aggregated revenue table without names/emails may be less sensitive than source tables, yet must still be evaluated for inference risk when a group contains a single customer, JOIN potential with other datasets, and the report's purpose/recipients. **RLS on the source does not automatically determine the label or permissions of derived outputs.**

## 12. Row-Level Access at Data Copy and Transfer Points

A system may isolate tenants very well in the primary DB yet still leak data when moving it to other stores.

| Location/Flow | Common vulnerability | Control measure |
|---|---|---|
| **BI/warehouse** | Data mart copies entire multi-tenant table without row filters | Source aggregation/projection, permissions on target dataset |
| **Search index** | Search results return chunks from other tenants | Trusted pre-retrieval filters, document/chunk permissions |
| **Vector/RAG** | Retrieval lacks tenant scope; LLM receives unauthorized context | Pre-retrieval authorization and output checks |
| **Cache** | Cache key uses only `order_id` | Tenant/actor scoping and appropriate revalidation |
| **Queue/DLQ** | Events copy full customer profiles and persist long-term | Minimal payloads, consumer scope, retention |
| **API export** | CSV endpoint uses query bypassing UI policy | Same row authorization, field allowlist, and recipient review |
| **SaaS/partner** | Recipient retains copies outside assignment | Data map, contracts, onward transfer and lifecycle controls |
| **Application log/APM** | Raw responses or IDs/PII logged during debugging | Minimal metadata logging, no plaintext logging |
| **QA/development** | Production clones contain all tenants | Synthetic data, scoped and time-bound exceptions |
| **Backup/restore** | Old policies/assignments reappear upon recovery | Restore gate, re-apply ACLs/labels and deletion records |

### 12.1. Export Is a Separate Permission Type

An employee authorized to view 10 orders to resolve tickets is not automatically authorized to download the entire list of 10,000 tenant orders. `view`, `bulk_read`, `export`, and `share` should be treated as **distinct actions**.

Before exporting:

- Verify the actor's row scope at the time of export.
- Apply necessary projection and masking.
- Verify purpose and recipient.
- Assign the **output file's** label and retention.
- Record `copy_id`, destination, and owner.
- Avoid long-lived public presigned URLs/links when inappropriate.

### 12.2. BI Should Use Aggregates Rather Than Detailed Copies When Possible

~~~sql
SELECT
    DATE_TRUNC('month', placed_at) AS report_month,
    COUNT(*) AS order_count,
    SUM(order_total) AS revenue_total
FROM authorized_orders_for_reporting
WHERE placed_at >= :period_start
  AND placed_at < :period_end
GROUP BY DATE_TRUNC('month', placed_at);
~~~

`authorized_orders_for_reporting` represents a source **with row-scope policies already applied** for reporting, not a built-in table. `DATE_TRUNC` syntax is DB-dependent. Even for aggregated metrics, evaluate small groups or inferable queries before opening access to broader recipients.

### 12.3. Do Not Automatically Relabel as Public After Export

A CSV or encrypted file can still contain Confidential/Restricted information. Source database labeling and permissions **do not automatically travel with the file**. Registries/manifests and destination enforcement must protect copies as real data.

## 13. Service Accounts, Admins, and Emergency Access

Some legitimate operations require broader scope than end users: schema migrations, backups, service recovery, security investigations, or approved analytics jobs. However, **never use a single all-powerful account for every service**.

| Role | Appropriate scope | What to avoid |
|---|---|---|
| End user | Data of authorized account/relationships | Viewing everything merely by knowing IDs |
| Support agent | Assigned tickets/orders | Entire tenant despite having no task |
| Supervisor | Approved teams and workflows | Unlimited privileges across all systems |
| Finance/BI | Reporting datasets/scope, prefer aggregates | Raw exports of all customers |
| Carrier service | Shipments assigned to the provider | Reading full transaction history |
| DB migration | Controlled schema changes | Migration account used by APIs |
| Security responder | Approved incident scope and timeframe | Unbounded break-glass |
| Backup service | Necessary snapshots and DR | Backup account becoming a business read channel |

### 13.1. Controlled Break-Glass

An emergency access process should include:

1. Purpose, case ID, and data needed to read.
2. Approving authority or post-hoc review mechanism appropriate for emergency workflows.
3. Limited scope and time window.
4. MFA/identity controls commensurate with risk.
5. Independent audit and usage alerts.
6. Revocation and post-incident review.

"Being an admin" does not establish a valid purpose to open customer profiles. For sensitive data, it may be necessary to separate infrastructure administrators from individuals authorized to decrypt/read content.

## 14. When Permissions Change: Tenant Membership, Assignment, and Context

### 14.1. Multi-Tenant Users

If a user is authorized to operate across multiple tenants, the currently selected tenant must be verified:

~~~text
requested_tenant = request.tenant_context

if requested_tenant not in trusted_memberships_for(actor):
    return DENY

effective_tenant = requested_tenant
scope_all_data_access(effective_tenant)
~~~

`requested_tenant` is a **client suggestion**, not authorization proof. Only after checking against trusted memberships does the backend use it as context for the request/DB transaction.

### 14.2. Assignments Have Lifecycles

When an agent leaves a team or a ticket is reassigned:

- Re-verify permissions on subsequent accesses.
- Check lifetimes of tokens, membership caches, and sessions.
- Revoke or expire previously issued links/exports when appropriate.
- Stop subscriptions/notifications no longer within scope.
- Invalidate caches or filters using old assignment lists.
- Bound races between permission changes and export/update operations.

There is no single standard revocation window across all systems. Determine based on risk and operational capability, but **never retain permissions indefinitely merely because an assignment once existed**.

### 14.3. Protecting Transaction Context

When using PostgreSQL RLS with transaction-scoped context, verify:

- Every query uses the **exact connection/transaction** with the tenant set.
- Rolled-back or failed requests cannot leave context reused by the next request.
- Background jobs do not carelessly use a default tenant.
- Results/caches from tenant A never mix into tenant B responses.
- Connection pools and transaction pools are tested with different principals.
- If context is missing, no rows are returned as a fallback.

A custom setting can be reset by callers holding SQL privileges; therefore, the solution must maintain a trust boundary from identity to DB and never allow untrusted clients to issue arbitrary SQL using the runtime role.

## 15. Auditing and Alerting on Row-Level Access

Audits should record enough information to investigate **who, what action, which record, for which purpose, and what outcome**, while avoiding creating extra copies of PII or confidential commercial content.

~~~yaml
event_id: row-access-evt-0142
occurred_at: 2026-11-30T08:15:00Z
source_service: support-api
actor_ref: opaque-agent-42
tenant_ref: opaque-tenant-A
action: orders.read
resource_ref: opaque-order-1042
purpose_id: order_support
policy_version: row-access-v3
classification: confidential
authorization_outcome: denied
reason_code: no_active_assignment
raw_record_content_in_audit: false
~~~

Reference IDs and timestamps **can still constitute personal-linking data**; logs require appropriate read access, retention, and export policies.

### 15.1. Alert-Worthy Events

- Repeated attempts to read records outside the tenant.
- An actor reading many sensitive records above legitimate baselines.
- Runtime roles newly granted `BYPASSRLS` or overly broad DB privileges.
- Unusual permission/tenant assignment changes just before exports.
- Search indexes or warehouses losing filter scope.
- Logs or backups discovered containing plaintext in broadly accessible environments.

Do not trigger High alerts for **every valid Confidential read**; combine actor, action, purpose, outcome, volume, and sensitivity to reduce alert fatigue.

### 15.2. Do Not Equate Alerts with Confirmed Incidents

A denied attempt does not prove data was leaked. Conversely, if audits are missing or bypass paths exist, the absence of events does not prove no one read the data. Explicitly distinguish **verified**, **potentially affected**, and **unknown**.

## 16. Performance, Indexes, and Policy Correctness

Row-level access can add query predicates or read assignment tables. Without appropriate indexes and design, increased latency tempts developers to bypass controls. Solutions must optimize queries **without removing authorization checks**.

### 16.1. Illustrative Index

~~~sql
CREATE INDEX orders_tenant_status_placed_idx
ON orders (tenant_id, status, placed_at DESC);
~~~

If queries filter by tenant and ID, a different index may make sense. Inspect `EXPLAIN`, read volumes, common patterns, and actual write/index overhead. Do not blindly index every column.

### 16.2. Policies Joining Assignment Tables

A row policy with complex subqueries can be costly and sometimes require privileges on referenced tables. Ways to improve:

- Review the permission relationship model and add indexes on assignment tables.
- Filter by tenant before evaluating detailed relationships.
- Separate stable permission scopes from rapidly changing business context.
- Manage permission caching and invalidation when assignments change.
- Test concurrency, recursion, and transaction isolation when policies read multiple tables.

A precomputed ACL table can help performance, but the ACL itself requires lifecycle updates when permissions are revoked; never let stale caches grant extra access.

### 16.3. Counts and Pagination

`COUNT(*)` or statistics can reveal record counts of other tenants if queries are unscoped. Total counts, facets, and pagination must obey the **exact same row policy** as result lists.

### 16.4. Sharding Does Not Replace Authorization

Placing each tenant on a separate shard isolates at one layer, yet a user within a tenant still may not be authorized to view every ticket. Conversely, a shared database is not inherently insecure if row-level controls are well designed and verified. Choose architectures based on threat model, workload, and operational capability.

## 17. Testing Row-Level Access from Database to API

### 17.1. Functional and Security Test Matrix

| Test case | Actor and scenario | Expected |
|---|---|---|
| Right tenant, right assignment | Agent A1 views order A1 | Allow within field scope |
| Right tenant, wrong assignment | Agent A1 views order A2 | Deny / no results |
| Different tenant | Agent A1 views order B1 | Deny, no data leaked |
| Guessed or copied ID from URL | Agent A1 tries out-of-scope ID | Do not reveal record |
| INSERT different tenant | Tenant A inserts row for tenant B | Blocked |
| UPDATE changing tenant | Actor edits `tenant_id` to B | Blocked by policy/validation |
| DELETE out of scope | Agent A1 deletes unauthorized order | Deny |
| List endpoint | API filters/pages across tenants | Only authorized rows |
| CSV export | Agent authorized for a few tickets | Cannot export beyond row/field scope |
| Search/vector | Query from tenant A | Never retrieves tenant B chunks |
| Assignment change | Agent loses task | Access revoked per policy |
| Connection pool | Request A then Request B | No tenant context bleed |
| Missing tenant context | Runtime role queries | Returns no rows |
| DB bypass role | Runtime granted `BYPASSRLS` | Config check detects error |
| Privileged view/function | Runtime queries via view | Does not exceed expected scope |
| Small-group aggregation | Finance queries by region | Does not disclose out-of-purpose info |
| Cached response | Tenant A/B interact with same ID | No cross-tenant cache leak |
| Backup restore | Snapshot contains old ACLs | Re-apply current policy/deletion before opening |
| Access log | Denied request | Contains no raw PII, payloads, or secrets |

### 17.2. Test with Production-Like DB Roles

Do not run tests only as superuser, because superusers bypass RLS. Verify:

- Role lacks `BYPASSRLS` and does not hold unintended owner privileges.
- Policies are `ENABLE`d and `FORCE`d where appropriate.
- Combinations of permissive/restrictive policies do not open unintended scope.
- `USING`/`WITH CHECK` are verified across appropriate CRUD operations.
- Role has proper `GRANT`s so tests do not pass/fail due to missing table privileges rather than RLS.
- Views/functions do not cause unintended bypasses.
- Connection settings/memberships are set properly and do not bleed across transactions.

### 17.3. Multi-Tenant Synthetic Test Dataset

~~~yaml
test_case: cross_tenant_and_assignment
actors:
  agent_a1:
    tenant: tenant_A
    assigned_orders: [order_A1]
  agent_a2:
    tenant: tenant_A
    assigned_orders: [order_A2]
  agent_b1:
    tenant: tenant_B
    assigned_orders: [order_B1]
expected:
  agent_a1_reads_A1: allow
  agent_a1_reads_A2: deny
  agent_a1_reads_B1: deny
  agent_b1_reads_A1: deny
  agent_b1_reads_B1: allow
  missing_tenant_context: deny
  insert_other_tenant: deny
  change_tenant_on_update: deny
  export_outside_assignment: deny
~~~

This test suite describes **system-wide** expectations. The tenant-only RLS policy in Section 7 **does not by itself satisfy the A1/A2 test within the same tenant**; achieving that requires additional assignment controls in the database or service and ensuring every read/export path enforces them.

## 18. Choosing Database RLS vs. Scoped Queries in the Application?

| Criterion | Database RLS | Scoped queries in application |
|---|---|---|
| Coverage | Queries via policy-bound roles/tables | Code paths with scope predicates |
| Risk of forgetting filters | Reduced when DB enforces | Easy for an endpoint/repository to omit predicates |
| Business context | Requires designing DB policies/context | Easy to use workflows and permission stores |
| Bypass privileges | Owner, superuser, `BYPASSRLS`, views/functions | Direct queries via broad role, alternate code paths |
| Portability | Depends on DB features/semantics | More DB-agnostic, requires discipline |
| Performance | Policy and planner must be inspected | ORM/query plans must also be inspected |
| Data outside DB | Does not auto-protect exports/caches | Also requires destination controls |
| Proof of correctness | Test DB roles/policies/context | Test APIs/repositories/authorization |

A commonly effective approach is **combining both layers**: the application understands actors and purposes; the database maintains an isolation boundary for tenants/records; outputs reduce columns; and exports, BI, caches, AI, and copies have separate controls. If a database lacks suitable native RLS, trusted views or a query gateway can be used, provided no bypass path exists.

## 19. Practical Scenario: Multi-Tenant SaaS

A commerce system has:

~~~text
tenants(tenant_id, display_name)

customers(
  customer_id, tenant_id, full_name, email, phone
)

orders(
  order_id, tenant_id, customer_id, created_by,
  status, order_total, placed_at
)

support_assignments(
  tenant_id, order_id, agent_id, assignment_status
)

delivery_shipments(
  shipment_id, tenant_id, order_id, provider_id, status
)

partner_terms(
  partner_id, tenant_id, negotiated_discount
)
~~~

Sample labels: `customers.email` and `phone` are Restricted; `orders.order_total` and `partner_terms.negotiated_discount` are Confidential; reporting aggregates require separate output evaluation.

### 19.1. Six Scenarios

**A — Cross-tenant IDOR:** Agent A1 of tenant A calls `GET /orders/ORD-B-001`. The API authenticates the agent, but the repository uses `findById`.

**B — Same tenant, wrong assignment:** Agent A1 views order A2 in tenant A. Tenant-only RLS permits the query.

**C — BI export:** Finance only needs monthly total revenue, yet the job exports all `orders` with `customer_id` to the warehouse and CSV.

**D — DB context bleed:** A tenant A request sets a session-level setting; the connection is reused for tenant B without resetting.

**E — Restore:** A backup contains old assignments/labels and data previously requested for deletion under a valid workflow. Once DR restore finishes, the API immediately serves traffic.

**F — AI retrieval:** A chatbot searches a multi-tenant vector index and only filters results after sending chunks to the model.

### 19.2. Learner Tasks

1. Create an **actor × action × row scope × field scope** matrix for Support, Finance, Carrier, and Admin.
2. Identify the flaw in each scenario and state the required **enforcement** point.
3. Design SQL or RLS to prevent cross-tenant reads, and add assignment policies within the same tenant.
4. Explain why hard-to-guess IDs do not replace authorization.
5. Design aggregated output for Finance and assess small-group risk.
6. Describe how to manage transaction-scoped context and test connection pooling.
7. Diagram data flows for cache, BI, export, index, AI, and backup; specify labels, purposes, recipients, and retention.
8. Propose at least eight tests spanning CRUD, lists, exports, runtime roles, and search.
9. Design auditing without real payloads.
10. Explain how to re-apply policies and deletion records upon backup restore.

### 19.3. Solution Guidance

| Scenario | Boundary | Remediation direction |
|---|---|---|
| A | Tenant + record | RLS/row predicates and API authorization, deny out of scope |
| B | Assignment + purpose | Active assignment/team scope alongside tenant |
| C | Row, field, recipient | Aggregate in approved zone, restrict exports and retention |
| D | DB execution context | Trusted transaction-scoped context, test pool and SQL paths |
| E | Backup → primary | Restore to restricted zone, re-apply ACLs/labels/deletions before opening access |
| F | Search/AI | Pre-retrieval permission filtering, context minimization, and output checks |

**Passing criteria:** Solutions must specify **who may access which rows, perform which actions, for which purposes**, backed by verification evidence. Simply saying "add `WHERE tenant_id` to every query" is insufficient when policies also involve assignments, exports, privileged roles, and derived data.

## 20. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Checking authentication only | Viewing others' data | Row/action authorization |
| Checking only `support` role | Every agent sees every order | Tenant + assignment + purpose |
| Trusting tenant in URL/body | Actor selects another tenant | Trusted identity/membership |
| Querying with `findById` then filtering | Unauthorized data enters cache/logs | Scope at query/DB and service |
| Runtime uses superuser/BYPASSRLS | Policies bypassed | Role separation and real-role testing |
| Enabling RLS but owner bypasses | Owner queries ignore policy | `FORCE` when appropriate, restrict owner privileges |
| Overly broad OR policies | Exposes a subset of out-of-tenant rows | Review composition, test multiple actors |
| `USING` only for UPDATE | New state can cross scope | `WITH CHECK` and field allowlist |
| Trusting custom GUC as identity | Direct SQL clients spoof tenant | Block SQL from untrusted callers, proper DB auth |
| Session context sticks in pool | Request B uses tenant A | Transaction-scoped context and testing |
| Treating RLS as masking | Excess fields still leak | Projections and field policies |
| UI filters while CSV export does not | Out-of-scope copies | Enforcement at source and export |
| Search filters post-retrieval | AI sees unauthorized chunks | Pre-retrieval filtering |
| Cache key lacks scope | Cross-tenant data leakage | Scope-aware cache + revalidation |
| Admins read everything unconditionally | Over-privilege and wrong purpose | Time-bound/audited break-glass |
| Ignoring permissions on reassignment | Former agent keeps accessing | Revocation and cache invalidation |
| Ignoring small-group statistics | Personal data can be inferred | Disclosure review |
| Backup restore uses old permissions | Deleted/restricted data reappears | Restore gate and lifecycle |
| Audit logs raw rows | Logs become sensitive copies | Metadata sufficient for purpose only |
| Testing as superuser | Fails to prove runtime RLS works | Test with real roles, actors, and code paths |
| Skipping indexes while focusing on security | Slow policies trigger bypass pressure | Optimize queries while keeping authorization |

## 21. Row-Level Access Implementation Checklist

- [ ] Defined subject, resource, action, purpose, and tenant scope.
- [ ] Identity, membership, and assignment come from trusted sources, not merely request bodies.
- [ ] Missing required context triggers deny/review instead of defaulting to allow.
- [ ] Dataset/table access is not treated as permission to view all rows.
- [ ] Tenant isolation and assignment/owner/team controls are enforced separately.
- [ ] Row-level permissions combine with classification, field scope, and masking.
- [ ] SELECT, INSERT, UPDATE, DELETE, and export/share operations all have explicit rules.
- [ ] Both pre-update and post-update rows are checked on UPDATE, especially tenant/owner.
- [ ] APIs/repositories filter row scope before returning data or bulk-loading.
- [ ] If using PostgreSQL RLS: `ENABLE`, correct policies, and `FORCE` when needed.
- [ ] Runtime role is not superuser, `BYPASSRLS`, or an unintended bypassing owner.
- [ ] Reviewed composition of permissive/restrictive policies, views, and `SECURITY DEFINER` functions.
- [ ] Transaction context is set from trusted sources and cannot bleed across connection pools.
- [ ] Custom GUCs are not treated as standalone DB authentication for callers with SQL privileges.
- [ ] List queries, pagination, search, counts, and analytics follow the same row scope.
- [ ] Caches, queues, indexes, BI, AI, and copies enforce scope/retention at destinations.
- [ ] Exports enforce field allowlists, recipient/purpose reviews, and output labels.
- [ ] Admin/break-glass access has authority, time limits, and auditing.
- [ ] Permissions are re-evaluated when assignments, roles, or purposes change.
- [ ] Logs/alerts contain no raw PII, secrets, or unauthorized record content.
- [ ] Performance/indexes are checked without removing authorization conditions.
- [ ] Backups/QA/restores re-apply ACLs, labels, and deletion records per policy.
- [ ] Test suite includes at least two tenants, multiple agents per tenant, multiple roles, and CRUD.
- [ ] Includes tests against IDOR/BOLA, list filtering, exports, search, and view bypasses.
- [ ] Authorization defect tracking and policy changes have owners, versions, and evidence.

**Key takeaway:** *Row-level access* turns "permission to query a table" into **"accessing only the exact records that serve an authorized task."** Tenant isolation is foundational yet insufficient: assignment relationships, purposes, labels, masking, and field minimization are also needed. PostgreSQL RLS is an effective guardrail when roles, policies, and contexts are configured properly, yet copies in BI, caches, logs, exports, AI, or backups still require independent controls. The ultimate goal is **meaningfully reducing the number of people, rows, fields, and copies accessible**, with cross-system tests proving it.
