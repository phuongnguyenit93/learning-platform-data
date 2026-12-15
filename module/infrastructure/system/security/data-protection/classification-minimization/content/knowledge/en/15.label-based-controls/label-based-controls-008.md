# Label-Based Masking Policy

Within the **Label-Based Controls** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, a **label-based masking policy** uses data classification labels to select, apply, and verify how **information values are partially hidden or replaced** before data is displayed, returned via APIs, exported in reports, transferred to partners, or moved to other environments. The goal is for people or systems to see **only the portion of information needed for an authorized task**, while the underlying data remains protected per impact level and applicable obligations.

For example, support staff may need to verify the last four digits of a phone number without seeing the full number; a delivery partner may need the address and contact number for **only the assigned shipment**, rather than accessing all customer records; analytical reports usually need only aggregated figures; and logging systems should not receive raw payloads merely to record an error.

**Masking policy is not a rigid formula like "Confidential = mask four characters."** Labels signal how strictly data needs protection, while the concrete transformation depends on **field type, context, identity/role, purpose, record scope, recipient, impact, and mandatory rules**. Sensitive data may be viewed in full by an authorized role to complete its work; conversely, data labeled Internal may still need hiding from staff lacking task need.

> **Core Principle:** **Output only the exact data required**, applying masking at a controlled boundary before data reaches anyone who does not need the original value. Never use masking in place of authorization, purpose limits, retention, deletion, or lawful processing assessments.

This article is a self-contained technical and governance guide; the labels and rules presented are **illustrative examples for learning design**, not automatically binding policies for any organization.

## 1. Learning Objectives

After this lesson, learners can:

1. Explain **label-based masking policy** and distinguish it from redaction, tokenization, pseudonymization, encryption, and anonymization.
2. Identify data at field, record, dataset, or document levels requiring protection based on C/I/A impact and obligation tags.
3. Build a **label x role x purpose x action x data field x recipient/channel** matrix.
4. Design deny-by-default or safe controls when labels, permissions, or policies are missing.
5. Implement **server-side dynamic masking** and field/row limits directly at APIs or appropriate data layers.
6. Distinguish access-time dynamic masking from static transformation used to generate test or reporting copies.
7. Identify masking checkpoints across UI, APIs, exports, emails, message brokers, ETL, BI, logs, and vendors.
8. Handle label inheritance, derived data, large datasets, linkable data, and declassification requests.
9. Integrate masking with retention, deletion requests, logs, backups, and test data.
10. Build policy-as-code, audits, security tests, and accountable change processes.

## 2. What Problem Does a Label-Based Masking Policy Solve?

Labeling data helps an organization recognize protection levels, yet **labels alone do not stop information from being read**. Suppose a customer database is labeled Confidential; a support screen runs a query returning address, phone, email, date of birth, and purchase history to every logged-in employee. Even if the UI displays only a few fields, the API response still ships them all: the system **labeled data without controlling how much data was shared**.

A masking policy turns metadata into testable behavior:

- Which roles receive plaintext for each field?
- For which purposes and record scopes?
- Which fields should be omitted entirely instead of masked?
- When should partially masked values, reference IDs, or aggregates be returned?
- Must viewing original values be logged?
- Can masked outputs be stored or reshared, and under what label?
- Do any components outside the UI still receive raw data?
- If policy cannot be read or metadata is missing, what action is safe?

**A sound policy decision** simultaneously bounds **who sees it, which records, which fields, at what granularity, for how long, and why**.

### 2.1. Do Not Equate Label Level with Masking Technique

| Concept | Question Answered | Example |
|---|---|---|
| Classification label | How severe are disclosure impacts and handling limits? | Internal, Confidential, Restricted |
| C/I/A impact | How does loss of confidentiality, integrity, or availability cause harm? | High C, Medium I, Low A |
| Obligation tags | Which laws, contracts, or industry rules apply? | Personal data under applicable law |
| Authorization | Which actions may the subject take on which objects? | Support views only orders in their queue |
| Purpose limitation | What task is the data used for? | Delivery verification, not marketing |
| Minimization | Must the field be transmitted or stored at all? | Omit birth date from delivery requests |
| Masking | Field must be output, yet only partially/substituted? | `******4567` |
| Redaction | Can the value be stripped from the output? | Omit `address` field from report |
| Retention/deletion | Kept why, how long, deleted where? | Delete export file when purpose ends |

A masking rule addresses only **one link** in the control chain. If unauthorized users can hit another endpoint to fetch original values, UI masking fails to prevent disclosure.

## 3. Common Masking and Transformation Patterns

### 3.1. Dynamic Data Masking

**Dynamic masking** transforms outputs at read/query time, typically based on caller context. Source data may remain intact in the database while callers who do not need plaintext receive masked values.

Simulated example:

~~~text
Protected internal source:
  recipient_phone = 0901234567

Regular support staff:
  recipient_phone = ******4567

Staff assigned to call customer with valid permissions:
  recipient_phone = 0901234567

Sales report:
  recipient_phone = (field omitted)
~~~

Key point: **privileged roles alone are not enough** without bounding records by active task, purpose, tenant, and time. Avoid granting raw access to all customers merely because a user belongs to a support group.

### 3.2. Static Data Masking

**Static masking** transforms a dataset to produce a **sanitized copy** prior to use—commonly for dev/test, training, demos, or purpose-bound analytics.

For instance, generating test data with **fictitious** names, phone numbers, and addresses while preserving order–customer relationships and business fields needed for testing.

Do not use the term "static masked" to guarantee every copy is anonymous. Check linkability between test copies and source data, auxiliary fields, mapping keys, logs, snapshots, and generation methods.

### 3.3. Related Transformations

| Technique | Goal | Key Limitation |
|---|---|---|
| Partial masking | Show enough clue for verification | Exposed fragment may combine with auxiliary data to identify |
| Full masking | Hide value while indicating field exists | Presence or length may still leak information |
| Null/omit field | Do not return unneeded fields | Safer than sending guessable masked strings |
| Redaction | Remove sensitive content from releases | Must strip text layers, comments, and related metadata too |
| Tokenization | Replace with token mapped to original | Mapping vault and detokenization rights need protection |
| Pseudonymization | Reduce direct link to identity | May remain identifiable via mapping tables/auxiliary data |
| Aggregation | Return group/summary metrics only | Small groups and repeated queries allow reverse inference |
| Encryption | Protect data with keys at rest/in transit | Decrypt-authorized principals still see plaintext |
| Verified anonymization | Reduce identifiability to meet applicable criteria | Cannot be assumed from simple name replacement or hashing |

**UI masking does not remove data from APIs, logs, or databases.** Whenever claiming data is "masked," state **the exact output target, scope, verification method, and where originals still reside**.

## 4. Two-Axis Design: Labels and Context

Policies should never depend solely on data labels. Conceptually:

~~~text
Output policy =
    classification label + field sensitivity
  + verified C/I/A impact + applicable obligations
  + identity/role + purpose + record scope
  + requested action + recipient/channel
  + environment + policy version
~~~

This is a **descriptive decision-input expression**, not arithmetic addition.

### 4.1. Impact Label Axis

Illustrative scale:

| Label | Meaning | Typical Handling Direction |
|---|---|---|
| Public | Approved for release within defined scope | Need not mask for public reads; still protect integrity |
| Internal | Internal operations only | Limit recipients; mask when roles do not need field |
| Confidential | Disclosure may cause significant harm | Least privilege, purpose-bound scope, masked-by-default unless raw needed |
| Restricted | Very severe consequences per rubric | Prefer omitting; raw only in tight workflows with fitting approval/audit |

Not all Public data may be publicly edited. Labels primarily reflect confidentiality limits; **Integrity and Availability must be controlled separately**.

### 4.2. Execution Context Axis

| Context | System Information to Verify |
|---|---|
| Principal identity | Authenticated user or service account, authoritative identity |
| Role | Current business role; never read from client parameters |
| Purpose | Defined and verified task |
| Action | View, search, export, email, download, bulk query, restore |
| Record scope | Tenant, assigned order/customer, data relationships |
| Recipient | Individual, partner, service, distribution list, and final consumer |
| Channel | UI, REST API, batch export, webhook, message broker, file, email |
| Environment | Production, staging, test, BI, logs, archives |
| Applicable obligation | Legal, contractual, or sector rules evaluated in scope |
| Time/approval | Session validity, time-bounded exception approvals, policy state |

**High labels do not ban all valid operations; low labels do not authorize off-purpose reuse.** Decisions must evaluate attribute combinations.

## 5. Classification Granularity vs. Masking Enforcement Granularity

Labels may attach to fields, tables, files, or entire systems, whereas masking typically must be decided at **field and record level**.

| Level | Example | Application |
|---|---|---|
| Field | `customer_phone` | Mask or omit value by role/purpose |
| Record | An order with multiple fields | Return assigned orders only |
| Dataset | Store of millions of customers | Block out-of-scope mass exports |
| View/API schema | Field-reduced support record | Output schema contains approved fields only |
| File | Multi-sheet XLSX report | Check all sheets, metadata, and hidden content |
| Email | Body, quoted history, attachments | Inspect all outbound content |
| Event | JSON payload on topic | Publish only fields consumers need |
| Log | Request ID, exception, trace | Filter payloads and secrets before writing |
| Backup | Multi-dataset snapshot | Protect originals in backup stores; never confuse with UI masking |

### 5.1. Field-Level Labels Cannot Ignore Data Lineage

A field named `customer_ref` may look like an internal code in system A yet map directly to an identity in system B. If B can look up that code, masking names while leaving `customer_ref` visible may not lower identification risk.

Evaluate **linkability, field combinations, auxiliary data, and actual recipient permissions**.

### 5.2. Container Labels vs. Content Labels

A Restricted bucket might hold a Public-approved file, yet the container retains strict permissions. Conversely, placing a Confidential file in an Internal folder never lowers its label. Masking policies must check **destination safeguards** and never trust folder names alone.

## 6. Policy Matrix: Who Sees What?

Suppose a delivery system defines these roles:

- **Customer support:** verifies records and helps troubleshoot issues.
- **Assigned delivery operator:** contacts recipients and reaches exact addresses for assigned shipments.
- **Business analyst:** reviews performance reports, needing no contact info.
- **Finance reconciliation:** reconciles orders, amounts, and required records.
- **Security auditor:** reviews events and permissions, normally needing no full payloads.
- **System admin:** manages infrastructure, not automatically entitled to read all business data.

**Illustrative matrix, not fixed policy:**

| Field | Suggested Label | Support | Assigned Delivery | Analyst | Audit |
|---|---|---|---|---|---|
| `order_ref` | Linkable; needs assessment | Exact order | Exact order | Synthetic/aggregated ID if sufficient | Reference ID |
| `recipient_name` | Confidential candidate | Per task | Plaintext if genuinely needed | Omitted | Omitted normally |
| `recipient_phone` | Confidential candidate | Mostly masked; elevated when calling | Plaintext for assigned order | Omitted | Omitted |
| `shipping_address` | Confidential candidate | Hide unneeded parts or view per task | Plaintext for assigned order | Inference-checked region aggregate | Omitted |
| `order_total` | Impact-dependent | Per business need | Omitted if unneeded | Aggregated | Within investigation scope |
| `payment_token` | Restricted candidate | Omitted | Omitted | Omitted | No plaintext |
| `audit_event_ref` | Internal or dedicated label | Restricted | Omitted | Aggregated | Permissioned reference ID |

**The matrix must be conditioned per record.** A delivery operator allowed to see details for an assigned order never gains access to every customer's address.

### 6.1. Granting Temporary Privilege to View Plaintext

A workflow may let support staff view a full phone number when calling a customer with a valid justification. Design should enforce:

1. Authenticated identity with role checks.
2. Active ticket or task tied to **that exact record**.
3. Approved purpose and bounded access duration.
4. Unlocking only required fields, never the whole dataset.
5. Minimal audit logging of unmasked access.
6. Reverting to masked-by-default once the task ends.

You do not need to assign a lower classification label to let staff view original values. Temporary permissions and classification are separate decisions.

## 7. Masking Rules by Data Type

A Confidential label alone cannot **pick the masking method**. At the same tier, phone numbers, names, addresses, and IDs demand different handling.

| Field Type | Synthetic Example | Illustrative Action | Notes |
|---|---|---|---|
| Phone number | `0901234567` | `******4567` | Last four digits still leak partial info; linkable with auxiliary data |
| Email | `mai.nguyen@example.test` | `m***@example.test` | Domain may reveal organization; consider omitting field |
| Full name | `Nguyen Van An` | `N*** V*** A*` or omit | Masking name alone may still identify via address/ID |
| Address | `12 Sample St, District A` | `District A` or omit | Granular regions may still be rare |
| Date of birth | `1988-05-21` | Confirm age eligibility / age bracket only | Avoid keeping exact date if purpose does not need it |
| Account number | Synthetic value | Last segment per policy or token | Never copy full number to logs |
| Record ID | `CUST-2048` | Scoped token or opaque reference | Codes can link directly to individuals |
| Monetary amount | `250000` | Keep for finance; aggregate for analysts | High Integrity if used for decisions |
| Token/secret | Synthetic secret | Omit; never log | Never "partially mask" and send anyway if unneeded |
| Free text | Customer notes | Extract summary / redact with review | May hold unexpected out-of-schema data |
| Image/PDF | Screenshot, documents | True redaction and output verification | Visual overlay may leave underlying text intact |

Never generate fake masked strings mimicking valid formats and pass them into systems that might **persist them into databases as real data**. Display representations and computation inputs must stay distinct in schemas.

### 7.1. Partial Masking Is Not Anonymity

An email with a masked local part plus domain, transaction history, timestamps, and order IDs can still identify someone. **Masking lowers task exposure**, without automatically removing data from personal-data obligations.

### 7.2. Do Not Mask in Ways That Break Business Operations

If delivery needs to call the recipient, returning `******4567` breaks the workflow; the right fix is **scoping access by shipment and time**, allowing plaintext when genuinely needed while protecting transit, devices, and logs. If analysts do not need phone numbers, **omitting the field entirely** is better.

### 7.3. Handling Nulls, Invalid Data, and Non-Standard Formats

Masking engines need rules for short phone numbers, malformed emails, Unicode characters, single-word names, and multilingual data. Never return raw values simply because a masking function fails to match a format.

Prefer type-aware handling and **fail safely** when transforms cannot apply. Never use one regex across all ID formats or countries.

## 8. Priority Criteria: Omit, Aggregate, Mask, or Return Plaintext?

A helpful design sequence:

1. **Data unneeded?** Do not query, collect, or return the field.
2. **Only statistics needed?** Aggregate with reverse-inference checks.
3. **Only confirming a property?** Return an approved boolean or status.
4. **Only distinguishing records?** Return a scoped reference ID with fitting access controls.
5. **Partial value needed?** Mask/redact per field type and task.
6. **Plaintext needed to finish task?** Check role, purpose, record scope, and duration; audit properly.
7. **Permissions/purpose unverified?** Never emit plaintext; deny or hold for review.

### 8.1. Age Eligibility Check Example

An app needs to know whether a user meets an approved age rule. Instead of passing birth dates to every downstream system, return:

~~~json
{
  "customer_ref": "opaque-reference",
  "age_eligibility_verified": true
}
~~~

Ensure **eligibility** is computed by an authoritative component—never let clients pass `true`. Even booleans can qualify as personal data in context.

### 8.2. When Is Masking Only a Second-Best Solution?

If a system does not need a column, **omitting** beats masking. Sending full payloads and masking in the frontend multiplies plaintext exposure points. Conversely, for phone verification during support calls, partial masking reduces casual exposure across bulk screens.

## 9. Decision Precedence and Conflict Handling

A policy engine needs consistent, **explainable** evaluation ordering, for example:

1. Authenticate caller and check asset/tenant/record authorization.
2. Verify purpose, action, and permitted recipient/channel.
3. Apply mandatory constraints from obligations and approved policies.
4. Load labels/field tags/lineage and verify metadata freshness.
5. Bound record counts, fields, volume, and duration per task.
6. Select masking profile by **field type x label x role/purpose/action**.
7. Execute transformations server-side at egress boundaries.
8. Validate output schema, debug paths, errors, and serialization.
9. Record minimal audit; return output or deny.

### 9.1. Conflict Scenarios

- Role permits reading phone numbers, yet current purpose is "revenue report": **omit phone number**.
- Label is Internal, yet customer belongs to another tenant: **deny record**, do not merely mask.
- Label is Restricted, yet an approved ticket exists for that exact order: plaintext may be permitted within tight scope if policy and real obligations allow.
- Source table is Confidential, output is aggregated: evaluate output and permissions separately—do not auto-downgrade by pipeline name.
- Contract tag forbids sharing with a new partner: **masking cannot bypass it** if restrictions cover transformed data or lack evidence.

### 9.2. Deny-by-Default and Unknown States

Failing to find labels, policies, roles, scopes, or obligation tags does not imply safety. Default behavior for high-impact access must **withhold plaintext**; per policy, return structured errors, route to review, or emit verified minimal outputs.

Never tag unscannable content as PUBLIC or fall back to "unmask" simply because a policy service timed out.

## 10. Architecture for Enforcing Label-Based Masking

~~~mermaid
flowchart TD
    A["Caller: UI / API / export / partner"] --> B["Authentication + tenant & record authorization"]
    B --> C["Purpose, action, recipient and consent/legal constraints"]
    C --> D["Data catalog: labels, field tags, lineage"]
    D --> E["Policy Decision Point: select fields & masking profile"]
    F["Approved policy registry + version"] --> E
    E --> G{"Processing permitted?"}
    G -->|No/Unknown| H["Deny / Hold / Review"]
    G -->|Yes| I["Policy Enforcement Point: fetch minimum rows/fields"]
    I --> J["Server-side transformation / redaction"]
    J --> K["Validate exact output schema"]
    K --> L["Return approved data"]
    E --> M["Audit metadata and decision ID"]
    L --> N["Downstream labels, storage and retention checks"]
~~~

This conceptual architecture separates:

- **PDP (Policy Decision Point):** determines conditions, scope, and allowed transforms.
- **PEP (Policy Enforcement Point):** enforces decisions at APIs/databases/queries/exports/brokers with no bypass paths.
- **Data catalog/policy registry:** authoritative metadata for labels, field categories, versions, and controls.
- **Audit:** records who, which action, and what decision—without logging plaintext by default.

### 10.1. Enforcement Must Sit at the Right Boundary

If the UI masks values in JavaScript after the browser receives full JSON, attackers still read raw data in network responses. Servers must trim data **before it leaves the trust boundary**.

If a database offers dynamic masking or views, understand which accounts bypass masking, direct query rights, and alternate copy channels. A SQL view policy fails to protect direct exports run by accounts reading raw tables.

### 10.2. Combining ABAC and RBAC

**RBAC** grants role-based permissions; **ABAC** adds attributes such as tenant, purpose, valid location, action type, recipient, and assignment. For personal data, **role-only** is usually too broad.

For instance, `customer_support` views masked phones for orders in an assigned queue; unmasking occurs only with a valid task. Service accounts should be constrained by API scope and workload identity, avoiding generic "admin roles."

## 11. Policy-as-Code: Illustrative YAML Sample

The YAML below expresses **a training policy**, not an existing governance system's format or lesson metadata YAML.

~~~yaml
policy_id: LABEL-MASKING-EXAMPLE
version: 1
state: illustrative_not_approved

classification:
  scale: [PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED]
  default_for_unknown: review_and_no_raw_release
  keep_cia_separate: true

decision_inputs:
  - verified_subject
  - role
  - purpose
  - action
  - tenant_and_record_scope
  - recipient
  - channel
  - field_category
  - effective_label
  - applicable_obligations
  - asset_version

global_rules:
  require_authenticated_subject: true
  require_documented_purpose: true
  deny_cross_tenant_access: true
  default_fields: deny_unlisted
  allow_client_selected_masking_mode: false
  enforce_on_server: true
  prohibit_raw_secrets_in_output: true
  block_unknown_or_conflicting_high_risk_labels: true
  never_treat_masking_as_deletion: true

profiles:
  customer_support_view:
    conditions:
      role: customer_support
      purpose: handle_assigned_order
      action: view
      record_scope: assigned_orders_only
    fields:
      order_ref: emit
      recipient_phone: mask_keep_last_4
      recipient_name: mask_name
      shipping_address: omit
      order_total: emit_when_needed
      payment_token: omit

  delivery_operator_view:
    conditions:
      role: delivery_operator
      purpose: fulfill_assigned_delivery
      action: view
      record_scope: assigned_deliveries_only
      recipient: verified_delivery_workflow
    fields:
      order_ref: emit
      recipient_name: emit_if_required
      recipient_phone: emit_if_required
      shipping_address: emit_if_required
      payment_token: omit
    extra_controls:
      require_short_lived_access: true
      audit_full_value_access: true

  analytics_summary:
    conditions:
      role: business_analyst
      purpose: approved_aggregate_analysis
      action: report
    fields:
      order_ref: omit
      recipient_phone: omit
      recipient_name: omit
      shipping_address: aggregate_to_approved_region
      order_total: aggregate
      payment_token: omit
    require_inference_risk_review: true

  generic_external_export:
    conditions:
      action: export
      recipient: external
    default: deny_pending_authorized_review

logging:
  include_raw_values: false
  fields:
    - decision_ref
    - asset_ref
    - subject_role
    - purpose_code
    - recipient_category
    - policy_version
    - action
    - outcome

lifecycle:
  retention_source: approved_purpose_specific_policies
  copy_tracking: required
  backup_restore_revalidation: required

review_triggers:
  - source_label_changed
  - field_added_or_schema_changed
  - new_recipient_or_purpose
  - masking_transform_changed
  - access_role_changed
  - obligations_or_retention_changed
~~~

Production engines must define **exact permitted schemas, rule precedence, validators, approvers, and failure behavior**. This YAML alone does not enforce itself. Specifically, the delivery operator profile is no blanket license to view every order anytime; verify active assignment, purpose, and duration on the backend.

### 11.1. Why Should `default_fields` Be `deny_unlisted`?

If an API adds new fields like `identity_document` or `health_note`, a denylist-based policy allowing everything else may accidentally expose them. **Field allowlists** force review before new fields are shared.

### 11.2. Policy Version

Every significant response and audit event should reference the active policy version. When policies change, you must know under which rules earlier exports or decisions were issued.

## 12. Server-Side Enforcement Pseudocode

~~~text
function getApprovedOrderView(actor, orderId, purpose, channel):
    assert authenticate(actor)
    assert purpose.isRegistered()
    assert channel.isApprovedFor(actor, purpose)

    asset = catalog.loadApprovedAsset("orders.delivery_contact")
    assert asset.labelState == "APPROVED"

    orderScope = authorization.resolveAssignedOrderScope(actor, purpose)
    if not orderScope.contains(orderId):
        return DENY

    obligations = policy.loadApplicableObligations(asset, actor, purpose)
    if obligations.hasUnresolvedBlockingCondition():
        return HOLD_FOR_REVIEW

    decision = maskingPolicy.evaluate({
        actor: actor.verifiedIdentity,
        role: actor.verifiedRole,
        purpose: purpose,
        action: "view",
        channel: channel,
        assetLabel: asset.effectiveLabel,
        fieldTags: asset.fieldTags,
        obligations: obligations,
        recordScope: orderScope,
        policyVersion: maskingPolicy.version
    })

    if not decision.allowed:
        auditMinimal(decision, "DENIED")
        return DENY

    sourceFields = decision.requiredSourceFieldAllowlist()
    record = database.readAuthorizedOrder(
        orderId,
        orderScope,
        sourceFields
    )

    output = {}
    for field in decision.allowedOutputFields():
        output[field] = applyApprovedTransform(
            field,
            record[field],
            decision.fieldRule(field)
        )

    assert output.hasNoUnexpectedFields()
    assert output.containsNoRawSecrets()
    auditMinimal(decision, "ALLOWED")
    return output
~~~

Pseudocode illustrates the flow, not a certified implementation. Production systems must address caching, async access, concurrency, dependency failures, injection, framework logging, serialization, query pagination, delegated principals, and all raw data endpoints.

### 12.1. Masking Does Not Replace Authorization

If a user is unauthorized to view order **ORD-9999**, returning a masked name and phone still leaks **order existence** and business state. For out-of-scope records, return **DENY** per policy—never return a masked record assuming it is safe.

### 12.2. Policy Avoids Trusting Client Input

Never trust `role=admin`, `purpose=security_review`, or `mask=false` sent by a browser. The backend must verify identity, permissions, tasks, and approvals from trusted sources. Never let clients pass arbitrary masking profile names to switch to plaintext.

## 13. API Before-and-After Masking Examples

Suppose an order holds synthetic data:

~~~json
{
  "order_ref": "ORD-2048",
  "recipient_name": "Nguyen Van An",
  "recipient_phone": "0901234567",
  "shipping_address": "12 Sample St, District A",
  "order_total": 250000,
  "payment_token": "synthetic-secret-placeholder"
}
~~~

### 13.1. Response for Regular Support

~~~json
{
  "order_ref": "ORD-2048",
  "recipient_name": "N*** V*** A*",
  "recipient_phone": "******4567",
  "order_total": 250000,
  "data_view": "customer_support_masked"
}
~~~

Here `shipping_address` and `payment_token` are **omitted entirely**, rather than returned raw and hidden on the client. `order_total` still requires business justification and may be omitted if a task does not need it.

### 13.2. Response for Reporting

~~~json
{
  "day": "2026-11-30",
  "region": "District A",
  "order_count": 108,
  "total_order_value": 27500000,
  "data_view": "approved_daily_aggregate"
}
~~~

Before exposing, check small groups, drill-down paths, and auxiliary linkage. Aggregated results are not automatically Public.

### 13.3. Separate Schemas for Raw and Display Models

Avoid one shared code object mixing raw and masked fields, risking accidental raw serialization. Define **separate DTOs/views** per profile with explicit allowlists. Calculations or reconciliations run on real values inside authorized services—never overwrite the database with asterisk-masked strings.

## 14. Database-Layer Masking: Benefits and Limitations

Databases may provide views, row-level security, column privileges, or dynamic masking depending on the product. This forms a risk-reduction layer, yet does not govern recipients, purposes, obligations, or export permissions on its own.

### 14.1. Illustrative SQL View

Example query serving a report needing only order counts and total values:

~~~sql
-- Read only minimal fields from an authorized view.
-- Does not replace reverse-inference reviews or tenant limits.
SELECT
    CAST(order_created_at AS DATE) AS order_day,
    shipping_region,
    COUNT(*) AS order_count,
    SUM(order_total) AS total_value
FROM approved_orders_reporting_view
GROUP BY
    CAST(order_created_at AS DATE),
    shipping_region;
~~~

This view is **not a self-sufficient safety mechanism**. Protect underlying sources, avoid direct `SELECT` grants on raw tables, and review who may query small groups or pick identifying filters.

### 14.2. SQL Masking Can Be Inferred via Other Queries

Even when `SELECT` returns masked values, users with broad query access can infer data through filters, counts, sorting, joins, or functions depending on database engine and configuration. Therefore:

- Control query execution rights and table scope.
- Deny direct access to raw tables unless required.
- Bound bulk or anomalous queries.
- Review impacts of joins, `GROUP BY`, and small groups.
- Verify policies across exports, BI, and replicas.
- Test against the **specific database's behavior**, never assuming identical masking semantics across engines.

## 15. Label-Based Masking in Emails, Files, and Exports

### 15.1. Emails and Attachments

An email with an Internal body attaching a Confidential CSV must be handled per the most sensitive content recipients **can actually access**. Masking a line in the email body does not lower attachment sensitivity.

Before sending:

1. Inspect subject, body, quoted history, attachments, inline images, and links.
2. Verify actual recipients, including groups and external addresses.
3. Ask which fields/records recipients genuinely need.
4. If a reference number suffices, drop personal data from the email.
5. For files requiring delivery, generate transformed exports on the server and inspect all sheets/pages.
6. Use approved channels, download permissions, and expiries.
7. Record audits without unnecessary plaintext.

**Bcc, TLS, "Confidential" email footers, or password-protecting ZIPs do not grant sharing authority.** Recipients can still copy content they are allowed to open.

### 15.2. CSV/XLSX/PDF Exports

An exported file may hold:

- Hidden sheets, pivot caches, comments, or formulas referencing source data.
- PDF text layers, metadata, or embedded attachments.
- Headers, filenames, and paths containing identifiers.
- Columns hidden in the UI yet present in the payload.

Masking prior to file generation is necessary yet **insufficient**. Inspect generated files, access rights, labels, metadata, and export retention; never downgrade labels merely because a file extension changed.

### 15.3. Data Links Instead of Attachments

Sharing links to a document store reduces replication, provided the store authenticates users, scopes permissions by identity, disables "anyone with link," and enforces audits/expiries. If URLs embed bearer tokens, the URLs themselves become secrets requiring protection.

## 16. APIs, Events, Webhooks, and External Partners

One service may feed many consumers with varying needs. Never publish a "full customer event" to all consumers hoping each masks it locally.

### 16.1. Minimal Event Payloads

Instead of an order-status event carrying address, email, phone, and payment history, emit:

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "order_ref": "ORD-2048",
  "status": "READY_FOR_DELIVERY",
  "event_ref": "EVT-9012"
}
~~~

Consumers needing details call an API authorized by role/purpose/scope. **Order IDs can still link to people** and are not automatically Public; evaluate and tag payloads in context.

### 16.2. Webhooks and Partners

A delivery partner authorized to fulfill deliveries may need phones and addresses **strictly for assigned shipments**. Never issue a single shared token capable of exporting the entire store. Enforce:

- Recipient service/workload authentication.
- Scoping by merchant, tenant, order, and workflow state.
- Approved purpose, field list, and processing region.
- Message signatures/authentication where applicable.
- Policies for logs, retention, retries, and dead-letter queues.
- Copy tracking and end-of-sharing termination workflows.

A webhook payload already delivered and stored by a partner cannot be erased simply by editing masking rules at the source; govern downstream handling through accountability and applicable terms.

### 16.3. Bulk Exports Require Separate Policy

Permission to view one record does not permit downloading 100,000 records. For exports, weigh scale, recipients, expiries, cumulative risk, and review workflows. **Masking one field does not make a massive export harmless.**

## 17. Masking for Test, Demo, and Model Training Data

Non-production environments are often seen as low risk, yet copying production verbatim leaves **sensitive content intact**. A sound policy:

1. Prefer **synthetic data** or completely fictitious fixtures.
2. Where statistical fidelity is needed, use transformed copies assessed for linkage risk.
3. Retain only tables/fields needed for testing.
4. Destroy or tightly safeguard reversible mapping tables.
5. Restrict developer and CI tool permissions.
6. Set dedicated retention and deletion schedules for datasets, snapshots, artifacts, and logs.
7. Inspect test data after restores or copies.
8. Never use real data for demos or external AI classifiers without approval.

### 17.1. Static Masking Must Preserve Only Needed Business Relationships

A test suite checking order–customer relations can use **consistent synthetic IDs** across tables without retaining mappings to real identities. Reusing the same token for a person across multiple exports still permits linkage across exports; weigh domain scope, rotation, and purpose.

### 17.2. Synthetic Is Not a Default Classification Label

Simulated data may lack real individuals yet expose internal configurations, business workflows, or accidentally reused real secrets. Inspect actual sample contents rather than slapping Public on anything inside a `test` directory.

### 17.3. ML Data and Embeddings

When masking training data, note that raw inputs, annotations, extracted text, features, embeddings, checkpoints, model artifacts, and logs carry distinct lifecycles. Embeddings do not automatically guarantee anonymity; assess access rights and linkage risks before downgrading.

## 18. Masking and Label Inheritance

When a Confidential asset is copied or converted, labels must propagate proportionate to remaining data. **Masking does not automatically downgrade source labels.**

Example diagram:

~~~mermaid
flowchart LR
    A["Orders DB\nConfidential"] -->|Raw copy| B["Backup / raw staging\nProtect by content"]
    A -->|Server-side masking| C["Support API\nMasked view"]
    A -->|Scoped full access| D["Assigned delivery API\nPurpose + record guard"]
    A -->|Aggregate / inference review| E["Analytics summary\nSeparate output label"]
    A -->|Filter and redact| F["Approved partner export\nOutput decision"]
    C -->|Audit metadata| G["Audit store\nNo raw phone"]
    E -->|Report publication request| H["Pre-release review"]
~~~

### 18.1. Conservative Inheritance Policy

- Verbatim data copy -> preserve protection aligned with source.
- Format conversion with unchanged content -> never auto-downgrade.
- Join with another source -> assess linkability and aggregate impact.
- Projection dropping fields -> evaluate output separately without altering source label.
- Masked view -> protect output per real content; **never infer Public**.
- Aggregate -> may reduce sensitivity after reverse-inference checks.
- Backup -> may carry higher impact by aggregating multiple assets.

### 18.2. When Can Outputs Be Downgraded?

Declassification requires **a distinct output asset, scope, evidence, authorized approver, policy, and transformation version**. Never downgrade merely because a masking function ran or a dashboard shows few fields.

Approving an Internal report does not make raw staging, source data, or backups Internal.

### 18.3. When Source Labels Change

If a table previously labeled Internal rises to Confidential due to a newly added sensitive field, use lineage to find downstream copies, check whether targets contain that field, update policies, and verify permissions. Never assume masking rules written for old schemas remain sufficient after adding fields.

## 19. Free Text, Scanned Files, and Hard-to-Mask Elements

Unstructured data poses hard challenges for masking policies. A `delivery_note` field can contain names, phone numbers, personal instructions, or unexpected details.

### 19.1. Entity Detection Alone Is Insufficient

Regex, NLP, OCR, and ML classifiers aid detection, yet yield false positives and false negatives. Never treat "model found no PII" as proof free text is safe.

Controls may include:

- Omitting free-text fields when tasks do not need them.
- Replacing free text with structured fields/enums where feasible.
- Isolating unstructured data in tightly permissioned zones.
- Applying redaction and review for outputs slated for publication.
- Blocking/quarantining when parsers fail to scan.
- Testing across multiple languages, typos, images, and unusual formats.

### 19.2. Documents and Images

Covering a screenshot region with a display layer while leaving the original image attached still exposes data. For PDFs, check text layers, annotations, embedded files, and metadata; for workbooks, check hidden sheets, pivot caches, and formulas.

**Inspect outputs as recipients will access them**, not only inside the authoring UI.

## 20. C/I/A: Masking Addresses Only One Dimension of Security

Masking reduces information exposure, primarily supporting **Confidentiality**. It does not independently mitigate **Integrity** or **Availability** risks.

| Impact Dimension | Example | Related Controls |
|---|---|---|
| High C | Bulk contact data leak | Masking, omission, least privilege, export limits |
| High I | Unauthorized edits to addresses, amounts, approval docs | Tight write rights, validation, reconciliation, version control |
| High A | Dispatch data unavailable on time | Resilience, redundancy, backups, drills |
| Multiple obligations | Data under applicable laws/contracts | Basis, purpose, sharing, retention, workflow notifications |

**Never assume masking satisfies all data protection duties.** A partner permitted to view masked phone numbers still lacks basis to process that information for unrelated purposes.

### 20.1. Data with High Integrity Impact but Low C

A published price list needs no masking for public readers, yet still needs source authentication, write restrictions, reconciliation, and unauthorized-edit detection. Policies scaling masking solely on composite labels can miss integrity safeguards.

### 20.2. Masking Is Not Deletion

Originals persist in databases even when everyone sees masked views. When purposes end or valid deletion requests arrive, dispose of real data and copies under lifecycle policies—never merely return asterisks.

## 21. Retention, Deletion, and Legal Holds

Label-based masking provides no retention formula. **Retention** must be governed by purpose, applicable obligations, start triggers, end-of-life actions, and approved exceptions.

| Asset | What Can Masking Policy Do? | Lifecycle Issues to Handle Separately |
|---|---|---|
| Delivery records | Mask for regular support | Keep for delivery/support until valid milestone |
| Partner exports | Trim fields before sending | Storage limits, deletion, and recipient duties |
| Access logs | Log reference IDs only | Log TTLs, archives, and backups |
| Test datasets | Static/synthetic transforms | Usage expiry, snapshot and artifact deletion |
| Aggregated reports | Strip identifiers, cap small groups | Justification for retaining reports and release rights |
| Production backups | Not served to regular readers | Rotation, keys, restores, and reapplying executed deletions |

### 21.1. Do Not Derive Retention from Labels

Never deduce "Restricted deletes after 7 days" or "Public stays forever." A record needing valid retention stays protected per its sensitivity throughout its lifespan; unneeded fields should be reduced or removed under separate policy.

### 21.2. Deleting Across Copies

When expired or validly requested, inspect databases, caches, search indexes, data warehouses, exports, emails, logs, tests, backups, and partners. A masked view does not address raw data already copied elsewhere.

### 21.3. Backup Restore

Old backups can reintroduce deleted records into production. Protect restores and sync active deletions and retention **before granting user access**. Immutable backups may require rolling expiration and post-restore re-deletion aligned with practical obligations—never assume instant per-record erasure everywhere.

### 21.4. Legal Hold

Where approved preservation exceptions apply, document scope, owner, and review deadlines separately. Masking does not end holds; label downgrades never erase retention obligations.

## 22. Logs, Audits, and Protecting Secrets

Systems designed to curb exposure must not accidentally **write plaintext to logs** while masking.

Unsuitable example:

~~~text
INFO outgoing response: phone=0901234567 token=synthetic-secret-placeholder
INFO masked response: phone=******4567
~~~

Here logs leaked original values even though the final response was masked.

Minimal audit example:

~~~text
decision_ref=MASK-2026-4812
asset_ref=ORDER-OPAQUE-2048
subject_role=customer_support
purpose=handle_assigned_order
action=view
channel=support_api
policy_version=3
field_profile=masked_contact
result=allowed
~~~

Even opaque references can link to users or assets, demanding fitting **read rights, labels, and retention**.

### 22.1. Observability Leak Vectors

- Automatic HTTP body logging.
- Error handlers serializing raw objects.
- Trace span tags carrying headers/cookies/tokens.
- APM profilers capturing request or query parameters.
- DLQs retaining raw failed-event payloads.
- Dashboards exporting logs to external providers.
- Debug dumps, snapshots, temp files, and CI artifacts.

Filter at the source before shipping logs, and check whether third-party pipelines/SDKs intercept bodies prior to masking.

### 22.2. Monitoring Controlled Unmasking

When authorized personnel view plaintext via workflow, audits should log **access-grant events and scope**—not the viewed values. Anomaly alerts can track unmask volume, frequency, breadth across records, or out-of-shift activity.

## 23. Testing Label-Based Masking Policies

Tests must verify **values and permissions along bypass paths**, not merely UI screenshots.

| Test Case | Expected Result |
|---|---|
| Support views order in own queue | Returns exact allowlist fields, masked phone |
| Support accesses other tenant's order | Denied; no masked profile returned |
| Delivery operator views unassigned order | Denied, despite matching role |
| User sends `mask=false` | Backend decision unaffected |
| Token lacks role/purpose | No plaintext returned; deny/review per policy |
| Policy service timeout | Never fails open to plaintext |
| API adds new field | Unlisted field omitted from output |
| Null/invalid phone format | Never falls back to plaintext |
| Search API returns snippets | Highlights leak no hidden data |
| Sort/filter on masked field | Cannot infer raw values via repeated queries beyond access |
| Bulk export of many orders | Enforces separate rules, permission/volume limits |
| PDF has text layer under overlay | Extractable text detected; release blocked |
| XLSX has hidden sheet | Sensitive data in hidden sheets not missed |
| Email has Confidential attachment | Message label and policy reflect full bundle |
| Event adds new payload field | Consumers never receive out-of-scope fields |
| Failed request log | Excludes phone/token/raw payload |
| Test data copied from production | Never auto-downgraded; approved transforms/exceptions applied |
| Old backup restored | Reapplies active permissions, labels, deletions, and retention |
| Aggregated dataset with group of one | Never assumed anonymous; inference review required |
| Partner access window expires | Stops receiving plaintext; audited and copies handled per duties |
| Source label upgraded | Downstream re-evaluated and policies updated |
| Data carries special obligation tags | Masking never bypasses purpose/sharing restrictions |
| User holds Admin role | Not automatically allowed plaintext on all fields |
| Multiple queries fetch different masked slices | Cannot stitch slices into full value under policy design |
| Serializer emits raw internal field | Test catches and rejects response |

### 23.1. Volume and Consistency Testing

An API might mask a single record properly yet fail during pagination, batching, streaming, or retries. Test:

- Single records and multi-record lists.
- Multiple roles and multiple tenants.
- Same role under different purposes.
- Nulls, Unicode, short strings, international formats.
- Schema migrations and new fields.
- Cache hits and cache misses.
- Pagination, exports, sorting, filtering, and retries.
- Error paths, timeouts, fallbacks, circuit breakers.
- Restores, queue replays, and late-arriving events.

### 23.2. Independent Output Inspection

Post-transform, run permissioned tests inspecting retrievable data in **actual JSON, downloaded files, delivered emails, and logs**, not just UI rendering. Use structurally representative synthetic test data rather than copying production.

## 24. Inference Attacks Bypassing Surface Masking

Masking shrinks direct exposure, yet users with query access can still infer values through:

- **Filters:** asking "does phone start with 0901?" and narrowing iteratively.
- **Sorting:** ordering by hidden fields to learn relationships.
- **Counts:** counting single-member groups.
- **Joins:** linking reference IDs against available data.
- **Autocomplete/search:** suggestions surfacing masked values.
- **Error messages:** duplicate or validation errors leaking partial values.
- **Timing/side channels:** response-time differences revealing existence.
- **Multiple masked views:** piecing together differently masked fragments.
- **Bulk downloads:** masked field still identifying when combined with other columns.

Mitigations include row/field permissions, blocking queries on secret fields, distinct output schemas, reduced precision, small-group suppression, rate limits, bulk-query audits, and search/BI permission reviews. **Do not just add more asterisks** and assume inference paths are closed.

## 25. Performance, Caching, and Consistency

Per-request masking incurs metadata lookup and policy overhead; optimizations must **never drop security controls**.

### 25.1. Permission-Scoped Caching

Never cache a raw response under key `order_id` and reuse across users. Caching masked responses must still key on role, purpose, tenant, and policy version. Missing context in cache keys can serve privileged responses to regular users.

Logical structure example:

~~~text
Unsafe cache key:
  order:ORD-2048

Safer logical cache scope:
  tenant + order_ref + authorized_view_profile + policy_version
~~~

This illustrates the concept for verification. Real caching must tie to sessions/permissions, revocation conditions, key protection, and fitting TTLs. Avoid putting personal data in observable cache keys needlessly.

### 25.2. Policy Changes or Role Revocation

When roles, labels, assignments, or purposes change, invalidate caches or bound lifetimes so stale permissions do not linger. Never let services fall back to expired policy caches to return plaintext.

### 25.3. Masking and Batch Throughput

For high-volume ETL, generate reduced static datasets inside appropriately protected zones rather than masking on every query. Static datasets still carry lifecycles, permissions, and retention; never skip linkability checks for speed.

## 26. Change Governance and Accountable Roles

| Role | Responsibility |
|---|---|
| **Data owner** | Defines purposes, required fields, impacts, and authorized users |
| **Data steward** | Maintains catalogs, field classifications, labels, lineage, and policy metadata |
| **Data custodian** | Implements permissions, masking, APIs, exports, logs, caches, backups, and data disposal |
| **Security** | Establishes C/I/A criteria; checks enforcement, DLP, audits, and bypass paths |
| **Privacy/Legal/Compliance** | Verifies applicable obligations and purpose/sharing/retention conditions |
| **Engineering/API owners** | Enforces allowlists, authorization, tests, fixes, and monitoring |
| **Business operators** | Use data strictly for purpose; report missing fields or over-exposure |
| **Recipients/vendors** | Fulfill contractual conditions and safeguards per actual accountability |

### 26.1. Changes Requiring Re-Review

- Adding fields like `phone`, `health_note`, `government_id`.
- Updating labels or rubrics, including automated classifier upgrades/downgrades.
- Adding roles, permissions, or plaintext-view workflows.
- Changing recipients, cloud/SaaS providers, regions, or export paths.
- Joining external datasets, scaling volume, or extending retention history.
- Altering masking transforms or API/schema versions.
- Adding search, filtering, drill-downs, or small-group reports.
- Changing retention/holds, deletion requests, or backup/restore mechanisms.
- Changing laws/contracts or applicable obligation reviews.
- Finding plaintext in logs, errors, or exported files.

### 26.2. Do Not Change Production by Blindly Editing One Config

Policies may live in Git or registries, yet require peer review, write-access limits, regression testing, and rollback plans. Flipping `MASK` to `EMIT` in a profile can leak fields immediately.

Expanding plaintext access requires scope and expiry; downgrading output labels needs evidence and authorized approval. **Updating configuration** differs from **legal or business approval**.

## 27. Masking Failure Incidents: Response Playbook

Suppose an API release accidentally returns full phone numbers to support instead of `******4567`.

Response workflow:

1. **Contain:** pinpoint affected endpoints, versions, tenants, roles, fields, timeframe, and request volume.
2. **Stop ongoing exposure:** roll back, toggle off features, restrict endpoints, or patch policies per runbook.
3. **Trace copy paths:** browsers/clients, CDNs, caches, logs, APM, exports, recipients, backups.
4. **Gather minimal evidence:** request IDs, policy versions, response schemas, audits, and timestamps—avoid cloning plaintext into tickets.
5. **Assess impact:** C/I/A, actual exposed data, recipients, scale, and linkability.
6. **Coordinate Security/Privacy/Legal:** determine remediation/notification duties per real scope.
7. **Handle controllable copies:** purge caches, restrict access, notify downstream, reconcile retention.
8. **Fix root cause:** missing allowlists, skipped checks, bad cache keys, broad admin rights, or client-side masking.
9. **Regression test:** roles, purposes, tenants, exports, logs, error paths, schema changes.
10. **Report limitations honestly:** never claim full revocation if data reached third parties.

Merely restoring catalog labels does not undo mis-sent responses. **A masking failure can be a data exposure incident** requiring handling under incident response policy.

## 28. Operational Metrics and Evidence

| Metric/Evidence | Meaning |
|---|---|
| Percentage of assets with field-level labels | Metadata coverage; does not prove accuracy alone |
| Percentage of APIs/exports using allowlists | Catches paths returning all fields by default |
| Plaintext access count by role/purpose | Surfaces misuse or operational needs |
| Policy evaluation failed/unknown rate | Tracks blind spots and fail-safe triggers |
| Test-suite masked-output pass rate | Technical enforcement quality |
| Schema errors adding fields without policy | Detects API-change leak risks |
| DLP plaintext detections out-of-channel | Finds export/email/log drift |
| Downstream copies lacking handling policy | Exposes lifecycle blind spots |
| Time to remediate masking failures | Operational responsiveness |
| Overdue unmask exceptions | Catches temporary access turning permanent |
| Restore tests reapplying deletions/labels | Prevents expired data resurrection |
| Percentage of test datasets using synthetic data | Cuts unneeded production usage |

Never treat "masking as many characters as possible" as a KPI. Quality means **unneeded data is omitted, needed data reaches the right people, and out-of-scope paths are verifiably blocked**.

## 29. Common Mistakes

| Mistake | Consequence | Proper Design |
|---|---|---|
| Masking only in frontend | API still ships originals | Server-side policy and output schemas |
| Support role sees all records | Exposure outside assigned tasks | Record/tenant/assignment scoping |
| Confidential auto-masks 4 chars on every field | Different field types need different transforms | Field category x purpose x action |
| Masked data assumed Public | Linkability or inference remains | Independent output assessment and obligation tags |
| Masking used instead of legal basis | Sharing can still breach purpose | Verify processing conditions and recipients |
| Missing labels fall back to raw | Unknown data paths leak | Appropriate deny/hold/review |
| Client allowed to pass `unmask=true` | Policy bypass | Backend decisions from verified identity |
| Tokens partially masked yet still sent | Leaks unneeded secret info | Omit secrets; use secret managers/workflows |
| Ignoring hidden sheets or text layers | Released files still hold raw data | Inspect actual extracted contents |
| Masking applied after body logged | Logs capture raw payloads | Redact at logging source |
| Cache keys using order ID only | Regular users receive admin responses | Scope caches to policy and invalidate |
| Uncontrolled sorting/filtering on secret fields | Users infer values | Bound queries and test inference |
| Unlimited bulk exports | Massive leak even with masked fields | Separate export rights and volume caps |
| Copying production to test then UI-masking | Raw data sits in test | Verified synthetic/static transforms |
| Treating masking as deletion | Raw data stays in DB, logs, backups | Lifecycle retention/deletion |
| Public labels allow public editing | Ignores Integrity impact | Separate write rights and version control |
| Source-masked data needs no vendor terms | Obligations/purposes/copies persist | Govern vendor duties and sharing conditions |
| Having YAML policy equals compliance | Enforcement unverified | Test APIs, exports, logs, and deployed configs |

## 30. Case Studies

### Case A — Frontend Masks While Backend Sends Raw Data

A support screen displays `******4567`, yet the JSON response carries the full phone number. Developers argue normal users don't open Developer Tools so it is safe.

**Question:** Where is the flaw and at which layer should it be fixed?

**Guidance:** Data has already left the trust boundary; masking here is cosmetic. Move policy to the server with field allowlists/DTOs, record-level permissions, and real-response tests. Check logs and caches too.

### Case B — Delivery Partner Needs Plaintext

A courier needs to call recipients and find exact addresses. Support proposes masking all addresses and phones before sending, breaking delivery.

**Question:** Can plaintext be provided?

**Guidance:** Yes, when purpose, relationship, processing conditions, and scope are approved; restrict to assigned shipments, receiving staff/systems, time limits, logs, and downstream copies. Never downgrade labels or grant store-wide access.

### Case C — Small-Group BI Report

An analyst builds daily sales reports by ward without customer names. Several groups contain a single transaction; viewers hold auxiliary data revealing the buyer.

**Question:** Is this anonymous and Public?

**Guidance:** Not yet. Assess reverse inference and repeated queries, reduce granularity/suppress small groups, evaluate outputs, and obtain release approval. Models or SQL aggregation never grant Public labels automatically.

### Case D — Adding a New Field

Support APIs previously returned `order_ref`, `recipient_name`, and masked phone. A release adds `identity_document` to the shared model; the serializer emits the new field automatically.

**Question:** Why did policy fail and how to prevent it?

**Guidance:** Missing allowlist or dedicated DTOs. Check schema diffs, policies for new fields, and response unit/integration tests. Withhold unapproved fields by default.

### Case E — Classification Service Unreachable

The policy engine cannot reach the data catalog. Operations wants to fall back to unmasking to keep orders flowing.

**Question:** Is this reasonable?

**Guidance:** Not where sensitive data could leak. Fail safely—use valid pre-approved cached policies where appropriate, or pause/route to review; never emit raw data simply because a dependency failed.

### Case F — Test Data with Swapped Phone Numbers

A production copy replaces phone numbers with fake ones yet keeps real names, exact addresses, and the old mapping table. QA assumes the dataset is anonymous.

**Question:** Where is this assessment flawed?

**Guidance:** Identifying data and linkability persist. Assess holistically, drop/replace needed fields, and secure mapping tables and snapshots. Prefer synthetic data.

### Case G — Plaintext Access Never Expires

A support agent receives unmask permission for a special order, yet after the ticket closes, access stays open across all records.

**Question:** Which conditions are missing?

**Guidance:** Record scope, purpose, expiration, and revocation. Plaintext viewing must be task-bound and audited—never left as permanent global permission.

### Case H — Logs Capture Plaintext Before Masking

API responses mask cleanly, yet an inner middleware logs raw requests/responses before transformations run.

**Question:** How should existing logs be handled?

**Guidance:** Block payloads at the logging source; inventory old logs, archives, dashboards, exports, and backups; restrict permissions, assess impact, and remediate under retention/incident rules. Do not just fix the UI.

### Case I — Masking vs. Deletion Requests

A customer submits a valid deletion request. The app masks phone numbers to `******4567` in the UI while keeping raw numbers in the database, search index, archives, and backups.

**Question:** Is deletion satisfied?

**Guidance:** No. Masking is a display/access control; evaluate retention, exceptions, and execute disposal across stores, tracking evidence and restores.

### Case J — Public Data with High Integrity

A public price list needs no masking for shoppers. A developer concludes Public means anyone can edit the table.

**Question:** Which decisions must be separated?

**Guidance:** Read permissions vs. write permissions; masking aids confidentiality, not integrity protection. Enforce publishing rights, validation, change audits, and version control.

## 31. Label-Based Masking Policy Implementation Checklist

- [ ] Internal label taxonomy, C/I/A impacts, and field categories clearly defined.
- [ ] Data owner, custodian, security reviewer, and obligation points of contact assigned.
- [ ] Asset/field labels, sources, and lineage kept current.
- [ ] Policies weigh role, purpose, action, recipient, channel, tenant, and record scope.
- [ ] Client flags or overly broad roles never used to grant unmasking.
- [ ] Omitting unneeded fields prioritized ahead of masking.
- [ ] Server-side enforcement and separate field allowlists/DTOs used.
- [ ] Record-level permissions verified even when returning masked data.
- [ ] Nulls, malformed formats, Unicode, and unknown labels handled safely.
- [ ] Every new field reviewed before API exposure.
- [ ] Masking profiles tailored to each data type and task.
- [ ] Secrets/tokens excluded from logs and unnecessary outputs.
- [ ] Tests guard against bypass via search, filtering, sorting, autocomplete, and bulk exports.
- [ ] Full outputs inspected in PDFs/Excel, metadata, attachments, and emails.
- [ ] Policies cover events/webhooks, consumers, partners, and vendors.
- [ ] Label inheritance, separate output decisions, and declassification workflows governed.
- [ ] Test/dev prefer synthetic data or verified transformations.
- [ ] Logs, caches, indexes, audits, backups, and restores carry fitting controls.
- [ ] Retention/deletion policies align with purpose and obligations—never inferred from masking.
- [ ] Review or fail-safe behaviors defined when policy services/catalogs fail.
- [ ] Minimal audits capture plaintext views and policy changes.
- [ ] Versioning, regression tests, approved rollouts, and rollback/containment in place.
- [ ] Temporary unmask access, exceptions, and review triggers tracked.
- [ ] Downstream copies and post-restore deletions verified.
- [ ] Incident playbook covers masking failures.

---

**Key Takeaway:** **Label-based masking policy** is not fixed character substitution, but **an enforceable rule for reducing data according to classification and authorized context**. Strong design prioritizes **dropping unneeded data**; for needed data, chooses masking/aggregation/plaintext by **field, role, purpose, action, record, and recipient**; enforces on the server before sharing boundaries; verifies outputs and bypass paths; and preserves lineage and audits. **Masking does not anonymize data, grant sharing authority, or replace retention and deletion.** Policy is complete only when it spans databases, APIs, files, emails, events, logs, caches, backups, tests, and related downstream copies.
