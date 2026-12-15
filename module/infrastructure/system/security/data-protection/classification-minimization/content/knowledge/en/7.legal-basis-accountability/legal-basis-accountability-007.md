# Data owner approval

## 1. What is data owner approval and what problem does it solve?

In data governance, **data owner approval** is a decision by the **data owner** or a validly delegated representative regarding a proposal to use, access, share, transform, retain, or delete data within **assigned authority**. Decisions must rest on a concrete purpose, classification tier, necessity, recipients, risk, and other mandatory conditions. They must be traceable and enforced via technical controls or operational procedures.

The **"Data owner approval"** topic sits in the **Legal Basis and Accountability** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies: inventory, sensitivity labeling, purpose and sharing scope definition, masking, collection reduction, retention, data deletion, and protecting logs, copies, and test data across the full lifecycle. Data owner approval is an **accountability checkpoint** ensuring data-use decisions are recorded and translated into actual system behavior.

For example, the analytics team asks to copy all order data into a BI tool. The data owner must not simply click "Approve" because the team belongs to the same company. The approver must know **which metrics the tool needs to measure, whether full names and phone numbers are truly needed, where copies will reside, who may download, how long data will be kept, and whether processing conditions have been verified by competent functions**.

After this lesson, learners can:

1. Distinguish **data owner approval**, **valid processing basis/conditions**, **data subject consent**, **information security approval**, and **technical authorization**.
2. Identify which changes require submission to a data owner and the minimum request record.
3. Build an approval workflow that checks purpose, classification, sharing scope, minimization, retention, and copy handling.
4. Establish authority boundaries, role allocation, conflict handling, exceptions, and validity periods.
5. Translate approved decisions into controls across APIs, IAM, exports, logs, BI, tests, backups, and data deletion.
6. Collect verification evidence and re-evaluate when purpose, data, or recipients change.

## 2. First, distinguish the different kinds of "permitted"

A data processing activity may require **multiple conditions simultaneously**; satisfying one condition does not automatically satisfy the rest.

| Concept | Question to answer | Typical actor or ground |
| --- | --- | --- |
| **Business necessity** | Is the data genuinely needed for a specific business outcome? Is there a lower-data option? | Requesting team and data owner, advised by steward |
| **Valid processing basis/condition** | Is the activity permitted under applicable policies, contracts, and laws? | Assessment by competent function, legal/privacy when needed |
| **Data subject consent** | Did the individual provide appropriate consent where law or policy requires it? | Consent collection and management flow per applicable basis |
| **Data owner approval** | Does the owner permit using this asset for the proposed purpose, scope, and duration? | Data owner or properly scoped delegate |
| **Security approval / risk acceptance** | Do controls meet requirements? Who has authority to accept residual risk? | Security and risk-accepting authority per internal rules |
| **Technical authorization** | Which data may the identity/actor access in the current call? | IAM, policy engine, application, database |

**Data owner approval does not create a lawful basis.** Internal sign-off does not replace identifying notice duties, processing conditions, rules for sensitive data, or data subject rights under applicable law. Meanwhile, even where law permits an activity under certain conditions, an organization may still require **internal approval** and extra risk controls.

Do not confuse the **data owner** with the **person whom personal data describes**. In internal governance policies, the data owner is typically a role accountable for a data asset, whereas the **data subject** is the individual holding rights and interests over their personal data. A data owner's decision cannot extinguish that individual's rights.

### 2.1. Good approval is valid only within a defined scope

Compare two decisions:

- **Vague:** "Approve Analytics team to use customer data."
- **Verifiable:** "Approve monthly provincial delivery-aggregation job; export only month, province, completed order count, and average delivery duration to the named BI workspace; view permission restricted to operations team; exclude full names/phones/addresses; no onward sharing; follow approved retention; re-review if tool or purpose changes."

The second decision gives **boundaries for designing APIs, permissions, and test cases**. Without boundaries, an approval can be interpreted as permission to use data for activities never examined initially.

## 3. Determining who holds approval authority

Not everyone with read access to data has authority to permit others to use it. Data owners must be **explicitly designated** in the data inventory or governance charter. In multi-domain systems, a dataset may combine data from multiple owners; in that case, define a co-approval workflow or an authorized decision body.

| Role | Responsibilities and limits |
| --- | --- |
| **Data owner** | Accountable for purpose, classification tier, usage scope, and sharing decisions per delegation; has authority to reject or require narrowing |
| **Data steward** | Standardizes records, checks inventory/lineage, proposes labels, spots excess data, tracks decisions and evidence |
| **Proposing business/product owner** | Explains need, outcomes, duration, lower-data options, and impact if access is denied |
| **Technical owner/custodian** | Evaluates feasibility, data residency, IAM, APIs, logs, backups, deletion, and implements approved controls |
| **Security** | Assesses threat scenarios, authorization, protective controls, residual risk, and escalation cases |
| **Privacy/legal/compliance** | Advises on or verifies processing conditions/bases, applicable obligations, purpose limits, and partner agreements |
| **Risk-accepting authority** | Decides whether to accept exceptions or residual risk under a separate governance framework |
| **Data consumer/recipient** | Proves scope of data needed; accountable for adhering to purpose, export limits, and retention periods |

In smaller organizations, one person may wear multiple hats, yet must record **which role they act in when making a decision**. For instance, an operations engineer authorized to create backup copies may not have authority to approve sending that data to an advertising partner.

### 3.1. Sample RACI allocation

RACI stands for **R** (Responsible), **A** (Accountable), **C** (Consulted), and **I** (Informed).

| Activity | Data owner | Data steward | Requesting team | Security/Privacy | Engineering |
| --- | --- | --- | --- | --- | --- |
| Define and justify purpose | A | C | **R** | C | C |
| Gather metadata and check record completeness | A | **R** | C | C | C |
| Propose classification and minimization options | A | **R** | C | C | C |
| Assess domain-specific processing conditions | C | C | C | **R** per assignment | I |
| Approve sharing scope for asset | **A/R** | C | I | C | C |
| Approve exceptions exceeding risk threshold | C | C | I | C or R | C; delegated authority is A |
| Implement IAM, field scope, TTL, log controls | A | C | C | C | **R** |
| Verify post-deployment scope and review | A | **R** | C | C | **R** technical part |

This is a governance design example, not a mandatory rule. Real authority must rest on charters, delegations, and applicable requirements. **A data owner must not assume authority to approve legal exceptions or accept risks above their level** unless the organization explicitly delegates that authority.

## 4. Situations requiring data owner approval

Every routine query does not need a new ticket. Organizations should approve **purposes, user groups, processing types, and data scopes** at the policy or request level, then let systems enforce individual accesses within those bounds. When material conditions change, re-evaluate.

| Situation | Why review is needed | Scope requiring decision |
| --- | --- | --- |
| **New processing purpose** | May lie outside approved purposes | Outcome, basis, fields, recipients, retention |
| **Adding recipient/partner** | Data enters new environments, permissions, and obligations | Recipient, fields/records, onward sharing, processing location, deletion |
| **Opening broad view or bulk export** | Increases volume of data a single account can extract | Subjects, roles, quotas, rationale, audit |
| **Using real data in dev/staging** | Creates copies in differently configured environments | Row count, de-identification, duration, exceptions |
| **Creating new BI store, search index, export file** | Adds storage points, linkage risk, and harder deletion | Derived schema, permissions, pipelines, lifecycle |
| **Adding sensitive fields or joining sources** | Changes impact and re-identification potential | Re-classification, processing operations, controls |
| **Extending retention or changing deletion policy** | Increases how long data exists | Need, retention duty, copies, expiry conditions |
| **Changing storage location or partner infra** | Access boundaries, processing location, and provider change | Infrastructure, regions, obligations, controls, contracts |
| **Stopping processing/deleting sensitive data** | May affect operations, evidence, or retention duties | End of purpose, hold exceptions, deletion mechanism |

Example of a case **not needing manual approval every time**: a support agent already granted permission to read specific fields of **orders they are actively handling**, within approved policy duration and scope. The app must still check identity and authorization on every request. If the agent wants to export **all customers**, that is a scope change requiring the corresponding control step.

### 4.1. Automation under an approved policy

Routine access decisions may run via **policy-as-code**, such as role, tenant, assigned order, and order status. Automation applies only within boundaries approved by the owner; it **never replaces assessing new purposes** or legal conditions.

## 5. What must an approval request record contain?

For sensitive data, approval is meaningful only when the decision-maker sees the information needed to weigh trade-offs. At minimum:

| Group | Required info | Purpose of info |
| --- | --- | --- |
| **Identity** | request_id, date, requester, owner, objective | Trace the request |
| **Purpose** | purpose_id, business output, use case, duration | Separate concrete need from vague goals |
| **Data** | asset_id, classification label, field scope, record scope | Know precisely which data is processed |
| **Operations** | read, write, aggregate, transmit, export, copy, delete | Grant proportional permissions |
| **Flows and storage** | source, target, location, third parties, logs/backups/tests | Reveal new exposure points |
| **Minimization** | lower-data options, necessity rationale per field | Prevent excessive grants |
| **Processing conditions** | basis and competent function's assessment, restrictions | Avoid substituting internal sign-off for other conditions |
| **Controls** | IAM, masking, encryption, monitoring, export limits | Reduce likelihood and impact of incidents |
| **Lifecycle** | retention, end trigger, deletion trigger, backups/partners | Avoid indefinite data persistence |
| **Decision** | approver, role, status, conditions, validity limit, evidence | Translate into verifiable policy |

A record saying **"approved=true"** without purpose, subjects, data level, or duration is too weak to serve as grounds for enforcing permissions.

### 5.1. Example of a well-written request description

Operations wants to track delivery failure rates by **month and province**. A sound request can state:

> Requesting an aggregated table in the internal BI workspace containing month, province, completed order count, failed order count, and average delivery duration. Do not transfer full names, phone numbers, street addresses, or customer IDs. The table is regenerated from the transaction source and kept per the approved analytics schedule; view permissions are restricted to the operations team.

Approvers may request an additional check on **small groups** or inference risks across combined reports. This shows "aggregated data" still needs impact checks rather than defaulting to public.

## 6. Approval workflow from proposal to enforcement

~~~mermaid
flowchart TD
    A[Proposal to process or share data] --> B[Data steward checks record and inventory]
    B --> C{Purpose, owner, fields, and recipients clear?}
    C -->|No| D[Return request for missing evidence]
    D --> B
    C -->|Clear| E[Assess necessity and lower-data options]
    E --> F[Check labels, processing basis, and risk]
    F --> G{Any mandatory conditions unmet?}
    G -->|Yes| H[Do not deploy; escalate to competent team]
    G -->|No| I[Data owner evaluates scope and conditions]
    I --> J{Decision}
    J -->|Reject| K[Record rejection rationale]
    J -->|Request changes| D
    J -->|Approve with conditions| L[Implement controls and verify conditions]
    J -->|Approve| L
    L --> M{Technical verification PASS?}
    M -->|No| N[Block activation and fix]
    N --> L
    M -->|Yes| O[Activate within approved scope and duration]
    O --> P[Monitor, recertify, revoke, or delete]
~~~

### Step 1 – Intake

The proposer describes the **desired outcome**, rather than just submitting a column list to download. If a request says "need all customer data for analytics", the steward asks to narrow by analysis type, record count, timeframe, recipients, and data representation.

### Step 2 – Check inventory and boundaries

Cross-check **data asset, owner, classification tier, data lineage, origin, and copies**. If data ownership or travel paths are unknown, clarify before approving. Datasets joining multiple domains may require multi-owner consent or an authorized council.

### Step 3 – Assess necessity and lower-data alternatives

Require justification for each field group or operation tied to business results. Ask: *Can we compute at source, aggregate before sending, scope by order/tenant, share only reference IDs, reduce precision, or use synthetic data?* If a lower-data alternative meets requirements, prioritize it.

### Step 4 – Verify processing conditions and assess risk

Assigned competent teams check **processing conditions**, notice/sharing duties, contractual rules, and impact assessments where applicable. Security evaluates permissions, exposure points, re-identification risk, recipient risk, and controls proportional to the label. If a mandatory condition is missing, an owner's signature cannot bypass it.

### Step 5 – Data owner issues a bounded decision

The data owner may **approve**, **approve with conditions**, **request changes**, **reject**, or **escalate** if beyond their authority. Clearly record conditions that must pass **before activation**; incomplete conditions do not count as active permission.

### Step 6 – Technical owner implements and verifies

Approval moves to active state only once IAM/API/data pipelines/logs/retention satisfy approved boundaries, backed by tests and evidence. Service accounts or admin tools must not automatically receive broader rights for "operational ease".

### Step 7 – Recertify and revoke

Set validity periods or review triggers: project end, partner change, added fields, purpose change, incident, storage relocation, or owner change. Upon expiry or end of purpose, **revoke permissions, stop processing flows, handle copies, and store evidence** per applicable schedule/obligations.

## 7. Approval statuses and handling

| Status | Meaning | Enforcement effect |
| --- | --- | --- |
| **DRAFT** | Under preparation, incomplete record | No access granted |
| **PENDING_REVIEW** | Submitted, under review | No new access granted |
| **NEEDS_CHANGES** | Scope adjustments, extra evidence, or conditions needed | Not activated |
| **APPROVED_CONDITIONAL** | Owner agrees provided stated conditions are met | Activate only after verifying conditions and other approvals |
| **APPROVED_ACTIVE** | Decision and all deployment conditions verified | Grant strictly within scope and duration |
| **REJECTED** | Request denied with reasons | No access granted |
| **SUSPENDED** | Paused due to risk or unmet conditions | Revoke/temporarily block matching access |
| **EXPIRED/REVOKED** | Expired or revoked | Stop old-scope processing; handle remaining data |

These statuses are an **illustrative governance model**, not a mandatory standard. The crucial rule is **fail closed**: pending records, expired approvals, or unmet conditions must never default to valid permission.

## 8. Approval tied to data classification and data minimization

Data labels reflect consequences if data is exposed, altered, misused, or unavailable; approvals answer **who may use which data, for what purpose, and until when**.

| Data type / scenario | Owner's questions | Example approval boundary |
| --- | --- | --- |
| **Recipient contact details** | Who genuinely needs phone number and address? | Only the delivery driver assigned to the order during delivery window |
| **Customer data for BI** | Do viewers need individual customers or just metrics? | Aggregated table only, checked for re-identification |
| **Credentials, API keys, tokens** | Any reason to move secrets to another system? | Keep secrets in secret manager; never accept logging or test datasets |
| **Confidential data exports** | How many rows, who receives, how long do links last? | Controlled export, fixed scope, download expiry, deletion schedule |
| **Test data** | Which test cases cannot use synthetic data? | Synthetic data by default; separate exception if approved |
| **Merged multi-source data** | Does joining reveal new behaviors or identities? | Re-evaluate labels, purposes, and rights on derived output |
| **Backups and archives** | What recovery level is needed, for how long? | Per recovery targets and approved schedule; restrict restore access |

**Approval does not lower data sensitivity.** An API key approved for use by an owner still must be protected as a secret. Similarly, encryption or display masking reduces risk without making redundant copying necessary.

### 8.1. Broad role approval differs from specific access permission

An owner may approve the **delivery-agent role** to access the **recipient_phone** field for assigned shipments. This **does not mean** everyone holding that role can view all phone numbers. The system must also enforce **record scope** by order, tenant, status, and context.

## 9. Operationalizing decisions: approval records and policies

A decision record should link to **policies**, the **data catalog**, **API contracts**, and **test evidence**. Do not store real personal data or secrets inside approval records.

### 9.1. Illustrative YAML metadata

~~~yaml
approval_id: appr-delivery-analytics-2026-01
request_id: req-delivery-analytics-2026-01
status: APPROVED_CONDITIONAL
purpose_id: operations.monthly_delivery_performance
purpose_description: "Monthly delivery performance report by province"
data_assets:
  - asset_id: order.shipment_events
    original_classification: CONFIDENTIAL
    output_kind: aggregated_statistics
    allowed_fields:
      - report_month
      - province
      - delivered_count
      - return_count
      - average_delivery_minutes
    prohibited_fields:
      - recipient_name
      - recipient_phone
      - full_delivery_address
      - customer_id
    record_scope: approved_reporting_period_only
recipients:
  - recipient_id: internal-operations-bi
    environment: approved-reporting-workspace
    onward_sharing: prohibited
controls:
  - aggregation_at_source
  - review_small_groups_and_inference
  - enforce_reader_roles
  - audit_exports_without_raw_customer_data
  - approved_retention_and_deletion
retention_rule_ref: approved-operations-report-retention
legal_and_privacy_review_ref: verified-review-record
decision:
  approved_by_role: order-data-owner
  approved_by_identity_ref: owner-identity-in-approval-system
  decided_at: "2026-11-30"
  scope_version: 1
  conditions_before_activation:
    - verify_aggregate_query_and_small_group_controls
    - verify_bi_access_and_retention
  activation_status: blocked_until_conditions_pass
  review_triggers:
    - new_purpose
    - new_recipient
    - added_sensitive_field
    - material_pipeline_change
evidence_refs:
  - reporting-query-contract-test
  - bi-role-and-export-review
~~~

**These are hypothetical values for learning.** Values like `verified-review-record`, `owner-identity-in-approval-system`, or `approved-operations-report-retention` are placeholders for real references. Never assert an approval is complete merely because a YAML template has an `approved_by_role` field.

### 9.2. Illustrative policy-as-code

A data-access guard may require both an **active decision** and **exact-record permission**:

~~~python
def can_read_delivery_contact(actor, shipment, request_context, approval):
    if approval.status != "APPROVED_ACTIVE":
        return False
    if approval.purpose_id != "delivery.fulfill_assigned_shipment":
        return False
    if not approval.is_within_validity_window():
        return False
    if request_context.purpose != approval.purpose_id:
        return False

    return (
        actor.is_authenticated
        and actor.has_role("delivery-agent")
        and actor.tenant_id == shipment.tenant_id
        and actor.is_assigned_to(shipment.id)
        and shipment.status in {"READY", "IN_TRANSIT"}
    )

def delivery_contact_view(actor, shipment, context, approval):
    if not can_read_delivery_contact(actor, shipment, context, approval):
        raise PermissionError("Access denied")
    return {
        "order_id": shipment.order_id,
        "recipient_name": shipment.recipient_name,
        "recipient_phone": shipment.recipient_phone,
        "delivery_address": shipment.delivery_address,
    }
~~~

This is **pseudocode**, not a production implementation. In real systems, `request_context.purpose` must not be a client-supplied string accepted at face value; the server must bind purpose to **identity, policy, and approved workflows**. Access must be enforced server-side across all read paths, batches, exports, admin tools, and background jobs.

**A common implementation bug:** the API checks the role yet skips verifying exact tenant and assigned record. Users can read out-of-scope data even though the owner approved per-order access only. Approval records must be concrete enough to generate such negative test cases.

## 10. Approval conditions across the full data lifecycle

Data owner approval must span all points where data **resides or is forwarded**, not just the initial access request screen.

| Phase / point | What the owner must see | Corresponding control and evidence |
| --- | --- | --- |
| **Collection** | Purpose and necessary fields | Schemas/forms reject excess fields; validation tests |
| **Source database** | Owner, label tier, readable subset | IAM policies, DB permissions, risk-appropriate audit |
| **Internal APIs/sharing** | Consumers, field scope, record scope, actions | Server-side contracts and DTO/permission tests |
| **External partners** | Recipient identity, purpose, processing location, onward sharing | Approval flow, agreements, payload tests |
| **BI/analytics** | Need raw data or only aggregated reports? | Minimal queries, download limits, small-group inference checks |
| **Logs/tracing** | Fields genuinely needed to debug errors | Never log passwords/tokens/raw payloads; log tests |
| **Caches/queues/temp files** | Reason for copy, lifetime, readers | Field-reduced payloads, TTL/lifecycle, cleanup evidence |
| **Backups/snapshots** | Recovery objectives, copy count, restore permissions | Backup policy, expiry limits, restore and deletion checks |
| **Staging/test** | Genuine need for real data? | Synthetic data; separate scoped, time-bound exceptions |
| **Deletion/de-identification** | End of purpose or retention duty? | Deletion schedules, downstream systems, evidence and exceptions |

An approval to "use raw data for delivery" **does not automatically allow** copying the entire database to staging or logging delivery payloads centrally. Copies and secondary purposes must be reviewed independently or explicitly included in evaluated scope.

### 10.1. Copy permissions and retention

The same delivery address field may need retention in the orders database to fulfill orders, yet **caches only need minutes/hours matching functional needs**, while backups follow recovery policy limits. The data owner must approve objectives and boundaries; technical owners implement TTLs, permissions, logs, and expiry schedules.

For **immutable backups**, immediate per-record deletion may be infeasible. Decisions must specify expiry schedules, access restrictions, how to avoid restores resurrecting source-deleted data, and how compliance with applicable duties is demonstrated.

## 11. Exceptions and conflicts between decisions

The cases below require dedicated workflows rather than pushing through a single "Approve" button:

### 11.1. Unclear or missing data owner

If the inventory lacks a valid owner, the steward must ask competent authorities to assign one. Never treat owner silence or an aging request as **implicit approval**.

### 11.2. Multiple owners or joined data

A table combining customer, payment, and behavioral data may fall under multiple policies. Determine the owner of the **derived data** and rights of source owners. Lacking valid delegation, escalate to a council or competent authority under policy instead of having one person sign off for all.

### 11.3. "Urgent access" requests

Emergency procedures may exist, yet should limit purpose, duration, grantees, scope, and auditing, alongside proper approvals and post-incident review. Never grant rights above classification rules or skip legal conditions merely because of an "urgent" tag.

### 11.4. Exceptions lacking full controls

If an environment lacks field-filtering capabilities, choose a lower-risk option or **defer processing**. When an exception is permitted, records must list the competent risk acceptor, compensating controls, expiry date, and remediation plan. Data owners do not implicitly hold power to accept all security risks or breach processing obligations.

### 11.5. Old approvals and new purposes

Marketing wants to use phone numbers collected for delivery in a promotional campaign. This is a **different purpose**; delivery approval does not cover the campaign. Evaluate compatibility of the new purpose, processing conditions/bases, notices, and related rights, alongside internal decisions within delegated authority.

### 11.6. Revocation and incidents

When out-of-scope data usage is discovered, immediate access suspension and incident handling may be needed. Waiting for the next data owner meeting is inappropriate for exposed tokens or public sensitive exports. Afterward, update approval status, investigate scope, remediate copies, and adjust controls.

## 12. Producing evidence and verifying post-approval

**An approval record does not mean controls are working.** To close the accountability loop, pair approval records with execution trails:

| Question to prove | Appropriate evidence |
| --- | --- |
| Who decided and did they hold authority? | Owner/delegation list at approval time, signed audit log or approval workflow |
| How much was the proposal narrowed? | Pre/post-review comparison of field scope, record scope, consumers, retention |
| Does the API return only approved fields? | Contract tests, negative permission tests, response inspections |
| Are export/vendor permissions restricted? | IAM, BI roles, object storage permissions, DLP policies, flow traces |
| Is excess sensitive data in logs? | Error-case tests and filter configuration checks |
| Are unauthorized production copies in test? | Staging dataset catalog, synthetic data proof, secret checks |
| Do TTLs and deletions actually run? | Lifecycle configs, job outcomes, cache/index/downstream checks |
| Did processing stop upon expiry or revocation? | Permission revocation logs, stopped jobs, copy cleanups, partner notices if applicable |

Do not paste sensitive content into tickets as evidence. Store test IDs, permissioned log links, signatures/decisions, and check results without exposing raw source data.

### 12.1. Operational metrics

| Metric | How tracked | Limitation |
| --- | --- | --- |
| **Share of sensitive flows with owner approval** | Flows with active approval / detected sensitive flows | Denominator must include uncataloged flows |
| **Share of approvals with full scope** | Records having purpose, field/record/recipient/retention / total reviewed | Must verify content is genuinely specific |
| **Expired approvals still retaining access** | Active runtime permissions past expiry | High-priority fix due to policy-implementation drift |
| **Time from approval to control verification** | Time from decision until tests/IAM/retention pass | Delays can cause inconsistent deployments |
| **Number of data-minimized requests** | Fields, records, copies, or recipients removed after review | Measure alongside business functionality still succeeding |
| **Open or expired exceptions** | By owner, sensitivity tier, expiry, acceptor | Never use raw counts alone to judge risk |

Assessing **decision quality and alignment with runtime permissions** matters more than counting how many "Approve" buttons were clicked.

## 13. Case study exercise: request to use delivery data for BI

**Scenario:** An e-commerce company has a production orders table containing order ID, full name, phone number, email, street address, province, order value, status, and delivery date. An analytics team wants to sync **the entire table** to an external BI SaaS to report **delivery success rate by province and month**. The team asks for export rights for the whole department and plans to keep BI data indefinitely. To make it "safe", they propose encrypting in transit and masking phone numbers on the dashboard. The data owner receives a ticket with **Approve/Reject** buttons, lacking field lists, retention, recipients, and processing-condition assessments.

**Tasks:**

1. Name at least **six missing items** leaving the data owner with insufficient grounds to decide.
2. Propose a **specific purpose**, genuinely needed dashboard fields, and how to reduce data before sharing.
3. State who must be consulted and which conditions must complete before activation.
4. Draft a **conditional approval** decision with scope, validity limit, responsibilities, and review triggers.
5. Identify checks proving the decision is enforced across pipeline, BI, logs, backups, and test data.

### 13.1. Reference answer guide

**Missing grounds:** external SaaS/recipient not fully identified, purpose not described at operational level, field-by-field necessity unstated, export audience unrestricted, retention/deletion undefined, BI copies/caches/logs unassessed, processing conditions unreviewed, derived data unclassified, and inference risk unchecked. Transit encryption and dashboard masking **do not resolve** the SaaS storing unnecessary raw source data.

**Data reduction option:** compute completed orders, failed orders, and total orders by province/month at source; send only necessary aggregated figures to BI. Check small groups and linkage risks before treating data as lower sensitivity. Since the outcome is purely reporting, **do not transfer full names, phone numbers, emails, full addresses, or customer IDs**.

**Consultation and conditions:** data steward checks inventory/lineage; security evaluates IAM, exports, BI store; privacy/legal checks contextual processing conditions and recipient agreements; technical owner proves pipeline field filtering, logs free of raw data, deletion schedules, and synthetic test data.

**Sample decision:** "Conditionally approve sending monthly provincial aggregated metrics to the named BI workspace, viewable strictly by the operations team, with no access to granular customer data and no onward sharing. Prior to activation, complete processing-condition checks, recipient contract and permission verification, aggregated-query/small-group testing, and verification of logs, retention, and deletion mechanisms. Re-review at project end or upon changes to purpose, recipients, fields, or major scale. Status remains inactive until all conditions complete."

**Verification:** test BI dataset schema contains only approved columns; verify actual permissions and exports; test zero personal identifiers in logs/error payloads; reconcile retention and backup configs at destination; review test data, temp files, snapshots, and copy cleanup notices on completion.

## 14. Decision checklist for data owners

- [ ] Owner is recorded in inventory and holds **authority to approve that processing type**.
- [ ] Purpose is **specific, has measurable outputs**, and matches reviewed scope.
- [ ] Fields, records, operations, and recipients are described concretely enough to test.
- [ ] Options for **not collecting, not transferring, aggregating, pseudonymizing, or appropriate masking** were examined.
- [ ] Evaluated sensitivity labels, re-identification risks, and impact of joined data.
- [ ] Processing conditions/bases, sharing obligations, and applicable contracts verified by competent roles.
- [ ] Considered logs, analytics, caches, queues, export files, backups, tests, and partner copies.
- [ ] Permissions and technical controls have implementers, verification plans, and pre-activation gates.
- [ ] Retention, stop triggers, and deletion/de-identification reference approved policies.
- [ ] Status, approver, timestamp, scope, conditions, duration, and evidence sources are stored.
- [ ] Re-review triggers exist when adding fields or changing purposes, recipients, architecture, storage regions, or risk.
- [ ] Checked permission revocation and copy handling upon decision expiry.

**Remember:** data owner approval is an **accountable decision within a defined scope**, not an indefinite license to use data and not a substitute for a valid processing basis. The process adds value when it forces proposers to prove necessity, narrows fields/records/recipients/duration, documents decision-makers, and turns those conditions into permissions, tests, retention, and data deletion across the entire lifecycle.
