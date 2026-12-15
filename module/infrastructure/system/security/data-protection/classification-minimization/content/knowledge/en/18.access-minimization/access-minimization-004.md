# Need-to-Know

## Learning Objectives

After this lesson, learners can:

- Explain the **need-to-know** principle and its role in **data access minimization**.
- Distinguish need-to-know from **least privilege**, **classification-based clearance**, **purpose limitation**, role-based access control (RBAC), and attribute/relationship-based controls (ABAC/ReBAC).
- Determine **who needs which data types, on which assets, for which actions, over what timeframe, and for what purpose**; avoid granting access based solely on job titles.
- Design authorization checks at the **tenant, case, record, field, file, derived artifact, export action, and recipient** levels.
- Enforce access decisions across backends, storage, databases, jobs, events, logs, backups, and AI/RAG; distinguish **masked view access** from **original view/download access**.
- Use **time-bound/JIT access**, approvals, revocations, access reviews, supervised break-glass, and separation of duties to reduce excess access.
- Connect need-to-know with data classification, purpose, data minimization, retention, deletion, logs, test data, and processors across the entire lifecycle.
- Design positive/negative tests and verification evidence demonstrating **no sensitive content leaks** in audits.

This lesson belongs to the **Access Minimization** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on inventorying, sensitivity labeling, defining purpose/sharing scope, and minimizing data collected, used, stored, and deleted alongside related copies. Need-to-know answers a pivotal question: **does an authenticated subject genuinely need to know this specific content to perform an authorized task?**

## 1. What Is Need-to-Know?

**Need-to-know** is the principle of allowing people, service accounts, or recipients to **access only the information required for a defined and authorized task or purpose**, at the appropriate level of detail and duration.

For example, a support agent assigned to handle a customer ticket:

- May need to see the **ticket ID, status, related messages, and contact channel** to reply.
- May only need to see the **verified outcome** instead of identity document photos and full OCR text.
- Does not inherently need to read **every ticket of every customer**, even within the same department.
- Does not automatically hold permission to **export CSVs of all records**, **download original images**, send data to AI providers, or inspect copies in backups.
- Once no longer assigned to the ticket, access tied to that work relationship must be **reviewed for revocation**.

Need-to-know does not mean "nobody can view data." Systems must allow access that is **genuinely needed for valid business tasks**, while avoiding the provision of excess data.

### Three Questions to Decide

1. **Why?** What is the approved task/workflow and purpose?
2. **What needs to be known?** Which assets, records, fields, and level of detail suffice to complete the task?
3. **Within what scope?** Who, which tenant, work relationship, action, recipient, and valid time window apply?

If any condition remains unverified, do not default to allowing access simply because the requester is logged in.

## 2. How Do Need-to-Know, Least Privilege, and Clearance Differ?

These principles complement one another while addressing different concerns:

| Principle | Core question | Example | Limitation if used alone |
| --- | --- | --- | --- |
| **Authentication** | Is the subject who/which system they claim to be? | Employee logs in via SSO/MFA | Logging in does not prove need to view records |
| **Least privilege** | What minimum privileges does an account need for its tasks? | Only `read_ticket`, not `admin_export` | Holding `read_ticket` can still allow viewing too many tickets |
| **Need-to-know** | Does the subject need **this specific information** for the current task? | Only assigned tickets, only needed fields | Requires evaluating relationship and purpose at access time |
| **Clearance/classification** | Does the subject meet the protection requirements of the label? | Person cleared for `RESTRICTED` | High clearance does not mean permission to read all data at that level |
| **Purpose limitation** | Does data usage match an authorized purpose? | Email used to reply to a ticket | A valid purpose does not automatically grant access to everyone |
| **RBAC** | Which role may perform which action? | `support-agent` has `read_masked` | Broad roles cannot express specific tickets/tenants/relationships |
| **ABAC** | Which subject/resource/action/context attributes must hold? | Label, tenant, shift, purpose, device | Attributes require trusted and up-to-date sources |
| **ReBAC** | What valid relationship does the subject have with the resource? | Agent assigned to ticket, team supervisor | Relationships alone do not prove what content or detail level is needed |

A sound design typically **combines** these models. For instance, the `support-agent` role is a baseline prerequisite, while the access policy also checks the assigned ticket, tenant, data label, `resolve_ticket` purpose, `read_masked` action, and permitted time window.

**Do not confuse "confidentiality" level with "business criticality."** Public data may be mission-critical for integrity/availability; identifying data may require high protection while serving only a narrow verification workflow. Need-to-know governs permission to know content; it does not replace integrity and availability controls.

## 3. Start from the Task, Not Existing Permissions

An anti-pattern is asking: "Which tables do support staff usually view?" and granting broad table access. The need-to-know approach asks first about the **task and desired outcome**, then determines the required fields.

Example support agent objective: "Confirm whether an order has been delivered."

| Information | Actually needed? | Reason |
| --- | --- | --- |
| Order ID verified as belonging to customer/ticket | Possibly needed | Identify the right order |
| Delivery status | Needed | Answer the question |
| Delivery timestamp at required granularity | Possibly needed | Explain status |
| Full delivery address | Usually not needed for a status check | Increases exposed personal data |
| Identity document photo | Not needed for this task | Does not serve delivery status |
| Raw payment details | Not needed | Out-of-purpose risk |
| All orders across all tenants | Not needed | Exceeds work relationship |
| Session tokens or API keys | Not needed | Secrets do not serve support |

"Possibly needed" must be justified by the actual workflow; this table does not establish universal rules for every platform.

### Template for Expressing Need-to-Know

```text
Subject [role + relationship]
may only [action]
on [asset, tenant/record/field scope]
to [approved purpose and task]
under [conditions/time limit]
with [visibility level, destination, and audit mechanism].
```

Example:

> A support agent currently assigned to a ticket within the right tenant may only read status info and reduced contact fields to resolve the ticket during valid assignment duration; downloading original identity images and bulk exports are controlled separately.

This statement is a **business rule to implement and test**, not a working IAM policy merely by being written down.

## 4. Dimensions That Must Be Checked in an Access Decision

A decision can be described by a set of conditions:

```text
Decision = Policy(
  subject, subject_entitlements,
  resource, data_label, owner, tenant,
  relationship, action, approved_purpose,
  recipient_or_destination, context, time,
  policy_version
)
```

Key dimensions:

| Dimension | Illustrative attributes | Interpretation |
| --- | --- | --- |
| **Subject** | `user_id`, `service_identity`, authentication state | Who is requesting, is the identity trusted |
| **Role/entitlement** | `support_agent`, `identity_reviewer` | Baseline functional permissions |
| **Resource** | `asset_id`, `case_id`, `document_id`, `field_id` | Exact object being accessed |
| **Classification** | `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` | Protection level per content/context |
| **Tenant/scope** | `tenant_id`, project, compartment | Do not cross customer or project boundaries |
| **Relationship** | Assigned-to, case-owner, supervisor-of | Does an actual business relationship exist |
| **Action** | `read_masked`, `read_original`, `export`, `share`, `delete` | Read permission does not imply all actions |
| **Purpose** | `resolve_case`, `verify_identity` | Approved reason for processing |
| **Destination** | UI, partner API, BI, email, model provider | To whom and through where data goes |
| **Context** | MFA, device posture, network source, ticket state | Additional risk-based conditions |
| **Time** | Assignment end date, JIT grant expiry | Access must end when need ends |
| **Policy version** | `POLICY-V3` | Explains decisions and tracks changes |

Most importantly, **attributes must come from authoritative sources**. Never allow clients to self-assert `tenant_id`, `assigned=true`, or `purpose=approved` to gain read access. The server must retrieve them from authenticated sessions, assignment records, and approved activity registries.

### Decisions Are Intersections of Conditions, Not Point Sums

Someone who passes clearance, role, and MFA must still be denied if accessing the **wrong tenant**, **lacking a relationship**, or **using the wrong purpose**. Higher clearance cannot "compensate" for lacking record authorization.

If binding attributes cannot be verified, the system needs appropriate **deny/review/fail-safe mechanisms**, alongside workflows to remediate faulty metadata. Never automatically treat unlabeled or unmapped records as public data.

## 5. Authorization Granularity: Dataset, Record, Field, and Action

Need-to-know must be enforced at the right granularity; protecting a table while letting an endpoint return full objects can still expose data beyond need.

| Granularity | Example | Control point |
| --- | --- | --- |
| **Dataset/table** | BI team only reads aggregated data | Appropriately permissioned warehouse/view |
| **Record/row** | Agent sees only assigned tickets | Row-level filters and per-resource checks |
| **Column/field** | View only last four digits of contact channel | Field allowlists, masked projections |
| **Document** | Only identity reviewers view original photos | Storage authorization, signed URL scope |
| **Document section** | Only one page/field needed for cross-check | Verifiable extraction or redaction |
| **Action** | Viewing does not mean downloading/exporting | Separate `read_masked`, `download_original` rights |
| **Derived asset** | Summaries, OCR, reports, embeddings | Labels/ACLs/lineage per source and output |
| **Time window** | Access lasts until ticket completes | Revocation or grant expiration |
| **Recipient** | Partner receives status only, not documents | Egress policy and data contracts |

### Example: Read vs. Export

Support staff may see in the UI:

```json
{
  "ticketId": "CASE-EXAMPLE-104",
  "verificationStatus": "VERIFIED",
  "contactMasked": "***-***-1234"
}
```

But must not be allowed to call an endpoint returning:

```json
{
  "ticketId": "CASE-EXAMPLE-104",
  "identityDocumentOriginal": "UNAVAILABLE_TO_THIS_ROLE",
  "identityOcrText": "UNAVAILABLE_TO_THIS_ROLE"
}
```

Values in this example are synthetic to illustrate **permission differences**; real systems should **omit forbidden fields entirely from responses** or return appropriate errors rather than sending originals and hoping the client hides them.

Masking reduces displayed information but **does not replace authorization**. The backend must verify the viewer is authorized for the ticket and action even when returning masked strings. Nor should a "debug/getRaw" API bypass UI restrictions.

## 6. Need-to-Know Across the Task Lifecycle

Access permissions typically have shorter lifecycles than an employee's tenure at a company.

Example:

```mermaid
flowchart TD
  A["New ticket"] --> B["Assign to responsible team/person"]
  B --> C["Check role + tenant + relationship + purpose"]
  C --> D{"Eligible to view?"}
  D -- "No" --> X["DENY / require valid assignment"]
  D -- "Yes" --> E["Return minimal fields / masked view"]
  E --> F["Audit access metadata"]
  F --> G{"Ticket/relationship still active?"}
  G -- "Yes" --> C
  G -- "No" --> H["Revoke access, invalidate cache / URLs"]
  H --> I["Review exports and derived data"]
```

Do not let a past assignment create **permanent read access**. Account for change events:

- Ticket is transferred to another employee or team.
- Case closes, is canceled, or no longer requires access.
- Employee changes departments, leaves, ends contract, or has role revoked.
- Tenant/project/compartment changes or splits.
- Data is upgraded in label after sensitive attributes are detected.
- Time-bound permission expires or MFA/device conditions change.
- Source data is deleted or subjected to new restrictions.
- Provider, processor, or recipient is no longer authorized to receive data.

**Revoking at the source is insufficient** if signed URLs, caches, search indexes, exported files, or service account tokens retain access. Identify what can be revoked and track already-shared copies outside immediate control.

## 7. Using Classification and Labels Properly

An organization may use `PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED` to illustrate sensitivity. However, need-to-know cannot be reduced to:

```text
if user.clearance >= resource.label:
    allow_all()
```

A clearance check may be necessary, yet is **never sufficient on its own** for resources constrained by tenant, purpose, or case.

Example:

- Employees A and B both hold `RESTRICTED` clearance.
- A handles ticket `CASE-ALPHA` in tenant X.
- B handles ticket `CASE-BETA` in tenant Y.

A cannot read `CASE-BETA` files simply because they hold the same clearance. An approved cross-tenant job aggregating reports may need backend processing via a dedicated mechanism, yet that does not grant the job operator permission to download original records to a personal laptop.

### Labels Are Not Complete Sharing Permissions

Beyond the level, consider:

- **Compartment/project:** Does it belong to the work scope?
- **Tenant boundary:** Does it belong to the served customer?
- **Data category:** Identity, financial, business-confidential, or secret?
- **Processing purpose:** Does it correspond to an approved activity?
- **Legal/contractual restrictions:** Applicable business and jurisdictional conditions.
- **Entitlement and action:** Are view, edit, export, share, and delete controlled separately?

An `INTERNAL` document may not be shareable across two projects or sent to partners. A `PUBLIC` report may only be published if it is the **exact approved version**, without assuming every draft with the same title is public.

## 8. Connecting Need-to-Know with Data Minimization

**Access minimization** and **data minimization** are directly related:

- **Collection minimization:** Do not collect fields if unnecessary.
- **Storage minimization:** Do not keep extra data or copies without remaining purpose.
- **Access minimization:** Only people/tools with valid need may view the needed portion of data.
- **Sharing minimization:** Send only required data to the right recipient and purpose.
- **Display minimization:** Return status, masked values, or aggregates instead of raw records when sufficient.

For example, a customer support workflow only needs to confirm "is the requester the account owner?" A dedicated verification service can be authorized separately to return `verification_status` to support staff. Staff do not necessarily need to see document photos or OCR data to complete the task.

### Purpose–Field–Subject Matrix

| Workflow | Subject | Minimal data | Not provided by default |
| --- | --- | --- | --- |
| Reply to order status | Assigned agent | Status and order code in right tenant | Identity documents, raw payment data |
| Special identity verification | Authorized reviewer | Fields/docs required for cross-check per workflow | Full unrelated records, out-of-activity data |
| Delivery notification | Approved notification worker | Necessary contact address, status | Support history or ID numbers |
| Support effectiveness analytics | Authorized BI team | Counts, aggregated rates | Full identifying lists |
| Debug transaction errors | SRE investigating incident | Correlation ID, error code, technical state | Raw tokens, passwords, full requests |
| Ticket-support RAG | Service acting for authorized caller | ACL-matching chunks, question, minimal context | Chunks outside ticket or tenant |
| OCR/AI provider | Approved processor | Exact pages/fields needing extraction | All files or unrelated attributes |
| Testing | Developer/test runner | Synthetic data matching test structure | Production copies with real identifiers by default |

**Higher privilege does not compensate for excess collection/sharing.** If a recipient only needs status, do not send identity photos and rely on contracts asking them "not to look at the rest."

## 9. RBAC + ABAC + ReBAC: Practical Design Combination

In real applications:

- **RBAC** constrains capabilities: `support_agent` can invoke `read_case_summary`.
- **ReBAC** constrains resources: the person is assigned to or has a valid relationship with the ticket.
- **ABAC** evaluates remaining attributes: tenant, label, purpose, status, time, destination, device, MFA.

This does not require every project to deploy three separate frameworks. Conditions can be combined within one policy engine or trusted middleware, provided decisions **are enforced where data leaves the system**.

### Illustrative Decision Table

| Subject and action | Relationship/conditions | Decision |
| --- | --- | --- |
| Assigned employee, `read_masked` | Right tenant, active ticket, valid purpose | `ALLOW_MASKED` |
| Same person, `download_original` | Lacks original-file entitlement | `DENY` |
| Employee in another team, `read_case` | No authorized relationship | `DENY` |
| Database administrator, `read_identity_document` | Holds only infrastructure ops privileges | Does not auto-`ALLOW` |
| Authorized reviewer, `read_original` | Right case, verification purpose, protections met | May `ALLOW` per policy |
| BI job, `export_aggregate` | Approved dataset, safe group sizes | May `ALLOW` aggregated output |
| BI job, `export_raw_documents` | Purpose is purely statistical | `DENY` |
| AI service, `retrieve_chunk` | Chunk lacks ACL or tenant metadata | `DENY/REVIEW` |
| Expired service account, `read` | No valid workload identity/grant remains | `DENY` |

Do not confuse a **highly privileged operator** with **someone authorized to process content**. System, backup, or database administration may confer broad technical reach; architectures should reduce that reach where feasible (role separation, encryption, key control, supervised access) rather than treating technical capability as data-subject consent.

## 10. Metadata and a Sample Policy

A policy record must express **why**, **for whom**, **for what**, **until when**, and **which actions**, rather than storing only a role list.

```yaml
# Synthetic policy model, not a standard IAM product configuration.
policy_id: SUPPORT-CASE-NEED-TO-KNOW-V1
status: DRAFT_FOR_REVIEW
owner_role: support-data-owner
processing_activity_id: ACT-RESOLVE-CUSTOMER-CASE
approved_purpose_ref: PURPOSE-RESOLVE-CASE

resource:
  asset_type: support_case
  classification_scope: [INTERNAL, CONFIDENTIAL, RESTRICTED]
  tenant_isolation: required
  relationship_required: assigned_case_or_approved_supervisor

subject:
  allowed_role_families: [assigned_support_agent, approved_case_supervisor]
  active_employment_or_contract: required
  service_identity_supported: false

actions:
  read_case_status: conditional_allow
  read_masked_contact: conditional_allow
  read_identity_document_original: deny_by_default
  export_bulk_cases: deny_by_default
  share_to_external_vendor: separate_review_required

field_policy:
  status: allow_for_case_workflow
  contact: masked_by_default
  identity_document_image: not_in_default_response
  identity_ocr_text: not_in_default_response
  authentication_secrets: never_in_response

conditions:
  ticket_assignment_current: required
  tenant_match: required
  purpose_from_approved_workflow: required
  classification_approved: required
  policy_version: 1

lifecycle:
  revoke_on_assignment_end: true
  invalidate_scope_dependent_cache: true
  access_review_policy_ref: SUPPORT-ACCESS-REVIEW
  audit_retention_policy_ref: ACCESS-AUDIT-RETENTION

review:
  decision: PENDING
  evidence_ref: null
```

This is a **learning sample**. `status: DRAFT_FOR_REVIEW` and `decision: PENDING` indicate the policy is not yet approved for production enforcement. Even after approval, backends, databases, storage, and APIs must actually evaluate these conditions; YAML alone does not stop access.

### Do Not Merge Classification and Authorization

The `RESTRICTED` label may be stored on a document, yet **permissions** must live in separate policies/entitlements. If a label changes, review impact on policies and derived artifacts; never use client-provided labels to decide data release.

## 11. Execution Architecture: PEP, PDP, and Trusted Attribute Sources

- **PEP (Policy Enforcement Point):** location blocking or restricting access, e.g., API, object gateway, query layer, export job, and retrieval.
- **PDP (Policy Decision Point):** component evaluating conditions and returning allow/deny/masked/review decisions per policy.
- **PIP (Policy Information Point) or metadata sources:** provide trusted attributes such as roles, assignments, tenants, asset labels, approvals, and grant expirations.
- **PAP (Policy Administration Point):** manages policy versions and approvals/changes.

Component names vary by architecture; the goal is **having no data path outside the PEP**.

```mermaid
flowchart LR
  USER["Employee / service identity"] --> GATE["API PEP: authenticate"]
  GATE --> PDP{"PDP: subject, resource, action, purpose?"}
  IAM["IAM / role / grant"] --> PDP
  META["Asset label, tenant, case assignment"] --> PDP
  ACT["Processing activity registry"] --> PDP
  PDP -- "DENY / REVIEW" --> STOP["Block or require valid workflow"]
  PDP -- "ALLOW_MASKED" --> MASK["Service projection / masking"]
  PDP -- "ALLOW_ORIGINAL conditionally" --> RAW["Controlled access gateway"]
  MASK --> RESP["Minimal response"]
  RAW --> RESP
  RESP --> AUDIT["Audit metadata; no raw payload"]
  GATE --> DL["Download/export/event paths also have separate PEPs"]
  DL --> PDP
```

### Policy Checks Must Sit in the Right Places

- Do not check only on the frontend while leaving raw APIs open.
- Do not check only in controllers while skipping SQL queries, object storage, batch exports, or event consumers.
- Do not send full entities and mask only in the browser.
- Do not let clients decide which fields are `PUBLIC` or whether a purpose is valid.
- Do not cache authorization decisions forever: relationships, tenants, labels, and approvals change.
- When PDP/metadata sources are unavailable, apply fail-safe policies based on action/risk; never fail open to allow.

## 12. Pseudocode: Checking the Right Case and Returning Minimal Data

The pseudocode below illustrates **check ordering**, not a production library.

```python
def read_case_view(authenticated_subject, case_id, requested_view, workflow_ref):
    subject = identity_service.resolve_verified(authenticated_subject)
    if subject is None or not subject.active:
        return deny("UNAUTHENTICATED")

    # Fetch metadata from authoritative sources; do not trust client-sent tenant/role.
    case = case_repository.load_authoritative_metadata(case_id)
    if case is None:
        return not_found_or_deny()

    if subject.tenant_id != case.tenant_id:
        return deny("TENANT_SCOPE")

    activity = purpose_registry.resolve_approved_workflow(workflow_ref)
    if activity is None or activity.id != case.allowed_activity_id:
        return deny("PURPOSE_NOT_APPROVED")

    if not assignment_service.has_current_case_relationship(
        subject.id, case.id, action="read"
    ):
        return deny("NO_BUSINESS_RELATIONSHIP")

    if case.classification_status != "APPROVED":
        return review("CLASSIFICATION_REQUIRED")

    if requested_view == "masked":
        if not access_policy.permits(
            subject, case, "read_masked", activity.purpose
        ):
            return deny("ACTION_NOT_ALLOWED")
        return case_projection.minimal_masked_view(case.id)

    if requested_view == "original":
        if not access_policy.permits(
            subject, case, "read_original", activity.purpose
        ):
            return deny("ORIGINAL_NOT_ALLOWED")
        return case_gateway.authorized_original_view(case.id)

    return deny("UNKNOWN_VIEW")
```

### What the Pseudocode Does Not Yet Handle

- Permission checks and data queries must prevent **race/TOCTOU** when assignments or labels change between steps; use transactions, versioned/conditional queries, or re-checks at point of service when needed.
- Prevent sequential IDs from leading to **IDOR/BOLA**; permissions must verify the specific resource.
- Export, download, share, bulk read, search, and object URL actions require separate policies.
- Responses must strip unauthorized fields on the **backend**, not only render masked values on the frontend.
- Validation and error handling must avoid revealing resource existence to unauthorized callers, per API design.
- Audits should log `subject_ref`, `resource_ref`, `action`, `decision`, `policy_version`, `time`, and non-sensitive reasons; never copy raw documents or secrets.
- Request-supplied `workflow_ref` can be forged: the server must verify it binds to an **approved action/workflow**, not merely appear in a valid string list.

## 13. Database Row-Level Security and Field Projection

Even when an API has policy middleware, a query missing a tenant predicate can return thousands of out-of-scope records. **Defense-in-depth** combines database-appropriate query/row-level security (RLS) with field projection.

### SQL Illustrating Filtering Needs

```sql
-- Illustrative logic; parameters and policies must come from a trusted server.
SELECT case_id, status, updated_at
FROM support_cases
WHERE case_id = :requested_case_id
  AND tenant_id = :authorized_tenant_id
  AND assigned_agent_id = :authenticated_agent_id;
```

The query selects only fields needed for ticket status; avoid `SELECT *` and returning full entities. However, a **simple `assigned_agent_id` predicate does not fit every workflow**: supervisors, multi-assignee cases, temporary delegation, or team transfers require explicit relationship tables/logic. Never take `authorized_tenant_id` directly from user-supplied query parameters.

In PostgreSQL or DBMSs supporting RLS, tenant/subject policies can defend against application queries omitting predicates. **Verify role semantics, ownership, RLS bypass, connection pooling, session context, and privileges on views/functions**. RLS does not automatically restrict returned columns nor replace purpose/action checks.

### Three Vulnerability Types to Test

1. **Horizontal access:** User A views User B's record with the same role.
2. **Cross-tenant access:** Tenant A account queries an ID belonging to Tenant B.
3. **Vertical/action access:** A masked-only user invokes original/export endpoints or modifies labels.

Need-to-know cannot be verified solely by unit-testing one policy method; test **end-to-end** from client/API through queries and file/export paths.

## 14. Just-in-Time and Time-Bound Access

**Just-in-time (JIT) access** grants access when a verified need arises, bounding scope and duration instead of granting standing broad privileges.

A JIT request can include:

| Component | Example |
| --- | --- |
| Subject | Authenticated support staff |
| Reason | Handling an open escalated ticket |
| Asset | `CASE-EXAMPLE-001`, not the entire table |
| Action | `read_original` for a piece of evidence needing review |
| Purpose | `verify_case_request` |
| Label | `RESTRICTED` per policy |
| Approver | Owner or authorized reviewer |
| Duration | Short window approved per risk |
| Additional conditions | MFA/step-up, managed device, valid session |
| Audit | Request ID, approval, grant, usage, and revocation timestamp |

### JIT Lifecycle

```mermaid
sequenceDiagram
  participant A as Requester
  participant W as Workflow / Approval
  participant I as IAM / Grant service
  participant P as PEP / Data service
  participant L as Audit store

  A->>W: Request asset/action/purpose/duration
  W->>W: Verify task, owner, label, reviewer
  W->>L: Log request/decision with metadata
  W->>I: Issue scoped, TTL-bound grant upon approval
  I-->>A: Bounded grant/session
  A->>P: Access specific asset
  P->>I: Verify active grant and conditions
  P-->>A: Action-filtered data
  P->>L: Log minimal access event
  W->>I: Revoke on task completion or expiry
  I->>L: Log revocation outcome
```

**An expired grant does not ensure previously downloaded data is revoked.** Design exports separately, limit download counts, and evaluate watermarking or commensurate measures where genuinely needed, clearly documenting the scope of technical control.

### Do Not Turn JIT into Rubber-Stamping

An `Approve for 24 hours` button granting tenant-wide access without linking a ticket still violates need-to-know. Scope should be narrow by asset/action/purpose; access can be shorter than default limits or revoked immediately upon ticket closure. Approvers need context and authority; never assume MFA on requests suffices on its own.

## 15. Emergency Access: Break-Glass Is Not a Routine Shortcut

Some incident scenarios may require **emergency access** to restore service or protect users when standard workflows cannot respond in time. If an organization permits *break-glass*, it must design:

1. **Clear activation criteria:** incident types, impact scope, request channel.
2. **Actor identification and strong authentication**, limiting who can activate it.
3. **Scope/asset/action/duration** as narrow as possible.
4. **Reason and incident reference** per procedure, without copying raw data into tickets.
5. **Independent audit**, alerts to supervisors, and post-event review.
6. **Automatic revocation mechanisms**, checking remaining valid caches/tokens/exports.
7. **Avoid reusing unaccountable shared accounts** whenever individual identity management is feasible.
8. **Separate operational permissions from content permissions:** a system outage does not automatically require opening all personal data.

For instance, an SRE inspecting a queue failure may only need **message IDs, statuses, and error codes**, not customer content. Only when reading original records is proven necessary and properly authorized should corresponding access be considered.

Break-glass does not replace routine processes; abuse is a signal requiring review.

## 16. Service Accounts, Background Jobs, and Processors Also Have Need-to-Know

Not just humans. A **service identity** can read data at scale, run automatically, and receive less UI scrutiny.

### Service-to-Service

- Issue **distinct workload identities per service/job**, avoiding a single shared token across all microservices.
- Separate read/write permissions by **resource, API operation, environment, and purpose**.
- A job processing statuses does not inherently have permission to read original ID files.
- Restrict data store/secret manager access to specific assets and bounded credential lifetimes.
- Govern event schemas, avoiding publishing raw entities merely because consumers "might need them."
- Monitor dormant service accounts or those with overly broad permissions.
- When a job is retired or repurposed, revoke grants/secrets and review remaining data.

### Processor/Subprocessor

An approved OCR provider receives **only the exact files/pages/fields needing extraction** for one activity; that does not allow the provider to use the data for marketing or training. Assess **actual roles, contracts, processing regions, subprocessors, authorized support staff, retention, and deletion/return** under applicable terms.

### Illustrative Permission Matrix

| Service | Needed permissions | Unneeded by default |
| --- | --- | --- |
| `notification-service` | Contact channel and send status for the exact event | Identity images, credentials |
| `identity-verifier` | Documents needed for the approved workflow | Entire ticket store or marketing data |
| `support-api` | Cases/fields per user permissions | Bulk raw exports by default |
| `analytics-job` | Approved datasets/aggregates | Unrestricted access to scans |
| `backup-worker` | Controlled backup/restore | Permission to decrypt and read content when unneeded |
| `rag-retrieval-service` | Indexes/chunks matching caller's ACL | All chunks of all tenants |
| `log-collector` | Event metadata and needed error codes | Raw passwords, Authorization tokens, OCR text |

## 17. Need-to-Know When Sharing, Exporting, and Creating Derived Data

Granting read permission in a source system does not authorize **moving data across new boundaries**.

For example, an employee assigned to a ticket may read customer contact details to resolve the request, yet has no right to send the full record to Google Sheets, personal email, BI warehouses, or unapproved model providers.

### Questions Before Every Egress

- Which person/recipient genuinely needs the information?
- Is the recipient's purpose separately approved?
- Is the original required, or is a **masked, redacted, tokenized, or aggregated** version sufficient?
- Does sharing change tenant, compartment, country/processing region, or processor role?
- Will the destination keep copies, logs, prompts, indexes, backups, or export files?
- Once the purpose ends, to what extent can shared data be revoked or dispositioned?
- Is there approval evidence for the **output version** rather than relying on source labels?

### Derived Data Is Not Automatically Less Sensitive

OCR text can hold full ID numbers from the original file; summaries may quote names and details verbatim; joining multiple tables can increase identifiability; embeddings can still relate to sensitive data. Therefore:

- Attach appropriate `source_asset_id`, `tenant_id`, `classification`, `acl_ref`, `purpose`, and version to outputs.
- Evaluate access policies against both **output and related sources**, per processing type.
- Never auto-label `PUBLIC` after summarization, pseudonymization, or vectorization.
- Downgrade output labels only after **content/risk inspection and policy-compliant approval**.
- When a source changes labels or loses permissions, identify outputs requiring re-evaluation/reindexing/invalidation.

## 18. Need-to-Know in AI and RAG

For RAG, a dangerous mistake is stuffing all retrieved chunks into the prompt and simply instructing the model **"not to disclose unauthorized documents."** By then, unauthorized data has already crossed the boundary to the model or provider.

### Principled Flow

```mermaid
flowchart TD
  SOURCE["Source: label + tenant + owner + ACL + purpose"] --> CHUNK["Chunk / embed / index with lineage"]
  ACTOR["Requester + workflow"] --> AUTH["Authentication + resolved purpose"]
  AUTH --> FILTER["Authorized retrieval scope"]
  CHUNK --> FILTER
  FILTER --> VERIFY{"Verify per-chunk/source permission"}
  VERIFY -- "Insufficient metadata/permission" --> DENY["Exclude chunk from prompt"]
  VERIFY -- "Authorized" --> MIN["Select minimal excerpts and fields"]
  MIN --> MODEL["Approved model/provider"]
  MODEL --> CHECK["Check output / citations / source rights"]
  CHECK --> ANSWER["Return to right recipient and purpose"]
  CHECK --> CACHE["Cache by tenant/subject/source version"]
  SOURCE --> INVALIDATE["Revoke/change permission/delete source"]
  INVALIDATE --> CHUNK
  INVALIDATE --> CACHE
```

### Easy-to-Miss Pitfalls

1. **Untrusted metadata:** Ingestion auto-tags chunks `public=true` without checking the source.
2. **Shared vector index:** Separate collection names are insufficient for tenant isolation; filters and permission verification must be exact.
3. **Search snippets/titles:** Titles or citations alone can leak unauthorized data.
4. **Embeddings:** Not automatically anonymous; assess risk and restrict usage per source.
5. **Context caches:** Identical questions from two users may not share cached answers.
6. **Tool calling:** A model might invoke a tool with an ID unauthorized for the requester; tools must enforce authz like standalone APIs.
7. **Outputs:** Models can combine data across sources or create new inferences; evaluate before sharing.
8. **Training/evaluation:** Permission to assist users does not authorize using conversations for training.
9. **External model providers:** Assess purpose, inputs, retention, subprocessors, and relevant conditions.
10. **Source deletion/editing:** Identify affected chunks, caches, summaries, logs, exports, and copies via lineage.

Need-to-know in AI means **authorizing the data actually fed into tools and information actually returned**, not merely crafting polite prompts.

## 19. Logs, Audits, Backups, and Test Data

Auxiliary systems often hold broad access for operational reasons. They still require need-to-know.

### 19.1. Logs and Telemetry

Operations teams usually need to know **what event occurred**, not read raw customer records. Logging designs should favor:

- `correlation_id`, controlled `asset_ref`, error codes, actions, decisions, timestamps.
- Never log raw `Authorization` headers, session tokens, passwords, document files, or full requests/responses.
- Restrict access to sensitive debug contents; apply review and appropriate retention if collected under exceptions.
- Do not ship logs containing personal data to monitoring SaaS outside approved purposes.

### 19.2. Backup and Restore

Backups can hold data across all labels. Backup or restore operators **need recovery capability**, not default access to inspect individual record contents. Restrict export/download privileges, manage keys, separate roles, and audit restores.

Post-restore, **re-apply classification states, ACLs, revocations, retention, and deletions** that occurred after the snapshot. An old snapshot must never become a path to access records a user is no longer authorized to view.

### 19.3. Test and Staging

Developers need to test authorization rules and data processing, not **real production data** by default. Prefer synthetic data; in exceptional cases using real-derived data, evaluate purpose, transformations, accessors, re-identification risk, retention, logs, and vendors.

### 19.4. Support and DBA Access

Support staff or DBAs should not hold full-data access merely to fix rare bugs. Provide **reduced-data views, incident-scoped queries, time-bound JIT grants, and auditing**, while separating infrastructure managers from those authorized to read content wherever feasible.

## 20. Access Reviews and Revoking Excess Permissions

Need-to-know is a requirement that **changes with tasks**, so grants cannot merely be checked at onboarding and kept indefinitely.

### Access Review Process

1. **Inventory current permissions:** groups, roles, direct grants, service accounts, API keys, JIT grants, storage ACLs, and exports.
2. **Assign owners** to asset categories and data groups; define who approves original reads or exports.
3. **Reconcile tasks:** Does the user still belong to the relevant project, tenant, case, ticket, or workflow?
4. **Reconcile actions:** Do they still need `read_original`, `download`, `bulk_export`, or only `read_masked`?
5. **Evaluate expirations:** Have temporary grants, vendor accounts, tokens, and permissions of departed/transferred staff been revoked?
6. **Review indirect permissions:** nested groups, admins, shared service accounts, cloud roles, database views.
7. **Record decisions:** keep/reduce/revoke/review, approver, reason, scope, timestamp, and policy version.
8. **Execute and verify:** never equate "revocation approved" with the system having successfully revoked access.
9. **Handle downstream effects:** affected caches/sessions/tokens, signed URLs, copies/exports, and data processors.
10. **Monitor drift:** permissions reappearing after redeploys, group syncs, restores, or migrations.

### Unused Access Is a Signal, Not Proof

An account that has not read data for months might still hold a periodic on-call duty. Conversely, a daily-used permission might still be **out of purpose**. Never keep/remove grants based solely on usage counts; require owner confirmation of need and risk level.

### Shared Accounts and Delegated Access

When multiple people share credentials, proving who needed to know what becomes very difficult. Prefer individual/workload-specific identities, scoped roles, time-bound delegated access, and audits tied to accountable individuals. If legacy systems force shared accounts, enforce compensating controls and a deprecation roadmap.

## 21. Auditing Access Decisions Without Copying Data

Audits must suffice to detect mis-authorization and prove policy compliance, yet audit records themselves are assets requiring classification, restricted access, and retention.

### Synthetic Event Sample

```yaml
event_id: ACCESS-DECISION-EXAMPLE-001
occurred_at: "2026-11-30T09:35:00+07:00"
actor_ref: SUPPORT-USER-EXAMPLE-007
actor_type: human
tenant_ref: TENANT-EXAMPLE-A

resource:
  asset_id: CASE-EXAMPLE-104
  asset_type: support_case
  classification_ref: CLASSIFICATION-V2
  resource_version: 12

request:
  action: read_masked
  activity_id: ACT-RESOLVE-CASE
  purpose_ref: approved_case_support
  destination: approved_support_ui

authorization:
  relationship_ref: ASSIGNMENT-EXAMPLE-104
  role_ref: assigned_support_agent
  policy_version: NEED-TO-KNOW-V3
  decision: ALLOW_MASKED
  reason_code: ASSIGNED_CASE_AND_PURPOSE_VALID

audit:
  correlation_id: CORR-EXAMPLE-001
  raw_record_in_audit: false
  raw_identity_document_in_audit: false
  retention_policy_ref: ACCESS-AUDIT-RETENTION
```

**Never log raw records, document numbers, passwords, tokens, or prompts** merely to prove an allow or deny decision. `asset_id` or `actor_ref` can also link to individuals in real environments; restrict audit access and retention per policies/obligations.

### An Allow Event Does Not Prove the Entire Chain Is Safe

An `ALLOW_MASKED` decision in the API does not guarantee object storage blocks direct downloads, BI jobs do not export raw data, or caches do not store plaintext. Test and monitor across **actual PEPs**, especially bypass paths.

When access is denied, log security decisions (resource ref, reason code, actor, time) as needed for investigation, without disclosing extra resource details to the caller unless policy permits.

## 22. Connecting Need-to-Know with Retention and Deletion

**Read permission** and **data retention permission** are not the same decision.

A file may need to be retained for reconciliation obligations while support staff no longer need access after closing the ticket. In that case:

- Revoke operational access and confine the file to a tightly controlled storage zone.
- Do not use the file for new purposes outside the approved scope.
- Determine the retention end date/event under a separate policy.
- Delete/restrict temporary copies, caches, OCR, indexes, exports, and processor copies once corresponding needs expire.
- Audit deletion status and exceptions without copying file contents.
- On backup restore, never restore outdated out-of-scope permissions.

Conversely, someone permitted to read data is not authorized to **delete evidence under a retention obligation** without authority. `delete`, `restore`, and `change_retention` actions require distinct permissions and cannot be inferred from `read`.

### When Access Is Revoked Yet Copies Persist

Revoking access for user A should immediately affect **APIs, download gateways, search, and A-scoped caches** within system capabilities. Yet already-downloaded CSVs or documents sent externally cannot be revoked like online access. Govern exports upfront, limit recipients, enforce retention, and establish post-sharing processes; never promise "revoke access" means all copies have vanished.

## 23. End-to-End Need-to-Know Testing

Test suites should use **synthetic records, users, and tokens in an isolated environment**, covering both permitted and forbidden scenarios.

| Scenario | Expected |
| --- | --- |
| Assigned agent views status of right ticket/tenant | `ALLOW`, only needed fields |
| Same agent views policy-masked contact | `ALLOW_MASKED`, response lacks raw fields |
| Same agent downloads original ID image without permission | `DENY` at both API and object gateway |
| Agent with same role yet unassigned | `DENY` by relationship |
| Tenant A agent calls tenant B record ID | `DENY`; no content or sensitive metadata leaked |
| High-clearance user in different compartment | `DENY` when scope fails |
| Authorized reviewer accesses original for right case, purpose, conditions | `ALLOW` per policy, minimal audit logged |
| Request self-asserts `purpose=approved` for invalid workflow | `DENY`; server verifies purpose |
| Client modifies `tenant_id` or `assigned_agent_id` | Does not alter authorization source; `DENY` if wrong |
| API returns full entity then frontend hides fields | Contract test fails; backend emits allowlisted fields only |
| Search/filter endpoint allows paging across all tickets | Must apply row/resource scope to counts, lists, facets, exports |
| Signed URL keeps downloading raw after access revoked | URL/gateway must enforce within system limits and policy |
| Tenant A cached answer served to tenant B | No content leaked via shared cache |
| RAG retrieves chunks of out-of-relationship ticket | Blocked before prompt, including snippets and citations |
| Model tool passed ID outside requester's permissions | Tool enforces authz independently and denies |
| Source label elevated before index reindexing | Do not serve via stale ACL; alert pending state |
| BI service account attempts raw identity document export | `DENY` due to out-of-purpose and action |
| New OCR processor receives image without approval | `DENY/REVIEW` egress |
| Backup operator reads content without content rights | Never auto-`ALLOW` solely from ops rights |
| Developer uses production customer copies for testing | Not default; review, prefer synthetic data |
| User changes department or ticket is reassigned | Revoke/recompute grants and related caches |
| JIT grant expires while user still has session | `DENY` after expiry, do not trust UI state |
| Break-glass triggered without incident/owner | Block or alert per emergency policy |
| PDP or assignment registry fails | Never fail open; apply defined safe behavior |
| File past retention kept because role can view | Enforce retention/deletion per separate policy |
| Deletion request involves assets under retention obligation | Do not delete wrongly; route cleanly with evidence |

### Testing Against IDOR/BOLA and Bypasses

Do not test only the UI. Test direct APIs, file download URLs, nested GraphQL resolvers, query filters, cursor pagination, batch endpoints, search indexes, webhooks, and exports. A `hasRole("support")` rule offers insufficient protection if the endpoint still accepts any record's ID.

### Testing Mid-Flight Changes

- Ticket reassigned to B while A is downloading a file.
- Label elevated from `INTERNAL` to `RESTRICTED` while cache holds old version.
- User grant revoked while technical session/token remains valid.
- Approval valid at request time yet expired before export execution.
- Paginated query returns newly out-of-scope records.

These race conditions require **versioning, conditional access, URL/cache bounds, and re-checks** commensurate with risk; never promise immediate revocation of content a user has already finished downloading.

## 24. Common Design Mistakes

1. **"Logged in, so allowed to view":** Authentication does not prove need.
2. **"Same role, so allowed to view all records":** Missing tenant/resource/relationship.
3. **"High clearance grants reading":** Label and specific task need are separate conditions.
4. **"Just hide the export button":** Direct endpoints or object URLs remain open.
5. **"Frontend masking is enough":** Raw data already crossed the API and may hit logs/caches.
6. **"Purpose is a client-sent string":** Clients can self-assert valid purposes.
7. **"Infrastructure admins have full rights to read content":** Separate operational privileges from data access where feasible.
8. **"View means download/share":** Actions must be checked separately.
9. **"Checked only in the controller":** Query layers, jobs, exports, file services, and RAG can bypass.
10. **"Checked only tenant":** Within a tenant, ticket assignment, purpose, and field scope still apply.
11. **"Time-bound JIT is enough":** Short-lived access to the entire store still violates need-to-know.
12. **"Break-glass for convenient debugging":** Lacks conditions, post-review, and revocation.
13. **"Service accounts need no review":** Workload identities often have massive access scale.
14. **"Vectorized data is anonymous":** Chunks, embeddings, and summaries carry lineage and source risks.
15. **"Revoked in IAM means done":** Signed URLs, caches, copies, and tokens may remain valid.
16. **"Read permission dictates retention":** Data may be retained for obligations without active operational read rights.
17. **"Logs/audits need full payloads":** Creates unnecessary sensitive copies.
18. **"Allowed to read means allowed to train AI":** Training is a separate activity/purpose.
19. **"Deleting source makes all copies disappear":** Backups, processors, BI, caches, and exports require separate governance.
20. **"Policy metadata = enforced policy":** Requires PEPs and end-to-end permission testing.
21. **"Grant at login and never revisit":** Tasks, teams, assignments, and labels change.
22. **"Deny everything to be safe":** Disrupts valid tasks; provide minimal sufficient access and clear approval paths.
23. **"Ignoring direct API/BOLA":** Predictable IDs or spoofed headers bypass the UI.
24. **"Allowing when attributes fail":** Missing label/assignment metadata does not imply access is permitted.

## 25. Comprehensive Practice Exercise

An enterprise operates a sales and customer support platform. Assets include:

- **A — Tickets:** status, messages, assignee, tenant, and timestamps.
- **B — Identity document photos:** submitted only for requests requiring special verification.
- **C — OCR text:** derived from B, potentially containing national ID numbers.
- **D — `verification_status`:** verified status from a specialized workflow.
- **E — Weekly reports:** needing only ticket counts by team/week, yet the pipeline currently includes raw customer data.
- **F — RAG index:** built from tickets and OCR text, missing ACLs/tenants on some chunks.
- **G — Logs, backups, tests, and OCR processor:** potentially holding copies of B/C.
- **H — BI service account:** holding rather broad read privileges on the production database.

Three subjects:

1. **Support agent S:** assigned to ticket `CASE-A` in tenant X.
2. **Reviewer R:** authorized to verify identity for ticket `CASE-A` for a specific duration and purpose.
3. **Support agent T:** same role as S, yet only handles `CASE-B` in tenant Y.

A transaction partner only needs to know D. The BI team needs E. Engineering wants to use all of F for an internal chatbot; operations wants read access to all documents "for quick debugging."

### Tasks

1. Build a **subject–resource–action–purpose–scope–duration** matrix for S, R, T, BI, the processor, and the chatbot.
2. Determine minimal fields S needs from A/D and R needs from B/C; distinguish `read_masked`, `read_original`, and `export`.
3. Design policy checks for exact ticket, tenant, classification, purpose, and assignment relationship; do not trust client-supplied tenant/role.
4. Propose API projections for status views, minimal egress flow for the partner, and aggregated dataset E for BI.
5. Design how to handle F missing permission metadata; specify conditions for RAG to retrieve chunks and use caches.
6. Explain when JIT is needed, who approves, duration/scope, and how it is revoked.
7. Provide at least eight positive/negative tests covering cross-tenant, BOLA, export, provider, service account, revoked grant, and source reclassification.
8. Describe the permission lifecycle after ticket closure and its relationship with retention/deletion of B/C/G.

### Suggested Answers

| Subject | Suggested minimal permissions | Not granted by default |
| --- | --- | --- |
| **S** | View status and reduced contact details of CASE-A; right tenant/purpose | Download original B, view all tickets in tenant X or Y |
| **R** | View documents/fields genuinely needed for cross-check on CASE-A with valid entitlement and conditions | Use documents for marketing, training, or bulk export |
| **T** | Access only assigned tickets in tenant Y | Read CASE-A or tenant X data |
| **Partner** | Request code and status D needed for approved activity | Photos B, OCR C, full profiles |
| **BI** | Reduced dataset E assessed for inference risk | B/C or raw customer profiles |
| **Chatbot/RAG** | Only chunks authorized for requester, tenant, case, purpose | Uncontrolled retrieval across F lacking ACLs |
| **OCR Processor** | Minimal input for approved verification activity | Own purposes or other tickets' data |
| **SRE/DBA** | Operational metadata, controlled JIT if genuinely needed beyond that | Standing permission to read all scan contents |

**Positive tests:** S views CASE-A status; R views original B under valid time-bound JIT permission; BI receives checked and approved statistics E; partner receives minimal D.

**Negative tests:** T calls CASE-A API; S downloads original B from object URL; client modifies tenant ID; BI service exports C; chatbot retrieves chunks from CASE-B into prompt; user reads cache after revocation; processor receives unapproved file; break-glass without matching incident/approval.

**Access and deletion:** When CASE-A closes, review and revoke operational rights of S/R, invalidate URLs and caches, and dispose of temporary copies per policy. B, C, and G may have distinct retention conditions; neither arbitrarily delete legally retained items nor continue granting access solely because data remains stored. Derived F and processor copies must be tracked via lineage.

### Self-Check Questions

- Can someone with `RESTRICTED` clearance read every scan with that label?
- Does holding the `support-agent` role suffice to read any ticket?
- Can a masked version replace all ticket authorization checks?
- Does an expired JIT grant automatically delete CSVs the user previously downloaded?
- Can RAG retrieval expose chunks to a model and rely on the prompt to refuse disclosure?
- Does retaining data per retention obligations mean every employee still needs read access?

All six answers are **no**. Need-to-know demands decisions by **asset, task, relationship, action, purpose, scope, and time**, enforced and tested at every point data passes through.

## Key Takeaways

**Need-to-know is the principle of letting subjects know only the exact information required to complete an authorized task, at the right time and within the right scope.** It complements least privilege and classification: **the right role or clearance is insufficient** without business relationship, tenant, purpose, and action-specific authorization. Systems should combine RBAC/ABAC/ReBAC, verified field projections and masking, and authorization across APIs, databases, storage, exports, services, and AI/RAG; use JIT, access reviews, and revocation when needs end. All source and derived data, logs, backups, test environments, and processors must be governed by separate purposes, labels, retention, and deletion so access restriction never stops at a single UI button.
