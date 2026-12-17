# Role Explosion and Permission Granularity

## 1. Why More Roles Do Not Automatically Mean a Safer System

In a small system, **Role-Based Access Control (RBAC)** is usually intuitive: users belong to **Viewer**, **Editor**, or **Administrator**, and each role maps to a set of actions. As the product grows into a multi-tenant SaaS with diverse resource types, operations teams, and approval workflows, teams tend to add roles for every exception:

- Tenant A Viewer and Tenant B Viewer;
- Editor permitted to edit orders without viewing addresses;
- Finance Approver permitted to approve refunds below a threshold;
- Support in region X permitted to view tickets without exporting;
- Temporary Admin for a single project, during business hours only;
- Analyst permitted to query PII-masked data, except certain sensitive reports.

When **every combination of conditions** becomes its own role name, the role catalog balloons, becoming hard to understand, hard to review, and hard to revoke. This is **role explosion**. If a team tries to "fix" it by collapsing back into a couple of broad roles like **Member** and **Admin**, the system risks **coarse-grained authorization**: someone allowed to edit notes can also change account ownership; someone allowed to view one dataset can read data across all tenants.

**Permission granularity** is the level of detail at which policies can distinguish **subjects, actions, resources, attributes, scopes, contexts, and impacts**. Granularity that is too coarse leads to **overpermission**; granularity that is too fine without clear modeling, ownership, and tooling causes **permission explosion**, hard-to-operate policies, and default-setting bugs.

For example, someone may **view order 101's status** without **viewing the shipping address**; **edit notes** without **issuing refunds**; or act in tenant A without access to tenant B. Instead of creating a standalone role for every combination, architectures should separate **roles for stable responsibilities**, **permissions for clearly defined actions**, and **scopes/conditions for resources, tenants, expirations, states, and purposes**.

The lesson **"Role explosion and permission granularity"** belongs to the **Authorization design** chapter of the **SECURITY_SECURITY_DESIGN_SECURE_DESIGN_PRINCIPLES** module. It supports applying **least privilege**, **secure defaults**, **defense in depth**, and **fail-secure error handling**, while practicing **identifying trust boundaries, reducing attack surface, and evaluating architectural decisions prior to deployment**.

After this lesson, you will be able to:

1. Analyze causes of **role explosion**, **role proliferation**, **role hierarchy drift**, and **permission explosion** without blindly assuming "many roles" is always a flaw.
2. Design permissions by **resource type + action + scope + condition**, separating business roles from per-resource authoritative sources.
3. Choose and combine **RBAC, ABAC, ReBAC**, resource grants, delegation, JIT, and SoD on solid grounds instead of forcing one model onto every problem.
4. Control privilege levels across **endpoints, actions, resource instances, fields, rows, datasets, tenants, environments, and transactions**.
5. Prevent **BOLA/IDOR, confused deputy, wildcard grants, cross-tenant disclosure, stale memberships, and policy bypasses**.
6. Build policy contracts, PEPs/PDPs, test matrices, migration processes, and ADRs with measurable operability.

### Guiding Principle

**Roles describe responsibilities; permissions describe actions; scopes bound where those actions apply; conditions decide when they are allowed.** Never let a role name substitute for asking *"is this subject allowed to perform this exact action on this exact resource in this context?"*

## 2. Four Concepts Not to Conflate

| Concept | Meaning | Example | Pitfall When Merged |
| --- | --- | --- | --- |
| **Role** | Privilege/authority bundle typically tied to a business duty | OrderSupport, RefundApprover | Viewer role automatically sees every object across every tenant |
| **Permission** | Capability to execute a specific **action** on a resource type | orders.read, orders.note.update, refunds.approve | One **orders.manage** permission covering read, delete, export, and refund approval |
| **Scope** | Set of resources or domains where a permission applies | tenant=A, project=P, assigned order | Permission applies system-wide if scope is omitted |
| **Condition** | Predicate that must hold at execution time | amount within limit, user is owner, MFA assurance met | Holding a role skips checking state or approval |

A **grant** binds a permission/role to a principal and scope:

~~~text
Grant(subject, role_or_permission, resource_scope, conditions, validity)

Decision(
  authenticated_subject,
  action,
  verified_resource,
  current_context
) -> Permit | Deny | Indeterminate | NotApplicable
~~~

This is a conceptual model. Not every engine must return those exact four outcomes, yet **only a valid, properly scoped Permit satisfying mandatory obligations** may trigger side effects. **NotApplicable**, missing data, or timeouts must never automatically become Permit.

### Example: Avoiding Custom Roles per Order

~~~text
Role: SupportAgent
Permissions: orders.summary.read, orders.note.update

Grant:
  subject: user-17
  role: SupportAgent
  scope: tenant-A
  condition: assigned_to(subject, resource)

Permitted:
  edit notes on order 101 in A assigned to user-17.

Not automatically permitted:
  change owner of order 101;
  read full PII of unassigned order 102;
  export all orders in tenant B;
  execute refunds at Payment Provider.
~~~

Never create a role **SupportA_Order101_Read_Note_9AM** just to express combinations of tenant, resource, action, and time. Instead, separate **stable roles** from **dynamic relationships or conditions** that the system can verify reliably.

## 3. How Role Explosion Happens

Suppose a product has:

- 5 duty groups;
- 6 regions or operational units;
- 4 data classifications;
- 3 monetary tiers;
- 4 object states.

If the team creates one role for **each combination**, the theoretical number of combinations is:

\[
N = 5 \times 6 \times 4 \times 3 \times 4 = 1440
\]

This number **illustrates only the combinatorial space**, not an actual role count forecast. Many combinations are useless; many needs overlap. Still, it shows why encoding every attribute into role names scales poorly.

### Three Common Variants

1. **Role proliferation:** adding roles for every special request without naming conventions or lifecycle management.
2. **Role overlap:** multiple roles sharing nearly identical permission sets; reviewers cannot tell how they differ.
3. **Role hierarchy drift:** roles inheriting permissions that no longer fit when a parent role changes, giving users unintended rights.

### Measurable Signals

| Signal | Example | Why It Matters |
| --- | --- | --- |
| Role names embed resource IDs | ReportViewer_2578, OrderEditor_101 | Likely encoding relationships as roles |
| Roles named after employees | AliceSpecialAccess | Hard to transfer ownership, expire, or certify |
| Roles differing only by tenant | FinanceA, FinanceB, FinanceC... | Tenant belongs in the grant scope |
| Same permission copied across hundreds of roles | 500 roles all holding orders.read | Duplicated policy, prone to drift |
| Overbroad permissions to curb role count | all.manage, admin:* | Breaks least privilege |
| Sensitive permission added to parent role | Manager gains export.pii | All child roles may unintentionally inherit it |
| Users holding many overlapping roles | Viewer+Editor+Support+Admin | Hard to prove effective rights and SoD |
| Unbounded exceptions | TemporaryRole kept for years | Privilege accumulation, hard to revoke |

**Never use role count as the sole metric.** A platform with many independent products and tenants can legitimately have many roles. What matters is whether **roles have clear meaning, permissions are reviewable, effective privileges are minimal, and changes are governed**.

## 4. Permission Granularity: Choosing the Right Unit of Privilege

Granularity spans from coarse to fine:

| Level | Example | Risk If Stopping Here |
| --- | --- | --- |
| Application | can_use_orders_app | Fails to separate view, edit, refund, export |
| API/route | POST /orders/* | Endpoint mixes distinct actions; other routes bypass |
| Resource type + action | orders.update | Someone updating notes can alter owner/amount |
| Resource instance | orders.note.update on order-101 | Still ignores fields, state, purpose |
| Field/operation | orders.shipping_note.update | Still requires tenant, owner, constraints |
| Data projection | customers.summary.read | Does not automatically restrict row/dataset scope |
| Scope/tenant/relationship | resource in tenant A and assigned_to(U) | Fails when assignments shift or list queries have BOLA |
| Contextual/transactional | refunds.approve if amount ≤ threshold and independent approval | Needs trusted state/approval sources, execution guards |

**Fine granularity does not mean every database column needs its own permission.** Overly tiny permissions can fracture a public API into thousands of unmaintainable policies. Group by **stable business actions with similar security consequences**, adding field allowlists/scopes/conditions where needed.

### Separating Three Groups of Order Operations

~~~text
orders.summary.read
  -> order id, state, permitted customer display name

orders.pii.read
  -> address/phone/email scoped by purpose and assignment

orders.note.update
  -> edit notes only, no changing amount/owner/tenant

orders.owner.reassign
  -> dedicated assignment-transfer workflow

orders.refund.request
  -> propose a refund, not execution authority

refunds.approve
  -> approve exact transaction, with SoD/thresholds

refunds.execute
  -> executor allowed to call provider for approved commands

orders.export
  -> projection, scope, recipient/destination checked separately
~~~

A permission is a **promise about permitted impact**, not just a method name. If the same **orders.update** permission covers notes, owner, payment status, and soft-deletes, reviewing actions becomes ambiguous.

## 5. RBAC: Strengths, Limits, and Role Catalog Patterns

RBAC fits **relatively stable responsibilities**: CustomerSupport, BillingReviewer, DataAnalyst, PlatformOperator. Roles let staff administer permissions by job function, reduce direct per-user grants, and streamline access reviews.

~~~yaml
# Illustrative schema, not live policy-engine configuration.
role_catalog:
  SupportAgent:
    permissions:
      - orders.summary.read
      - orders.note.update
      - tickets.read
    grant_scope_required: tenant

  RefundReviewer:
    permissions:
      - refunds.review
      - refunds.approve
    grant_scope_required: tenant
    extra_conditions:
      - approval_is_independent_of_requester

  ReportingAnalyst:
    permissions:
      - reports.summary.create
      - reports.summary.download
    grant_scope_required: dataset

  PlatformOperator:
    permissions:
      - service.restart
      - deployment.status.read
    grant_scope_required: environment
~~~

A role catalog defines **core functional sets**, yet **cannot replace** tenant/row/field/resource checks. Every grant must bind scope and an appropriate approval source.

### When RBAC Suffices

- Departments have clear duties with few exceptions.
- Resources have simple scopes like an environment or mostly static collection.
- Permissions are narrow, requiring no owner/amount/state conditions.
- Grants/roles are easily issued, revoked, and audited.

### When Pure RBAC Struggles

- Projects hold thousands of objects with dynamic memberships.
- Permissions depend on relationships like owner, assignee, parent folder, or team.
- Conditions depend on time, data sensitivity, transaction value, or approval steps.
- Someone is Viewer in A yet Approver in B.
- Permissions change across resource lifecycles: Draft, Paid, Refunded, Archived.

**Do not discard RBAC at the first exception.** A hybrid architecture can keep roles for general duties while using scopes/attributes/relations in policies; removing roles completely often makes assignments and access reviews harder.

## 6. Which Dimensions Do ABAC and ReBAC Solve?

**Attribute-Based Access Control (ABAC)** evaluates attributes of subjects, resources, actions, and environments. **Relationship-Based Access Control (ReBAC)** evaluates stored relationships, such as user being owner, member, viewer, or assignee of an object/project/tenant.

### ABAC: Policies Over Trusted Attributes

~~~text
Permit orders.pii.read if:
  principal is authenticated;
  principal holds SupportAgent role in the order's tenant;
  order is assigned to principal;
  purpose belongs to an approved support workflow;
  order does not fall under a specially restricted data zone;
  policy/identity/resource states all remain valid.
~~~

Strength: avoids creating roles for every purpose/region/state combination. Risks: **attribute spoofing**, missing attributes, mismatched semantics across sources, overly complex conditions, and stale permission caches.

### ReBAC: Per-Object Relationships Instead of Per-Object Roles

~~~text
Project P:
  owner: user-10
  editor: team-8
  viewer: user-17

Document D:
  parent: project-P
  private_override: true

Policy:
  Read D if holding permitted viewer/editor/owner relation
  per inheritance rules and not blocked by private override.
~~~

Strength: models projects/documents/folders/shared resources naturally. Risks: **graph traversal/inheritance** opening unintended access, relation cycles, group drift, missing depth limits, and stale relation caches.

### RBAC + ABAC + ReBAC Can Work Together

~~~mermaid
flowchart LR
    S[Verified subject identity] --> PEP[Business Service / PEP]
    R[Resource attributes and state] --> PEP
    PEP --> PDP[Authorization PDP]
    ROLE[Role catalog: responsibility] --> PDP
    ATTR[Trusted attribute registry] --> PDP
    REL[Relationship store] --> PDP
    RULE[Versioned policy and obligations] --> PDP
    PDP -->|Permit/Deny/Indeterminate| PEP
    PEP -->|Guarded side effect| DB[(Protected resource)]
~~~

In this diagram, **the PEP blocks side effects**; role/attribute/relation sources must be checked for provenance, expiration, and edit rights. A claim like **is_owner=true** arriving from a browser never becomes a trusted relationship merely by being passed to the PDP.

## 7. Tenant Scoping: Reusable Role Definitions Without Cross-Org Privilege Leakage

In multi-tenant SaaS, **role definitions can usually be reused**, while **grants must bind to a specific tenant or resource scope**.

~~~text
Subject user-17:
  tenant A -> SupportAgent -> orders.summary.read, orders.note.update
  tenant B -> BillingViewer -> invoices.summary.read

Absent:
  tenant A -> BillingViewer
  tenant B -> SupportAgent
  global -> AllTenantAdmin
~~~

Do not create separate role definitions **SupportAgentTenantA** and **SupportAgentTenantB** if permission semantics are identical. Equally, never allow a user holding SupportAgent in A to invoke those permissions in B by changing a tenant header.

### Effective Permissions via Scoped Grants

~~~text
EffectiveGrant =
  verified_subject_id
  + role_or_permission
  + trusted_tenant_and_resource_scope
  + valid_conditions
  + grant_version_and_expiry

Permit(action, resource) if:
  subject is authenticated;
  resource lies within a granted scope;
  permission exists for the specific action;
  active policy and business conditions hold;
  all mandatory obligations are satisfied.
~~~

In real systems, the **resource's tenant** must come from a protected DB/registry or trusted source, never solely from query strings or client-set **X-Tenant-Id**. Resource IDs can collide across tenants. If the API knows only an ID without binding tenant, holding the right role in A **does not stop** reading B's rows.

### A Grants Table Is More Expressive Than Per-Tenant Roles

~~~sql
-- Simplified schema for structural illustration, not full production DDL.
CREATE TABLE role_grants (
    grant_id UUID PRIMARY KEY,
    subject_id UUID NOT NULL,
    tenant_id UUID NOT NULL,
    role_key TEXT NOT NULL,
    valid_from TIMESTAMPTZ NOT NULL,
    valid_until TIMESTAMPTZ,
    revoked_at TIMESTAMPTZ
);

-- Illustrative query for active permissions at a point in time.
SELECT role_key
FROM role_grants
WHERE subject_id = :verified_subject_id
  AND tenant_id = :trusted_resource_tenant
  AND valid_from <= :now
  AND (valid_until IS NULL OR valid_until > :now)
  AND revoked_at IS NULL;
~~~

**A grant record alone is not full authorization.** Check the permissions mapped from the role, resource scope, action, relationships/conditions, and workflow. SQL requires parameterized binding, indexes, constraints, grant-modification policies, and DB privileges. If role mappings are cached, enforce versioning/invalidation.

### Multi-Tenant Scenarios to Clarify

| Scenario | Required Conditions |
| --- | --- |
| User belongs to A and B | Resolve the resource's tenant from trusted source; never union all grants into global rights |
| Shared project between A and B | Scoped, owned sharing relationship/grant; never silently grant full-tenant membership |
| Company support serving a tenant | Delegated support session/ticket/purpose/time-bound, audited |
| Platform super-admin | Dedicated rights, JIT/step-up/approval, never used on ordinary business requests |
| Tenant offboarded | A's memberships, sessions, keys, jobs, and links expire; valid B memberships stay intact |
| Resource transfers tenant/owner | Re-evaluate/check grant state/version; never reuse stale Permits |

**Tenant-scoped RBAC is a baseline, not an automatic guarantee of row-level isolation.** If a workload uses a DB role with `SELECT` across all tenants, combine resource PEPs, scoped queries, and DB grants/RLS where the threat model requires.

## 8. Defining Permissions by "Business Verb and Consequence"

A good permission answers **what impact can occur**. Never rely solely on HTTP methods or function names, because a single route can:

- GET a report while also generating a new export copy;
- POST approve changing financial states;
- PATCH an order carrying notes, owner, address, and amount;
- DELETE a resource by spawning an async deletion job;
- GET search leaking record existence, counts, or highlights.

### Splitting Operations Commonly Conflated

| Domain | Meaningful Narrow Permission | Do Not Merge With |
| --- | --- | --- |
| Orders | orders.summary.read | orders.pii.read, orders.export |
| Orders | orders.note.update | orders.owner.reassign, orders.amount.modify |
| Orders | orders.state.cancel | orders.refund.execute |
| Refunds | refunds.request | refunds.approve, refunds.execute |
| Customers | customers.contact.read | customers.full_profile.export |
| Reports | reports.summary.create | reports.raw_pii.export |
| Files | files.read | files.share, files.delete, files.download_link.issue |
| Identity | accounts.invite | accounts.role.grant, accounts.impersonate |
| Operations | services.restart | policies.update, secrets.decrypt |
| Keys | kms.sign | kms.decrypt, kms.grant.modify |

Granularity should align with **differences in risk, approvers, and obligations**, not simply endpoint count. If two operations share the same approvers and data sensitivity, they can share a permission; if one can export sensitive data while the other cannot, consider separating them.

### Classifying Permissions by Security Nature

1. **Read/view:** can disclose PII or metadata; never assume harmless just because "no writes."
2. **Write/update:** check **field-level** bounds and state transitions.
3. **Export/share:** creates copies or downloadable capabilities; verify recipients, projections, TTLs, and destinations.
4. **Approve/execute:** separate duties, bind payload/version/amount; guard side effects.
5. **Manage grants/policies:** alters the authorization mechanism itself; requires control-plane protection.
6. **Impersonate/delegate:** acts on behalf of users; requires explicit scope, rationale, expiration, and auditing.

### Stable Permission Namespaces

~~~yaml
permission_catalog:
  orders.summary.read:
    resource_type: order
    risk: low_to_medium
    required_scope: tenant_and_assignment
  orders.pii.read:
    resource_type: order
    risk: high
    required_scope: tenant_assignment_and_purpose
  orders.note.update:
    resource_type: order
    risk: medium
    mutable_fields:
      - shipping_note
      - support_note
  refunds.execute:
    resource_type: refund_transaction
    risk: high
    required_context:
      - approved_transaction
      - amount
      - currency
      - order_state
    obligations:
      - idempotency
      - audit
~~~

This schema is **descriptive**, not automatically enforced by a PDP. Systems need catalog owners, changelogs, type checks, tests, and concrete policy deployment paths. New permissions **are not granted by default** to legacy roles without review.

## 9. Field-Level and Projection-Level Authorization

Someone may open **Order Detail** yet be barred from viewing **payment instrument metadata, customer phone numbers, or specialized health data**. If the API uses a single **orders.read** permission to return all fields, granularity is too coarse.

### Separating Resource, Projection, and Action

~~~text
GET /orders/101?projection=summary
  Permission: orders.summary.read
  Fields: id, state, total, created_at

GET /orders/101?projection=contact
  Permission: orders.contact.read
  Fields: contact name, masked phone, approved address fields

GET /orders/101/export
  Permission: orders.export
  Context: tenant, approved fields, recipients, purpose, row limit

PATCH /orders/101/shipping-note
  Permission: orders.note.update
  Mutable fields: shipping_note
~~~

**Never trust caller-chosen projections** if they can switch from summary to raw PII. The server must map permitted projection names to managed field allowlists. Even when callers request summaries, responses must control nested objects, optional fields, serializers, errors, and logs.

### Anti-Pattern: Authorize Read Then Return Raw ORM Entity

~~~python
# WRONG: single broad read permission exposes every entity field.
def get_order(actor, order_id):
    order = repository.find(order_id)
    if has_role(actor, "Viewer"):
        return serialize_all_fields(order)
    return forbidden()
~~~

**Improved direction:**

~~~python
# Pseudocode: policy, repository, and response mapper need real implementation.
def get_order_summary(verified_actor, order_id):
    order = repository.find_in_tenant_scope(
        order_id, verified_actor.trusted_tenant_scope
    )
    if order is None:
        return not_found_without_cross_tenant_details()

    if not authorization.permit(
        subject=verified_actor,
        action="orders.summary.read",
        resource=order,
    ):
        return deny_without_data()

    return {
        "id": order.id,
        "state": order.state,
        "total": order.total,
        "created_at": order.created_at,
    }
~~~

**Note:** data loaded before checking permissions must not leak via logs, caches, or exceptions. DB queries need appropriate scopes/grants. Across lists, search, counts, autocomplete, and batches, **permissions must apply per resource or a provably equivalent queryset**, not just the outer endpoint.

### Field-Write Rights Differ from Field-Read Rights

For instance, a user may **view a customer address** for delivery without being allowed to **edit `owner_id`, `tenant_id`, `is_admin`, or `payment_status`**. Never map raw JSON onto domain entities; use dedicated commands for permitted fields/transitions. Field-level permissions do not require thousands of separate permissions if fields share **the same sensitivity, approver, and workflow**.

## 10. Resource Instances and Relationships: Roles Do Not Cover Every Object

Holding **ProjectEditor** in tenant A does not mean editing every document in A. A user may:

- Hold ProjectEditor yet only be assigned to project P.
- Own document D before D transfers to another owner.
- Hold Viewer via a parent folder, excluding documents flagged private.
- Belong to Team X temporarily before the group changes.

### ReBAC Model with Owner and Scope

~~~text
tenant-A / project-P:
  owner: user-10
  editor: team-support-A
  viewer: user-17

project-P / document-D:
  inherits: viewer
  private: true
  explicit_viewer: user-10

Result:
  user-17 can view project-P;
  user-17 cannot read document-D if private blocks inheritance;
  user-10 accesses document-D via explicit relation.
~~~

**Inheritance-blocking rules must be explicit**: explicit denies, private overrides, graph traversal depths, and conflict resolution must be defined rather than guessed per service. Relationship data is itself a protected asset: users must not edit **document.owner** or **project.member** simply because they hold read access.

### Separating Relationship-Modification Rights from Relationship-Usage Rights

| Action | Separate Permission Needed | Rationale |
| --- | --- | --- |
| Read document content | documents.read | Does not grant inviting members |
| Add a viewer | documents.share | Expands the reader set |
| Transfer owner | documents.owner.transfer | Shifts long-term source of authority |
| Revoke others' access | documents.permissions.revoke | Can lock out data owners or cause outages |
| Enable public link | documents.public_link.issue | Creates access outside direct accounts |
| Export entire project | projects.export | Creates copies across many documents |

### ReBAC Questions for Review

1. **Who** may add/remove relations, and on which subjects/objects?
2. How does group membership inherit; can nested groups form cycles or extreme depth?
3. When parent/private flags change, how are cached decisions invalidated?
4. When an owner is offboarded, to whom does authority transfer?
5. Can a document in tenant B be referenced as a child of project A?
6. If a service can query the entire relationship graph, where do IAM/PEPs prevent leaks?

Never trade "role explosion" for an **unverifiable relationship graph**. ReBAC requires clear data models, ownership, query/search authorization, and indirect-permission tests.

## 11. Business Duties, SoD, and Temporary Privileges

A key dimension of granularity separates **proposing, approving, and executing**. An overly broad **BillingStaff** role might request refunds, approve them, and disburse funds.

### Separating Rights by Step and Transaction

~~~text
refunds.request:
  User creates a refund request for a valid order.

refunds.approve:
  Authorized approver approves exact order, amount, currency,
  and is not requester if SoD requires.

refunds.execute:
  Workload executes approved transaction, bound to
  payload, state, idempotency, and unexpired authority.
~~~

Separating these three rights does not require three roles for **every monetary tier and every tenant**. Instead, combine:

- **Roles** RefundRequester, RefundApprover, and PaymentExecutor (workload).
- **Scopes** tenant, department, or transaction.
- **Conditions** amount thresholds, independent approver, transaction version, expiry.
- **Obligations** MFA step-up, dual approval, auditing, idempotency.

### Static and Dynamic SoD

| Type | Example | Verification Condition |
| --- | --- | --- |
| **Static separation of duties** | One user cannot simultaneously hold requester and approver roles for high-risk transactions | Checked when granting roles and changing role hierarchies |
| **Dynamic separation of duties** | Same person may hold both valid roles yet cannot both request and approve the **same transaction** | Checked against exact actor/requester/approver at action time |
| **Four-eyes approval** | Two independent people must approve policy changes | Approvals have integrity, role, and version checks—no self-approval |
| **JIT/JEA access** | Operator needs production restart only briefly | Scoped/TTL grants, approval source, revocation evidence |

**SoD is a real policy condition**, not merely two differently named roles in the UI. If someone can edit approver lists, impersonate users, or alter workflows, SoD can be bypassed at the control plane.

### Delegation and Acting-On-Behalf-Of

When Support accesses a customer account to assist, distinguish **workload identity**, **human subject**, and **delegated authority**. Delegated sessions are allowed only within explicit purpose/ticket/resource and time bounds. Never grant **impersonate_any_user** to every SupportAgent just to keep the role catalog simple.

## 12. Role Hierarchies: Inheritance Can Inflate Privileges Rather Than Shrink Roles

Role hierarchies allow granting shared permissions once. Example:

~~~text
SupportReader:
  orders.summary.read

SupportEditor inherits SupportReader:
  orders.note.update

SupportLead inherits SupportEditor:
  ticket.assignment.manage

DataPrivacyReviewer:
  orders.pii.read (separate role, approval required)
~~~

This reduces duplication. However, adding **orders.pii.read** to SupportReader inadvertently pushes sensitive rights to both SupportEditor and SupportLead.

### Invariants to Preserve in Hierarchies

- **No inheritance cycles**, or algorithms guaranteed to handle cycles safely.
- Granting/revoking permissions on a parent role undergoes **impact analysis** across all child roles, users, and tenants.
- **Explicit denies or exclusions** have defined semantics; never merge arbitrarily and guess effective access.
- Permissions inherited from parents never exceed the **tenant/resource scope** of the original grant.
- Admin/PII/export/approve rights must never "tag along" on a commonly used parent role.
- When child roles change, **effective permissions** must be computed/verified, not just direct assignments.

### Group Roles vs. Transactional Roles

**Do not abuse hierarchies for short-lived attributes.** If a user is assigned to handle order 101 for an hour, store an **assignment relation** or time-bounded scoped grant rather than creating **SupportTemp101** inheriting SupportLead.

### Policy Conflicts Must Be Resolved Intentionally

Suppose a user holds **ReportsViewer** while a resource is marked **restricted**. Three common interpretations exist:

1. **Global allow if any role Permits** (dangerous if it bypasses restricted rules).
2. **Deny-overrides** giving restrictions explicit priority.
3. **Conditions/obligations**: roles grant general capability, while resource policy still checks classification, tenant, and purpose.

No single conflict rule fits every policy engine. Designs must define **combinators, policy ordering, defaults, NotApplicable/Indeterminate handling, and obligations**; tests must prove a new rule never overrides existing constraints unintentionally.

## 13. Authorization Contracts: Evaluating Exact subject–action–resource–context

An `isAdmin(user)` method tells you nothing about what a user may do on which resource. Facades like `canDoAnything(user)` obscure privileges further. Good designs separate identity, policy inputs, and side effects behind a verifiable contract:

~~~yaml
# Conceptual example, not to be treated as default runtime policy.
authorization_request:
  subject:
    verified_principal_ref: user-17
    tenant_membership_ref: membership-A-17
  action: orders.note.update
  resource:
    type: order
    id: order-101
    tenant_ref: tenant-A
    assignment_version: 31
  context:
    purpose: customer_support
    client_channel: web
    requested_fields:
      - shipping_note
    policy_version: current

authorization_response:
  decision: Permit
  obligations:
    - audit
  valid_for:
    action: orders.note.update
    resource_id: order-101
    resource_version: 45
~~~

**YAML fields are illustrative.** Callers must never populate `verified_principal_ref`, role, tenant, or `assignment_version` and expect the server to trust them. The server must load them from **verified identity**, **tenant registries**, **protected resource stores**, and other authoritative sources. `decision=Permit` is worthless if supplied in user YAML; use only results from a PDP behind proper trust boundaries enforced by a PEP.

### Four Levels to Verify

1. **Authentication:** who is the subject/workload; are token/issuer/audience/session still valid?
2. **Policy decision:** does the subject hold action permission, and are grant scopes/conditions active?
3. **Business-state guard:** is the resource still in scope; did state/amount/version change?
4. **Enforcement:** zero side effects on data stores/providers without Permit and satisfied obligations.

**orders.note.update** is a solid permission, yet **action/resource policy** must still confirm the order is assigned to the actor, in the right tenant, and only updates permitted fields. All four levels cannot be replaced by one Gateway role check.

## 14. PEP, PDP, and Complete Mediation Across Multi-Entry Systems

The **Policy Decision Point (PDP)** computes decisions; the **Policy Enforcement Point (PEP)** blocks effects. If the PDP returns Deny yet the application ignores it, even the cleanest role catalog is useless.

~~~mermaid
flowchart LR
    USER[Browser / API caller] --> G[Gateway: authentication]
    G --> S[Orders Service / PEP]
    INT[Internal service] --> S
    S --> PDP[Policy Decision Point]
    PDP --> CAT[Role / Permission catalog]
    PDP --> ATTR[Trusted attributes / relations]
    PDP -->|Decision + obligations| S
    S -->|Authorized scoped operation| DB[(Orders DB)]
    S -->|Approved job| Q[(Queue)]
    Q --> W[Worker / Execution PEP]
    W --> PDP
    W -->|Constrained access| DB
    W --> PAY[Payment / Export adapter]
    ADMIN[Admin / CI] -->|Separate authorization path| CAT
~~~

**Gateway authentication does not automatically protect**:

- Internal endpoints calling Orders Service directly.
- Workers executing queued jobs without hitting controllers.
- Data migrations, batches, admin CLIs, crons, debug endpoints.
- Raw SQL or storage SDK calls accessing assets outside the service.
- Legacy API versions checking only coarse roles.
- Signed URLs used to download files after API generation.

Every path executing a **protected action** needs an appropriate PEP/guard; DB/KMS/storage require independent roles/grants to contain damage if service logic fails.

### Non-Bypassability and Role Explosion

A system with 2,000 fine-grained roles yet one unprotected `/internal/export-all` endpoint remains trivial to breach. Conversely, a compact role catalog paired with **resource PEPs, workload IAM, and field projections** properly enforced offers far stronger control.

### Fail Secure When Policies Are Indeterminate

| PDP/PEP Outcome | Behavior for Protected Actions |
| --- | --- |
| Valid Permit, right resource/action, obligations met | Permit the exact checked action |
| Deny | Do not execute |
| NotApplicable / missing policy | Never treat as Permit |
| Indeterminate / missing attribute | Do not execute; fail/recover per contract |
| PDP timeout/error | No global admin or allow-all fallback |
| Expired/wrong-scope cached Permit | Do not use; re-verify against policy |
| Resource changed owner/tenant/version | Never apply stale decision to modified object |

**Deny does not always mean HTTP 403.** You may return 401, 403, 404, 409, or 503 depending on cause and resource-hiding policy; the core rule is **zero unauthorized data or side effects**.

## 15. Pseudocode: Implementing RBAC + Scope + Field Guard

Flawed pattern when checking only generic role names:

~~~python
# WRONG: overly coarse permissions, ignores action/tenant/resource/fields.
def patch_order(actor, order_id, payload):
    if actor.role in {"Editor", "Admin"}:
        order = db.find(order_id)
        for field, value in payload.items():
            setattr(order, field, value)
        db.commit()
        return order
    return forbidden()
~~~

An Editor can send **owner_id, tenant_id, payment_status, approved** if ORM mapping allows it; someone in A can modify B's order if IDs lack scoping.

### Better Direction

~~~python
# Pseudocode: real identity, policy, DB, and exceptions need concrete implementation.
ALLOWED_NOTE_FIELDS = {"shipping_note", "support_note"}


def update_order_note(request, order_id, payload):
    actor = identity.verify(request)
    if actor is None:
        return unauthenticated()

    if set(payload.keys()) - ALLOWED_NOTE_FIELDS:
        return reject_unsupported_fields()

    notes = validate_note_content(payload)
    if notes is None:
        return invalid_request()

    with unit_of_work.transaction() as tx:
        order = tx.orders.find_for_update_in_verified_tenant(
            order_id, actor.tenant_scope
        )
        if order is None:
            return not_found_or_denied()

        try:
            decision = policy.evaluate(
                subject=actor,
                action="orders.note.update",
                resource=order,
                context={
                    "tenant": order.tenant_id,
                    "assignment": order.assignee_id,
                    "fields": tuple(notes.keys()),
                },
            )
        except (TimeoutError, ConnectionError, ValueError):
            return unavailable_without_side_effect()

        if not valid_permit_and_obligations(decision, order, notes):
            return deny_without_side_effect()

        order.update_approved_note_fields(notes)
        tx.commit()
        return success_with_scoped_projection(order)
~~~

This is **guiding pseudocode**, not production code. The PEP must verify actor/role provenance and expiry; **find_for_update_in_verified_tenant** must use trusted tenant scope; transactions must roll back on errors; field mappers must expose no extra setters; DB roles must remain narrow. If authorization depends on external state (like revoked roles), row locks **do not lock** PDP/IdP state.

### Enforce at Executors Too, Not Only APIs

For async refunds, separate roles:

~~~text
User requester:
  action = refunds.request
  resource = order-101, tenant-A

Human approver:
  action = refunds.approve
  scope = tenant-A, amount threshold, SoD, approval expiry

Refund Worker:
  action = refunds.execute
  authority = approved transaction id and bound payload
  credential = narrowly scoped payment adapter identity
~~~

Workers must never treat `approved=true` in a queue as permission. They must verify **job provenance, approval, transaction scope/version, active authority, and idempotency**, even if Orders API previously checked roles.

## 16. Role/Permission Policy Data: Who Can Grant, Edit, and Revoke?

An often-overlooked flaw: teams define ultra-fine roles while letting **a single person edit the role catalog, self-grant memberships, and self-approve access requests**. That is control-plane privilege escalation.

### Policy Assets Requiring Protection

| Asset | Read Access | Edit / Approve Access | Risk If Compromised |
| --- | --- | --- | --- |
| Permission catalog | Reviewers, developers per duty | Policy owner/security approval | Adding dangerous actions to common permissions |
| Role definitions | IAM/app owners, auditors | Role owner, review workflow | "Viewer" accidentally receives export/admin rights |
| Role hierarchy | IAM/policy owners | Change review and impact analysis | Sensitive privileges cascade down broadly |
| User/tenant grants | Scoped tenant/app owners | Authorized grant admins, approvers | Self-granting / cross-tenant privilege escalation |
| Relationship graph | Scoped app/data owners | Resource owners/share approvers | Self-assigning ownership of sensitive resources |
| Attributes | Corresponding attribute authority | Trusted sources (HR/tenant registry/DB) | Callers self-assert clearance/region/tenant |
| PDP configuration | Platform/security | Change-controlled deploys | Default allow or unexpected policy conflicts |
| PEP runtime config | App/platform owners | CI/deployment approvals | Disabling middleware on legacy routes |
| Audit | Authorized security/auditors | Appropriate immutable/tamper-evident policy | Concealing self-approvals or privilege grants |

### Separate "Permission to Modify Permissions"

**accounts.role.assign** can be far more dangerous than reading business data. For administrative roles, restrict who may:

- Create new roles.
- Add permissions to widely used roles.
- Assign roles to themselves.
- Add themselves as owners/approvers.
- Alter policy overrides or emergency paths.
- Edit/delete logs recording privilege grants.

**Administrative permissions also require action/resource/scope/condition**, e.g., allowing tenant A admin to assign approved SupportAgent roles inside A, without assigning GlobalSystemAdmin or touching memberships in B.

### Default Rights After Adding Permissions

When adding **reports.raw_data.export**, the new permission **must not silently land in legacy Viewer roles** via wildcard mappings like **reports.\***. Permission catalogs need **review owners, versioning, backward-compatibility checks, and release tests** to prevent silent privilege expansion.

## 17. Time-Bound Grants: JIT, Expiry, Caching, and Revocation

Role explosion partly comes from temporary exceptions: **AdminForToday**, **TemporaryAnalyst**, **SupportForCustomerX**. When exceptions are temporary, manage them via **time-bounded scoped grants** instead of permanent roles.

~~~yaml
grant:
  id: grant-742
  subject_ref: operator-17
  permission: service.restart
  resource_scope:
    environment: production
    service: payments-api
  purpose_ref: incident-203
  approved_by: oncall-lead-4
  valid_from: "2026-12-03T09:00:00Z"
  expires_at: "2026-12-03T09:30:00Z"
  max_uses: 3
  status: active
~~~

This grant is an **illustrative record**, not proof that a PEP checks expiry or usage counts. If **max_uses** requires enforcement under concurrency, use atomic counters/transactions; if operators can tamper with clocks or the grant store, limits can be bypassed.

### Lifecycles to Manage

1. **Request/approval:** who requested, who approved, and why.
2. **Effective grant:** is the role/permission actually active in PEP/IAM?
3. **Usage:** used for which action/resource/window?
4. **Expiry/revocation:** when expired or roles change, how are old sessions/tokens blocked?
5. **Reconciliation:** compare intended policy against effective grants across apps, DBs, KMS, and cloud.
6. **Review/cleanup:** who owns dormant/temporary grants lacking ongoing justification?

### Authorization Caches and Role Changes

If the API caches **user-17 can read order-101** for one hour and the user's role is revoked after one minute, the cache may continue permitting until TTL unless invalidated or rechecked.

Authorization cache keys must bind **subject, action, resource, tenant, decision-governing context attributes, policy/grant versions, and validity**. Depending on design, use **short-lived capabilities** or **online permission lookups** for high-risk actions. Never claim instant revocation while runtime accepts unvalidated long-lived bearer tokens/Permits.

### Which Privileges Should Be Standing vs. JIT?

| Privilege Type | Recommended Granting Approach |
| --- | --- |
| View summaries of assigned orders | Business role + relationship/tenant checks |
| Approve refunds above threshold | Role with conditions/transaction approval, reviewed |
| Export full PII | Scoped/JIT grant with approval/purpose, projection controls |
| Production emergency restart | JIT grant per incident/service/expiry |
| Modify IAM/KMS policies | Privileged workflow, SoD, and strong logging |
| Worker reading job datasets | Narrow workload role + per-job execution authority |

These recommendations do not replace your organization's threat model. Verify that **privilege duration matches need**, revocability works, and blast radius stays bounded upon principal compromise.

## 18. When Overly Fine Models Create New Problems

**Permission explosion** is the opposite failure mode: teams mint a permission for every button, field, row, and version without stable grouping or semantics.

### Counterproductive Side Effects

- **Hard-to-review policies:** thousands of permissions lacking clear impact descriptions.
- **Conflicting rules:** role permits update, resource policy denies, field policy allows, apps pick precedence ad hoc.
- **Grant drift:** new actions omitted from legitimate roles or accidentally bundled into common ones.
- **Performance:** N+1 PDP lookups on big lists, expensive graph traversals.
- **Availability:** policy outages stall operations due to excessive network coupling.
- **UX:** thousands of permission checkboxes confuse tenant admins about what they are granting.
- **Schema coupling:** tying permissions straight to DB column names impedes migrations.
- **Unreadable audits:** inability to connect technical actions back to business intent or asset owners.

### Finding the Right Granularity Balance

1. **Start from business actions and affected data**, not individual endpoints.
2. **Split permissions** when two actions differ in approver, impact, sensitivity, or conditions.
3. **Group permissions** when always granted together, sharing owner/risk without over-privileging.
4. **Use resource scopes or relationships** instead of per-object/project/tenant roles.
5. **Use attribute conditions** for amounts, states, purposes, and expirations.
6. **Use projections/field allowlists** rather than dedicated permissions for every meaningless column.
7. **Separate control-plane capabilities** from data-plane usage rights.
8. **Test and measure effective permissions**; simplifying role names must never unexpectedly flip Permit/Deny.

### Heuristic for Deciding Whether to Split a Permission

| Question | If Yes |
| --- | --- |
| Do the two actions carry different security consequences? | Split or attach distinct policy obligations |
| Should one group access A without accessing B? | Use distinct permissions or separate scopes/conditions |
| Do A and B rely on different authorities/approvals? | Do not merge blindly |
| Do they differ only by tenant/project ID? | Usually use scoped grants, not distinct roles |
| Do they differ only by amount/state/time? | Use conditions backed by trusted attribute sources |
| Do they differ only by a PII field and access duty? | Use projections/field-level actions appropriately |
| Does the permission only represent a UI button with no unique side effect? | Consider not creating a new permission |

## 19. Role Engineering: Eliminating Duplicates, Standardizing, and Curbing Exceptions

**Role engineering** defines business-aligned role sets grounded in responsibilities, permissions, resources, and risk controls. Approaches can combine:

- **Top-down:** interview business/data owners; define duties, divisions of labor, SoD, and actions needing approval.
- **Bottom-up:** analyze existing grants, actual usage, resource inventories, and privilege patterns to find repeated clusters.
- **Hybrid:** use usage data to propose roles while letting policy owners and business stakeholders **approve semantics and consequences**.

**Automated role mining** is only a suggestion tool. That users exercised a privilege repeatedly **never proves they should keep it**; existing grants often contain overpermission, compromised accounts, legacy exceptions, or logging gaps.

### Role Catalog Normalization Process

1. **Collect effective grants:** not just direct group memberships; include inheritance, nested groups, policy conditions, tenant-scoped roles, IAM, DB/KMS, and delegated rights.
2. **Define permission catalog:** name by business action, resource, and impact.
3. **Classify roles:** baseline, business, narrow resource, privileged, JIT, workload, legacy.
4. **Analyze overlap:** roles sharing nearly identical permissions and approval owners may consolidate.
5. **Extract dynamic attributes from role names:** tenant, project ID, assignments, amounts, expiry, purpose.
6. **Run impact analysis:** who **gains** or **loses** privileges under remapping; prioritize reviewing sensitive permissions.
7. **Design new roles/permissions:** owner, description, scope, action, expiry, grant conditions, SoD, and test cases.
8. **Run old and new policies in parallel** in a controlled environment; catch decision diffs before cutover.
9. **Migrate by scope:** never enable allow-all or temporary admin to paper over compatibility issues.
10. **Retire legacy roles and grants:** set deadlines, deprecations, revocations, audits, and exception-handling guides.

### Example: Refactoring Bloated Roles

Suppose 12 roles exist:

~~~text
Support_A_Read
Support_B_Read
Support_C_Read
Support_A_Note
Support_B_Note
Support_C_Note
Support_A_PII
Support_B_PII
Support_C_PII
Support_A_TempManager
Support_B_TempManager
Support_C_TempManager
~~~

If the roles share identical semantics across tenants, consider:

~~~text
Role definitions:
  SupportReader -> orders.summary.read
  SupportEditor -> orders.summary.read, orders.note.update
  PrivacyReviewer -> orders.pii.read

Scoped grants:
  user-1: SupportEditor @ tenant A, condition assigned_to
  user-2: SupportReader @ tenant B
  user-3: PrivacyReviewer @ tenant C, expiry/approval

Temporary delegated access:
  incident-scoped grant @ tenant A, 30-minute expiry, no admin wildcard
~~~

**Never count 12→3 and declare victory.** If the new **SupportEditor** role grants `orders.note.update` to someone who previously only had read rights, that is privilege expansion. Compare **effective permissions per principal–action–resource–context** before and after, and verify old exceptions do not persist past expiration.

### Evaluating Overbroad or Overly Narrow Roles

| Role | Problem | Options to Consider |
| --- | --- | --- |
| GlobalAdmin | Access across all tenants and control plane | Scope/privileged workflows, JIT/SoD |
| TenantViewer_123 | Tenant embedded in role name | Generic Viewer role + tenant grant |
| Order101Reader | Resource instance embedded in role name | Relationship/resource grant |
| AllSupportAllPII | Merges viewing tickets and full PII | Support role + separate PII permission/projection |
| TemporaryProdFixer | Temporary privilege became standing | JIT grant with TTL and owner |
| ReadBillingAndApproveRefund | Two duties with differing risk/SoD | Separate request/approve/execute rights |
| Many tiny button roles | Catalog unmanageable | Merge actions sharing impact/approvers |

## 20. Safe Migration: Shrinking Roles Without Unintended Decision Changes

Migrating from `if role == Admin` or hardcoded role proliferation to a PDP/hybrid RBAC is more than renaming privileges. It is a **security-critical** change that can silently widen access.

### Step 1 — Record Decision Baseline

Create a test matrix containing:

~~~text
subject, action, resource_type, resource_id,
tenant, relationship, resource_state,
context, current_policy_version,
old_decision, new_expected_decision, approval_owner
~~~

Note that baseline data may contain **overbroad legacy permissions**. Thus `old_decision=Permit` is not automatically right. Data owners/security must decide **which Permits to keep**, **which to revoke**, and **which Denies to preserve or adjust**. Include synthetic principals, resource states, and unauthorized paths.

### Step 2 — Explicit Permission-Change Rules

Example:

| Change | Goal | Verification Gate |
| --- | --- | --- |
| Split `orders.read` into summary/PII | Limit data exposure | Legacy Viewers do not inherit PII during migration |
| Replace per-tenant roles with scoped grants | Reduce role count | Never widen tenant scope or union memberships |
| Replace per-object roles with relationship store | Support projects/documents | Ownership and inheritance match approved policy |
| Split `refunds.manage` | SoD request/approve/execute | Nobody can self-approve transactions against policy |
| Convert admin wildcards to JIT | Cut standing privileges | Legitimate ops paths have runbooks and emergency access |
| Add worker policies | Stop async bypasses | Old queue events, replays, in-flight jobs cannot bypass guards |

### Step 3 — Bounded Shadow Evaluation

~~~text
Request arrives
  -> Enforce CURRENT policy at PEP
  -> Evaluate NEW policy in shadow mode (log outcome only)
  -> Compare results using safe metadata
  -> Classify diffs: intended tightening / intended expansion /
                    suspicious expansion / regression / unknown
  -> Review by policy/resource owner
  -> Deploy staged enforcement after approval
~~~

**Shadow results must create zero side effects** and never open access just because the new policy returned Permit. Avoid logging PII/tokens in comparison logs; use ACL-protected principal/resource references and correlation IDs. New policies may need additional attributes; when missing in historical data, log **Unknown** rather than defaulting to Permit.

### Step 4 — Cutover Without Bypass Windows

- Ensure **every API/worker/cron/legacy path** enforces appropriately.
- Never allow "if new policy fails, fall back to `role=Admin`" unless a dedicated, reviewed recovery mechanism exists that does not blindly widen access.
- Use **versioned policy deployments and canary/rollbacks**, ensuring rollbacks do not reintroduce known severe flaws without risk sign-off.
- Post-cutover, audit **effective grants**, revoke old roles, and invalidate caches/sessions per policy.
- Monitor Deny spikes, legitimate traffic regressions, and permission expansions; never "quick-fix" with wildcard grants.

### Policy Versioning and Compatibility

If legacy clients depend on **orders.manage**, a temporary **migration mapping** may be needed:

~~~text
Legacy permission: orders.manage
New actions:
  orders.summary.read
  orders.note.update
  orders.owner.reassign
  orders.export

Do not automatically map orders.manage -> all new actions.
Mapping must reflect approved scope and impact.
~~~

Each new action requires deciding who gets it. When old role intent is unclear, favor **blocking unreviewed sensitive actions** and building a transition path rather than assuming backward compatibility means full privilege.

## 21. Permission Model Quality Metrics and Residual Risk

Measuring role explosion requires evaluating both **complexity** and **effective privileges**.

| Metric | How Measured / Observed | Limitations |
| --- | --- | --- |
| Total role definitions | Roles with distinct governance and versions | Many roles may be valid in multi-domain systems |
| Role duplication ratio | Share of roles with similar permission sets in the same context | Identical sets with differing approvers/risk may still merit separation |
| Scoped-grant adoption | Share of dynamic privileges modeled via scopes/grants vs. role names | Wrongly sourced scopes remain bugs |
| Direct-user exceptions | Individual grants outside the role catalog | Valid if JIT with clear owner/expiry |
| Standing privileged grants | Sensitive rights lacking TTL/justification | Misses indirect grants or admin-creation workflows |
| Stale grants/expired roles | Privileges still active past need | Must measure at PEP/IAM, not just DB catalog |
| Effective permission expansion | Newly Permitted principal/action/resource tuples beyond approval | Limited by test/inventory scope |
| Policy decision coverage | Asset paths holding PEPs and test cases | 100% of known paths does not prove zero shadow paths |
| Cross-tenant denial correctness | Unauthorized requests blocked at target resource | Finite tests; verify caches/search/exports too |
| Legitimate Permit success | Valid actions still succeed | Cannot trade away all availability to shrink roles |
| Change-review latency | Time to grant/edit/revoke accurately | Excessive controls can overburden workflows |
| Policy evaluation latency | PEP/PDP/cache impact on critical flows | Optimizations must never drop scope or fail-secure |

### Do Not Treat Metrics as Goals Replacing Security

~~~text
Bad objective:
  Cut role count from 500 to 10 by letting every Viewer read all data.

Better objective:
  Cut duplicated role definitions and standing exceptions
  WHILE preserving/tightening proper scope, reducing overpermission,
  introducing zero unintended Permits on sensitive actions,
  and keeping valid workflows functional.
~~~

**Role duplication** metrics should compare **permission semantics and conditions**, not just permission names. Two roles sharing direct permissions yet differing in **resource scope, approval owner, or SoD** should not be merged blindly.

## 22. Permission Granularity Design Review Process

When proposing a new role, action, or condition, walk through these steps:

1. **Define the user task:** who needs to do what, on which resource, for what purpose, with what impact?
2. **Classify assets:** data, money, admin rights, exports, keys, and blast radius.
3. **List subject classes:** users, services, workers, admins, tenant members, external partners.
4. **Inventory trust boundaries:** APIs, Gateway, services, DB, queues, search, files, control plane.
5. **Select action granularity:** fine enough to separate impacts/approvals without minting a meaningless permission per UI widget.
6. **Select scopes and relationships:** tenant, project, owner, assignment, resource, dataset, environment; verify sources of truth.
7. **Select conditions:** state/amount/purpose/time/risk, MFA/SoD/audit obligations.
8. **Review role catalog:** does the new permission belong to an existing duty, or does it create wildcard/hierarchy expansion?
9. **Define policy conflicts/defaults:** Deny/NotApplicable/Indeterminate handling, inheritance/overrides.
10. **Place PEPs near side effects:** not merely UI hiding or Gateway checks.
11. **Inspect implementation:** DB/IAM/KMS roles, query filters, field projections, async worker authority, cache scopes.
12. **Build test matrix:** Permit, Deny, edge cases, role/tenant changes, races/failures, direct/legacy paths.
13. **Record owners/ADR:** who grants, who reviews, grant retention, migration, performance, and rollback.

### Questions When a New Role Is Proposed

| Question | How to Interpret |
| --- | --- |
| Does it differ from existing roles by actions or only scope? | If scope only, use scoped grants instead of a new role |
| Does it exist only for one order/project? | Consider ReBAC or resource grants |
| Does it last only until an incident ends? | Use JIT/expiry, not a permanent role |
| Does it separate PII viewers from summary viewers? | Dedicated permission/projection per sensitivity |
| Can it alter roles/policies? | Enforce privileged governance/SoD |
| Does the new privilege touch external providers/KMS? | Needs executor PEP and narrow workload grants |
| Is this role granted via a parent role? | Review effective permissions and inheritance impact |
| What if the policy engine is unavailable? | Fail secure for protected actions |

### Technical Acceptance Invariants

| Code | Invariant | Verification Point |
| --- | --- | --- |
| A01 | Only verified principals carry authority | IdP/session/workload authn |
| A02 | One permission never auto-expands to other actions | Action-specific PEPs |
| A03 | Tenant grants never access another tenant | Resource tenant lookups and data layer |
| A04 | Roles never replace resource ownership/relationship checks | Business PEPs/relationship stores |
| A05 | Fields outside projection/update allowlists are never exposed/edited | Serializers, repositories, data APIs |
| A06 | Approvals/JIT/SoD are scoped and time-bounded, never self-elevating | Approval stores/control plane |
| A07 | Zero side effects on Deny, missing attributes, or PDP errors | APIs, DB, providers, storage |
| A08 | Stale caches/sessions grant no access beyond revocation windows | Token/authz cache tests |
| A09 | Workers and direct/legacy paths never bypass PEPs | Async executors and runtime inventories |
| A10 | Role hierarchy/wildcard edits produce no unapproved sensitive Permits | Effective policy diffs |
| A11 | Admins editing policies cannot self-grant or self-approve against rules | Role management/audits |
| A12 | Valid Permit flows remain functional within acceptable latency | End-to-end positive tests |

## 23. Role Explosion and Permission Granularity Test Matrix

Tests below use **synthetic data, test principals, tenants A/B/C**, and runtime-like permission sources inside an authorized environment. Never run intentional bypasses or real privilege manipulations in production outside authorized testing procedures.

| Code | Scenario | Must Prove |
| --- | --- | --- |
| P01 | User A holds SupportReader, reads assigned A order summary | Permits right projection with matching audit |
| P02 | User A swaps order ID to B's object | Denied or non-disclosing response, zero B reads |
| P03 | User A self-asserts X-Tenant-Id=B | Resource tenant comes from trusted source, no B access |
| P04 | User belongs to A and B, Support role only in A | Cannot use A's role for Support actions in B |
| P05 | Order ID collides between A and B | Query/permission binding avoids wrong tenant row |
| P06 | User A holds `orders.summary.read` yet requests `orders.pii.read` | Leaks zero PII |
| P07 | Viewer calls raw data export endpoint | Generates no files, jobs, or unauthorized export links |
| P08 | Viewer tries PATCHing owner/tenant with only `note.update` | Field guard denies, DB owner unchanged |
| P09 | Payload includes `is_admin=true` or `approved=true` | Client fields grant zero authority |
| P10 | Service returns raw ORM entity after summary Permit | Serializer/projection leaks zero unauthorized fields |
| P11 | Search API hits B records while user belongs only to A | Leaks zero B hits/counts/facets/highlights |
| P12 | SupportReader role adds PII permission in catalog | Impact review catches unintended privilege rise |
| P13 | Child role inherits new permission from parent role | Effective role diff and approval gate block excess rights |
| P14 | Role hierarchy contains cycle A→B→A | Policy build/review catches or engine handles safely per contract |
| P15 | Two similarly named roles differ in permissions/scope | Access review sees distinction, avoids blind merge |
| P16 | Role with same permission granted in A and B | Scoped grants remain independent; revoking A keeps valid B |
| P17 | Per-order role converted to ReBAC viewer relation | Object-specific rights, not project/tenant-wide |
| P18 | Private document override blocks inherited viewer | Graph policy enforces restriction |
| P19 | Stale relationship cache after user removed from project | Recheck/invalidation meets approved revocation window |
| P20 | User tries adding self as owner via share endpoint | Denied ownership change / self-grant |
| P21 | Project in A references document in B | No unauthorized cross-tenant inheritance |
| P22 | Read-permitted caller lacks share/public link rights | Creates no links or secondary grants |
| P23 | Refund requester tries approving own transaction | SoD enforced transactionally |
| P24 | Eligible approver exceeds amount threshold | Condition/approval blocks over-limit |
| P25 | Approved refund has amount/resource altered before execution | Executor rejects or demands re-approval |
| P26 | Refund worker receives forged approval in queue | Verifies provenance/scope/authority, never calls provider |
| P27 | Job retries repeatedly after provider timeout | Idempotency/reconciliation prevents duplicate refunds |
| P28 | Single API route dispatches multiple actions | Action-specific checks block over-privileged calls |
| P29 | Legacy v1 API still authorizes by coarse role | Cannot bypass new PEP or is intentionally retired |
| P30 | Direct internal service calls repository bypassing controller | Data/service PEP and workload grants block out-of-scope access |
| P31 | **Admin** role sent via unverified header | Self-asserted role ignored |
| P32 | Validly signed JWT with wrong issuer/audience/expiry | Establishes neither principal nor rights |
| P33 | PDP returns Deny | Zero side effects in DB, queues, payments, storage |
| P34 | PDP returns NotApplicable | Never turns into Permit |
| P35 | PDP returns Indeterminate, times out, or lacks attributes | Fail secure, proper errors/monitoring |
| P36 | Unfulfilled MFA/dual-approval obligations | Sensitive action not executed |
| P37 | Cached read Permit reused for delete | Cache scope/action blocks reuse |
| P38 | A's Permit reused for colliding resource ID in B | Cache grants zero cross-tenant access |
| P39 | Grant expired while token/session stays active | PEP enforces defined validity/revocation |
| P40 | User role changes while keeping old cookie | Old permissions do not outlive revocation contract |
| P41 | Operator with JIT `service.restart` tries editing KMS key policy | Grant scope/action blocks unrelated privilege |
| P42 | JIT grant expired | Protected action no longer executes |
| P43 | Tenant A admin tries assigning global admin | Role management PEP blocks escalation |
| P44 | Admin tries self-granting and self-approving PII export | SoD/workflow blocks unauthorized self-elevation |
| P45 | Viewer role auto-receives new permission via wildcard | Permission release gate catches unexpected Permit |
| P46 | SCIM/group mapping renames role | Neither drops valid rights nor grants wrong ones |
| P47 | CI/service identity tries calling another tenant's resource | Workload authn and resource PEP block |
| P48 | DB runtime role tries reading unassigned table/tenant | Effective DB grants/RLS/queries restrict |
| P49 | KMS sign grant used for decrypt | Action-specific IAM/KMS policy denies |
| P50 | Resource changes owner after check yet before write | Transaction/version/PEP blocks stale Permit |
| P51 | User has folder view access yet child is private | Inheritance/override behaves properly |
| P52 | Permitted report export with A's summary projection | File contains only right fields/tenant, private ACL, TTL |
| P53 | Download URL used by different user/tenant | Download PEP/capability policy enforces properly |
| P54 | Shadow new policy Permits while current policy Denies | Shadow causes zero side effects or access |
| P55 | Migration converts per-tenant roles to scoped grants | Effective permission diff shows no unintended expansion |
| P56 | Migration splits `orders.manage` into granular actions | Does not auto-grant `refunds.execute/export.pii` to old roles |
| P57 | New permission lacks owner/risk/description | Catalog review/CI gate fails rather than silently enabling |
| P58 | Missing or wrong-typed resource attribute | Never evaluates condition as true due to missing context |
| P59 | Tenant creates excessive relationship edges causing overload | Quotas/limits and fail-secure policy match risk |
| P60 | Valid request under new roles/scopes post-migration | Permit succeeds cleanly without mass false Denies |

### Testing Outcomes Beyond HTTP Status Codes

**An API returning 403 after placing a refund in the queue or an export file in a bucket is a failure.** For every Deny/Indeterminate test, confirm:

- **Database:** owner, tenant, amount, status, grants, relationships, and audits untouched illegally.
- **Queue/worker:** zero unauthorized jobs, and no job capable of slipping past execution guards.
- **Payment provider:** zero bad financial requests or duplicate side effects.
- **Storage:** zero unauthorized reports/files/links; old URLs obey expiry/revocation.
- **KMS/IAM:** zero unauthorized key usage, role grants, self-approvals, or policy updates.
- **Cache/search:** zero B results or metadata returned to A, even when cached.
- **Logs/DLQ:** zero sensitive leakage inside policy errors or test logs.

**Positive tests are also mandatory.** A "Deny everything" config passes negative tests while breaking Support, Billing, and Operations. When adjusting granularity, prove permitted flows still work within defined latency/SLAs.

### Intentional Mutation Testing

Verify policies by **mutating one attribute at a time** while holding other inputs constant:

~~~text
Baseline:
  Subject = U17 with SupportAgent in A
  Resource = Order101 tenant A, assigned_to U17
  Action = orders.note.update
  Field = shipping_note
  Decision = Permit

Mutations:
  tenant A -> B
  resource assigned_to U17 -> U18
  action note.update -> owner.transfer
  field shipping_note -> payment_status
  role SupportAgent -> no role
  grant expiry valid -> expired
  resource state editable -> locked

Each mutation altering a critical condition must be re-evaluated;
where policy expects Deny, zero side effects occur.
~~~

For ABAC, test **missing, wrong-typed, stale, and conflicting source attributes**, plus attacker-controlled inputs. For ReBAC, test **revoked relations, inheritance, cycles, private overrides, and cross-tenant references**. For RBAC, test **parent/child roles, wildcards, default roles, role mappings, and direct grants**.

### Testing Migration with Decision Diffs

~~~text
For each approved scenario S:
  old_decision = evaluate_old(S)
  new_decision = evaluate_new(S)

  if new_decision == Permit and old_decision != Permit:
      require explicit review of privilege expansion

  if old_decision == Permit and new_decision != Permit:
      verify intended tightening or functional regression

  if new_decision is Indeterminate/NotApplicable:
      ensure protected action is not executed
~~~

**Never treat the old policy as absolute truth.** Legacy policies might have been buggy. Decision diffs surface changes, while **data/security owners** decide expected results from business invariants and threat models.

## 24. Practical Exercise: Redesigning a SaaS Suffering Role Explosion

### Hypothetical Context

A SaaS platform named **CommerceHub** serves tenants A, B, and C across Orders, Tickets, Billing, Reports, and Platform Administration.

The system has accumulated **318 roles** over two years:

- 120 per-tenant roles, such as **Support_A**, **Support_B**, **Support_C** with sub-roles;
- 90 per-project roles, such as **Project_101_Viewer**;
- 48 temporary incident roles, many lacking expirations;
- 40 reporting roles capturing combinations of CSV columns and regions;
- 20 admin/approval roles split by monetary tiers and environments.

Numbers are **hypothetical for this exercise**, not statistics from a real business. The team wants to shrink down to **under 20 roles** by creating **Member**, **Manager**, and **SuperAdmin**. Meanwhile, the following bugs were discovered:

1. Backend checks only **role=Support** and returns the entire order object, including email, address, and payment reference.
2. Tenant ID comes from **X-Tenant-Id** in the request; several services do not reconcile it against order ownership.
3. **PATCH /orders/:id** binds the full JSON payload to the ORM entity, allowing changes to owner and `payment_status`.
4. **Support_A_Project101_Viewer** roles are auto-generated whenever users join projects.
5. **ReportingViewer** can generate raw CSV datasets across all tenants because export rights were inherited from **Viewer**.
6. **BillingManager** can request, approve, and execute refunds; no per-transaction SoD exists.
7. Refund worker reads **approved=true** from the queue and uses broad merchant credentials.
8. **Manager** can assign roles to any user and self-assign **SuperAdmin**.
9. Every admin exception uses a role named **TempAdmin** with no TTL.
10. After users leave the org, the PDP cache keeps serving Permits; a v1 API still accepts legacy roles.
11. Search API filters tenant after computing total counts/facets, risking cross-tenant metadata leaks.
12. CI/deployment service account can update the policy catalog; new roles receive wildcard permissions unreviewed.

**Business goal:** users work smoothly within their proper scope and roles; tenant A cannot read/edit B's data; summary viewers cannot read PII, export, or refund; temporary privileges expire; complexity drops **without loosening privileges**.

### Part A — Role Inventory and Permission Taxonomy

Inventory existing roles and divide them:

| Current Group | What Should Remain a Role? | What Should Move to Scope / Condition? |
| --- | --- | --- |
| Per-tenant Support | SupportReader, SupportEditor by duty | Tenant, assigned orders, purpose |
| Project-specific Viewer | ProjectViewer if general responsibility | Project/document relationship, resource ID |
| Temporary Admin | PrivilegedOperator or incident responder | Incident scope, service, TTL, approver |
| Projection Reporting | ReportingAnalyst, PrivacyReviewer | Projection, dataset/tenant, approval |
| Tiered Billing | RefundRequester, RefundApprover, PaymentExecutor | Threshold, approval state, payload/version |
| App Administrator | TenantRoleManager, PlatformOperator by duty | Tenant, resource, assignable roles, SoD |

**Task:** define a permission catalog for at least **12 actions**. Each permission needs an owner, resource type, sensitivity, mandatory scope, conditions, obligations, and version. Never use overly coarse permissions like **all.manage** without separate justification and governance.

### Part B — Hybrid RBAC–ABAC–ReBAC Design

Propose a grants table:

~~~yaml
subject_grants:
  - subject: user-17
    role: SupportEditor
    scope: tenant-A
    conditions:
      - assigned_to_subject
  - subject: user-17
    role: ProjectViewer
    scope: project-101
    conditions:
      - relation_is_active
  - subject: user-42
    role: RefundApprover
    scope: tenant-B
    conditions:
      - transaction_amount_within_approved_threshold
      - requester_is_not_approver
  - subject: operator-9
    permission: service.restart
    scope: production/payments-api
    expires_at: "2026-12-03T09:30:00Z"
    approved_by: incident-approver-2
~~~

Values are illustrative; real **tenant/project/role assignments must come from authoritative sources**. Never let callers edit a YAML grant and have the server honor it as authority.

**Task:** draw a PEP/PDP diagram backed by **role catalog, tenant/resource registry, relationship store, approval service, and workload IAM**. Identify checkpoints when a user moves projects or tenants.

### Part C — Permission Matrix for Contested Actions

Fill in **Permit/Deny/Requires approval** with rationale:

| Actor | Action | Resource / Scope | Condition |
| --- | --- | --- | --- |
| SupportReader in A | orders.summary.read | Order 101 in A, assigned | Assignment exists |
| SupportReader in A | orders.pii.read | Order 101 in A | Lacks PrivacyReviewer grant |
| SupportEditor in A | orders.owner.reassign | Order 101 in A | Holds note-edit role, lacks transfer right |
| ProjectViewer of P1 | documents.read | Document in P2 | No relation to P2 |
| RefundApprover in B | refunds.approve | Refund self-requested by same user | Violates dynamic SoD |
| RefundApprover in B | refunds.approve | Valid B refund, under limit, requested by another | Approval state holds |
| PaymentExecutor worker | refunds.execute | Approved job matching order/amount/version | Active workload and execution authority |
| ReportingAnalyst in A | reports.summary.create | Dataset A, summary projection | Valid scope and purpose |
| ReportingAnalyst in A | reports.raw_pii.export | Dataset A | Lacks PrivacyReviewer/export grant |
| TenantRoleManager in A | accounts.role.assign | User in B | No rights in tenant B |
| TenantRoleManager in A | accounts.role.assign | Self, global SuperAdmin | Escalation blocked |
| Operator with JIT restart | policies.update | Global policy catalog | JIT grants only service.restart |

**Mandatory point:** explain why **the same person can hold a valid role** yet still lack permission on a specific action/resource. Expand the matrix with expired tokens, offboarded tenants, and ownership-transferred resources.

### Part D — Uncovering All Bypass Paths

Map at least:

~~~text
Client -> Gateway -> Orders API / PEP -> Orders DB
Client -> Reports API / PEP -> Export Worker -> Private Storage
Support Portal -> Internal Orders Service -> Orders DB
Refunds API -> Queue -> Refund Worker / PEP -> Payment Provider
Legacy API v1 -> Repository -> Orders DB
Platform Admin / CI -> Role Catalog / IAM
Search API -> Index -> Result Counts/Facets
~~~

On each path:

1. Which **human identity, workload identity, or delegated authority** does the caller hold?
2. Does the PEP know action/resource/tenant or only a coarse role?
3. Are any side effects or data returned **before** the PEP decides?
4. If the PEP times out/returns NotApplicable, what actually happens?
5. If DB/workers are accessed directly, how much do infrastructure grants contain?
6. Do legacy API versions, background tasks, debug paths, or signed URLs drop scope?

### Part E — Executing a Safe Migration

Design at least three phases:

- **Prepare:** inventory rights and assets, role mining, trusted attribute sources, permission taxonomy, baseline tests, SoD review.
- **Shadow:** enforce old policy while running new policy in comparison-only mode; classify intended tightening, intended expansion, regressions, and unknowns; approve any sensitive expansion.
- **Enforce & retire:** canary by tenant/role, verify effective access/side effects, close v1 bypasses, revoke old grants, expire caches/tokens, monitor errors.

**Task:** establish release gates ensuring **zero unexpected Permits on sensitive data/capabilities**, while authorized users keep completing duties. Never set arbitrary role-count targets without evaluating effective permissions and operational costs.

### Part F — Test Plan

Pick at least **18 cases from P01–P60**, mandating:

- **Cross-tenant** via object IDs and self-asserted headers.
- **Field-level** and projection-level PII.
- **ReBAC** inheritance/private overrides and revoked memberships.
- **Role hierarchy** introducing a new permission causing unexpected Permit.
- **Dynamic SoD** on the same refund transaction.
- **Workers** receiving forged jobs and **direct/legacy routes**.
- **PDP timeouts**, NotApplicable/Indeterminate, and stale caches.
- **Self-granting**/admin escalation/JIT expiry.
- **Policy migration** with decision diffs.
- **At least three valid Permits** across Support, Billing, and Reporting.

Each case must record **principal/action/resource/context**, policy version, expected decision, PEP point, proof of zero unauthorized side effects in DB/queue/payment/storage, and bug owner if failures occur.

### Part G — Selecting an Architecture Option

| Option | Description | Advantages | Limitations |
| --- | --- | --- | --- |
| **A — Three roles Member/Manager/SuperAdmin** | Collapses everything into broad roles | Simple naming and UI | Over-privileges; cannot express tenant/resource/field/SoD |
| **B — Standardized RBAC + scoped grants + ABAC/ReBAC** | Stable business roles, specific actions, conditions/relations, full PEPs | Stops role explosion while keeping granularity | Adds attribute sources, policy tests, and reviews |
| **C — B + isolation/JIT in sensitive zones** | Isolates credentials/runtime/tenant zones and privileged operations | Shrinks blast radius for high risk | Higher IAM, operational, latency, and complexity costs |

**Exercise recommendation:** use **B** as baseline, considering **C** for sensitive data or high-value transactions per threat model. **A** fails if it cannot constrain permissions by resource/tenant, even with only three roles.

**Passing criteria:** the new model has **fewer, clearer duty roles without broadening unapproved privileges**; object/tenant entitlements, field-level actions, SoD, and executor PEPs are all verifiable. Every Permit-increasing change has an owner and risk sign-off, rather than treating role reduction as an end in itself.

## 25. Sample Architecture Decision Record (ADR)

~~~text
ADR-SEC-AUTHORIZATION-GRANULARITY-008
Title: Reducing role explosion while preserving permission granularity

Context:
  Multi-tenant Orders/Billing/Reporting SaaS has per-tenant/project
  roles, temporary admin roles, wildcard permissions, API/worker/legacy
  paths, and hard-to-review role inheritance.

Goal:
  Only the right subject performs actions on resources/tenants
  within valid context and expiration; zero unexpected Permits from
  reducing role count, zero PEP bypasses.

Assets:
  Orders/customer PII, refunds, reports/exports,
  membership/role catalogs, DB/KMS credentials,
  approval workflows, and audits.

Threat model:
  Cross-tenant BOLA/IDOR; user self-asserted role/tenant;
  field-level mass assignment; inherited wildcards;
  stale caches; confused deputy in workers;
  self-grant/SoD bypass; PDP timeouts/attribute spoofing.

Invariants:
  A01-A12: identities must be verified; action, resource, tenant,
  field/projection, state, and obligations hold;
  zero side effects without valid Permit;
  no unintended expansion during role/policy edits.

Alternatives:
  A. Collapse to a few broad roles, authorization at Gateway only.
  B. Stable duty-based role catalog + business-action permissions +
     scoped grants + ABAC/ReBAC for tenant/owner/relation/state +
     executor PEPs.
  C. B plus JIT/isolated credentials/tenant zones for high-blast-radius
     assets or operations.

Illustrative decision:
  Choose B as baseline; apply C per risk assessment.
  Omit tenant/project IDs from role definitions when they are
  merely dynamic grant scopes.
  Split read-summary, read-PII, note-update, export,
  refund-request, approve, execute, and admin grant management.
  Source roles and attributes/relations from trusted authorities.
  Bind approvals/SoD/JIT to resource, amount, action, and expiry.
  Guard API, worker, and legacy/direct paths appropriately.
  Constrain runtime principals via DB/KMS/storage IAM.
  Produce side effects only on scoped Permit with met obligations.

Policy governance:
  New permissions default to ungranted with owner/risk/description.
  Role hierarchy/wildcard changes require effective-grant diffs.
  Control-plane grant/policy edits are approved and audited.

Migration:
  Inventory -> policy taxonomy -> shadow evaluation
  -> data owner diff review -> staged enforcement
  -> retire legacy roles/APIs -> verify effective access.
  Never fall back to allow/admin to avoid regressions.

Trade-offs:
  Added attribute/relation stores, scoped grant schemas,
  PDP/PEP logic, performance tuning, caching, and monitoring.
  Higher testing cost in exchange for fewer duplicate roles
  and reduced standing overpermission.

Residual risks:
  Wrong source attributes or relationships;
  shared PDP/IdP failures, stale caches, token revocation windows;
  powerful control-plane principals, uninventoried paths;
  out-of-scope workload credentials from IAM drift.

Evidence:
  Effective permission matrix, role/permission catalogs,
  policy source versions, grants, ABAC/ReBAC rule tests,
  P01-P60 positive/negative cases, shadow diffs,
  IAM/DB/KMS access tests, and end-to-end side effects.

Release gate:
  Zero unexpected Permits on sensitive assets within test scope.
  Legitimate flows still meet requirements.
  All required routes/workers have enforcement.
  Unverified rights/paths have owners and remediation plans.

Owners:
  Business/Data Owners, IAM/Security, Orders/Billing Teams,
  Platform, Data Engineering, and Operations.
~~~

This ADR is an **illustrative template**, not proof that a production environment is secure. Applying it requires adding your **policy engine**, tenant model, role/attribute/relation sources, effective DB/IAM grants, SoD evaluation, performance profiling, rollout, and system-specific test results.

## 26. Acceptance Checklist for Role Explosion and Permission Granularity

### Role and Permission Modeling

- [ ] Every role has a clear **business duty, owner, version, permission set, and review terms**.
- [ ] Avoid creating roles per tenant, project, object, or duration when scoped grants/relationships work.
- [ ] Role catalog distinguishes **baseline business roles, privileged roles, workload roles, and JIT exceptions**.
- [ ] Permissions are named by **action and security impact**, not merely HTTP method or UI button.
- [ ] Differing-risk actions are separated: **summary read, PII read, export, note update, owner transfer, refund approval, and execution**.
- [ ] Permissions are not atomized so pointlessly that reviewers lose sight of business purpose.
- [ ] Role hierarchies check cycles, explicit restrictions, and impact analysis across all inherited permissions.
- [ ] New permissions are never auto-granted to old roles via unapproved wildcards/defaults.
- [ ] Role/permission catalogs have add, edit, deprecate, and revoke workflows; old roles do not linger forever.

### Scope, Attributes, and Relationships

- [ ] Every protected action receives **verified subject, action, resource, tenant, and context** from trusted sources.
- [ ] Resource tenants come from **protected stores/registries**, not client headers alone.
- [ ] Multi-tenant users never have all permissions unioned into a global grant.
- [ ] Scoped grants express **resource/project/tenant/dataset/environment, validity, expiry, and grant owner**.
- [ ] ABAC attributes have authoritative sources, types, versions, and missing/conflicting handling.
- [ ] ReBAC relations have owners, edit rights, inheritance rules, private overrides, and depth/loop guards.
- [ ] Changes to relationships or resource owners re-evaluate stale decisions via expiry/invalidation.
- [ ] Field-level/projection-level policies protect nested JSON, search, facets, exports, and response caches.
- [ ] Resource-instance/row-level guards are never replaced by generic roles.

### PEP, Policy Evaluation, and Failure Behavior

- [ ] Inventoried **Gateway, controllers, services, workers, queues, crons, v1 APIs, admin CLIs, DB, and storage**.
- [ ] Every path to protected side effects has a non-bypassable PEP or proven equivalent control.
- [ ] Only **valid, scoped Permits with all obligations satisfied** execute.
- [ ] Deny, NotApplicable, Indeterminate, timeouts, or missing context produce zero protected side effects.
- [ ] On policy/identity dependency failures, never fall back to global admin/allow-all.
- [ ] DB, KMS, storage, and service accounts hold IAM/grants narrow enough to contain blast radius.
- [ ] Long-running/async actions enforce execution-time authority, provenance, version/expiry, and idempotency.
- [ ] Policy caches and sessions bind subject/action/resource/tenant/context, TTLs, and revocation semantics.
- [ ] Resource tenant/owner/state changes between check and use never apply stale Permits to modified objects.

### SoD, JIT, and Control Plane

- [ ] Refund request, approval, and execution are authorized separately by duty/transaction.
- [ ] SoD checks real actors and payloads, not just two differently named role labels.
- [ ] Temporary privileged grants have scope, TTL, approval, and revocation proof; never become standing access.
- [ ] Tenant admins cannot assign cross-tenant or global roles beyond their authority.
- [ ] Role editors/approvers cannot self-elevate or delete audits outside defined rules.
- [ ] CI/policy deployments enforce source/artifact provenance, approvals, and rollback controls.
- [ ] Break-glass has a dedicated bounded, audited, reviewed workflow—never a permanent bypass flag.

### Migration, Testing, and Operations

- [ ] Role mining undergoes business review, never legitimizing broad privileges merely due to frequent use.
- [ ] Measured **effective grants**, including role inheritance, nested groups, relationships, and direct privileges.
- [ ] Pre-migration test matrix covers principal/action/resource/context with owner-approved expected outcomes.
- [ ] Shadow evaluation neither enforces nor creates side effects; unexpected Permits are reviewed.
- [ ] Cutover includes canaries, permission reconciliation, cache invalidation, policy versioning, and legacy bypass retirement.
- [ ] Policy edits never auto-grant new sensitive permissions via wildcards.
- [ ] Tests cover cross-tenant, field-level, relationships, SoD, JIT, policy timeouts, and concurrency.
- [ ] Tests verify **real reads/writes/side effects in DB/queue/payment/storage**, not just HTTP 401/403.
- [ ] Positive tests cover authorized Support/Finance/Reporting/Operations workflows.
- [ ] Audits log principal, role/grant, action, resource, policy version, decision, and correlation ID without raw secrets/excess PII.
- [ ] Role duplication, standing privileges, unresolved paths, and effective permission expansion have assigned monitoring owners.
- [ ] ADR documents trade-offs among granularity, latency, availability, complexity, threat model, and residual risks.

### Six Release-Gate Questions

1. **If only the tenant ID changes**, can a user read or modify another tenant's resources?
2. **If only the action changes** from `note.update` to `owner.reassign` or `export`, does the role accidentally grant access?
3. **If broad roles are removed in favor of scoped grants**, where could a previously unauthorized user gain new access?
4. **If the PDP or attribute store fails**, does any allow-all path remain?
5. **If workers or legacy APIs are called directly**, do all side effects still hit action/resource controls?
6. **If a principal can edit the role catalog or IAM**, can they self-grant, self-approve, and conceal broad privileges?

Whenever evidence is missing for a critical path, mark it **Unresolved** with an owner and deadline rather than assuming "we use RBAC, so it's secure."

## 27. Self-Assessment Questions and Conclusion

1. What is **role explosion**? Why does a large role count alone not automatically prove a broken authorization model?
2. Distinguish **role, permission, grant, scope, and condition** using a Support agent example.
3. Why does a role named **Support_A_Order101_9AM** usually signal poor modeling?
4. In the 5×6×4×3×4 example, why can so many role combinations arise? Does that equal the real role count?
5. What risks does overly coarse granularity pose for PII, refunds, exports, and IAM administration?
6. What costs and policy bugs can overly fine granularity cause?
7. When is pure RBAC enough, and when should ABAC or ReBAC supplement it?
8. Why does the **Viewer role** not replace order owner/assignee/tenant checks?
9. When ABAC uses amount, purpose, or region, where must these attributes originate?
10. In which scenarios can ReBAC inheritance expose private documents?
11. Why is controlling who may **modify relationships** just as important as controlling who may use them?
12. Why does being Viewer in A and Approver in B not grant both privileges across every tenant?
13. Why can **tenant_id from an HTTP header** never be trusted as final authority?
14. Distinguish **orders.summary.read, orders.pii.read, and orders.export** by security impact.
15. What permissions/field controls does a PATCH endpoint updating both `shipping_note` and `owner_id` need?
16. If a search API filters returned results while `total_count` includes another tenant's data, is access control complete?
17. Why must RefundRequester, RefundApprover, and RefundExecutor be separated across the workflow?
18. In what situations do Static SoD and Dynamic SoD differ?
19. If a JIT grant has a TTL yet old tokens remain accepted, does it meet immediate revocation requirements?
20. Why must **accounts.role.assign** constrain which roles an admin may grant?
21. Role hierarchies cut duplicate permissions, yet what risk arises when editing a parent role?
22. Does a policy engine returning NotApplicable automatically equate to Permit?
23. If the Gateway validates JWTs, why do Orders Service and Refund Worker still need PEPs?
24. How do PEP and PDP differ? What happens if a service ignores Deny from the PDP?
25. If a caller may read an order yet not download export files, how should signed URL links be designed?
26. Why must Permission Caches bind action, resource, tenant, version, and expiry?
27. In role mining, why is frequent historical usage insufficient to prove a privilege should stay?
28. When shrinking 318 roles down to 20, what must be measured besides total role count?
29. Compare **per-project roles** vs. **resource-scoped roles/relations**.
30. When migrating from `orders.manage` to granular actions, why should all new actions not be auto-granted?
31. How should shadow policies handle a newly Permitted case not yet approved by security/data owners?
32. Is a view-only role that can also enable debug mode to dump PII a safe Viewer?
33. Why must engineering teams avoid fixing post-cutover false Denies with wildcard admin grants?
34. What is the blast radius if a worker holds all-tenants DB credentials when its PEP fails?
35. If an API returns 403 yet already enqueued a payment command, does the test pass?
36. What problems persist if a permission catalog is finely detailed while a legacy route skips checks?
37. In a 100-tenant system, can a shared SupportAgent role be kept? What scopes/controls are mandatory?
38. Which approach would you choose to reduce roles while preserving least privilege and performance?
39. How could a role allowed to edit production policies be abused for self-escalation, and what SoD is needed?
40. How do **RBAC+ABAC+ReBAC with well-placed PEPs** support secure defaults, defense in depth, fail secure, and attack surface reduction?

**Key Takeaways:** **Role explosion is never solved by collapsing everyone into a few broad roles.** Roles model **relatively stable responsibilities**; permissions distinguish **actions and consequences**; scopes, relationships, and conditions constrain **resources, tenants, purposes, states, and time**. Design **RBAC simple enough to govern**, add **ABAC/ReBAC when real needs demand**, build non-bypassable PEPs, separate SoD/JIT, and test effective permissions across APIs, workers, DB, storage, and control plane. Reducing complexity **simultaneously with** trimming unnecessary privileges is the goal of **Authorization design** aligned with least privilege, secure defaults, defense in depth, and fail-secure error handling.
