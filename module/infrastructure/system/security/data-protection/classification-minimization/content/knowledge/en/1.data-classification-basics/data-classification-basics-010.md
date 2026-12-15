# Classification in Zero Trust

## 1. Context and Objective

In traditional perimeter-based security models, a user or service inside the internal network could receive excessive implicit trust. This is especially dangerous when data is replicated across APIs, databases, analytics tools, storage repositories, logs, and test environments. A valid account can still be compromised; an internal device can still be infected with malware; an employee permitted to view part of a profile is not thereby permitted to download the entire profile.

**Zero Trust** focuses on protecting each individual resource rather than granting trust by network location. Every access request must be evaluated against identity, privileges, device posture, context, risk, and current policy. For data resources, the **classification label** is a critical attribute deciding who may view which data, for what purpose, under what conditions, and at what level of detail.

This lesson belongs to the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, aiming at designing lifecycle data classification and minimization policies: inventory, sensitivity labeling, defining purpose and sharing scope, masking, collection limits, retention, deletion, and protecting data across logs, copies, and test environments.

After this lesson, learners can:

- Distinguish **data classification** from authentication, role-based access control, and encryption.
- Build a label scheme with clear criteria applied from field level up to files, datasets, and copies.
- Turn classification labels into conditions inside context-aware Zero Trust access policies.
- Design measures to reduce data exposure: denial, field filtering, masking, export limits, retention, and deletion.
- Recognize common failures when labels are missing, lost on copy, improperly downgraded, or unenforced on secondary access paths.

## 2. What Role Does Data Classification Play in Zero Trust?

**Data classification** is the process of determining sensitivity levels and potential impacts if data is accessed, disclosed, altered, or lost unexpectedly. Results are typically expressed via a **classification label** alongside supplementary attributes such as data category, owner, usage purpose, and retention duration.

For example, a customer support ticket may hold a routine request summary, a phone number, and identity verification information. These three fields do not necessarily share the same sensitivity. If the entire ticket is treated as one "internal" block, the system may expose more personal data than genuinely needed for handling.

In Zero Trust, classification supplies the answer to **"At what level must this resource be protected?"** The system must still evaluate other questions:

| Decision Question | Example Attributes | Role |
| --- | --- | --- |
| Who is requesting? | Authenticated identity, groups, roles, job attributes | Identify the subject and assigned privileges |
| What is being accessed? | Classification label, data category, owner, field set | Determine resource risk and protection level |
| For what purpose? | Customer support, operations, auditing purpose | Restrict usage strictly to approved purposes |
| Under what circumstances? | Managed device, risk signals, timestamp, session | Apply dynamic conditions, reduce trust as risk rises |
| Which action is permitted? | Read, edit, search, download, share, delete | Constrain permissions to the exact action needed |
| How much data is returned? | Allowed fields, record count, masking level | Enforce the data minimization principle |

Three easily confused concepts must be separated:

1. **Classification label** describes resource sensitivity; it does not grant access by itself.
2. **Subject clearance / attributes** describe one condition for access evaluation; someone with high clearance does not automatically have a need to view every lower-tier dataset.
3. **Access decision** is computed from policy, multiple attributes, and request-time context; outcomes may be deny or allow with constraints, such as returning only masked fields.

**Core principle:** labels help systems understand resources, yet policy enforcement mechanisms must guarantee least privilege, valid purpose, and continuous checks. Classification alone is insufficient to establish Zero Trust.

## 3. Designing a Classification Label System

### 3.1. A Reference Label Set

No single label list is mandatory for every organization. The table below is an implementation example that must be calibrated to risk, contracts, legal requirements, and industry specifics:

| Label | Characteristics | Examples | Typical Controls |
| --- | --- | --- | --- |
| `PUBLIC` | Approved for broad public distribution | Published product documentation | Integrity management, publication approval workflow |
| `INTERNAL` | Intended solely for authorized staff/systems inside the organization | Internal request-handling procedures, operational schedules | Valid identity, restrict sharing outside the organization |
| `CONFIDENTIAL` | Leaks may cause significant harm or breach commitments | Unpublished contracts, customer records with contact info | Task-based access, encryption, access monitoring, export restrictions |
| `RESTRICTED` | Highly sensitive data, severe impact if exposed | Identity verification docs, secret keys, sensitive health data where present | Purpose-specific policies, strong device/session controls, masking, auditing, and copy limits |

Examples are guidance only. Phone numbers, ID numbers, or health records may belong to different tiers depending on context and applicable regulations. **Classification does not replace identifying personal data, trade secrets, or legal obligations.** A single piece of data can simultaneously carry multiple labels across distinct axes.

At least two information dimensions should be maintained:

- **Sensitivity level:** `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED`.
- **Data category / obligation:** `personal_data`, `payment`, `credential`, `contract`, `business_secret`, `regulated`, etc.

Sensitivity level primarily guides control strictness. Data category and obligations determine specialized measures, such as excluding credentials from logs, enforcing record retention limits, or processing personal-data deletion requests.

### 3.2. Classifying by Risk and Purpose

For each data asset, the **data owner** should review:

1. **Origin:** customer-supplied, system-generated, partner-transferred, or synthesized from other sources?
2. **Content:** does it hold personal identifiers, financial info, authentication secrets, contractual data, or data combinable for re-identification?
3. **Impact:** what consequences do loss of confidentiality, corruption, or unavailability cause to individuals, the organization, and legal obligations?
4. **Valid purpose:** which business operations need the data? Are fields collected that are unnecessary for that purpose?
5. **Sharing scope:** which departments, services, vendors, or third parties genuinely require access?
6. **Lifecycle:** how long must it be retained, who is accountable for deletion, and how are copies and backups handled?

An asset whose label is undetermined **should not default to `PUBLIC`**. Policy may temporarily block usage, place it in a pending-classification queue, or assign a safe protective default per organizational rules. Downgrading a label requires justification and approval; a consuming service must never unilaterally lower labels just to bypass controls.

### 3.3. Labels and Accompanying Metadata

A resource can be described as follows (illustrative data, not a universal metadata standard):

```yaml
resource:
  id: support-ticket-482
  owner: customer-support
  classification: CONFIDENTIAL
  categories: [personal_data, contact_information]
  allowed_purposes: [resolve_support_request]
  region: VN
  retention_policy: support-ticket-180-days
  lineage: [customer-support-api]
  fields:
    ticket_id: INTERNAL
    issue_summary: INTERNAL
    customer_phone: CONFIDENTIAL
    identity_document: RESTRICTED
```

Field meanings:

- `owner` identifies who is accountable for defining and reviewing labels.
- `classification` at the resource level represents overall protection for the resource; it may equal the strictest tier among packaged internal fields.
- `categories` supports policies dedicated to personal data, credentials, or categories with special requirements.
- `allowed_purposes` binds data use to approved business purposes.
- `retention_policy` references centrally managed expiration/deletion rules.
- `lineage` aids tracing which systems data passed through to update labels, revoke access, or delete copies.

Avoid placing actual sensitive data values inside metadata, filenames, or labels themselves. Metadata also requires access control because knowledge of resource existence and structure can be sensitive.

## 4. Policy Enforcement Architecture in Zero Trust

Under the NIST SP 800-207 Zero Trust reference model, **policy decision** components can be distinguished from **policy enforcement** components. Concrete implementation names vary by system, but roles are commonly understood as follows:

- **Policy Engine (PE):** evaluates signals and policies to decide allow or deny.
- **Policy Administrator (PA):** establishes, adjusts, or terminates the access path per PE's decision.
- **Policy Enforcement Point (PEP):** blocks or permits access flows at the enforcement boundary, such as an API gateway, proxy, service layer, or data access gateway.
- **Attribute sources:** identity, device posture, data labels, purpose policies, risk signals, and other needed inputs.

```mermaid
flowchart LR
    U["User / Service"] -->|"Data read request"| PEP["PEP: API / data gateway"]
    PEP -->|"Evaluation request"| PE["Policy Engine"]
    IAM["Identity & subject attributes"] --> PE
    POSTURE["Device posture / risk"] --> PE
    CATALOG["Data catalog & classification labels"] --> PE
    POLICY["Access, purpose, retention policies"] --> PE
    PE -->|"Decision"| PA["Policy Administrator"]
    PA -->|"Establish / terminate access"| PEP
    PEP -->|"Controlled access"| DATA[("Data Store")]
    PEP -->|"Minimal audit events"| AUDIT["Audit / Monitoring"]
```

The diagram describes logic, not requiring each block to be a separate standalone microservice. In a small app, roles may be integrated; in large systems, decision and enforcement may be distributed. When field/record filtering is needed, the layer returning data must still enforce all decided constraints, even when access traverses multiple tiers.

For example: a customer-care agent authenticates properly to view a support ticket. The PE may confirm read permission for `issue_summary`, allow `customer_phone` only in masked form, and completely deny `identity_document`. Being on the corporate VPN or successfully logged in does not unlock the entire profile.

### 4.1. Labels as Attributes in ABAC Decisions

**Attribute-Based Access Control (ABAC)** inspects multiple attributes of subject, resource, action, and environment. Data classification labels typically sit within resource attributes.

A decision can be modeled as follows:

```text
decision = evaluate(
    subject = {identity, role, team, verified_session},
    resource = {classification, categories, owner, allowed_purposes},
    action = {read, export, modify, delete},
    context = {requested_purpose, device_posture, risk, time}
)
```

Outputs must be granular enough for the enforcement point—for example, `DENY`, or `ALLOW` with constraints `allowed_fields`, `row_filter`, `masking_rules`, `export_allowed`, `expiry`. If an enforcer cannot apply a mandatory constraint, it must deny or route to a controlled handling path.

### 4.2. Continuous Verification and Contextual Rights

"Continuous" does not necessarily mean performing full authentication on every byte of data. Systems must define sensible re-evaluation points and cadences: session open, API call, sensitive resource access, device posture change, elevated risk, role change, or permission expiration. A previously granted decision does not remain guaranteed valid if context changes.

Each action can carry distinct policies. `read` permission does not implicitly grant `export`, `share`, `bulk_download`, or `delete`. Bulk data export operations generally demand stricter constraints than viewing a single record.

## 5. From Classification Labels to Access Policies

### 5.1. Illustrative Policy Matrix

Suppose a customer support system holds four data groups. The matrix below illustrates an **example policy**, not a standard permission table for every organization.

| Subject and Purpose | `INTERNAL` Data | `CONFIDENTIAL` Data | `RESTRICTED` Data | Bulk Export |
| --- | --- | --- | --- | --- |
| Support agent, handling assigned ticket | Read ticket content | Needed fields only; contact numbers may be masked | Deny, except separate authorized verification flow | Deny by default |
| Verification specialist, identity verification purpose | Read related info | Verification fields only | Short-lived grant, compliant device, audited, scope-limited | Deny by default |
| Analytics service, reporting purpose | Appropriate aggregated data | De-identified/minimized per policy only | Deny raw data | Export approved result sets only |
| Customer account | Own resources per policy | Own profile fields if appropriately authenticated | Via separate verification flow, if permitted | Limit format/scope and rate |

In practice, policies should add **ownership scope** (`tenant_id`, assigned ticket, customer relationship), **purpose**, **device posture**, **risk**, and **expiration**. Higher classification raises protection requirements; it does not by itself fully specify who holds access rights.

### 5.2. Example Decision Logic and Data Projection

Suppose an API returns a support ticket. The steps below are intentional *pseudocode* illustrating control order; production implementations need strong typing, centralized policy, error handling, and tighter validation.

```text
function authorizeAndProject(request, ticket):
    if not request.identity.isAuthenticated:
        return DENY("unauthenticated")

    if ticket.classification is UNKNOWN:
        return DENY("unclassified_resource")

    if not isAssignedToTicket(request.identity, ticket.id):
        return DENY("out_of_scope")

    if request.purpose != "resolve_support_request":
        return DENY("purpose_not_allowed")

    if request.action != "read":
        return DENY("action_not_allowed")

    if not sessionAndDeviceMeetPolicy(request, ticket.classification):
        return DENY("insufficient_assurance")

    allowedFields = {"ticket_id", "issue_summary", "status"}

    if request.role == "support_agent":
        allowedFields += {"customer_phone_masked"}

    # Projection must happen server-side before data leaves the trust boundary.
    result = projectOnly(ticket, allowedFields)
    audit({actorId: request.identity.id,
           resourceId: ticket.id,
           action: request.action,
           decision: "allow",
           purpose: request.purpose})
    return ALLOW(result)
```

Key takeaway: the server selects the **list of allowed fields** before constructing the response. Fetching the entire profile to the browser and hiding fields in the UI does not protect data. Likewise, running `SELECT *` in SQL and filtering in the browser, exporting CSVs, or sending to logging systems can expose data before masking takes effect.

For denied actions, the system must also record controlled audit events, yet **never log denied field values**. Denials may be presented to users with brief messages avoiding revealing the existence or type of sensitive data if that metadata itself must be protected.

### 5.3. Label-Aligned Controls

Labels can trigger multiple protective layers rather than merely toggling read permissions:

| Control Layer | Application of Classification | Implementation Notes |
| --- | --- | --- |
| Authorization | Check permissions by label, purpose, subject, context | Deny by default when mandatory conditions cannot be verified |
| Output reduction | Row filtering, field projection, masking, aggregation | Enforce at backend or controlled data tier |
| Encryption | Select protection requirements in transit and at rest | Encryption does not turn sensitive data into public data |
| Copy / sharing controls | Restrict downloads, exports, third-party connections | Clearly separate single-record viewing from bulk export |
| Logging and monitoring | Emit access events commensurate with risk | Never log sensitive payloads or auth secrets |
| Retention and deletion | Enforce retention policies by data category/purpose | Cover copies, caches, indexes, and backups per procedure |
| Dev / test data | Generate synthetic or appropriately processed data | Never copy production data to test environments by default |

## 6. Classification Across the Entire Data Lifecycle

Classification works when labels travel with data through **collection → processing → storage → sharing → retention → deletion**. A labeled table can still leak if exports, logs, or copies lack corresponding controls.

### 6.1. Inventory and Collection Limits

The first step is identifying what data exists, who is accountable, and which systems it flows through. Catalogs can record `asset_id`, owner, origin, label, data category, purpose, recipients, storage systems, and retention policies.

Here, **data minimization** begins at form and API design: collect only fields genuinely needed for the defined purpose. Do not collect ID photos "just in case needed later" when the workflow currently needs only a ticket ID. Less collected data means fewer items to classify, protect, back up, and delete.

When reviewing a field, ask: which operation does this field support, is a less sensitive alternative available, who uses it, for how long, and is storing raw values necessary?

### 6.2. Labeling at the Right Granularity

Labels can attach at different levels:

- **Field / column:** e.g., `customer_phone` is `CONFIDENTIAL`, `identity_document` is `RESTRICTED`.
- **Record / row:** records tied to a special case may need distinct access conditions despite sitting in the same table.
- **Table, object, file, document:** overall protection tier must reflect the actual data contained inside.
- **Dataset, report, export:** labels derive from source inputs and transformation outputs, not merely report titles.

When multiple fields are bundled into a file that cannot be controlled field-by-field, safe policy usually takes the **strictest tier** among components as the file's protection label. That does not mean every field inside becomes equally sensitive; systems still need granular metadata to apply minimization where feasible.

### 6.3. Label Propagation and Preventing Improper Downgrades

When data is replicated, aggregated, or converted in format, **label propagation** rules are needed:

1. **Direct copy:** copies inherit the source's labels and obligations.
2. **Joining multiple sources:** consider the strictest tier and new risks emerging from combined data.
3. **Truncation or masking:** never downgrade automatically; evaluate whether re-identification or information recovery remains possible.
4. **Aggregation / statistics:** consider downgrades only after evaluating inference risk, small sets, auxiliary data, and approval workflows.
5. **Exports / sharing:** retain lineage, purpose, recipient, duration, and onward usage rights; controls are not lost on format conversion.

For example, age and postal code alone may carry low sensitivity, yet combined with transaction history and identifiers can increase re-identification likelihood. Systems must never assume aggregation always lowers risk.

**Masking** hides part of values upon presentation; **pseudonymization** substitutes identifiers with codes still re-linkable if keys/mapping tables exist; **true anonymization** requires assessing that re-identification is no longer feasible in real context and risk. These transforms differ in reversibility and protection obligations. Encryption or column renaming alone is insufficient grounds to downgrade labels.

### 6.4. Protecting Secondary Access Paths

A classification policy enforced only at the user interface is easily bypassed via these paths:

| Data Path | Common Risks | Required Measures |
| --- | --- | --- |
| Internal APIs or background services | Broadly privileged service accounts skipping purpose checks | Workload identity, resource/action permissions, short-lived credentials |
| SQL, BI tools, notebooks | Full-table queries, exporting personal records | Row/column filters, export limits, controlled workspaces |
| Search engines, indexes, caches | Copies failing to preserve labels or access rights | Propagate labels, filter at query time and before returning results |
| Logs, traces, error messages | Payloads, tokens, ID numbers entering logs | Log field allowlists, masking, separate permissions and retention |
| Backups, snapshots | Data persisting too long or restored out of scope | Encryption, authorization, retention limits, deletion/restore procedures |
| Dev / test environments | Real data replicated into lightly controlled spaces | Synthetic data, appropriately processed data, restricted access |
| Partner sharing | Usage purpose and duration diverging from source | Data-sharing agreements/policies, ingestion checks, lineage, revocation |

For logs and telemetry, the goal is **logging enough to audit and investigate** without recording unnecessary sensitive values. Fields like `actor_id`, `resource_id`, `action`, `decision`, `purpose`, policy ID, and timestamp are far more useful than dumping full requests/responses. Even identifiers in logs require access and retention controls.

### 6.5. Retention, Deletion, and Copies

Classification and usage purpose help determine **how long data must be kept**. Specific durations must derive from business need and relevant legal/contractual requirements; a `RESTRICTED` label does not mean keeping forever nor always deleting immediately.

A complete workflow requires:

- Retention policies tied to data categories and purposes, with valid exception conditions such as dispute holds.
- Upon expiration, blocking routine usage and deleting or anonymizing per approved policy.
- Tracking everywhere data went: exports, caches, search indexes, operational replicas, backups.
- Managing backup deletion and expiration per technical capability, lifecycle schedules, and retention obligations; avoid claiming all copies are wiped without evidence.
- Verifying that data restored from backups does not resurface outside active policy scope.

## 7. Practice Scenario: Delivery Address Change Support Ticket

A company runs a system handling delivery-address change requests. Support agents need to read the request summary and order status; delivery ops needs the approved shipping address; analytics needs only request counts by region. The system may store ID document photos when a special verification workflow genuinely requires it, but must not make photo collection the default for all tickets.

### Step 1: Catalog the Fields

| Field | Actual Purpose | Illustrative Label | Suggested Controls |
| --- | --- | --- | --- |
| `ticket_id`, `status` | Track request progress | `INTERNAL` | View within work scope |
| `request_summary` | Understand address change request | `INTERNAL` or higher if containing personal data | Discourage free-text sensitive inputs; inspect contents |
| `delivery_address` | Deliver to new address | `CONFIDENTIAL` | Support/delivery within order scope only; no bulk exports |
| `customer_phone` | Contact if verification needed | `CONFIDENTIAL` | Masked display when full digits are unneeded |
| `verification_document` | Special-case verification | `RESTRICTED` | Verification team only, time-bounded access, purpose evidence |
| `area_code` in aggregate report | Volume statistics | Evaluate post-aggregation | Check group sizes and inference risk |

### Step 2: Define Action-Based Policies

- `support_agent` reads only assigned tickets, viewing support fields and masked phone numbers; cannot download verification photos.
- `delivery_service` receives only shipping addresses and delivery info needed for eligible orders during fulfillment; cannot see verification docs.
- `verification_officer` accesses verification docs via a separate flow with appropriate identity and session, access reason, time limits, and audit events.
- `analytics_job` receives de-identified, aggregated data for reporting purposes; raw data exports are denied by default.

### Step 3: Backend Enforcement

Suppose an access request carries these attributes:

```json
{
  "subject": {"id": "agent-17", "role": "support_agent"},
  "resource": {"id": "support-ticket-482", "classification": "CONFIDENTIAL"},
  "action": "read",
  "purpose": "resolve_support_request",
  "context": {"managed_device": true, "session_risk": "low"}
}
```

An appropriate decision might be:

```json
{
  "decision": "ALLOW_WITH_CONSTRAINTS",
  "allowed_fields": ["ticket_id", "status", "request_summary", "customer_phone_masked"],
  "row_scope": "assigned_tickets_only",
  "export_allowed": false,
  "recheck_on": ["assignment_change", "session_risk_change"]
}
```

The PEP must verify assigned ticket scope and apply projection of allowed fields before returning the response. `managed_device` and `session_risk` here are policy signals; they do not guarantee access on their own. If the actor requests an unassigned ticket, changes purpose to `bulk_marketing_export`, or uses a non-compliant device, policy must yield the right outcome—typically denial.

### Step 4: Tracking Derived Data

When the system exports a CSV report, the export needs independent label evaluation based on actual content, record scope, and purpose. If the CSV holds individual customer delivery addresses, it cannot be labeled `PUBLIC` merely because the filename says "summary report." If the report holds solely statistics assessed for re-identification risk, the organization may consider a lower tier via an approval workflow.

### Step 5: Expiration and Deletion

When policy retention expires, ticket processing systems and derived data must be reviewed for deletion/anonymization per rules. Audit events are kept under a separate retention schedule if justified, rather than storing ticket payloads forever in the name of "debugging."

## 8. Implementation Workflow in a Real System

An engineering team can apply these steps in order:

1. **Define scope:** choose critical data flows such as customer profiles or financial reports; list apps, APIs, tables, files, partners, and related copies.
2. **Assign owners:** each asset has an accountable owner approving labels, purposes, recipients, and retention periods.
3. **Align taxonomy:** define labels, identification criteria, handling for unclassified items, combination rules, and downgrade rules.
4. **Label sources:** prioritize sensitive fields and records; build metadata/catalogs with lineage and policy versions.
5. **Define access needs:** specify roles, tasks, purposes, operation types, and minimum data to return.
6. **Author control policies:** jointly enforce ownership scope, labels, data categories, context, and risk signals; default-deny when mandatory conditions are missing.
7. **Place PEPs at data egress points:** govern APIs, background services, queries, exports, and integrations; eliminate frontend-only field hiding.
8. **Handle lifecycle:** ensure labels traverse transforms, indexes, caches, logs, backups, and test data; enforce retention, deletion, and restore workflows.
9. **Test abuse scenarios:** right role but wrong scope, purpose switching, export access, missing labels, joined sources, changing device risk.
10. **Measure and improve:** inspect labeling coverage, ungoverned data paths, denial events, exceptions, and reduction in returned sensitive fields.

### 8.1. Metrics to Verify Effectiveness

| Metric | What to Observe |
| --- | --- |
| Share of assets with valid owner and label | Visibility into what data exists and who is accountable |
| Number of access paths bypassing PEP | Risk of policy bypass via BI, exports, background services |
| Missing/incorrect labels after copy or transform | Reliability of label propagation and lineage |
| Denial rate for invalid purpose/scope | Policy enforcement activity; investigate anomalies rather than blindly targeting zero |
| Sensitive fields returned per business task | Degree of data minimization achieved in practice |
| Unhandled expired copies | Effectiveness of retention, deletion, and lifecycle controls |

These metrics must be interpreted in context. A high denial rate might show policy blocking illegitimate access, or indicate misaligned role design or UX. Counting applied labels alone does not reveal whether labels are accurate or actually enforced.

### 8.2. Common Design Pitfalls

| Mistake | Consequence | Remedy |
| --- | --- | --- |
| Treating "on internal network" as sufficient to view data | Privilege spreads if an account/device is compromised | Evaluate resource, subject, purpose, and context at every access path |
| Classifying only at overly broad database or document level | Cannot restrict fields of varying sensitivity | Add field-, record-, or dataset-level labels as appropriate |
| Allowing access when labels are missing | New assets, exports, or derived data slip past policy | Safe fallback for unknown labels: deny/quarantine per rules |
| Believing RBAC or encryption suffices for Zero Trust | Allows over-purpose reads or broad access post-decryption | Combine labels, work scope, ABAC, field filtering, and monitoring |
| Masking only in the UI | Raw data already reached the browser, logs, or third-party links | Enforce projection/masking in trusted backend layers |
| Assuming pseudonymized data is public | Linkage or re-identification remains possible | Assess risk before downgrading; protect mapping keys |
| Equating view rights with download rights | Bulk exports exceed business need | Separate policies for `read`, `export`, `share` with row limits |
| Deleting primary records while forgetting copies | Data persists in caches, indexes, backups, tests | Govern lineage, retention, and deletion/restore procedures |

## 9. Core Principles to Remember

Classification in Zero Trust translates understanding of **data sensitivity and purpose** into enforceable control conditions. A label holds value when data consumers understand it, systems carry it through transformations, and access gates actively enforce the matching policies.

For the `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION` module, tightly link four activities: **accurate asset inventory → accurate content classification → granting access and returning strictly needed data → lifecycle-aligned retention and deletion**. Zero Trust embeds these decisions into every access attempt based on current evidence; labeling is simply the starting point of the control chain.

**Reference guidance:** NIST SP 800-207 (*Zero Trust Architecture*) presents Zero Trust principles and logical components; NIST SP 800-60 offers an impact-based approach to information categorization. When applying to a specific organization, combine internal policies, contractual requirements, and applicable data-protection regulations.
