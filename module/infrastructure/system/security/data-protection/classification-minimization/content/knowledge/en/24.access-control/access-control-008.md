# Access request: designing and operating data access requests

An **access request** is a request with a clear identity, purpose, scope, and duration to view, use, or act upon an information asset. In data access control, a request is not simply a message saying “give me database read rights”: it must pass through **need verification, policy evaluation, approval when required, minimal technical provisioning, monitoring, revocation, and revocation verification**.

This lesson belongs to the **Access control** chapter of the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module. The module focuses on designing **data classification and minimization** policies from inventory, sensitivity labels, processing purposes, and sharing scope to **masking, collection limits, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle**. Access requests connect **demonstrated need** with **actual access capability**: granting only the right person, right fields/records, right action, right time, and right usage location.

> **Principle:** Technical permissions do not create valid purposes or processing grounds. Approval does not mean the grantee can view all fields, export all data, keep copies indefinitely, or share into arbitrary environments.

**Learning objectives:** Identify types of access requests and decision makers; design request–decision–grant–use–revoke; build role/record/field/action/purpose matrices; combine RBAC/ABAC/JIT; model policies and workflows; enforce permissions in servers, APIs, SQL, and exports; verify permissions and handle expirations; build test suites, KPIs, scenarios, and checklists.

## 1. What kind of request is an access request?

Within an organization, an access request may be:

- A Support agent needing to view the status of an **assigned order** to assist a customer.
- Finance needing to reconcile transactions within a **specific period**, without needing contact lists.
- An SRE needing to view data-minimized logs while investigating a **single incident**.
- A service account needing to read **aggregates** for reporting, without raw customer records.
- A delivery partner needing to read **delivery details of orders assigned to them**.
- An operations engineer needing to activate temporary access to **restore data in an isolated sandbox**.
- QA requesting permission to download the production database for testing, which can be satisfied using **synthetic fixtures** without production access.

A complete request specifies at least **subject, object, action, purpose, tenant/record scope, field scope, duration, destination, and conditions**. Saying “my team needs customer data to do our work” is insufficient.

### Difference from a data subject access request

`Access request` is also used for a **Data Subject Access Request (DSAR)**, an individual’s request to access data/information about themselves under applicable conditions. Both workflows share verification concerns, yet **are not identical**:

| Attribute | Staff/service/partner access request | Data subject access request |
| --- | --- | --- |
| Requester | Employee, workload identity, vendor. | Individual or authorized representative. |
| Purpose | Performing a defined organizational task. | Exercising access rights under applicable legal conditions. |
| Outcome | Scoped grant, role, session, or API permission. | Appropriate response/data copy over a secure channel, not an admin role. |
| Approval | Data owner, security, manager, risk-based policy. | Privacy/rights workflow evaluating verification, scope, and relevant conditions. |
| Risk | Over-privilege, scope creep, export, holding rights past expiry. | Misidentification, disclosing others’ data, out-of-scope responses. |

This lesson focuses on **access requests to grant permissions for performing work**. If the requester is a customer seeking access to their own data, route to the proper DSAR workflow—never grant `SELECT` on production tables.

## 2. Request, approval, authorization, and provisioning are distinct steps

| Concept | Question | Example |
| --- | --- | --- |
| **Request** | Who wants to do what, on which data, why, for how long? | View order summary on ticket T-57. |
| **Policy decision** | Is it permitted and under what conditions? | `PERMIT_WITH_OBLIGATIONS`: status only, no phone. |
| **Approval** | Does an authority accept this exception/scope? | Data owner approves separate contact-view action. |
| **Provisioning** | Was the grant/role/technical right created matching the decision? | Attach JIT grant with scope and expiry. |
| **Authorization at use** | When calling the API, is the subject still permitted this action? | Gateway checks tenant, assignment, policy. |
| **Revocation** | Once need ends, is the permission genuinely disabled? | Revoke grant, sessions/tokens, and caches. |

**An approved ticket does not prove the actual grant is right.** Conversely, seeing a role in IAM does not prove a valid decision exists. Reconcile **approved entitlements** against **effective entitlements** across applications, databases, IAM, tokens, and services.

**Authentication** confirms who the subject is; **authorization** decides which actions are allowed. MFA strengthens authentication assurance, yet **does not shrink overly broad permissions**.

## 3. Access request design principles

1. **Least privilege:** minimal permissions across assets, records, fields, and actions.
2. **Need-to-know:** never expose sensitive content to those who do not need it, even if their role sounds fitting.
3. **Purpose limitation:** grant permissions for verifiable purposes/tasks, never vague ones.
4. **Default deny:** if mandatory labels, roles, tenants, or approvals are missing, never auto-permit.
5. **Just-in-time (JIT):** prefer permissions activated for work and auto-expiring upon completion.
6. **Just-enough-access (JEA):** JIT is insufficient if the session still holds full database admin rights.
7. **Separation of duties (SoD):** high-risk requesters never self-approve when policy requires independent approval.
8. **Policy enforcement at use:** prior approval never replaces runtime permission checks.
9. **Revalidation:** changes in roles, tasks, record ownership, classification, or policy can invalidate prior grants.
10. **Auditable yet minimal:** record decisions/actions/outcomes without copying raw PII or secrets into tickets/logs.

**Minimize data before granting permissions:** if the purpose can be met with aggregates, projections, masked hints, or synthetic data, grant that capability instead of raw access. Granting access to excess data cannot be excused by promising “the user won’t open the sensitive column.”

## 4. Request type and risk matrix

| Request type | Example | Risk | Matching mechanism |
| --- | --- | --- | --- |
| Human read | Support views order on ticket. | Cross-tenant or out-of-assignment PII leaks. | SSO, record-level authorization, DTO projection. |
| Service-to-service | Job aggregates order counts. | Workload holds overly broad `SELECT`. | Scoped workload identity and minimal consumer schema. |
| Privileged/admin | DBA diagnoses an incident. | Bypassing data boundaries, destructive rights. | PAM/PIM, JIT, MFA when needed, session audit. |
| Vendor/external | Carrier fetches assigned deliveries. | Sharing too many fields or too many orders. | Recipient registry, action-specific tokens, row filters. |
| Bulk/export | Finance downloads reconciliation set. | Creating un-revocable copies. | Export approval, row/field allowlist, retention. |
| Emergency/break-glass | Emergency recovery. | Abuse of bypasses. | Scoping, alerts, short duration, post-review. |
| Standing role | Long-lived positional role. | Privilege creep after duty changes. | Access reviews, recertification, role mining. |

`READ` is not equivalent to `VIEW_MASKED`, `VIEW_RAW`, `EXPORT_BULK`, or `READ_BACKUP`. An ill-defined “read data” grant silently expands whenever the system adds APIs or columns.

## 5. Minimum information in an access request

Before permitting submission, a form should capture:

| Field | Meaning | Where it comes from |
| --- | --- | --- |
| `request_ref` | Request ID for audit and tracing. | Server-generated. |
| `requester_ref` | Who actually submitted it. | Authenticated identity; clients cannot edit. |
| `subject_ref` | Account/person/service receiving the grant. | Verified directory/registry. |
| `resource_ref` | Asset/schema/dataset or API involved. | Governed data catalog. |
| `purpose_ref` | Ticket, incident, task, or workflow. | Verified registry/ticket. |
| `action` | View summary, view raw, export, update, delete. | Semantic enum, never arbitrary wildcards. |
| `row_scope` | Record IDs, tenant, task conditions. | Verified object ownership and assignment in backend. |
| `field_scope` | Required fields or masked hints. | Policy allowlist, never arbitrary fields. |
| `environment` | Production/test/DR, account, region. | Trusted infrastructure. |
| `destination` | Portal, partner, project, or usage channel. | Recipient/destination registry. |
| `requested_duration` | Time window or ending event. | Proposed by requester, bounded by backend per risk. |
| `justification` | Brief description of why needed. | Requester, without attaching raw customer data. |

### Illustrative JSON request

```json
{
  "resource_ref": "orders_primary",
  "action": "VIEW_ORDER_SUMMARY",
  "purpose_ref": "ticket_demo_57",
  "requested_scope": {
    "record_refs": ["ord_demo_28"],
    "fields": ["order_id", "status", "delivery_window"]
  },
  "requested_duration": "PT45M",
  "destination_ref": "support_portal",
  "justification": "Verify order status for assigned ticket"
}
```

`PT45M` is merely an ISO 8601 duration example, not a default value. `requester_ref`, tenant, role, classification, approval, and policy version must come from server-verified sources. Never put raw customer addresses/phone numbers into `justification` to request permissions; use authorized record/ticket IDs.

## 6. Trusted metadata sources for grant decisions

An engine must not approve based on self-asserted data:

| Signal | Trusted source | Risk if wrong |
| --- | --- | --- |
| Identity and role | IdP/identity governance. | Spoofed accounts, revoked roles. |
| Tenant and organization | Backend tenant registry. | Cross-tenant access. |
| Object owner/assignment | Live business system. | Viewing unassigned tickets/orders. |
| Category/classification | Data inventory, label registry. | Sensitive fields treated as Public. |
| Purpose/ticket | Approved ticket/incident and workflow source. | Client sends `purpose=SECURITY` to bypass rules. |
| Record lifecycle | Source service and retention/restriction registry. | Restricted/deleted data reused. |
| Destination/recipient | Partner, environment, and channel registry. | Exporting to unapproved hosts. |
| Policy/approval version | Policy registry and approval store. | Reusing stale approvals for new scope. |
| Session/device context | IAM/conditional access where applied. | Hijacked sessions or missing required protections. |

A request may be **business-relevant yet unauthorized for processing**—for instance, Support needing to verify a payment yet lacking authority to view full account numbers. Relevance does not replace authorization or separate processing conditions.

## 7. RBAC, ABAC, ReBAC, policy-as-code, and PAM

| Model | Role in access requests | Example |
| --- | --- | --- |
| **RBAC** | Defines baseline role permissions. | `SUPPORT` can invoke summary view action. |
| **ABAC** | Evaluates subject/object/action/context attributes. | Tenant, status, time, assignment, classification. |
| **ReBAC** | Evaluates subject–record relationships. | Agent is assigned to handle a specific ticket. |
| **PBAC** | Applies centralized policies, conditions, and obligations. | Return only three fields for a specific task. |
| **PAM/PIM** | Governs privileged rights, sessions, and JIT. | DBA activates permissions tied to an incident. |

These models **complement rather than exclude each other**. For instance, a `SUPPORT` holder still needs matching tenant, ticket assignment, and field scope; someone with PAM restore rights does not automatically gain permission to exploit personal data inside snapshots.

### Task-scoped ABAC pseudocode

```text
Permit VIEW_ORDER_SUMMARY when:
  actor.authenticated is true
  actor.role includes SUPPORT
  actor.tenant == order.tenant
  actor.isAssignedTo(order.activeTicket) is true
  grant.isActiveAt(now) is true
  approvedPurpose == CUSTOMER_SUPPORT
  fieldObligations are supported by PEP
Otherwise deny or require review
```

This is illustrative semantics, not direct syntax for XACML, Rego, or Cedar. Real implementations must handle nulls, deny precedence, policy combining, versions, and attribute lookup failures.

## 8. Scoping permissions by tenant, record, field, action, and time

| Layer | Question | Enforcement point |
| --- | --- | --- |
| **Tenant** | Does subject belong to the exact org/customer? | Verified tenant context, row filters/RLS. |
| **Record** | Authorized for this specific order/ticket? | Ownership/assignment/object ACLs. |
| **Field** | Need status, phone, address, payment ref, or hint only? | Query projection, DTO allowlist, server-side masking. |
| **Action** | View, modify, export, approve, delete, or restore? | Action-specific permissions. |
| **Time/context** | Ticket open? Grant expired? Role changed? | JIT grants + per-request checks. |
| **Destination** | Which portal or vendor receives the data? | Recipient-specific policies, export gateways. |

**Frontend masking is insufficient.** If an API returns a raw phone number and React masks it with CSS, callers still read the raw value over the network. If a field is unneeded, **omit/project** it first; if only verification is needed, the server returns a masked hint per permission; if the task genuinely requires full values, use a separate action with matching scope/approval.

Tenant isolation **does not replace record authorization**: a support agent may belong to tenant A yet must not view all orders in tenant A if their task covers only specific tickets.

## 9. Field–purpose–action matrix for a commerce app

| Recipient/task | Order status | Delivery phone | Delivery address | Payment reference | Bulk export |
| --- | --- | --- | --- | --- | --- |
| Order-owning customer | Allowed for own order | Only when needed per permissions | Per order-confirmation need | Approved display form | Not automatic |
| Support viewing assigned ticket | Allowed | Omit or masked hint | Omit/abbreviated | Omit | No |
| Support resolving lost delivery | Allowed | Raw via separate action if genuinely needed | Exact order, controlled | No | No |
| Approved carrier | Delivery-needed info | Contact needed for assigned order | Delivery address for assigned order | No | Minimal manifest only |
| Finance reconciliation | Matching payment status | No | No | Needed per period | Approved scope and fields only |
| Revenue analytics | Aggregates | No | No | No | Aggregate reports only |
| SRE debugging timeouts | Error codes/correlation IDs | No | No | No | No raw dumps |

**This table is a purpose-driven reference design, not an automatic grant.** Every row still requires evaluating identity, contracts/processing conditions, tenant, record, and time. Permission to see `contact_hint` does not imply `VIEW_FULL_CONTACT`.

## 10. Pre-approval risk assessment

| Factor | More restrictive case | Elevated risk requiring scrutiny |
| --- | --- | --- |
| Data | Minimized summary view. | Raw PII/financial/secrets. |
| Record set | One ticket-linked record. | Bulk/multi-tenant/cross-environment. |
| Action | Read-only per task. | Export, delete, sensitive edits, restore. |
| Duration | Short grant, auto-expires. | Broad standing rights without review. |
| Recipient | Assigned employee. | Vendor, shared accounts, or unclear identities. |
| Environment | Production app with PEPs. | Laptops, staging clones, unknown SaaS. |
| Controls | MFA/JIT/audit and clear revocation. | Long-lived bearer tokens, bypasses, no audits. |

A **risk score** can determine review depth, yet must never override mandatory conditions like tenant isolation, valid authorization, or prohibiting raw secret exports. Conversely, a low-risk task without a valid purpose should still not be granted.

### Who approves?

- Managers/task owners confirm **need**.
- Data owners confirm **data and scope**.
- Security/Privacy/Compliance participate per **impact and obligations**.
- Authorized approvers decide **exact action, version, and duration**.
- Provisioning services **never add permissions** beyond the decision.

High-risk requests require **separation of duties**: requesters must not create, approve, and provision grants for themselves when policy requires independent approval.

## 11. Request–Decision–Grant–Session–Revoke

| Entity | Core data | Why keep separate? |
| --- | --- | --- |
| **AccessRequest** | Requester, subject, purpose, scope, duration. | Represents the initial proposal. |
| **AccessDecision** | Effect, policy version, approver, obligations. | Decision holds only for that exact request/version. |
| **AccessGrant** | Action/record/field/tenant scope and expiry. | Provisioned rights can diverge from request state. |
| **AccessSession** | Activation time, factors, and JIT conditions. | Sessions can expire/revoke before grants. |
| **UsageAudit** | Action/asset ref/decision ref/outcome. | Evidence of actual use, without raw payloads. |
| **Revocation** | Reason, timestamp, IAM/token/cache status. | Must verify actual permissions are gone. |

Each entity has its own **retention**. Never keep full customer data inside request tickets to “prove need.” Nor equate `APPROVED` with `ACTIVE`: provision and verify.

### Architecture diagram

```mermaid
flowchart LR
    REQ["Requester"] --> IN["Intake portal"]
    ID[("Identity + tenant")] --> PDP["PDP / policy engine"]
    INV[("Asset label + record owner")] --> PDP
    CASE[("Purpose + ticket / assignment")] --> PDP
    IN --> PDP
    PDP -->|"REVIEW"| REV["Data owner / approver"]
    PDP -->|"AUTO PERMIT + obligations"| PROV["Grant provisioning"]
    REV --> PROV
    PROV --> PEP["API / DB / Export PEP"]
    PEP --> DATA[("Protected source")]
    PROV --> AUD[("Minimal audit + grant registry")]
    PEP --> AUD
    AUD --> REC["Expiry / revoke / reconcile"]
    REC --> PROV
```

`DENY` or `INDETERMINATE` branches must never proceed to provisioning. `REQUIRE_REVIEW` demands a valid decision from an authorized approver—not merely the existence of a ticket.

## 12. Approval workflow and state machine

```mermaid
flowchart TD
    A["Request received"] --> B["Verify subject, asset, purpose and scope"]
    B --> C{"Trusted metadata sufficient?"}
    C -- "No" --> D["DENY / REQUIRE_REVIEW"]
    C -- "Yes" --> E["Least-data alternative + risk assessment"]
    E --> F{"Policy decision"}
    F -- "DENY" --> G["Denied + minimal reason"]
    F -- "Review" --> H["Authorized approvers"]
    H --> I{"Approved exact scope/version?"}
    I -- "No" --> G
    I -- "Yes" --> J["Provision scoped grant / JIT"]
    F -- "Permit" --> J
    J --> K["Verify effective permission"]
    K --> L["PEP enforce at every action"]
    L --> M["Audit + monitor + reassess"]
    M --> N{"Expired / ticket closed / role changed?"}
    N -- "Yes" --> O["Revoke session, token, grant + verify"]
    N -- "No" --> L
```

Requests and grants should have **separate state machines**. A general model:

- `REQUESTED` → `VALIDATING` → `DENIED` / `NEEDS_REVIEW` / `APPROVED`.
- `APPROVED` → `PROVISIONING` → `ACTIVE` or `FAILED`.
- `ACTIVE` → `EXPIRED` / `REVOKED` / `SUSPENDED` per context.
- `SUSPENDED` returns to `ACTIVE` only after re-verification if policy permits.
- `FAILED` must **fail securely**, never granting broad permissions to bypass errors.
- Every transition requires identity, timestamp, expected version, and verified rules.

**An approval may not be provisioned** if obligations cannot be enforced; never report success solely because a ticket reached `APPROVED`.

## 13. Binding approvals to versions and preventing TOCTOU

**Time-of-check to time-of-use (TOCTOU)** occurs when the state used for approval no longer holds when the grant is exercised.

Example:

1. A reviewer approves `VIEW_ORDER_SUMMARY` for an open ticket.
2. The ticket transfers to another agent; sensitive attachments are added to the record.
3. The old grant remains unrevoked and the API returns the full `OrderEntity`.
4. Someone no longer on the task views new out-of-scope contents.

Mitigations:

- Bind approvals to `request_id + request_version`; scope edits require a new decision.
- Store `asset_id`, tenant/record scope, actions, and field allowlists; disallow unbounded wildcards.
- Bind `policy_version` and required label/classification versions.
- Re-check `assignment`, ticket state, and restrictions/holds at use time.
- **Deny new fields by default** instead of letting them appear when serializers expand.
- Emit revocation/re-evaluation events when owners, roles, tasks, policies, sources, or labels change.
- For irreversible privileged actions, verify expected records/versions **right before commit**.
- Cache decisions with appropriately short TTLs keyed on subject, tenant, object, action, purpose, and version; avoid shared cross-scope caches.

For frequently changing resources, **do not always lock a static content version**. Reading current status can remain valid across versions while **re-evaluating permission boundaries and allowed fields** whenever data changes.

## 14. Just-in-time and Just-enough-access

- **JIT:** activates grants only for a short time or task.
- **JEA:** grants only actions and data sufficient for the task, even inside a JIT session.
- **PAM/PIM:** manages privileged access paths, recording approvals, sessions, elevations, and revocations.

An SRE investigating slow database queries **does not automatically need full customer rows**. A better progression is: metrics → data-minimized traces → diagnostic views → incident-scoped privileged requests if genuinely required.

### Example temporary grant, summary only

```yaml
grant_id: grant_demo_084
subject_ref: support_user_demo_4
resource_ref: orders_primary
tenant_ref: tenant_demo
purpose_ref: ticket_demo_57
record_refs:
  - ord_demo_28
allowed_actions:
  - VIEW_ORDER_SUMMARY
allowed_fields:
  - order_id
  - status
  - delivery_window
start_at: "2026-11-30T08:00:00Z"
expires_at: "2026-11-30T08:45:00Z"
revoke_on:
  - ticket_closed
  - assignment_removed
  - subject_role_changed
  - policy_changed
policy_version: 8
```

This is **illustrative metadata**, insufficient as an actual entitlement. In production, grants are issued and verified by the server—never let requesters submit arbitrary YAML and receive permissions.

### Do not trade away availability unreasonably

JIT needs fast workflows for predictable situations, safe fallbacks when approvers are absent, and controlled break-glass paths. Making “every request wait on 3 manual approvers” stalls operations; classify requests by risk and automate **decisions governed by explicit policies**.

## 15. Policy-as-code: minimal data is a mandatory obligation

The following YAML is an **illustrative DSL**, not the syntax of a specific engine.

```yaml
policy_id: data_access_request
version: 8
owner: security_data_governance
default_effect: DENY

rules:
  - id: support_assigned_order
    action: VIEW_ORDER_SUMMARY
    purpose: CUSTOMER_SUPPORT
    require:
      - authenticated_subject
      - verified_tenant_match
      - active_assignment_to_order_ticket
      - active_grant
      - trusted_label_available
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - order_id
        - status
        - delivery_window
      deny_fields:
        - delivery_phone
        - delivery_address
        - payment_ref
        - raw_support_note
      audit: MINIMAL_METADATA

  - id: shipping_partner_delivery
    action: GET_ASSIGNED_SHIPMENT
    purpose: ORDER_FULFILLMENT
    require:
      - verified_partner_identity
      - shipment_assigned_to_partner
      - active_delivery_workflow
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      allow_fields:
        - shipment_ref
        - delivery_address
        - delivery_phone
      record_scope: ASSIGNED_SHIPMENTS_ONLY
      export_bulk: false

  - id: finance_reconciliation_export
    action: EXPORT_RECONCILIATION
    purpose: PAYMENT_RECONCILIATION
    require:
      - approved_finance_role
      - approved_period
      - verified_recipient
      - active_export_approval
    effect: PERMIT_WITH_OBLIGATIONS
    obligations:
      projection: RECONCILIATION_FIELDS_ONLY
      store_artifact_private: true
      enforce_artifact_expiry: true
      restrict_share_to_recipient: true

  - id: production_raw_dump
    action: EXPORT_PRODUCTION_FULL_DUMP
    effect: DENY
```

A real engine must define semantics for `require`, rule ordering, deny precedence, scopes, missing-attribute errors, and obligations. **Unenforceable obligations mean raw data must not be served**. Policies must never trust `approved=true`, `purpose=SECURITY`, or `classification=PUBLIC` self-asserted by HTTP clients.

**Important:** Policies decide only whether data **may be accessed as requested**; legal/contractual obligations and processing necessity must be evaluated independently where applicable.

## 16. PDP/PIP/PAP/PEP and two layers of permissions

An implementation model can separate:

- **Policy Administration Point (PAP):** defines/reviews policies; source of truth for versions.
- **Policy Information Point (PIP):** verified identities, record owners, labels, purposes, ticket states, and other attributes.
- **Policy Decision Point (PDP):** grants, denies, or requires reviews and obligations.
- **Policy Enforcement Point (PEP):** APIs, DBs, exports, object gateways enforcing decisions.

**Both control layers must align**:

1. **Permission to create grants:** which scope can a requester ask for and get approved?
2. **Permission to use grants:** does a specific runtime request satisfy current scope and conditions?

If a review approves viewing summaries while an API exposes `GET /orders/{id}/full` checking only the `SUPPORT` role, that is an **authorization bypass**. Grants cannot be enforced solely via UI buttons.

### Structured policy decision

```json
{
  "decision_ref": "decision_demo_008",
  "effect": "PERMIT_WITH_OBLIGATIONS",
  "action": "VIEW_ORDER_SUMMARY",
  "resource_ref": "ord_demo_28",
  "allowed_fields": ["order_id", "status", "delivery_window"],
  "denied_fields": ["delivery_phone", "payment_ref"],
  "policy_version": 8,
  "grant_ref": "grant_demo_084"
}
```

Real engine contracts must ensure `allowed_fields` and `denied_fields` semantics never conflict, and prevent clients from spoofing policy decisions. Decisions travel over trusted server channels or are re-evaluated at the PEP.

## 17. API/Spring Boot: authorize before mapping DTOs

Illustrative **Java pseudocode** showing flow; not a complete production controller.

```java
SupportOrderView getOrderSummary(
        AuthenticatedActor actor, String orderId) {

    // Metadata for authorization is not the raw customer record.
    OrderMetadata metadata =
        orderRepository.findMetadataForAuthorization(orderId);

    if (metadata == null ||
        !authorization.canAccessAssignedOrder(actor, metadata)) {
        throw new AccessDeniedException("Order unavailable");
    }

    AccessDecision decision = policyEngine.evaluate(
        AccessRequest.forAction(
            actor.subjectRef(),
            actor.verifiedTenant(),
            metadata.recordId(),
            metadata.recordVersion(),
            "VIEW_ORDER_SUMMARY",
            "CUSTOMER_SUPPORT"
        )
    );

    if (!decision.permits() ||
        !decision.mandatoryObligationsSupported()) {
        throw new AccessDeniedException("Not permitted");
    }

    // Query by allowlist; DO NOT serialize full OrderEntity.
    SupportOrderView view = orderRepository.getApprovedProjection(
        metadata.recordId(),
        actor.verifiedTenant(),
        decision.approvedFields()
    );

    if (!view.appliedRequiredObligations()) {
        throw new AccessDeniedException("Field obligations failed");
    }

    audit.recordDecisionMinimal(decision.id(), metadata.recordId());
    return view;
}
```

Details to add in real implementations:

- `findMetadataForAuthorization` must also avoid disclosing **existence of cross-tenant records**.
- `approvedFields()` comes from policies and server-known column lists; **never concatenate SQL directly from client input**.
- Records/assignments/labels can change between checking and querying; use transactions, version guards, or anti-TOCTOU designs.
- Object/tenant authorization must exist on every endpoint, including batches/GraphQL/downloads.
- PDP, mapper, or masking errors must **deny/review**, never falling back to returning the full entity.
- Do not log `metadata`, `view`, or raw exception bodies unnecessarily.
- When users are allowed to view status, the system can query **summary columns directly** instead of reading raw data and masking.

### APIs must not design bypass switches

```text
GET /orders/ord_demo_28?unmask=true

Anti-pattern:
  if query.unmask: return OrderEntity

Correct concept:
  action = VIEW_FULL_CONTACT
  require verified subject + assignment + purpose + specific approval
  require same record/tenant + active expiry
  return only necessary contact data
```

A `unmask=true` parameter does not grant permission. A **separate action** with matching conditions is needed so requests cannot escalate merely by editing URLs.

## 18. SQL and databases: row-level + column-level

Database views help restrict fields, and RLS can reinforce row restrictions. However, **never treat database views as complete authorization**.

```sql
-- Example projection; service must check action and record scope.
CREATE VIEW support_order_summary AS
SELECT
    id AS order_id,
    tenant_id,
    status,
    expected_delivery_date
FROM orders;

-- Query with server-verified tenant.
SELECT order_id, status, expected_delivery_date
FROM support_order_summary
WHERE tenant_id = :verified_tenant
  AND order_id = :authorized_order_id;
```

**What is missing?** You still need to confirm `authorized_order_id` actually belongs to the caller’s assigned ticket; tenant filtering alone is insufficient. If the DB uses RLS, ensure session context cannot be spoofed, check owner/bypass roles, policies for exports and batch queries, and never trust a `current_tenant` variable controlled by client apps.

### Misconceptions about database permissions

- `SELECT` on a source table can expose more than an API projection.
- Dynamic database masking does not replace **record permissions**; privileged roles may bypass masking depending on the product.
- `SELECT *` inside a new procedure/view can slip sensitive columns into responses unnoticed by reviewers.
- A dropped DB grant may still leave **active sessions, connection pools, cached credentials, or dump files**; verify revocation takes effect.
- `CREATE SNAPSHOT` or `BACKUP` rights can create raw copies and must be governed separately from API reads.

## 19. Privileged access: DBA, cloud admin, and break-glass

Privileged rights can cross boundaries inaccessible to business roles. For example, cloud admins can read backup objects, DBAs can query entire tables, and operators can restore snapshots into test environments. Thus specific actions must be governed.

| Purpose | Recommended scope | Must not imply |
| --- | --- | --- |
| Fix slow indexes | Data-minimized metrics and explain plans; JIT diagnostic role if needed. | Permission to dump customer data. |
| Update database config | Config-change action for exact cluster and time window. | Permission to view raw rows. |
| DR restore | Backup/restore inside isolated recovery domain. | Permission to use backups as test fixtures. |
| Security incident investigation | Logs and records in incident scope under authority. | Permission to export all logs or all customers. |
| Emergency break-glass | Emergency scope, MFA/alerts/post-review, and TTL. | Permanent permissions or classification downgrades. |

**Break-glass** is a justified, accountable exception—never a checkbox toggled by the requester. Emergency uses must record who, reason, timestamp, asset/action, and outcome, while audits **never copy sensitive payloads**.

## 20. Export and sharing permissions are different requests from viewing

Someone allowed to view orders in the app is not permitted to download a CSV of thousands of customers. When a request involves `EXPORT` or `SHARE`:

- Distinguish `VIEW_ONE`, `EXPORT_SUBSET`, `EXPORT_RAW`, `SHARE_EXTERNAL`.
- Define **row scope and field allowlists**, approved recipients, and destinations.
- Prefer **aggregates/projections** over raw data.
- Build private artifacts, inspecting schemas/content/hidden metadata before release.
- For PDF/DOCX/XLSX, inspect text layers, comments, hidden sheets, tracked changes, embedded files, and metadata.
- For CSVs, handle escaping and **formula injection** risks for target spreadsheet apps.
- Issue download grants bound to the **exact artifact/version**, TTL, and receiver scope.
- Distinguish link expiry, grant revocation, and artifact deletion; recipient-downloaded files can persist.
- Record lineage, owners, retention, backup/object versions, and deletion workflows.

**A share link is not verifiable export authorization simply because its URL is hard to guess.** Bearer/presigned URLs can be forwarded or logged; when per-recipient revocation is required, consider an **authenticated download gateway** checking grants on every request.

## 21. Service accounts, workload identities, and machine-to-machine permissions

Service accounts lack interactive human logins yet still require **access requests and ownership**:

| Attribute | Must define |
| --- | --- |
| Service owner | Accountable team, workload identity. |
| Workload purpose | Specific API, topic, dataset, or job. |
| Environment | Production or non-production, project/account. |
| Resource/action | Minimal read/subscribe/publish/write. |
| Credentials | Prefer workload identities/short-lived credentials over widespread static secrets. |
| Rotation/revocation | Rotate/revoke on deploy, owner change, consumer retirement, or incident. |
| Scope drift | When schemas/topics add fields/records, do consumer rights expand? |
| Monitoring | Actions anomalous relative to stated purpose. |

A job counting daily orders **does not need all raw customer data** merely because it runs “internally.” Services should consume aggregates or minimal event schemas.

**Never use one shared admin credential** across all jobs and environments. Granting broad privileges so “automation runs smoothly” enables uncontrolled production-to-staging or vendor copying.

## 22. Revocation: stopping new access and verifying actual permissions

Revocation is more than setting `grant.status=REVOKED` in a business database. Permissions can linger in:

- Unexpired access tokens/sessions or authorization caches.
- Unsynced role memberships in IdPs, databases, or cloud IAM.
- Connection pools retaining old sessions.
- Presigned URLs/capability links still accepted by storage.
- Downloaded export files or recipient copies.
- Local caches, search indexes, offline devices.
- Backup/DR snapshots holding data copies oblivious to new revocations.

### Revocation workflow

1. Record trigger: expiry, ticket closed, role change, assignment removed, incident, owner revocation.
2. Mark the grant invalid in the **authoritative store**.
3. Invalidate sessions/tokens or block new actions per architecture.
4. Revoke related IAM/DB permissions or sessions.
5. Invalidate policy caches, gateway caches, and controlled download paths.
6. For exports, revoke share links and manage artifact lifecycles **separately**.
7. Reconcile effective permissions and system states; retry on partial failures.
8. Record minimal evidence and real remaining limitations.

**Never claim previously downloaded files are revoked** simply because a link expired; nor claim every in-flight stream stops instantaneously on every platform. Designs must state revocation semantics explicitly.

## 23. Access recertification: long-lived grants need accountable owners

Periodic or event-driven **access reviews** should ask:

- Does the subject still hold the corresponding role, duty, and tenant link?
- Does the asset still exist, and have classifications/categories or owners changed?
- Is the grant still used for its approved purpose?
- Can raw views switch to summaries/aggregates or narrower rights?
- Are duplicate broad rights inherited from other roles, groups, or nested groups?
- Do terminated external partners still hold active tokens?
- Are there ownerless, stopped service accounts still retaining secrets?
- Are generated exports or active sessions persisting past deadlines?

**Unused long-standing grants are a review signal**, not automatic proof to delete immediately if an approved rare/emergency workflow relies on them. Conversely, “frequently used” does not prove proper scope; it could be ongoing misuse.

Reviewers should inspect **effective permissions** across IAM/DB/apps, not merely a list of approved requests.

## 24. Where access control meets retention, deletion, and data minimization

Access grants never extend source data retention. A record can be deleted/restricted per policy even if a user once received a grant; an export file must not remain indefinitely simply because an approver approved the download.

| Object | Governing policy |
| --- | --- |
| Source record | Classification, purpose, retention, and hold/restriction duties. |
| Access request | Audit of need/decision; separate retention for request records. |
| Access grant/session | Expiry, revocation, recertification, and active status. |
| Usage audit | Minimal metadata, separate protection, and retention. |
| Export artifact | Field/row scope, recipient, TTL, deletion of temp/cache/object versions. |
| Search/cache copies | Tenant/record/field permissions and invalidation on source changes. |
| Test/staging | Default to synthetic data; never grant production raw dumps just to test. |
| Backups/DR | Separate restore permissions; check deletion/restriction states post-restore. |

### A conflict example

Support holds a grant to view an order’s contact inside a ticket. The ticket closes; the grant must expire. Yet the order’s invoice may still be retained under separate obligations. **Never retain Support access merely because the invoice remains stored.** Nor delete the invoice merely because Support’s grant was revoked.

**Access expiry, record retention expiry, and export artifact expiry are three separate clocks**, each requiring independent governance and verification.

## 25. Storing request/grant metadata safely in PostgreSQL

Access requests require minimal governance metadata for auditing without **duplicating customer payloads**. Illustrative schema:

```sql
-- Design example. Add foreign keys, tenant/RLS policies,
-- audits, encryption, migrations, and constraints per real system.
CREATE TABLE access_requests (
    request_id UUID PRIMARY KEY,
    request_version BIGINT NOT NULL DEFAULT 1,
    requester_ref TEXT NOT NULL,
    subject_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    resource_ref TEXT NOT NULL,
    purpose_ref TEXT NOT NULL,
    action_code TEXT NOT NULL,
    requested_scope_ref TEXT NOT NULL,
    requested_until TIMESTAMPTZ NOT NULL,
    state TEXT NOT NULL CHECK (
        state IN ('REQUESTED','VALIDATING','NEEDS_REVIEW',
                  'APPROVED','DENIED','CANCELLED')
    ),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE access_grants (
    grant_id UUID PRIMARY KEY,
    request_id UUID NOT NULL REFERENCES access_requests(request_id),
    approved_request_version BIGINT NOT NULL,
    subject_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    resource_ref TEXT NOT NULL,
    approved_scope_ref TEXT NOT NULL,
    policy_version BIGINT NOT NULL,
    status TEXT NOT NULL CHECK (
        status IN ('PROVISIONING','ACTIVE','SUSPENDED',
                   'EXPIRED','REVOKED','FAILED')
    ),
    not_before TIMESTAMPTZ NOT NULL,
    expires_at TIMESTAMPTZ NOT NULL,
    revoked_at TIMESTAMPTZ,
    CHECK (expires_at > not_before)
);

CREATE INDEX access_grant_subject_idx
    ON access_grants (subject_ref, status, expires_at);
```

**Limitations of this sample:**

- Tables record only `requested_scope_ref`/`approved_scope_ref`; registries must define scopes and **prevent clients from editing approved scopes**.
- Lacks proof that entitlements provisioned successfully; add statuses/evidence from IAM/DB.
- Omits approval chains/SoD, policy combining, group inheritance, and owner authorization constraints; add for real use.
- Request and grant versions need **optimistic locking** or equivalent transactions to block stale approvals.
- Subject/tenant/resource IDs can link to individuals, requiring **authorization, retention limits, deletion/restriction, and audit protection**.
- Never store raw tokens, private keys, passwords, or entire export files in request tables.
- `EXPIRED` may be updated asynchronously, yet **runtime must check real timestamps**, never relying on a cron job updating status to the exact second.

### Idempotent provisioning

If a worker retries after a timeout, use a deterministic `operation_ref` per request/version/action and check current effective grants before creating new ones. Avoid creating duplicate parallel grants with differing expirations or widening access from double processing. After revocation, old retries **must never reactivate** revoked grants.

## 26. Reconciliation: comparing approved vs. actual permissions

To verify “provisioned accurately,” compare across surfaces:

```mermaid
flowchart TD
    APP["Approved request / scoped decision"] --> REC["Effective access reconciliation"]
    IAM[("IdP / IAM role memberships")] --> REC
    DB[("DB grants / RLS / live sessions")] --> REC
    API[("Application entitlements / caches")] --> REC
    OBJ[("Object storage / export links")] --> REC
    REC --> DIFF{"Matches approved scope?"}
    DIFF -- "Yes" --> OK["Record verified status"]
    DIFF -- "No" --> FIX["Revoke extra / remediate missing"]
    FIX --> AUD[("Minimal evidence + escalation")]
```

An approval scoped to `VIEW_ORDER_SUMMARY` while the account remains in `DB_READ_ALL` **violates effective least privilege** even if one API PEP works properly. Likewise, an expired grant whose connection pool retains old privileges requires resetting sessions or alternative controls.

### Resolving discrepancies

| Discrepancy | Risk | Response |
| --- | --- | --- |
| Approval without grant | Task cannot proceed. | Inspect provisioning errors; never grant admin as workaround. |
| Grant without approval | Orphaned/out-of-band permission. | Suspend/review and verify source of permission. |
| Grant broader than approval | Out-of-scope access. | Narrow/revoke; investigate whether already used. |
| Grant revoked while token stays active | Continued access. | Update gateway/IdP/sessions and measure propagation lag. |
| Resource adds new field | Legacy grant accidentally opens new data category. | Field deny-by-default; review schema. |
| User changes role/tenant | Wrong org or job permissions. | Recompute effective permissions and invalidate sessions. |
| Partner contract ends | Token still calls API. | Revoke partner identity, grants, keys, and downstream access. |

**Audits should not prove compliance by re-reading raw PII from all assets** when configurations/permissions can be inspected using synthetic tests.

## 27. Access requests on unstructured data and documents

A `VIEW_DOCUMENT` request does not cover only what is visibly rendered on a page. Files can hold:

| Format | Commonly overlooked contents |
| --- | --- |
| PDF | Text layers, annotations, form fields, metadata, embedded files, revisions. |
| DOCX | Track Changes, comments, hidden text, custom properties, embedded objects. |
| XLSX | Hidden/very hidden sheets, pivot caches, named ranges, external links. |
| PPTX | Speaker notes, hidden slides, chart backing data, alt text. |
| Scanned images | PII/signatures/QR codes in pixels, EXIF, or derived OCR. |
| Logs/tickets | Free-text payloads, stack traces, accidentally pasted secrets. |

If a recipient needs only statistical excerpts from a contract, consider **generating a derived copy stripped of unnecessary data** instead of granting read access to the original file. **Drawing black boxes over a PDF is not safe redaction** if text remains in the text layer.

Permissions for **source documents** and **derived redacted documents** are distinct scopes. Someone permitted to download a redacted copy must not use the same link to fetch the original. Approvals should bind artifact IDs/versions and reviewed schemas/scopes.

## 28. Access requests in analytics, search, RAG, and test environments

Someone requesting dataset access for research may be served with **statistics or synthetic data** rather than raw rows.

| Scenario | Less-data alternative | Additional controls |
| --- | --- | --- |
| Revenue reporting | Approved daily/regional aggregates. | Tenants, small-group checks, drill-down limits. |
| BI dashboards | Purpose-bound views/projected datasets. | Row/column security, separate export privileges. |
| Support search | Index only needed fields; filter ACLs pre-return. | Never infer rights from ranking results. |
| Staff RAG support | Retrieve only docs/chunks user may view. | Check permissions before inserting chunks into prompts; re-check citations/sources. |
| ML feature analysis | Lower-sensitivity features, verified purpose. | Never use PII solely to bump metrics; prevent leakage. |
| Dev/staging tests | Synthetic fixtures with realistic constraints. | Separate secrets, networks, and sandbox endpoints. |
| DR restore drills | Isolated sandbox from authorized backup. | Do not expose to all testers; cleanup/restore reconciliation. |

**Semantic relevance does not replace authorization.** A search hit highly relevant to a query yet belonging to another tenant must be blocked **before content enters model context or reaches users**.

### Blocking production-copy access requests

A request saying “give me a production database dump for testing” should trigger a **need-to-copy** review, not merely role approval. If synthetic data, mocks, schemas, or summary metadata can reproduce the bug, deny the dump. If a rare exception is genuinely justified, use a dedicated approval workflow with **subsetting, pre-transfer transformation, verified destination, TTL, owner, and cleanup**—never leave staging → production connections open by default.

## 29. Verifiable observability and audits without data leaks

| Signal/KPI | Purpose | Alert trigger |
| --- | --- | --- |
| `access_requests_by_action_risk` | Demand by data class and action. | Spikes in bulk/raw requests. |
| `requests_missing_purpose` | Forms/tickets lacking grounds. | Unusual growth or mistaken auto-approvals. |
| `approval_scope_mismatch` | Compare approvals vs. provisioned rights. | Grants broader than decisions. |
| `grants_without_owner` | Unaccountable permissions. | Orphaned service accounts/grants. |
| `active_grants_past_expiry` | Rights active past expiration. | Unrevoked sessions/tokens/caches. |
| `revocation_propagation_lag` | Time from revoke to enforcement points. | Revocation SLA missed. |
| `cross_tenant_denials` | Track tenant isolation. | Probing records across tenants. |
| `unmask_and_raw_export_attempts` | Monitor high-sensitivity actions. | Spikes in unauthorized tries or odd approvals. |
| `break_glass_sessions` | Track emergency privileges. | Missing incident refs, post-reviews, or out-of-scope use. |
| `policy_obligation_failures` | PEPs failing masking/field limits. | Requests still returning 2xx with raw payloads. |
| `field_scope_violations` | APIs/exports emitting out-of-allowlist fields. | New PII fields leaking from schemas. |
| `stale_grant_decisions` | Policy/record state changed while grant lingered. | Reads succeeding after role/assignment changes. |
| `unreviewed_privileged_roles` | Unrecertified standing entitlements. | Unreachable owners, overdue reviewers. |
| `raw_pii_in_audit_test_findings` | Ensure logs/tickets omit raw source data. | Tokens, phones, addresses found in events. |

Minimal audit example:

```json
{
  "event": "access_decision_enforced",
  "request_ref": "access_req_demo_071",
  "grant_ref": "grant_demo_084",
  "resource_ref": "ord_demo_28",
  "action": "VIEW_ORDER_SUMMARY",
  "decision": "PERMIT_WITH_OBLIGATIONS",
  "obligations_result": "APPLIED",
  "policy_version": 8
}
```

Never log raw requests/responses, bearer tokens, share URLs, or private keys. Even resource refs and ticket IDs can link to individuals, so audits require their own classification, permissions, and retention. Having audits never justifies unlimited data collection.

## 30. Testing access requests and enforcement with negative cases

A test confirming only that the `Request Access` button flips state to `Approved` **does not prove** data is protected. Test bypass paths too:

| Test case | Scenario | Mandatory outcome |
| --- | --- | --- |
| Request missing purpose | No ticket/approved task. | Deny/review; no auto-grant. |
| Role outside task | Support unassigned to ticket. | Cannot view record despite holding role. |
| Cross-tenant | Tenant A user requests tenant B resource. | Denied without leaking out-of-scope info. |
| Schema expansion | API adds sensitive column post-approval. | New column excluded; schema allowlist holds. |
| Client-asserted scope | Sends `tenant_id`, `role=ADMIN`, `approved=true`. | Backend relies on trusted identities/registries. |
| Stale approval | Scope edited after review. | Decision fails to apply to new request version. |
| Expired grant | Token persists past `expires_at`. | Runtime denies new actions. |
| Reassigned ticket | Ownership transfers to someone else. | Former actor loses access; caches invalidated. |
| Break-glass abuse | User sends `emergency=true`. | Does not bypass policy; attempt recorded. |
| Provisioning failure | IAM fails creating scoped role. | Never falls back to broader role. |
| PDP timeout | Policy engine unresponsive. | Never allows raw access by default. |
| Mask obligation failure | DTO mapper unaware of field. | Fails securely; never returns full entity. |
| Batch export | User with VIEW only requests `EXPORT_ALL`. | Deny/review; no raw file built. |
| Share link forwarding | Grant for recipient X forwarded to Y. | Authenticated gateway rejects Y. |
| Presigned URL revocation | URL still valid on storage. | Architecture states limits; never assume DB flag revokes directly. |
| Search inference | Filtering phone prefixes/suffixes. | Prevents inferring raw data outside permission. |
| Logs/debugging | Exception carries synthetic PII payload. | Logs omit forbidden marker. |
| Service account drift | New consumer gains raw topic access. | Requires approval/field scope; never auto-widens. |
| Concurrent requests | Old request version approved while user edits scope. | Expected-version check blocks it. |
| Role inheritance | User holds another group granting broad rights. | Reconciliation detects effective over-privilege. |
| Non-prod raw access | Dev tries connecting to production DB. | Blocked by network/IAM/secret isolation. |
| Restore permissions | Old snapshot holds deleted rights/records. | Reapplies restrictions/deletions before serving. |

### Security invariants

```text
A. No grant without a trusted subject, purpose, asset and scope.
B. Approval of VIEW never implies EXPORT, DELETE or VIEW_RAW.
C. A grant cannot authorize rows or fields outside approved scope.
D. Tenant and object authorization hold even when data is masked.
E. A failed mandatory obligation cannot result in raw fallback.
F. Grant expiry/revocation block subsequent actions at enforcement points.
G. Changes to role, record assignment or policy trigger re-evaluation.
H. Bulk export and privileged access require separate decisions.
I. Audit and request tickets never store unnecessary sensitive payloads.
J. Every active privileged or service grant has an owner and review path.
```

Use synthetic markers to test data leaks rather than real customer data in unit/e2e tests. Verify HTTP payloads, storage ACLs, DB roles, connection pools, logs, export artifacts, and active sessions.

## 31. Attack scenarios and operational failure analysis

### 31.1. Approval laundering

An employee requests `VIEW_STATUS`, then the UI enables a file download button because it checks “has any approved request.” **Flaw:** reusing a narrow action’s approval to legitimize a broad action. Fix with decisions and grants carrying explicit **action, resource, scope, and version**, verified by the PEP each time.

### 31.2. Confused deputy via service account

An intermediate API holding cross-tenant read rights accepts `tenant_id` and `object_key` from the client and uses its machine credentials to return data. **Flaw:** the service acts on behalf of callers without forwarding/verifying real context. Fix: scoped delegated rights, verified tenants, and object authorization—never arbitrary client keys/paths.

### 31.3. Role creep via nested groups

A user receives the Support role, while a legacy group still carries `DATA_EXPORT_ADMIN`. Reviews checking only recent access requests miss the excess rights. **Fix:** effective permission reconciliation, group membership recertification, and SoD conflict alerts.

### 31.4. Shadow copies after export

A grant lasts only 30 minutes, yet during that window the user downloads a 500,000-row CSV, saves it to a laptop, and shares it in group chat. Revoking the grant **cannot revoke copied files**. Fix: disallow bulk exports unless needed; restrict fields/rows, destinations, audits, retention, and recipient copy handling.

### 31.5. Stale approval after classification change

An asset gains a `government_id` field, yet old policies auto-permit because the asset used to be Internal. **Fix:** label/schema versioning, deny-by-default on new fields, policy drift detection, and migration testing.

### 31.6. Over-frequent break-glass

Staff invoke emergency elevation daily to skip waiting for approvals. **Fix:** alerts and post-reviews, convert legitimate recurring needs into clear role/JIT policies, and block routine use of break-glass.

## 32. Case study: governing access requests in a multi-tenant commerce system

**Hypothetical context:** A commerce platform hosts three tenants, each with `orders`, `payments`, `support_tickets`, `shipments`, analytics reports, and backups. Support staff use an internal app; Finance downloads reconciliation files; carriers call delivery APIs; SREs monitor system observability. Current state:

- Anyone holding `SUPPORT` can call `GET /orders/{id}` returning the full entity.
- The portal grants access by role name without record assignments or requested durations.
- Finance still holds a legacy `EXPORT_ALL_CUSTOMERS` role for convenience on monthly reports.
- The backend returns raw phones while React hides them via CSS.
- The analytics service account subscribes to a topic carrying addresses, phones, and payment refs.
- External vendors occasionally receive presigned CSV URLs that get re-shared.
- Staging once used a production DB clone; QA asks to keep reading real data.
- Departed employees’ roles can linger in database connection pools and IdP groups.
- Error logs record user emails, request payloads, and grant links.

**Learner tasks:**

1. Define **four distinct actions** for Support summaries, Support contact exceptions, Finance reconciliation exports, and carrier deliveries.
2. Propose corresponding **field/row/tenant/action** matrices avoiding `READ_ALL`.
3. Design a request schema so requesters **never need raw PII in justifications**.
4. Identify fields from identities, asset labels, ticket assignments, and recipient registries that must be **server-verified**.
5. Write the `REQUESTED → REVIEW/APPROVED → PROVISIONING → ACTIVE → REVOKED` workflow and transition guards.
6. Specify which cases auto-approve per policy and which need data owners/SoD or JIT.
7. Design queries/DTOs serving only status and contact hints when needed, with no raw data over the wire before proper authorization.
8. Design Finance reports using **period-scoped projections** instead of bulk customer dumps.
9. Propose how to block staging from accessing production and use synthetic fixtures for QA.
10. List revocation points: application grants, IAM/DB roles, tokens, sessions, caches, export artifacts, and partner access.
11. Write eight negative tests covering cross-tenant, stale approvals, role inheritance, client-asserted purposes, PEP failures, and link forwarding.
12. Set at least five KPIs reflecting both minimization and revocation effectiveness.

### Solution hints

| Use case | Suitable scope | Must not open automatically |
| --- | --- | --- |
| Support summary | `order_id`, `status`, delivery window per ticket/tenant. | Raw contacts, payment details, exports. |
| Support contact exception | Exact record, verified ticket, dedicated action, short TTL. | Same-tenant orders outside the ticket. |
| Finance reconciliation | Invoice/payment ref, amount, currency, status, period. | Addresses, phone numbers, full customer datasets. |
| Carrier delivery | Assigned shipments, needed delivery contacts/addresses per contract. | Payment data and unassigned shipments. |
| Analytics | Aggregates or field-minimized event schemas. | Raw customer profiles on shared topics. |
| SRE incidents | Metrics, request refs, errors, JIT diagnostics when needed. | Standing raw access or full backups. |
| QA | Synthetic test datasets, sandbox secrets, isolated networks. | Production dumps for “faster testing.” |

**Permission design:** RBAC defines baseline functions; ABAC/ReBAC verify assignments, tenants, records, actions, and purposes. PDP emits obligations; PEPs at APIs/DB/exports enforce them strictly. Grants exist per task and revoke when tickets close, roles change, recipients revoke, or expirations arrive.

**Testing design:** Test beyond HTTP 200 on GET: verify responses omit raw fields, cross-tenant calls fail, exports emit no raw files, `unmask=true` fails, stale approval replays fail, and post-revocation sessions cannot run new actions.

**Observability design:** Track grants exceeding approvals, orphaned rights, TTL violations, out-of-scope copies/exports, policy obligation failures, and audit leaks—without storing PII to compute metrics.

**Passing criteria:** Every grant has a **verifiable** subject, purpose, scope, duration, enforcement points, and revocation results—not merely an “approved” line in a ticket.

## 33. Extended exercises and self-check questions

### Exercise A — narrowing an overly broad request

An employee requests `SELECT` on all `orders`, `payments`, and `customers` tables to investigate 12 double-refunded transactions. Propose three options ordered from least data upward, specifying roles, actions, durations, and fields. **Hint:** diagnostic/aggregate report → filtered query with masked references → JIT exception scoped strictly to those records with justified evidence, never a raw dump.

### Exercise B — revocation effectiveness

A grant expires at 10:00, yet a JWT or presigned URL can remain usable until 11:00. Does the system satisfy “no new actions permitted right at 10:00”? **Hint:** depends on real enforcement points; check online grant state or shorten token/capability lifetimes and define clear revocation semantics. Never assume a DB flag directly blocks already-signed storage URLs.

### Exercise C — policy conflict

A user holds `SUPPORT` for summaries while still inheriting `REPORT_EXPORT` from a prior job. Determine effective permissions, SoD conflicts, and recertification actions. **Hint:** decisions must be per action and asset/record; group inheritance must never legitimize excess exports.

### Quick questions

1. Why does an access request not equal runtime authorization?
2. Why is the `SUPPORT` role insufficient to protect row-level access?
3. Which two different problems do JIT and JEA solve?
4. When should a field be omitted instead of masked?
5. Why can changing a record’s classification make an old approval stale?
6. What should happen when a mandatory obligation fails to apply?
7. Does an expired link mean the recipient’s downloaded file is deleted?
8. Why must break-glass events undergo post-review?
9. How does an individual’s DSAR differ from an internal access request?
10. Why does need-to-know not automatically create a lawful basis?

### Answer summary

Runtime must still check active roles, tenants, records, fields, purposes, timestamps, and scopes; JIT limits duration while JEA limits permissions. Omit unneeded fields; if obligations fail, never emit raw data. Approvals bind to exact scope/versions and never expand via schema drift. Downloaded files live outside grants. Break-glass needs bounds and accountability. DSARs fulfill individual rights, not internal role provisioning; business purposes and processing conditions remain independent gates.

## 34. Access request implementation checklist

- [ ] **Internal/service access requests** distinguished from **data-subject access requests**.
- [ ] Every request specifies subject, asset, action, purpose, tenant/record/field scope, duration, and destination.
- [ ] Requesters/subjects verified via trusted identities; client-asserted roles, tenants, labels, or approvals ignored.
- [ ] **Non-raw alternatives** evaluated first: projections, masked hints, aggregates, or synthetic data.
- [ ] `VIEW` never implies `EXPORT`, `DELETE`, `RESTORE`, or `VIEW_RAW`.
- [ ] Policies enforce **tenant, record assignment, action, field, purpose, and duration**.
- [ ] Classifications/categories, owners, retention/restrictions, and label versions sourced from trusted registries.
- [ ] Field–purpose–action matrix exists with owners updating it when schemas/use cases change.
- [ ] Requests reviewed proportional to risk; high-privilege requests enforce SoD/appropriate approvals.
- [ ] `REQUESTED`, `APPROVED`, `PROVISIONING`, `ACTIVE`, `EXPIRED`, `REVOKED`, and `FAILED` distinguished.
- [ ] Grants bind to exact request/version, scope, policy version, and expiration conditions.
- [ ] Sensitive/privileged access prefers JIT/JEA without unneeded standing broad admin rights.
- [ ] PEPs across **APIs, DBs, events, exports, and object access** enforce obligations; not just UI hiding.
- [ ] Runtime blocks or routes for review when PDP, labels, policies, or masking fail.
- [ ] Object/tenant authorization checked on every use, including batches, GraphQL, downloads, and search.
- [ ] Unstructured files/shares reviewed for hidden content, metadata, and attachments.
- [ ] Bulk exports enforce field/row allowlists, recipients, private artifacts, expirations, and separate retention.
- [ ] Service accounts have owners, purposes, workload identities, scopes, rotation/revocation, and drift checks.
- [ ] Non-production lacks default production read rights; synthetic datasets and sandbox credentials used.
- [ ] Revocation covers roles, grants, sessions, tokens, policy caches, partner access, and links per real capabilities.
- [ ] Reconciliation compares **approved permissions** with **effective permissions**, including inherited grants.
- [ ] Periodic/event-driven access reviews handle orphaned and role-changed grants.
- [ ] Logs/request tickets omit raw PII, secrets, bearer links, or source payloads.
- [ ] Retention for sources, grants, audits, exports, and backups kept distinct.
- [ ] Restores from old snapshots reapply deletions, labels, permissions, and restrictions before serving.
- [ ] Negative tests cover cross-tenant, stale approvals, obligation failures, bypasses, expired grants, and role creep.
- [ ] KPIs track excess access, overdue revocations, scope mismatches, JIT/break-glass, and audit leaks.
- [ ] Over-scoped grant incidents have containment, action investigation, revocation, and remediation workflows.
- [ ] Outcomes reported honestly: granted accurately, pending, revoked, or remaining sessions/external copies.

## 35. Summary

An **access request** is a process to **justify need and constrain permissions**, not a form to hand out arbitrary roles. It must connect **requester, asset type, sensitivity label, purpose, action, record/field scope, duration, and destination** with authorized decisions, technical grants, and enforcement at every access point.

Within the **classification and data minimization** module, access requests ensure data validly collected/retained **is not automatically exposed to staff or services lacking need**. Least privilege, need-to-know, JIT/JEA, RBAC combined with ABAC/ReBAC, server-side projections, policy obligations, scoped/versioned approvals, minimal audits, and reconciled revocations are all parts of one system.

**The ultimate criterion is not how fast requests are approved**, but being able to prove that **the right person or workload performs only the exact right action on the exact right data, at the necessary granularity and duration, without widening rights via APIs, exports, copies, or expired sessions**.
