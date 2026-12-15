# Data-scoped RBAC: Role-based access control bound to data classification and scope

A booking platform has the roles `CUSTOMER`, `SUPPORT`, `ANALYST`, and `ADMIN`. Support agents need to read certain fields of assigned tickets; analysts only need monthly appointment counts; infrastructure administrators need to update configurations and check latency. If all three receive `SELECT` permission on the entire `appointments` table, the system has confused **permission to perform a job** with **permission to access all data**.

**Data-scoped RBAC** is the practice of using **Role-Based Access Control** to bind job roles to **specific operation permissions on data assets**, while scoping by **classification level, field group, record, tenant, purpose, recipient, and time** as needed. RBAC provides the foundational answer to *which role may perform which action*; content and context conditions determine *on which data and under which circumstances*.

This lesson belongs to the **Access control** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module guides the design of data classification and minimization policies from inventory and sensitivity labeling to defining processing purposes and sharing scope; learners apply masking, collection limitation, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

After this lesson, learners can:

- Properly explain **user/subject, role, permission, resource, operation, role assignment, and session** in RBAC.
- Design a **role–data–operation matrix** based on job duties and data labels rather than granting `read_all`.
- Distinguish **RBAC** from **ABAC, ReBAC, row-level security, field-level authorization**, and processing purpose controls.
- Enforce permission checks across **APIs, services, repositories, SQL, exports, events, analytics, and AI/RAG**, not solely in the UI.
- Apply least privilege, separation of duties, time-bound permissions, periodic reviews, controlled emergency access, and service account governance.
- Test scenarios involving **cross-tenant access, IDOR/BOLA, mass assignment, stale cached permissions, unlabeled derived data, and retention-only access**.
- Establish tests, minimal audit metadata, and metrics evaluating coverage and over-broad permissions.

> **Note:** Sample roles, YAML, SQL, and Java in this lesson are educational examples, not a default Spring Boot policy or a universal legal requirement. Data processing scope must be based on the organization’s actual purpose, legal role, obligations, and authority.

## 1. What is RBAC?

**Role-Based Access Control (RBAC)** is an authorization model in which *permissions* are assigned to **roles**, and *subjects* are assigned appropriate roles. When a subject requests an operation, the system evaluates the effective permissions of those roles.

Core concepts:

| Concept | Meaning | Example |
|---|---|---|
| **Subject** | Authenticated user or workload | Support agent, notification worker |
| **Role** | Group of job responsibilities | `SUPPORT_AGENT`, `REPORT_VIEWER` |
| **Permission** | Capability to perform an action on a resource type | `ticket:read_assigned` |
| **Resource/asset** | Object or dataset to protect | `support/tickets`, an attachment |
| **Operation** | Specific action | View, update, aggregate, export, delete |
| **Role assignment** | Managed subject–role relationship | Employee A belongs to the support team of tenant X |
| **Session/context** | Effective role in the current request | Authenticated, tenant X, on-shift, purpose |
| **Policy decision** | Outcome after evaluating permissions and conditions | ALLOW, DENY, REVIEW |

Conceptual model:

~~~text
User/Workload ──assigned_to──> Role ──granted──> Permission
Permission = Operation on Resource/ResourceType
Decision = RolePermission AND DataScope AND ContextConditions
~~~

The last line is not standard RBAC syntax; it represents an **augmented RBAC architecture** for scoping data.

### 1.1. Why is RBAC useful?

RBAC avoids granting piecemeal permissions to individual employees. When a new hire joins support, they receive an approved role rather than ad-hoc grants across individual databases. When they leave the team, permissions can be revoked by updating role assignments.

However, pure RBAC has weaknesses when relying solely on broad roles:

- Everyone with the same role may see every customer’s data.
- A role does not inherently know who a ticket is assigned to.
- A role does not express whether the processing purpose is support, analytics, or marketing.
- A role may be granted export rights when only on-screen viewing is needed.
- A single table may contain fields with different sensitivity levels.

**RBAC is the starting point for access governance, not a complete solution for data minimization.**

## 2. Questions to answer before granting permissions

Instead of starting with a table name or asking “can they SELECT?”, decompose an access request:

1. **Who** is acting? User, service account, job, or vendor?
2. **What is the job role** and who granted/approved it?
3. **For what permitted purpose** is processing authorized?
4. **Which asset** is being accessed, and who owns it?
5. **Which records** are permitted, by tenant/assignment/case?
6. **Which fields** are truly required, and under which category/label?
7. **Which operation**: read, update, aggregate, share, export, or delete?
8. **Where will the output go**: internal UI, BI, logs, vendor, or model?
9. **Until when is it valid**, and are there separate holds/retention/approvals?
10. **What evidence** proves the decision was enforced?

A design might define a permission as:

~~~text
role        = SUPPORT_AGENT
resource    = support/ticket
operation   = READ_CASE_DETAIL
record      = ticket.assigned_team == actor.active_team
field_scope = [ticket_status, issue_category, relevant_description]
purpose     = SUPPORT_ASSIGNED_CASE
recipient   = AUTHORIZED_SUPPORT_UI
~~~

In this example, the role only confirms the **job type**. Actual access still depends on assignment status, labels, and individual fields.

## 3. Classification labels are not access permissions

Classification helps assess the protection level required. **A label does not by itself grant access**.

| Label or state | Requirements to consider | What must not be inferred |
|---|---|---|
| **Verified PUBLIC** | Publication policy, source, scope, and version | Unowned data is PUBLIC |
| **INTERNAL** | Task-based permissions, no automatic public links | Every employee needs to view it |
| **CONFIDENTIAL** | Need-to-know, field/record/sharing controls | Holding an internal role grants reading all records |
| **SECRET** | Very narrow access, avoid copying and raw logging | System admins can read secrets by default |
| **PERSONAL_CONTACT** | Contact purpose, recipient, and field scope | Reporting services also need emails |
| **FREE_TEXT/ATTACHMENT** | Classify by content, source, and risk | Fields without sensitive regex matches are safe |
| **UNKNOWN/UNSCANNED** | Restrict and review | Treat as INTERNAL/PUBLIC for easier handling |

For example, an `ANALYST` may view **aggregated order counts** derived from CONFIDENTIAL data, without viewing customer emails. Output sensitivity must be evaluated separately: if a statistical group has only one person and combining it with other data can deduce identity, do not automatically downgrade the label to PUBLIC.

### 3.1. Classification, clearance, and need-to-know

Some systems use **clearance**: a subject has an authorized level matching a label. Yet checking only `clearance >= label` is usually **insufficient**. You must also verify:

- Does the role have permission to perform the operation?
- Does the subject have a valid relationship to the record?
- Is the current purpose approved?
- Are the fields and recipient within scope?
- Has the permission been revoked or expired?
- Are there additional policies by tenant, region, or state?

Do not assume every taxonomy is linearly ordered; **category-based labels and compartments** may not compare using a single number.

## 4. Designing a role catalog by job responsibility

A good role should represent a **stable set of responsibilities**, not access to all data in a department.

| Illustrative role | Primary responsibility | Minimal permissions to consider |
|---|---|---|
| `CUSTOMER` | Manage own appointments | Read/update in permitted states, verified owner |
| `SUPPORT_AGENT` | Handle assigned tickets | View/update related tickets; controlled fields |
| `SUPPORT_LEAD` | Assign and review escalations | View team or case scope per workflow |
| `REPORT_VIEWER` | Read dashboards | Read approved aggregates only |
| `REPORT_BUILDER` | Build new reports | Minimized datasets; export requires separate permission |
| `SECURITY_ANALYST` | Investigate security events | Audit metadata and case scope per approval |
| `PRIVACY_REVIEWER` | Assess purpose/retention/conditions | View metadata and content excerpts needed for verification |
| `DATA_STEWARD` | Manage catalog and labels | Update versioned metadata, not arbitrarily pull all payloads |
| `PLATFORM_OPERATOR` | Operate infrastructure | Configuration, health, metrics; not raw PII by default |
| `EXPORT_APPROVER` | Approve data sharing | Approve scope, not necessarily execute transfers |
| `RETENTION_EXECUTOR` | Run approved lifecycle jobs | Execute per manifest/policy, not export data arbitrarily |
| `VENDOR_CASE_WORKER` | Support per contract/case | Only permitted cases and fields within validity window |

**Do not create a `SUPER_DATA_ADMIN` role for routine daily operations.** When elevated access is needed, separate privileged workflows and evidence.

### 4.1. Avoiding role explosion

If an organization creates roles like `support-tenant-A-ticket-123-read-notes` for each record, role counts can grow uncontrollably. A design can use:

- **RBAC** for job type and operation.
- **ABAC** for tenant, classification, purpose, and time.
- **ReBAC** for assigned-to/owner-of/team-member-of relationships.
- **A policy engine or service code** to combine conditions.

Combining models does not mean every product needs a standalone engine. Small systems can implement this in services/repositories, provided policies are explicit and tested.

## 5. Permissions must bind to specific data and operations

`READ`, `WRITE`, and `ADMIN` permissions are usually too broad when applied across diverse data types.

A taxonomy might include:

~~~text
appointment:summary:read
appointment:contact:read_for_notification
ticket:assigned:read
ticket:assigned:update_status
ticket:attachment:read_approved
report:aggregate:read
report:aggregate:create
report:raw:export_approved
audit:event:read_case_scoped
classification:label:propose
classification:label:approve
retention:candidate:review
retention:execution:run_approved
sharing:agreement:approve
credential:reference:use_without_reveal
~~~

The permission `credential:reference:use_without_reveal` illustrates how a service can **use a secret via a managed mechanism** without receiving the plaintext value or secret export rights.

### 5.1. Role–operation–data matrix

| Role | Appointment summary | Contact | Ticket details | BI aggregate | Raw export | Purge |
|---|---|---|---|---|---|---|
| Customer | Own records | Own, when needed | Own case | No | Separate request workflow | No |
| Support agent | Assigned-case context | When needed for case | Assigned only | No | No | No |
| Support lead | Team/case scope | Conditional | Team/escalation | May view team metrics | Not by default | No |
| Report viewer | Not needed | No | No | Approved reads | No | No |
| Report builder | May use projection | Not by default | No | Create/read aggregates | Requires separate approval | No |
| Security analyst | Only case-relevant parts | Per approved investigation | Per incident scope | Not by default | Requires separate approval | No |
| Data steward | Catalog metadata | Not raw by default | Catalog metadata | Catalog metadata | No | No |
| Retention executor | Per approved manifest | Must not export | Per manifest | Per policy | No | Approved actions only |
| Platform operator | Health/metadata | Not by default | Not by default | Infrastructure | No | Not by default |

The matrix shows **design direction**, not confirmation of who already has access. Each row must link to source data and business conditions, classification, policy version, and approver.

## 6. Data scope: asset, field, record, row, and tenant

A common mistake is assigning the right role while leaving the **resource overly broad**.

### 6.1. Asset-level access

Suppose a role can view the `monthly_booking_aggregate` dataset. That permission does not automatically allow querying `appointments`, which holds the detailed source data used to build the aggregate.

### 6.2. Field/column-level access

A ticket may contain `status`, `category`, `email`, `free_text_notes`, and `attachment`. Staff triaging issues may only need status/category. Even when allowed to read a ticket, they do not automatically receive every field.

**Source-side projection** is a useful control: instead of reading the full entity and removing fields in the UI, query and return only the approved DTO.

### 6.3. Record/row-level access

Two people may both hold `SUPPORT_AGENT` while assigned to different cases. Access must be bound to `ticket.assigned_team` or an equivalent relationship, **not just the role**.

Conditions must be checked at the **backend and/or database**, because URL IDs can be tampered with. Never trust `assigned_to` or `tenant_id` sent by the client.

### 6.4. Tenant isolation

In a multi-tenant system, a `SUPPORT_AGENT` in tenant A must not read tenant B’s data, even if both tenants share the same physical table. Tenant must be verified from **trusted identity/session context**, not a self-asserted query parameter.

### 6.5. Time and state scope

A permission may be valid only during an on-call shift, an approved window, or while a ticket is open and assigned. When a case is reassigned to another team, caches and indexes must also reflect **current permissions**.

## 7. How pure RBAC differs from ABAC and ReBAC

| Model | Decision based on | Example | Limitation |
|---|---|---|---|
| **RBAC** | Roles and permissions | Support role can read tickets | Does not distinguish which ticket without additions |
| **ABAC** | Actor, asset, and context attributes | Tenant, classification, purpose, time window | Requires trusted attribute sources and clear policy |
| **ReBAC** | Subject–resource relationships | Actor is assigned to ticket | Relationships can change and caches go stale |
| **Row-level security** | Database row filtering predicates | Only session’s tenant | Does not resolve purpose or fields on its own |
| **Column/field authorization** | Which fields can be read/edited | Support reads only category/status | Requires enforcement in every serializer/export |
| **Purpose-based control** | Approved processing purpose | Email used for notifications, not marketing | Cannot rely on self-asserted purpose |

In practice, a decision may look like:

~~~text
ALLOW =
    hasRolePermission(actor, "ticket:assigned:read")
    AND actor.tenant == ticket.tenant
    AND relationship(actor, ticket) == ASSIGNED
    AND purpose == SUPPORT_ASSIGNED_CASE
    AND requestedFields subsetOf approvedFieldScope
    AND classificationPolicyPermits(actor, ticket)
    AND destination == AUTHORIZED_SUPPORT_APP
    AND approvalStillEffective
~~~

**No single true condition replaces all the remaining conditions.**

### 7.1. Deny-by-default and precedence

A policy must define how to handle cases where:

- The role permits access, but the data label requires stricter limits.
- An actor holds two roles with conflicting permissions.
- One rule allows reading, while another prohibits exporting.
- The assignment ended, though the role has not been revoked.
- Classification is unverified or the policy service is unreachable.

For sensitive data, a commonly useful strategy is **explicit deny / restrictive condition overrides broad grants**, though the exact combination logic must be designed consistently; avoid blindly OR-ing all permissions together and opening access outside purpose.

## 8. Least privilege, least data, and separation of duties

**Least privilege**: grant only the permissions needed to complete the task. **Least data**: let the actor handle only the records and fields needed. Both principles must operate together.

### 8.1. Separation of duties (SoD) examples

An employee permitted to **propose downgrading SECRET to INTERNAL** should not by default be able to **approve their own proposal**. Similarly, someone proposing deletion of a sensitive asset may require another person to confirm before execution.

Permissions that can be separated:

- `classification:change:propose` and `classification:change:approve`.
- `sharing:export:request` and `sharing:export:approve`.
- `retention:dispose:plan` and `retention:dispose:execute_approved`.
- `role:grant:request` and `role:grant:approve`.

Depending on risk, an organization may allow certain actions by the same person under a workflow with justification, logging, and commensurate controls. Neither enforce rigid SoD that blocks operations nor ignore self-approval risks.

### 8.2. Temporary access and JIT

**Just-in-time (JIT) access** grants time-bound permissions for an approved task:

- Clear actor, role, and case.
- Asset/tenant/field/operation scope.
- Approval conditions and justification.
- Start/end timestamps.
- Automatic revocation and minimal audit metadata.
- Downstream, session, and policy cache checks after revocation.

JIT does not replace field minimization. A `read_all_customers` permission for 10 minutes can still be overly broad.

## 9. Role assignment and permission lifecycle

A role assignment record should include at least:

| Attribute | Meaning |
|---|---|
| `assignment_id` | Grant decision identifier |
| `subject_ref` | Verified human/workload identity |
| `role_id` | Role from the role catalog |
| `scope_ref` | Tenant/team/project/case if applicable |
| `approved_by` | Authorized approver |
| `reason` / `purpose_ref` | Related task and conditions |
| `effective_from` / `expires_at` | Validity window |
| `policy_version` | Rules applied when granting |
| `revoked_at` | Revocation timestamp if revoked |
| `last_review_at` | Most recent access review |

### 9.1. Joiner–mover–leaver

- **Joiner:** grant minimal roles per task; do not copy a predecessor’s permissions verbatim.
- **Mover:** when staff change departments, revoke old roles before or concurrently with granting new ones.
- **Leaver:** disable associated identities/sessions/credentials and review vendor access.
- **Temporary contractor:** time-bound and contract-bound access with minimized data.
- **Service account:** owner, workload identity, and scope; never share personal accounts.

**Revoking an assignment in a permissions table does not guarantee that access tokens, session caches, signed URLs, or already-downloaded exports expire immediately.** Synchronization and revocation verification must be designed explicitly.

### 9.2. Access review/recertification

Periodically or upon change, owners should ask:

1. Does the role still serve the current job?
2. Which permissions are unused or exceed what is needed?
3. Are the tenants, teams, assets, and recipients still valid?
4. Do privileged, export, bulk read, and deletion rights still need to remain?
5. Are there orphaned role assignments, departed accounts, or overdue tokens?
6. Is metadata missing about approvers or expiration times?
7. Do downstream systems enforce revocations properly?

Do not treat **a recent login** as proof that a role is still needed for every data operation.

## 10. YAML example: RBAC bound to classification and purpose

This example is a **conceptual schema designed for this lesson**, not a default Spring Security format or a specific policy engine format.

~~~yaml
policy_id: DATA_RBAC_BOOKING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
policy_version: 1
owner: booking-security-data-owner
state: APPROVED_EXAMPLE

data_assets:
  booking/appointments:
    classification_ref: BOOKING_LABELS_V3
    tenant_required: true
    source_of_truth: booking-service
  support/tickets:
    classification_ref: SUPPORT_LABELS_V2
    relationship_source: support-assignment-service
  booking/monthly-aggregates:
    classification_ref: ANALYTICS_LABELS_V2

roles:
  SUPPORT_AGENT:
    permissions:
      - resource: support/tickets
        operation: READ_ASSIGNED
        purpose: SUPPORT_ASSIGNED_CASE
        relationship: actor_assigned_to_ticket_or_team
        field_allowlist:
          - ticket_status
          - issue_category
          - relevant_description
        recipients:
          - authorized_support_ui
        require_verified_classification: true
      - resource: support/tickets
        operation: UPDATE_ASSIGNED_STATUS
        purpose: SUPPORT_ASSIGNED_CASE
        field_allowlist:
          - ticket_status

  REPORT_VIEWER:
    permissions:
      - resource: booking/monthly-aggregates
        operation: READ_AGGREGATE
        purpose: MONTHLY_BOOKING_COUNTS
        field_allowlist:
          - report_month
          - completed_count
        recipients:
          - approved_bi_dashboard
    denied_operations:
      - EXPORT_RAW_APPOINTMENTS

  NOTIFICATION_WORKER:
    permissions:
      - resource: booking/appointments
        operation: READ_CONTACT_FOR_APPROVED_REMINDER
        purpose: SEND_APPOINTMENT_REMINDER
        record_scope: reminders_eligible_in_current_workflow
        field_allowlist:
          - appointment_ref
          - appointment_time
          - selected_contact_channel
          - selected_contact_value
        recipients:
          - approved_notification_provider
        no_raw_payload_logging: true

  DATA_STEWARD:
    permissions:
      - resource: data/catalog
        operation: UPDATE_PROPOSED_LABEL
        purpose: DATA_GOVERNANCE
    denied_operations:
      - EXPORT_ALL_RAW_DATA
      - APPROVE_OWN_DOWNGRADE

defaults:
  unknown_role: DENY
  unknown_permission: DENY
  unknown_purpose: DENY
  unknown_tenant_or_assignment: DENY
  unknown_recipient: DENY
  unknown_data_label: RESTRICT_AND_REVIEW
  additional_response_fields: DENY
  implicit_admin_data_read: DENY

governance:
  approval_required_for:
    - raw_export
    - bulk_sensitive_read
    - classification_downgrade
    - retention_disposal
    - emergency_access
  recertification_policy_ref: ACCESS_REVIEW_V2
  log_decision_metadata_only: true
  review_on_new_field: true
  review_on_new_purpose: true
  review_on_role_change: true
  review_on_new_recipient: true
~~~

`APPROVED_EXAMPLE` only marks this as an example; it **does not replace real approval**. The YAML must be translated into permissions in the identity system, APIs/services, queries, exports, and tests. Never trust `role`, `classification`, or `purpose` self-asserted by the client.

### 10.1. Policy versions and schema changes

If a developer adds `identity_document_number` to the `appointments` table, any role with `SELECT *` will accidentally receive the new data. A **field allowlist** or DTO projection can prevent automatic expansion.

When a schema adds a field/category/recipient:

- Evaluate purpose and classification.
- Decide which roles **truly need it**.
- Update the policy with a new version and reviewer.
- Test affected endpoints, events, and exports.
- Reconcile access tokens/policy caches during version rollout.

## 11. Enforcement architecture: Policy Decision and Enforcement

~~~mermaid
flowchart TD
    A["User / service workload"] --> B["Authentication: trusted identity"]
    B --> C["API / service PEP"]
    C --> D["Policy decision"]
    E["Role assignment / role catalog"] --> D
    F["Data catalog: label + owner"] --> D
    G["Purpose registry + approvals"] --> D
    H["Tenant / ticket relationship"] --> D
    D --> I{"Role + scope + operation + recipient valid?"}
    I -- "No / missing evidence" --> J["DENY / RESTRICT + audit metadata"]
    I -- "Yes" --> K["Read approved row/field projection"]
    K --> L["Output authorization & masking"]
    L --> M["Allowed recipient / response"]
    M --> N["Lineage, retention, audit metadata"]
~~~

A **Policy Decision Point (PDP)** renders decisions; a **Policy Enforcement Point (PEP)** blocks unauthorized operations where data is used or transmitted. Whether using an internal library or a standalone engine, avoid enforcing policy solely in the UI.

### 11.1. Key enforcement points

| Layer | Controls to implement |
|---|---|
| **API Gateway** | Authentication, route scopes, rate limits, reject untrusted clients |
| **Controller/Service** | Purpose, role permission, record/field authorization |
| **Repository/DB** | Tenant filter, projection, column privileges, RLS where appropriate |
| **Event broker** | Consumer identity, topic/field contracts, recipient controls |
| **ETL/BI** | Source authorization, dataset scope, output classification/export |
| **Object storage** | Bucket/object ACLs, links, expiry, and versioning |
| **Logs/observability** | Metadata allowlists, log query/export permissions |
| **Search/RAG** | ACLs and classification before retrieval/context |
| **Vendor integration** | Agreement scope, endpoint, token, and recipient |
| **Deletion/retention** | Approved executors only, manifests, holds, and verification |

A role checked at the gateway does not grant the caller permission to view all records; the service/repository must still evaluate the current resource.

## 12. Pseudocode: checking role and data before returning a response

~~~text
readTicketDetail(actor, ticketId, requestedFields, destination):
    identity = authenticate(actor)
    if identity is missing:
        deny("UNAUTHENTICATED")

    roleAssignments = accessRegistry.getEffectiveAssignments(identity)
    ticketMeta = ticketRepository.readAuthorizationMetadata(ticketId)

    if ticketMeta is missing:
        return notFoundWithoutDisclosingOtherTenant()

    purpose = purposeRegistry.resolveTrusted(
        identity, "SUPPORT_ASSIGNED_CASE", currentWorkflow()
    )

    if purpose is missing:
        deny("PURPOSE_NOT_APPROVED")

    decision = policyEngine.evaluate(
        identity = identity,
        roleAssignments = roleAssignments,
        resource = ticketMeta,
        operation = "READ_ASSIGNED",
        purpose = purpose,
        tenant = identity.verifiedTenant,
        assignment = trustedAssignmentService.lookup(identity, ticketId),
        requestedFields = requestedFields,
        destination = destination
    )

    if decision != ALLOW:
        auditMetadataOnly(identity, ticketId, decision.reason)
        deny("OUT_OF_SCOPE")

    projection = ticketRepository.readOnlyAuthorizedFields(
        ticketId, decision.recordFilter, decision.allowedFields
    )

    output = applyOutputControls(projection, decision)
    if not outputPolicy.allows(output, destination, purpose):
        deny("OUTPUT_OUT_OF_SCOPE")

    auditMetadataOnly(identity, ticketId, "TICKET_READ_ALLOWED")
    return output
~~~

This is **pseudocode**, not production code. For a ticket with `tenant_id`, tenant/assignment checks must occur within the **same secure query boundary** to prevent races between checking and reading.

### 12.1. TOCTOU and changing data

A ticket may be reassigned to another team immediately after the service checks assignment. A safe design must account for transactions, `WHERE` predicates in the final query, data versions, or equivalent consistency controls. Do not assume a prior check remains valid indefinitely.

### 12.2. Protecting information via error codes

When an actor lacks permission, the API should not disclose “this ticket belongs to tenant B, created by user X” in the response. A generic product-appropriate message may be used, while controlled audit logging records the decision reason for investigation.

## 13. Spring Boot/Spring Security: service-layer roles

Spring Security can verify **authorities** at endpoints, while tenant/assignment/field conditions must be verified using trusted backend data.

### 13.1. Distinguishing roles and authorities

A Spring Security configuration typically uses roles with the `ROLE_` prefix when calling `hasRole`, whereas `hasAuthority` matches the exact authority string. The two are not completely identical.

Illustrative usage:

~~~java
// Illustrative: authentication and @EnableMethodSecurity must be configured.
@Service
public class TicketReadService {

    private final TicketAuthorization authorization;
    private final TicketProjectionRepository repository;

    public TicketReadService(
            TicketAuthorization authorization,
            TicketProjectionRepository repository) {
        this.authorization = authorization;
        this.repository = repository;
    }

    @PreAuthorize("hasAuthority('ticket:assigned:read')")
    public TicketView readTicket(UUID ticketId, Authentication actor) {
        AuthorizedTicketScope scope =
                authorization.resolveAssignedScope(actor, ticketId);

        if (scope == null) {
            throw new AccessDeniedException("Not authorized");
        }

        // Repository must enforce tenant/assignment/scope in the actual query.
        return repository.findAuthorizedProjection(
                ticketId,
                scope.tenantId(),
                scope.assignedTeamId()
        ).orElseThrow(() ->
                new AccessDeniedException("Not authorized"));
    }
}
~~~

This Java snippet is **illustrative**, assuming `TicketAuthorization`, `TicketProjectionRepository`, `TicketView`, and `AuthorizedTicketScope` are properly defined. `@PreAuthorize` only checks the illustrated authority; it **does not enforce record scope, purpose, or classification on its own**.

### 13.2. Dangerous practice

~~~java
// DO NOT DO THIS: checking only role and returning the full entity.
@PreAuthorize("hasRole('SUPPORT')")
public TicketEntity readAnyTicket(UUID ticketId) {
    return repository.findById(ticketId).orElseThrow();
}
~~~

Risk: a user can swap IDs to read other people’s tickets (**Broken Object Level Authorization / IDOR**); the response may contain notes, attachments, contacts, and new fields that the UI does not display.

### 13.3. Minimal DTO/projection by default

A restricted DTO:

~~~java
public record TicketSummary(
    UUID ticketId,
    String status,
    String issueCategory
) {}
~~~

For an endpoint needing only a summary, have the repository select the exact columns. Do not load `free_text_notes`, email, and attachments into memory only to strip them after serialization.

**The `@JsonIgnore` annotation does not guarantee against leaks via logs, mappers, events, BI, or other SQL exports.**

## 14. SQL: restricting fields and rows

Suppose a table in PostgreSQL:

~~~sql
CREATE TABLE support_tickets (
    ticket_id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    assigned_team_id UUID NOT NULL,
    status TEXT NOT NULL,
    issue_category TEXT,
    customer_email TEXT,
    free_text_notes TEXT
);
~~~

A restricted projection query:

~~~sql
-- Tenant/team values must come from verified identity and assignment.
SELECT
    ticket_id,
    status,
    issue_category
FROM support_tickets
WHERE ticket_id = :ticket_id
  AND tenant_id = :verified_tenant_id
  AND assigned_team_id = :verified_team_id;
~~~

Use prepared statements and ensure parameters are **server-derived**, never concatenating client input directly into SQL.

### 14.1. PostgreSQL Row-Level Security (RLS)

RLS can add a defense line at the database:

~~~sql
ALTER TABLE support_tickets ENABLE ROW LEVEL SECURITY;
ALTER TABLE support_tickets FORCE ROW LEVEL SECURITY;

-- Illustrative policy restricting only by tenant;
-- does NOT replace assignment/purpose authorization.
CREATE POLICY tenant_isolation_support_tickets
ON support_tickets
FOR SELECT
USING (
    tenant_id = NULLIF(current_setting('app.tenant_id', true), '')::uuid
);
~~~

This condition is safe only when `app.tenant_id` is set by a **server that verified identity within the proper transaction/session scope**; if a client can run arbitrary SQL under the same DB role and set `app.tenant_id` itself, the design is untrustworthy. Review owner/BYPASSRLS rules, other policies, connection pooling, and DB role privileges.

With connection pooling, `SET LOCAL` inside an appropriate transaction can prevent tenant context from “leaking” to another request; verify actual framework/transaction boundaries. `FORCE ROW LEVEL SECURITY` does not replace special DB privileges/bypasses.

RLS protects rows; it **does not automatically restrict columns, purpose, exports, or recipients**.

### 14.2. Column grants or security views

Consider granting `SELECT` only on approved columns, views, or stored procedures. However, if a service uses a DB credential with `SELECT *`, projection in the controller is only an application-layer defense. Restrict DB accounts by workload and test alternative query paths.

## 15. Masking, tokenization, and encryption do not replace permissions

**Masking** reduces visible information in a context; **tokenization/pseudonymization** replaces identifiers with linkable references; **encryption** protects content at rest/in transit when designed properly. They **do not decide whether a subject is authorized to process the data**.

| Control | What it achieves | What it cannot do alone |
|---|---|---|
| Field-level authorization | Prevents actors from receiving out-of-scope fields | Does not fix incorrect data at the source |
| Dynamic masking | Displays partial data under restricted permissions | Does not remove plaintext from the database |
| Tokenization | Reduces plaintext identifier exposure at consumers | Does not guarantee anonymity while mapping exists |
| Encryption | Reduces risk of reading without keys | Does not make an application’s read rights legitimate |
| Aggregation | Reduces output granularity | Does not prevent small-group inference |
| DLP | Detects/blocks some sharing flows | Does not replace allowlists and purpose approvals |

For example, `REPORT_VIEWER` should only see monthly counts. Do not grant permission to read emails and assume masking two characters in the dashboard suffices.

### 15.1. Unmask is a separate permission

Some support scenarios may require viewing a full contact number. Separate `contact:read_masked` from `contact:reveal_approved`, requiring purpose/case, audit, and appropriate conditions. Do not let routine admin roles unmask every value automatically.

## 16. RBAC for export and data sharing

**Reading inside an application** differs from **exporting thousands of records to a file or sending them to a vendor**. Separate permissions are required for export, data filtering, and recipient verification.

Before exporting:

1. Does the actor have a role/authority for this **type of export**?
2. Are the purpose and business need approved?
3. What are the record/tenant/time window and field allowlist?
4. What is the output classification and post-aggregation inference risk?
5. Have the recipient, destination, DSA/DPA, or relevant conditions been verified?
6. Does the file require TTL, download constraints, encryption, and audit?
7. Can an aggregate be produced instead of a raw file?
8. After sharing, how are copies and recipient data handled?

### 16.1. Permissions that should be separated

~~~text
report:aggregate:view
report:aggregate:download
data:filtered_export:request
data:filtered_export:approve
data:filtered_export:execute_approved
data:raw_export:emergency_authorized
~~~

A report viewer does not by default have `data:raw_export`; an approver does not necessarily download or execute the job themselves.

### 16.2. Example export contract

~~~json
{
  "export_request_ref": "demo-export-204",
  "purpose_id": "MONTHLY_BOOKING_COUNTS",
  "dataset_ref": "booking/monthly-aggregates",
  "allowed_fields": ["report_month", "completed_count"],
  "tenant_scope_ref": "verified-tenant-context",
  "destination_ref": "approved-bi-report-store",
  "policy_version": 3
}
~~~

This is simulated metadata; **never trust JSON fields sent by the client as proof of approval**. The server must reconcile against registries, identities, data sources, and agreements.

## 17. Roles on event brokers, ETL, and BI

A service account consuming events may hold the `NOTIFICATION_WORKER` role, yet a topic carrying the entire customer object will still cause it to receive excess data.

### 17.1. Event payloads per consumer purpose

Do not publish by default:

~~~json
{
  "type": "appointment_created",
  "appointment": {
    "id": "demo-appt-01",
    "email": "demo@example.invalid",
    "phone": "DEMO_PHONE",
    "notes": "DEMO_PRIVATE_TEXT",
    "status": "CREATED"
  }
}
~~~

If many consumers only need to know the event occurred:

~~~json
{
  "type": "appointment_created",
  "schema_version": 2,
  "appointment_ref": "demo-appt-01",
  "status": "CREATED"
}
~~~

A service that truly needs the email can retrieve a **restricted projection** via a dedicated API that verifies permissions and purpose. This carries latency/availability trade-offs and must be designed per scenario rather than applying one rigid pattern everywhere.

### 17.2. ETL/warehouse

The `REPORT_BUILDER` role does not mean reading every raw table. Designs can include:

- Aggregated data products per approved purpose.
- ETL service accounts reading only needed source fields/records.
- Staging avoiding unnecessary logging or dumping of raw payloads.
- BI consumers viewing only aggregates assessed for inference risk.
- Separate permissions and audits for export/drill-down.
- Derived datasets having owners, classification, purpose, lineage, and retention.

**Masking columns in a dashboard while the warehouse still stores all emails** is not minimization.

## 18. Service accounts and workload identity

Service accounts often create risks of over-broad permissions and weak accountability when shared across applications.

| Workload | Data/operations needed | Not needed by default |
|---|---|---|
| Notification worker | Contacts for eligible appointments, send/status updates | Reading all tickets, exporting whole tables |
| Reporting worker | Minimal source or periodic aggregates | Emails, notes, attachments |
| Search indexer | Approved documents/fields, labels, and ACLs | Unrelated source access |
| Log collector | Field-minimized events | Raw request bodies and secrets |
| Backup service | Snapshot/restore permissions per duty | Data export read rights for BI |
| Retention executor | Execute approved manifests, policy versions | Logging deleted payloads |
| Vendor connector | Dataset per DSA and recipient | Entire database or staging environments |

### 18.1. Separating identities and credentials

Each critical workload should have its own identity and permissions, with an owner, expiration/rotation, audit, and revocation capability. Never share a DB `admin` account across APIs, ETL, CI, and vendors.

A token with scope `appointments:read` can still be overly broad if the backing API returns all tenants. **OAuth scopes/authorities do not automatically restrict response contents.**

### 18.2. Cross-environment

Dev/staging/test do not automatically make production data less sensitive. Default to synthetic data. If processed production copies are needed, they require dedicated scope and controls—never arbitrarily copy production roles into test environments.

## 19. RBAC for logs, audit, metrics, and data quality

Logs and telemetry are also data requiring authorization. An SRE needing latency and error codes does not necessarily need request bodies or emails.

| User | Need | Permission design |
|---|---|---|
| SRE | Observe performance | Metrics and sensitivity-minimized structured logs |
| Security analyst | Investigate anomalous access | Audit metadata and case-scoped queries |
| Developer | Debug service | Error codes, safe correlation IDs, minimal traces |
| Data steward | Check quality | Counts, rule IDs, asset metadata |
| Auditor | Check compliance | Policy versions, decisions, approvals, evidence |
| Vendor support | Debug errors per contract | Minimized/permitted data within a specific case |

**Do not grant all developers raw log export permissions** merely because they monitor the system. Logs may still contain excess data from earlier versions.

### 19.1. Auditing access decisions without retaining payloads

Example:

~~~json
{
  "event_name": "data_access_decision",
  "timestamp": "2026-11-30T09:00:00Z",
  "actor_ref": "support-demo-31",
  "role_ref": "SUPPORT_AGENT",
  "asset_ref": "support/tickets",
  "resource_ref": "ticket-demo-202",
  "purpose_id": "SUPPORT_ASSIGNED_CASE",
  "operation": "READ_ASSIGNED",
  "policy_version": 4,
  "decision": "DENY",
  "reason_code": "NOT_ASSIGNED"
}
~~~

This simulated metadata can still be linked to individuals; it requires its own labels, permissions, and retention. Do not log full tickets, document numbers, or tokens in audits merely to explain a decision.

## 20. RBAC for unstructured documents and attachments

PDFs, images, transcripts, and free-text notes can contain sensitive data **not reflected in the filename**.

An employee permitted to view a ticket is not automatically allowed to download every attachment. Verify:

- Does the file share the same owner and tenant as the ticket?
- Does the content carry a higher label than current permissions?
- Has the file been scanned/classified with sufficient confidence?
- Does the employee need the **full document** or only a redacted portion?
- Download or preview only in a secure interface?
- Do OCR text, thumbnails, previews, and exports inherit ACLs?
- Is there malware/unscannable content requiring quarantine?
- Has the purpose ended or has the attachment reached retention expiry?

**Do not downgrade automatically just because OCR/regex found no PII.** `UNSCANNED` or `UNKNOWN` states must trigger appropriate restrictions and review.

### 20.1. Presigned URLs require authorization at creation time

A time-limited object storage link does not re-check permissions on every open if it acts as a bearer token. When issuing a link, verify actor/purpose, object, expiration, download scope, and revocation feasibility in the design. Forwarded links can be used unexpectedly; do not equate an expired URL with deleted data.

## 21. RBAC in search, RAG, and AI agents

A RAG system may index tickets, internal documents, and scanned files. If the retriever searches purely by semantic similarity without filtering permissions, actors may receive out-of-scope content even when the UI is restricted.

~~~mermaid
flowchart TD
    A["User / agent request"] --> B["Authenticate workload and actor"]
    B --> C["Role + purpose + tenant/case check"]
    C --> D["Retriever checks current ACL/label"]
    D --> E["Scoped chunks with source/version"]
    E --> F["Minimal prompt context"]
    F --> G["Approved model endpoint"]
    G --> H["Check output and recipient"]
    H --> I["Return answer"]
    J["Source permission/deletion changed"] --> K["Invalidate/reindex caches and chunks"]
    K --> D
~~~

### 21.1. Mistakes to prevent

- `SUPPORT_AGENT` role allowed to query the entire vector database across all tenants.
- Chunks losing source IDs, ACLs, or classification labels during indexing.
- A new document labeled PUBLIC due to missing metadata.
- Stale policy cache continuing to permit a revoked user.
- Search results filtered on the frontend while raw snippets are already in the response.
- Agent allowed to call `getCustomerById` tool without checking record scope.
- Prompt injection telling the model to “ignore access rules.”
- Output cache still serving answers containing deleted or revoked data.
- Model endpoint/vendor changing without reviewing the recipient.

**Prompt instructions are not authorization.** Document contents may include malicious instructions, which remain untrusted data. Tool/retrieval permissions must be enforced by code/policy engines outside the model.

### 21.2. Data minimization when sending context

Even for documents permitted to view, you do not have to put the entire record into the prompt. Select **minimal relevant segments**, accounting for personal data, vendor policies, prompt/response logs, and result retention.

Embeddings are not automatically anonymous; retain lineage, classification, and deletion management.

## 22. Roles, retention-only data, and data deletion

A record may be **retained due to obligations** while no longer usable for its original purpose. RBAC must distinguish:

- `ACTIVE_PROCESSING`: roles may operate only within the active purpose.
- `RETENTION_ONLY`: record retained with very narrow permissions for verified justification.
- `PENDING_REVIEW`: insufficient information to open access.
- `ELIGIBLE_FOR_DISPOSAL`: proposed for deletion per policy.
- `DELETED/VERIFIED`: in-scope locations processed and verified.

If data is retained under legal hold, **analytics permissions do not automatically reopen**. Conditional retention differs from conditional use.

### 22.1. Executors do not need data export rights

A deletion worker may be allowed to **delete the exact candidate manifest** after approval, without permission to download all records locally. Purge jobs must have:

- Approved policy/version and scope.
- Checks for current state, active purposes, and holds.
- Batching/checkpointing, idempotent retries.
- Restricted per-asset permissions.
- Verification across caches, indexes, vendors, and backup lifecycles.
- Minimal audit metadata on counts and exceptions.

### 22.2. Restores must apply current permissions

Old backups may contain role assignments, ACLs, labels, and deleted data. During recovery, do not immediately open the service with old permissions if data leakage is possible. Isolate, reapply revocations/deletions, and verify access policies before serving.

A file deleted from primary storage has not necessarily disappeared from every snapshot, export, and vendor; evidence must state the exact scope.

## 23. Controlled emergency access / break-glass

Severe incidents may require temporary access exceeding normal levels. **Break-glass** should be a separate workflow, not an `ADMIN` role that permanently holds full permissions.

Design must include:

1. Defined activation triggers and severity levels.
2. Strong authentication and clear individual/workload identity.
3. Asset, field, tenant, operation, and incident-purpose scope.
4. Short duration with automatic expiration.
5. Pre-approval or post-review proportional to situation and obligations.
6. Appropriate immutable audit metadata and independent monitoring.
7. Alerts and usage review.
8. Revoking credentials/sessions/caches afterward.
9. Preventing break-glass from becoming a daily workaround for unimplemented permission flows.

**Break-glass does not waive protection requirements or legal obligations.** It is solely an exceptional control requiring authority and evidence.

## 24. Threat modeling: how can RBAC fail?

| Scenario | Vulnerability | Impact | Mitigation |
|---|---|---|---|
| Modifying ticket ID in URL | Checking role only, not record | IDOR/BOLA, ticket exposure | Object/tenant-level authorization |
| Adding field to DTO | Serializing full entity | New data exposed | Projection, allowlists, contract tests |
| User holds multiple roles | Unioning all permissions ignoring denies | Access widened beyond purpose | Policy precedence and restrictions |
| Tenant-wide support role | Missing assignment check | Reading out-of-duty tickets | ReBAC/record scope |
| Overprivileged DB service account | Shared credential | Multi-asset exposure on compromise | Workload-specific DB roles |
| Stale policy cache | Unsynchronized revocation | Continued unauthorized access | Invalidation/versioning, source checks |
| Public link by default | Wrong object ACL | External file viewing | Private defaults, controlled signed links |
| Export via SELECT * | Sharing all fields | PII/secret leakage | Field allowlists and DSA |
| BI copying raw tables | Analytics does not need identities | Extra copies and retention risk | Aggregates/projections |
| Search index loses ACLs | Semantic-only retriever | Content leaked via RAG | Pre-retrieval authorization |
| Prompt injection | Model trusted to grant access | Out-of-scope tool calls | Tool-level authorization |
| Devs using production dumps | Weak test environment access | Copying sensitive data | Synthetic data, approvals |
| Retention executor can export | Overly broad mixed privileges | Data leaked before deletion | SoD and job scoping |
| Backup restores old permissions | Revocations not replayed | Reopening revoked access | Restore validation |
| Logs contain payloads | All devs view logs | PII/credential exposure | Structured logging and log RBAC |

### 24.1. Authentication differs from authorization

- **Authentication:** proves who the person or workload is.
- **Authorization:** determines what they may do on which data in which context.

A valid JWT does not prove an actor can view someone else’s ticket. A properly logged-in user cannot automatically reuse data for a new purpose.

## 25. Implementation scenario: booking and customer support platform

**Hypothetical context:** A Spring Boot API manages `appointments` and `support_tickets`; Redis cache, a message broker, BI, object storage, a log platform, and a RAG chatbot participate. Users belong to tenants, and support is assigned by team.

### 25.1. Flaws in the initial design

~~~text
ROLE_SUPPORT -> GET /internal/tickets/{id} -> returns full TicketEntity
ROLE_ANALYST -> SELECT * FROM appointments
ROLE_ADMIN   -> reads and exports all data
ROLE_SRE     -> raw logs (request/response bodies)
RAG          -> searches all tickets by keyword
~~~

Consequences:

- Support staff try other IDs to read unassigned tickets.
- Analysts receive emails and notes even though only monthly counts are needed.
- SREs can see contact values or tokens in logs.
- Infrastructure admins hold unnecessary business permissions.
- RAG puts unauthorized chunks into prompts.
- Vendor sharing lacks field/recipient scope.
- Retention-only records are still processed by old jobs.

### 25.2. Redesigned architecture

| Use case | Role | Data scope | Operation | Enforcement |
|---|---|---|---|---|
| Customer views schedule | CUSTOMER | Own appointment, right tenant | Read summary | API + owner predicate |
| Support opens ticket | SUPPORT_AGENT | Assigned ticket, case-specific fields | Read/update allowed fields | Service + repository |
| Support views attachment | SUPPORT_AGENT + approval if needed | Permitted/labeled attachments | Separate preview/download | File gateway + object policy |
| Analyst views monthly counts | REPORT_VIEWER | Approved aggregates | Read | BI data product |
| Notification sends reminders | NOTIFICATION_WORKER | Eligible reminders, minimal contact | Read/send/status update | Workload identity + API |
| SRE checks latency | PLATFORM_OPERATOR | Service health and structured events | Read metrics | Observability RBAC |
| Security investigates | SECURITY_ANALYST | Incident-scoped audit data | Read/query | Case approval + audit store |
| Vendor export | APPROVED_EXPORT_EXECUTOR | DSA data schedule | Export | Export gateway + validation |
| Retention purge | RETENTION_EXECUTOR | Approved candidate manifest | Delete/reduce | Policy/version/hold checks |
| Support RAG | Actor role + document ACL | Authorized ticket chunks | Retrieve/answer | Retriever + tool auth |

### 25.3. Phased rollout plan

**Phase 1 — Inventory and purpose:** identify roles, data owners, assets, classifications, and APIs/events/exports accessing data.

**Phase 2 — Policy:** establish role–permission matrices and record/field/purpose restrictions, especially for sensitive data.

**Phase 3 — Enforcement:** implement service-level checks, query projections, tenant/assignment guards, export gates, and logging controls.

**Phase 4 — Downstream:** update brokers, BI, object storage, vendors, indexes, and RAG ACLs; revoke overly broad legacy permissions.

**Phase 5 — Testing and migration:** use simulated data to verify cross-tenant/field leaks, rollbacks, policy caches, and outputs at destinations.

**Phase 6 — Governance:** conduct periodic reviews, monitor usage, update roles on job changes, and review whenever fields, purposes, or recipients are added.

## 26. Data-scoped RBAC test suite

Do not just unit-test `hasRole()`; test decisions **where data is actually returned or transmitted**.

| Test | Scenario | Expected outcome |
|---|---|---|
| **Unauthenticated** | Caller not logged in | No data returned |
| **Unknown role** | Subject has no assigned permissions | Deny |
| **Right role, wrong tenant** | Support A queries tenant B | No record/metadata leaked |
| **Right role, wrong assignment** | Ticket not in team | Deny at backend/query |
| **IDOR/BOLA** | Swap ID in URL | Cannot read out-of-scope resource |
| **Field-level** | Summary API also returns email | Contract test fails |
| **Mass assignment** | Caller sends `classification=PUBLIC` or `assignedTeam` | Cannot overwrite forbidden fields |
| **Fake purpose** | Client asserts an approved purpose | Server verifies authoritative source |
| **Unknown label** | Asset lacks classification | Not treated as PUBLIC |
| **High-classification attachment** | Support has role but file is more sensitive | Restricted/routed for review |
| **View vs export** | Viewer tries downloading raw data | Export permission denied separately |
| **Unmask** | Viewer of masked field requests raw | Requires separate permission/conditions |
| **Multiple roles** | One role permits, another policy denies | Does not override restrictions |
| **SoD** | Proposer tries approving own downgrade/deletion | Blocked by workflow |
| **Expired JIT** | Temporary grant window ends | Session/policy stops granting access |
| **Mover** | Employee changes teams | Old team permissions revoked |
| **Leaver** | Employee leaves organization | Tokens, sessions, and vendor access handled |
| **Shared DB account** | Worker tries reading out-of-scope table | Blocked by DB/service policy |
| **RLS tenant context** | Connection lacks verified tenant | Returns no rows from other tenants |
| **Pool context leak** | Two cross-tenant requests reuse connection | Does not inherit previous tenant |
| **Owner/BYPASSRLS** | DB role holds bypass privileges | Tests detect overly broad configuration |
| **Schema drift** | `identity_document_number` added | Absent from DTOs/events/reports |
| **Cross-service event** | New consumer subscribes to topic | Receives no fields outside purpose |
| **New vendor** | Export endpoint changed | Blocked before sharing |
| **BI raw export** | Analyst creates file containing contacts | Denied; only scoped aggregates exported |
| **Logs/traces** | Exception contains simulated token | No raw token reaches collector |
| **Audit** | Access decision saved | Includes actor, policy, reason; no raw ticket |
| **Stale search ACL** | Ticket reassigned, index lags | Former assignee sees no content |
| **RAG prompt** | User A asks about user B’s ticket | Chunk B excluded from prompt |
| **Prompt injection** | Document tells model to call all-customers API | Tool/API stays restricted |
| **Model vendor change** | Unapproved new endpoint | No data transmitted |
| **Retention-only** | Analyst queries data retained for obligations | Denied outside purpose |
| **Purge worker** | Job lacks approved manifest | Deletion denied |
| **Backup restore** | Backup restores old roles/ACLs | Revocations/deletions reapplied before serving |
| **Break-glass** | Emergency access expires | Auto-revoked with audit/review |
| **Partial failure** | API revoke succeeds, cache fails | Reports PARTIAL; triggers retry/verification |

### 26.1. Negative tests matter more than a single “happy path”

An endpoint can return 200 for a valid actor while still leaking another tenant’s data. Each use case needs:

- Positive test confirming authorized actor gets **exact fields and records**.
- Test for unauthorized role.
- Test for right role with wrong record/tenant/case.
- Test for right role with wrong operation/recipient.
- Test for field/classification changes.
- Test for policy/cache/role revocation failures.
- Test for secondary flows: exports, logs, events, search, and RAG.

### 26.2. SQL/RLS tests must run under realistic DB roles

If integration tests run as a database superuser or schema owner exempt from RLS, results do not reflect production roles. Use identities/DB accounts simulating real privileges and verify `BYPASSRLS`, ownership, and connection pooling behavior.

Use **simulated canaries** instead of real customer records or live credentials.

## 27. Monitoring, auditing, and KPIs

| Metric | Governance objective |
|---|---|
| % of assets with owner, classification, and access policy | Data catalog coverage |
| % of roles with permission matrix and review date | RBAC clarity |
| Number of roles/identities with unnecessary `read_all`, `export_all`, or DB admin | Over-privilege |
| % of APIs enforcing object/tenant/field authorization | Reduce IDOR/BOLA and field leaks |
| % using DTO projections instead of full entities | Reduce out-of-scope transmission |
| Number of privileged grants without expiry | Privilege accumulation risk |
| Time from revocation to enforcement across PEPs | Revocation effectiveness |
| Number of service accounts shared across workloads | Accountability and blast-radius risk |
| % of exports with purpose, recipient, field allowlist, and audit | Sharing control |
| % of derived datasets with label, ACL, lineage, and retention | Downstream data protection |
| Detected out-of-purpose accesses to retention-only data | Purpose control |
| % of RAG corpora enforcing permissions pre-retrieval | AI control |
| % of access reviews completed on schedule | Lifecycle governance |
| Number of break-glass uses lacking post-review | Privilege risk |
| Detections of PII/secrets in out-of-scope logs/traces/vendors | Practical control quality |

**A high DENY count does not prove good RBAC**; it may indicate misconfigurations disrupting legitimate work. Track simultaneously whether needed permissions work properly, broad privileges decrease, revocations take effect, and actual data incidents decline.

### 27.1. Audit metadata also requires permissions

Decision logs may contain user references, ticket IDs, timestamps, and denial reasons—all of which can be sensitive when combined. Separate roles and retention are needed to read audits; do not let every developer download raw audits simply for debugging.

## 28. Common mistakes

1. **SUPPORT role means reading every ticket.** Missing record/assignment scope.
2. **Treating classification labels as permissions.** CONFIDENTIAL does not let every cleared employee read everything.
3. **Using `ROLE_ADMIN` to read all raw PII** when only infrastructure operations are needed.
4. **Failing to separate view from export** and bulk reads.
5. **Hiding fields only in the frontend** while the API returns the full entity.
6. **Omitting tenant filters in SQL** because the controller received a tenant ID.
7. **Trusting tenant/role/purpose in requests** without verification.
8. **Assuming a valid JWT suffices for authorization** on any resource.
9. **Role explosion** from trying to create per-record roles instead of combining conditions.
10. **Failing to manage field-level permissions** when schemas add sensitive columns.
11. **Sharing one service account across multiple workers**, resulting in overly broad permissions.
12. **Letting report viewers query raw tables** instead of aggregates.
13. **Making shared links public by default** upon file upload.
14. **Skipping ACLs on OCR, search indexes, and vectors/chunks.**
15. **Using prompts to tell AI to keep secrets** instead of enforcing at tools/retrievers.
16. **Treating masked output as anonymous or deleted.**
17. **Using encrypted storage as an excuse to grant broader permissions.**
18. **Failing to revoke roles when staff switch teams or leave.**
19. **Lacking expiry and review on emergency permissions.**
20. **Not separating approver and executor** for high-risk actions.
21. **Stale policy caches without revocation mechanisms.**
22. **Backup restores resurrecting old ACLs/permissions.**
23. **ETL/BI continuing to read retention-only data as usual.**
24. **Leaving logs/audits unprotected** despite containing sensitive data.
25. **Testing APIs only for 200/403 status** without checking payloads, recipients, and DB roles.
26. **Assuming RLS solves everything** despite columns, purposes, owner bypasses, and session context.
27. **Not tracking vendor/subprocessor permissions** after contract changes.
28. **Lacking owners and policy versions**, leaving access decisions unexplainable.
29. **Writing raw payloads into denial logs**, creating another sensitive copy.
30. **Measuring count of granted permissions instead of task necessity.**

## 29. Practice exercise: designing data-scoped RBAC for a booking system

**Context:** A platform uses Spring Boot, PostgreSQL, Redis, a message broker, BI, object storage, a log platform, a notification vendor, and a RAG chatbot. Hypothetical tables:

~~~text
appointments(
  appointment_id,
  tenant_id,
  customer_ref,
  appointment_time,
  status,
  contact_email,
  contact_phone,
  notes
)

support_tickets(
  ticket_id,
  tenant_id,
  assigned_team_id,
  appointment_ref,
  issue_category,
  status,
  free_text_description,
  attachment_ref
)

monthly_booking_aggregate(
  tenant_id,
  report_month,
  completed_count
)
~~~

Roles include `CUSTOMER`, `SUPPORT_AGENT`, `SUPPORT_LEAD`, `REPORT_VIEWER`, `SECURITY_ANALYST`, `PLATFORM_OPERATOR`, `NOTIFICATION_WORKER`, `EXPORT_APPROVER`, and `RETENTION_EXECUTOR`. Contact data and free text usually require higher protection than aggregate counts, depending on approved classification.

The operations team discovered:

- Anyone with `ROLE_SUPPORT` can view tickets from other tenants if they know the ID.
- The summary API returns email and notes even though the UI only shows status.
- The BI worker uses a full-privilege DB account and copies raw tables.
- An employee who changed teams can still see old tickets in search.
- A vendor receives an export file containing fields outside the agreement.
- The RAG retriever does not filter by tenant before sending context to the model.
- The retention executor also has permission to download raw records.
- After a restore, several old ACLs reappeared.

### Task 1 — Classification and owners

Build a table of assets/fields, classifications, purposes, data owners, storage locations, and recipients; distinguish roles permitted to view metadata from roles permitted to read payloads.

### Task 2 — Role/permission matrix

Define at least eight roles and their permissions by **resource, operation, record/tenant/field scope, purpose, recipient, and time**. Never grant `read_all` just to simplify code.

### Task 3 — RBAC with ABAC/ReBAC

Describe the conditions for `SUPPORT_AGENT` to read a ticket: role, assignment, tenant, classification, and purpose. Explain why `hasRole('SUPPORT')` alone is insufficient.

### Task 4 — API/Spring Security

Write pseudocode or Java for `GET /support/tickets/{id}/summary`: `@PreAuthorize` for authorities, record scope checks in the service/repository, returning only a minimal DTO, and minimal audit metadata.

### Task 5 — SQL and RLS

Write a SQL projection returning only `ticket_id`, `status`, and `issue_category` for verified tenant/assignment. Explain what RLS does **not** solve on its own and risks involving connection pools, DB owners, and `BYPASSRLS`.

### Task 6 — Masking and export

Separate permission to view masked contacts from case-scoped unmasking. Propose an export workflow with request/approval/execution, field allowlists, recipients, and retention; prohibit `REPORT_VIEWER` from exporting raw tables.

### Task 7 — Derived data

Describe how roles, ACLs, classification, purpose, and retention apply to events, BI, logs, search, OCR, RAG chunks, and vector indexes. Explain why a field removed from the UI can still surface downstream.

### Task 8 — Permission lifecycle

Design joiner–mover–leaver, JIT, break-glass, and periodic reviews. Explain how to invalidate tokens/sessions/policy caches and vendor permissions.

### Task 9 — Retention and restore

Distinguish roles for active processing from permissions on `RETENTION_ONLY` data. Present a plan to prevent resurrecting old data/permissions after backup restores, and ensure the executor cannot bulk export.

### Task 10 — Negative tests

Design at least **15 tests**, covering cross-tenant, IDOR, field leaks, mass assignment, unknown labels, role conflicts, unmasking, raw exports, DB RLS, token revocation, assignment changes, policy caches, RAG prompts, vendors, and restores.

### Task 11 — Incident scenario

A support agent uses stale permissions to download a file containing another tenant’s data. Write a runbook to stop access, preserve evidence, scope impact, handle tokens/links and received data, assess obligations, add regression tests, and update the matrix.

### Task 12 — KPIs

Propose metrics for the proportion of endpoints with object/field auth, broad permission counts, revocation time, shared service accounts, ACL/label coverage in indexes, and purpose-based export violations.

**Solution guidance:** Start from the job task, not `SELECT *`. RBAC manages **permission categories**, while tenant, assignment, fields, purpose, and recipients must be constrained additionally. APIs and SQL must restrict at the source rather than relying on the frontend. For search/RAG, enforce authorization before chunks enter prompts. For retention-only data, read permissions for expired purposes must be revoked even while physical copies remain due to other obligations.

## 30. Data-scoped RBAC acceptance checklist

- [ ] Every role has an owner, responsibilities, and clearly documented permissions.
- [ ] Every data asset has an owner, classification, and verified purpose.
- [ ] Role assignments have scope, approvers, validity windows, and revocation procedures.
- [ ] No implicit `admin = read all personal data` in routine workflows.
- [ ] View, update, unmask, bulk export, approve, and delete separated where needed.
- [ ] APIs verify actor/role/tenant/record/field and purpose before returning data.
- [ ] Self-asserted roles, tenants, labels, or purposes from clients are never trusted.
- [ ] DTOs/repositories return minimal projections; raw entities are not serialized by default.
- [ ] DB roles and RLS/column access are tested using realistic identities.
- [ ] Assignments and revocations propagate effectively to caches, sessions, and indexes.
- [ ] Authorization does not rely solely on UI visibility.
- [ ] Events/ETL transmit only fields and records needed per consumer purpose.
- [ ] BI receives only appropriate aggregate scope; raw exports require separate permissions.
- [ ] Object storage/file uploads restrict permissions and links by default.
- [ ] Logs, metrics, and audits have their own field allowlists, roles, and retention.
- [ ] OCR/chunks/embeddings/RAG retain source ACLs and classifications.
- [ ] Retrievers and tool policies enforce permissions before model context.
- [ ] Service accounts are separated per workload without overprivileged shared credentials.
- [ ] Retention-only data is accessed only per active obligations and scope.
- [ ] Deletion/hold/restore decisions are reapplied before serving old data.
- [ ] Emergency access has justification, time bounds, audit, and review.
- [ ] Negative/integration tests exist across APIs, DB, exports, brokers, logs, RAG, and vendors.
- [ ] Schema, role, purpose, label, and recipient changes trigger reviews.
- [ ] Audits store only minimal metadata without duplicating raw payloads.
- [ ] KPIs track over-broad permissions, access drift, revocation delay, and out-of-scope data.

**Remember:** *Data-scoped RBAC* binds **job roles to specific operations on data assets**, combined with limits on **tenant, record, field, classification label, purpose, recipient, and time** to avoid granting more access than needed. **The right role is not enough if the data scope is wrong.** RBAC must be verified across APIs, databases, exports, events, logs, and AI/RAG, alongside lifecycle governance for grants/revocations, exceptions, and data retention. The value of access control lies not in the number of roles created, but in ensuring **people and workloads process only the data they genuinely need and are authorized for, at the right time and within the right boundaries**.
