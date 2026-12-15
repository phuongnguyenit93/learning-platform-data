# Business necessity

## 1. What is business necessity?

**Business necessity** is proving that a specific data processing activity is genuinely required to achieve an **identified, legitimate, and explainable purpose** at an appropriate level of granularity, scale, recipient scope, and duration. In data governance, the key question is not merely "is this data useful?" but rather **"without processing this data in the proposed way, would the business objective genuinely be unachievable, or is there a less intrusive alternative that meets the equivalent requirement?"**

This is the **"Business necessity"** lesson in the **Processing Purposes** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies: from inventorying, sensitivity labels, usage purposes, and sharing scope to masking, collection limits, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle. Business necessity provides **verifiable justification** to decide which data is collected, used, shared, and retained.

After this lesson, learners will be able to:

1. Distinguish **business objective**, **processing purpose**, **necessity**, **convenience**, and **valid processing basis/conditions**.
2. Use an evidence-based assessment workflow to decide whether a data field or processing flow is genuinely necessary.
3. Connect "necessary or not" decisions to **risk classification**, minimization, authorization, sharing, and retention management.
4. Design metadata and technical controls embodying **purpose binding**: each activity uses only the data needed for the approved purpose.
5. Identify cases where "for business purposes" cannot be used to expand collection or data usage arbitrarily.
6. Review, measure, and terminate a processing activity once the purpose has ended or when a lower-data alternative exists.

## 2. Distinguishing objective, purpose, and necessity

An e-commerce system may have the objective "increase delivery success rate." That is a **business objective**. A specific processing purpose may be "use the recipient's phone number to make contact when delivering an assigned order." Once the purpose is defined, the team can assess **whether the full phone number is needed, who needs to view it, at what time, and until when it must be kept**.

| Concept | Question | Example |
| --- | --- | --- |
| **Business objective** | What outcome does the organization want to achieve? | Reduce failed delivery rate |
| **Processing purpose** | What specific activity is data processed to perform? | Allow the delivery courier to contact the recipient of an active order |
| **Business necessity** | Which data and operations are needed for that purpose? Is there a lower-data way? | Only the phone number for the assigned order, during the delivery phase |
| **Convenience** | Does it make tasks faster without being genuinely necessary? | Exporting full phone number history to all staff for "easy lookup" |
| **Processing basis or condition** | Is the activity permitted under applicable policies, agreements, and laws? | Appropriate basis and specific conditions confirmed by authorized parties |
| **Safeguards** | If processing is permitted, how is risk reduced? | Role-based access, record limits, masking, minimal logging |

**Business necessity is not automatically a legal basis.** The fact that an activity benefits the business—or is even needed for a feature—**does not by itself permit** collecting or sharing personal data. Depending on context and jurisdiction, you must assess processing bases, notice obligations, data subject rights, purpose limitations, and related conditions. Necessity must also be evaluated **relative to each specific processing basis** if required by applicable rules.

Likewise, **user consent** to an activity does not mean every collected field is necessary or every other purpose is appropriate. You must evaluate consent validity, its scope, and data minimization principles under applicable policies and regulations.

### 2.1. Reasons insufficient to prove necessity

- "This data **might be useful** for future product development."
- "Competitors also collect that field."
- "The analytics tool sends all attributes by default."
- "Having full data makes debugging easier."
- "It is encrypted, so we can keep it indefinitely."
- "Another team asked for it once, so keep it in case they need it again."
- "Updating the legacy system to drop the field takes too much time."

Those reasons may be prompts to review cost or feasibility, but they **do not replace stating a specific purpose and assessing less intrusive alternatives**. For certain technical tasks, practical solutions must balance availability, security, and auditability; decisions must be justified with evidence rather than applying "less data is always better" mechanically.

## 3. Testing business necessity with seven questions

An assessment can proceed sequentially:

| Step | Core question | Evidence or output |
| --- | --- | --- |
| **1. Clear purpose** | Which specific, legitimate purpose and activity is it tied to? | Purpose description, business process, owner |
| **2. Desired outcome** | What must the system decide, compute, or do? | Acceptance criteria, functional outputs, business metrics |
| **3. Causal link** | Does the requested data directly enable completing the output? | Field → feature/condition mapping |
| **4. Lower-data alternative** | Can it be omitted, derived, reduced in precision, aggregated, or processed at source? | Alternative analysis and functional impact |
| **5. Minimum scope** | Which fields, how many records, how many recipients, for how long? | Field scope, record scope, role scope, retention |
| **6. Conditions and risks** | What processing bases, approvals, protection duties, and significant risks exist? | Classification label, security/privacy review, decision/exceptions |
| **7. Verification and review** | Can we test that the system processes only within the approved scope? | Tests, audit evidence, owner, review triggers |

If the answer at step 1 is as vague as "improve user experience," it cannot justify all profiling, logging, or partner sharing. Break the purpose into a measurable activity, such as: **providing an estimated delivery window from active shipping status**.

### 3.1. Decision model

~~~mermaid
flowchart TD
    A[Data processing proposal] --> B{Purpose sufficiently specific and reviewed?}
    B -->|No| C[Clarify purpose and accountable owner]
    B -->|Yes| D{Data directly linked to desired output?}
    D -->|No| E[Do not collect or drop from flow]
    D -->|Yes| F{Lower-data option meets requirement?}
    F -->|Yes| G[Select or test lower-data option]
    F -->|Unclear| H[Pilot option and gather evidence]
    F -->|No| I[Limit fields, records, recipients, duration]
    G --> J[Verify processing conditions and risks]
    H --> J
    I --> J
    J --> K{Meets requirements and authorized approval?}
    K -->|No| L[Adjust, reject, or escalate for approval]
    K -->|Yes| M[Enforce, verify, and review]
~~~

This diagram is an internal assessment framework. When formal evaluation under a specific legal regulation is needed, the organization must carry out the specific tests and obligations of that regulation.

## 4. One business need may have multiple data options

Suppose the product needs to **count successful deliveries by province and by month**. There are at least three ways to implement this:

| Option | Data processed at receiving point | Notes |
| --- | --- | --- |
| **A. Export full orders** | Full name, phone number, address, customer ID, timestamps, status, amount | Extensive personal data unnecessary for statistical output |
| **B. Export filtered records** | Province, month, status of each order | Fewer fields, yet still record-level data; linkable when combined |
| **C. Aggregate at source** | Province, month, successful order count | Usually more appropriate if recipients only need summary tables; watch very small groups |

If option C satisfies the function and reasonable constraints, it is hard to justify forcing the reporting tool to ingest full customer identities merely because "the query is easier to write." Conversely, if a valid complaint investigation workflow needs to inspect **one specific order**, aggregated numbers are insufficient; conditional access can be granted to **that exact order and the exact fields needed for inspection**.

Illustrative SQL example for databases supporting `DATE_TRUNC`:

~~~sql
SELECT
    DATE_TRUNC('month', delivered_at) AS delivery_month,
    destination_province,
    COUNT(*) AS delivered_orders
FROM shipment_events
WHERE status = 'DELIVERED'
  AND delivered_at >= :start_time
  AND delivered_at < :end_time
GROUP BY DATE_TRUNC('month', delivered_at), destination_province;
~~~

An aggregated query **does not automatically guarantee anonymity**. Evaluate the risk of inferring individuals from small groups, overly granular filters, or combinations with other reports. Small-group suppression rules, query-rate limits, and export controls may be necessary depending on context.

## 5. Applying necessity across five minimization dimensions

Necessity is not solely about deciding whether to collect **a single column**. Each processing activity must examine at least five dimensions:

| Dimension | Example necessity question | How to limit |
| --- | --- | --- |
| **Attributes / granularity** | Is exact date of birth needed, or only an age-threshold verification result? | Return only check outcome, reduce precision, drop surplus fields |
| **Record scope** | Are orders of all customers needed, or only assigned orders? | Filter by user/tenant/order/time window |
| **Processing operations** | Is editing, downloading, copying needed, or read-only? | Separate rights for read, update, export; block bulk export if unneeded |
| **Actors and recipients** | Which services need raw values, and which need only aggregated outputs? | Separate DTOs, role/purpose permissions, contracts, and approvals |
| **Lifespan** | How long must data be kept for function, disputes, audit, or other obligations? | TTL, retention schedules, delete/de-identify when basis expires |

For example, an age-verification app may receive a date of birth for initial verification in an authorized workflow, while downstream services need only receive **age requirement met**. Keeping the real date of birth in diagnostic logs or company-wide dashboards requires separate justification rather than inheriting the first verification step's purpose.

## 6. Business necessity tied to data classification

**Classification** answers how high the impact would be if data is disclosed, altered, lost, or misused. **Necessity** helps decide whether that data should even be present and processed at a given point. Both must be combined because a field can simultaneously be genuinely required for a feature and carry high sensitivity.

| Data | Business need | Reference decision |
| --- | --- | --- |
| **Shipping address** | Order fulfillment and delivery handling | May be needed in delivery system for defined timeframe; restrict who views |
| **Shipping address** | Regional order counts | Only aggregated area or counts needed; no full address in BI |
| **Active API token** | Authenticate with provider | Needed in secret-managed component; never in logs/tests/reports |
| **Recipient phone number** | Call on failed delivery | May be needed per assigned order; restrict visibility for other roles |
| **Detailed payment info** | Calculate monthly revenue | Typically no need to pass raw payment data into summary reports |
| **Continuous exact location** | Recommend nearest branch once | Check if computed at request time without storing history |

A data label is **not downgraded** simply because it is encrypted, inside an internal network, or comprises a single record. Conversely, transformed outputs may receive their own label after assessing re-identification risk, volume, content, and joinability.

**Ordering principle:** if data is unneeded, prioritize **not collecting / not transferring / not storing**. If genuinely needed, apply corresponding classification and controls. Masking, encryption, and access controls reduce risk, not justify retaining surplus data.

## 7. Across the lifecycle: check beyond collection time

A processing purpose can evolve over time. Systems must verify necessity where data originates, where it is copied, and where its lifecycle ends.

| Stage | Example necessity check | Measure |
| --- | --- | --- |
| **Form design** | Which fields are genuinely needed for the current feature? | Drop unjustified fields, choose minimum precision |
| **APIs and integrations** | Which fields and records do consumers need to receive? | Request/response projections, record scopes, purpose-based rights |
| **Business processing** | Does the program need raw values or only a derived result? | Compute at source, return boolean/status/aggregate |
| **Analytics** | Does analysis need individual identifiers or group totals? | Aggregate, isolate mapping stores, control exports |
| **Logs and monitoring** | What info does ops need to investigate errors? | Events and error codes instead of payloads; strictly avoid secrets |
| **Caches / queues / temp files** | Must copies persist beyond the processing cycle? | Minimal payloads, TTLs, cleanup on failure or timeout |
| **Backups / recovery** | Which copies are needed for approved recovery targets? | Just enough copies, restore permissions, backup lifecycle |
| **Staging / test** | Does testing genuinely require real production data? | Synthetic data, separate credentials, controlled exceptions |
| **Third-party sharing** | What values does the recipient need, for how long, and may they reuse? | Field/record scope, purpose, retention and deletion terms |
| **Purpose completion** | Do retention obligations or other valid purposes remain? | Stop unpermitted processing, delete/de-identify per policy |

### 7.1. Example: logs for error investigation

A legitimate operational support need is knowing **why a delivery command was rejected**. Yet it is unnecessary to log the raw request containing name, phone number, address, and credentials:

~~~text
# Unsuitable design: contains unnecessary data
ERROR delivery.failed payload={name: ..., phone: ..., address: ..., token: ...}

# Data-reduced design
ERROR delivery.failed request_id=evt-62c9
      order_ref=ORD-1024 error_code=DELIVERY_PROVIDER_TIMEOUT
      retryable=true
~~~

Order IDs can still link to individuals inside the system, so log access controls and appropriate retention are still required. **Hiding values in the log viewer UI** does not remove raw data from storage; the safer method is not logging payloads or secrets at the source. If live credentials appear in logs, treat it as an actual security incident, including assessing exposure scope and revoking/rotating credentials as needed.

### 7.2. Example: copies and backups

"Needing incident recovery" justifies maintaining backups per policy, yet **does not automatically justify unlimited snapshots**. Documentation must specify recovery objectives, retention windows, access rights, storage regions, and expiration processes. For immutable backups lacking immediate selective deletion, organizations need controls spanning until expiration and preventing restores from resurrecting deleted data from primary systems.

### 7.3. Example: test data

To test order flow correctness, teams can generate **synthetic orders** with fake addresses and phone numbers belonging to no real person. Reproducing a bug does not automatically legitimize copying all of production into staging. If an extraordinary case truly cannot be reproduced synthetically, evaluate and approve a specific exception limiting fields/rows, de-identification measures, and a copy cleanup schedule.

## 8. Necessity decision records: how to document verifiably?

You do not need a lengthy document for every routine read; decisions can be managed at the **purpose/processing activity** level and linked to data and flows. Sensitive processing, purpose changes, or new sharing warrant deeper justification.

### 8.1. Essential metadata fields

| Field | Meaning |
| --- | --- |
| **purpose_id and specific description** | Identifies the activity and intended output |
| **business_owner / data_owner** | Who is accountable, who holds approval authority |
| **processing_operation** | Collect, read, transform, share, export, retain, or delete |
| **data_asset and field_scope** | Assets/fields permitted for processing |
| **record_scope** | Subjects, tenants, timeframes, and filter conditions |
| **recipients** | Who is authorized to receive and for what purpose |
| **necessity_reason** | Why each field or operation is needed for the output |
| **alternatives_considered** | Field removal, truncation, aggregation, source computation, and selection rationale |
| **classification and control_refs** | Labels and corresponding controls |
| **authority_review_ref** | Decisions/approvals/applicable bases confirmed by authorized roles |
| **retention_rule and deletion_trigger** | Until when retained and when processing ceases |
| **verification and review_trigger** | Evidence, verifier, and re-evaluation events |

Do not put raw sensitive data into necessity records. Catalogs should keep **metadata and references** to controlled evidence systems.

### 8.2. Example YAML for a processing purpose

~~~yaml
purpose_id: delivery.contact_recipient
purpose_name: "Contact recipient to complete assigned delivery"
business_owner: order-operations
data_steward: order-domain-steward
status: approved_for_defined_scope
expected_outcome: "Courier can contact recipient of the assigned order"
processing_operations:
  - read
  - transmit_to_approved_delivery_partner
data_assets:
  - asset_id: order.delivery_contact
    classification: CONFIDENTIAL
    allowed_fields:
      - order_id
      - recipient_name
      - recipient_phone
      - delivery_address
    record_scope: assigned_active_shipments_only
necessity_reason: >
  Courier needs to identify drop-off location and suitable contact method
  while fulfilling an assigned order.
alternatives_considered:
  - "Do not transfer history of completed orders"
  - "Do not transfer payment info or purchase history"
  - "Prefer intermediary contact channels if functionally sufficient"
recipients:
  - name: approved-delivery-partner
    purpose: fulfill_delivery
    onward_sharing: subject_to_approved_agreement
controls:
  - role_and_record_scope_enforcement
  - audit_access_without_raw_contact_payload
  - secure_transport
  - time_bounded_access
retention_rule_ref: approved-delivery-retention
deletion_trigger_ref: delivery-data-lifecycle-rule
authority_review_ref: reviewed-processing-activity-record
verification:
  evidence_refs:
    - delivery-api-contract-test
    - delivery-partner-field-review
  recheck_on:
    - purpose_change
    - new_recipient
    - new_sensitive_field
    - bulk_export_request
~~~

This is an **illustrative template**, not a universal schema or proof that a concrete activity is legally authorized. References must resolve to real decisions and verified deployment configurations.

## 9. Turning purpose into API and pipeline controls

A "use only for approved purposes" policy is weak if enforcement relies on a client-supplied string like `purpose=delivery`. The server must **authenticate the caller, verify permissions tied to an approved purpose, limit records/fields, and check every egress path**.

### 9.1. Example purpose-check pseudocode

~~~python
def authorize_delivery_read(user, shipment, approved_context):
    return (
        user.is_authenticated
        and approved_context.purpose == "fulfill_delivery"
        and user.role in approved_context.allowed_roles
        and shipment.id in user.assigned_shipment_ids
        and shipment.status in {"READY", "IN_TRANSIT"}
    )

def get_delivery_view(user, shipment, approved_context):
    if not authorize_delivery_read(user, shipment, approved_context):
        raise PermissionError("Access denied")

    # Return only fields needed to fulfill the active order.
    return {
        "order_id": shipment.order_id,
        "recipient_name": shipment.recipient_name,
        "delivery_address": shipment.delivery_address,
        "recipient_phone": shipment.recipient_phone,
    }
~~~

This snippet illustrates business logic and is insufficient for production as-is: real systems must verify assignments from trusted sources, enforce multi-tenancy, prevent authorization bugs, protect admin/batch paths, and configure appropriate auditing. Where only status is needed, a separate API should return a smaller DTO.

### 9.2. Technical control points

- **Collection:** schema validation and rules rejecting extra fields outside the business contract.
- **Queries:** filter by tenant, role, target object, and timeframe; prevent free-form parameters from escaping scope.
- **Responses:** build server-side DTOs/field projections; avoid returning raw database entities.
- **Batches and events:** minimal payloads for consumers; limit records, queue retention, and dead-letter queues.
- **Exports:** separate permissions, approved purpose, row limits, and monitoring for sensitive exports.
- **Logs / tracing:** only events/identifiers needed for investigation; block secrets and sensitive payloads.
- **Retention:** distinct schedules for sources, copies, caches, logs, analytics, tests, and backups.
- **Purpose changes:** detect via change reviews or policy checks when adding fields, endpoints, recipients, or reports.

Other controls like encryption, masking, and separating mapping stores remain necessary for data permitted to be kept; they complement necessity evidence rather than replacing it.

## 10. Reviewing new purposes or purpose changes

Suppose recipient phone numbers were initially used to **contact for delivery**. Six months later, marketing wants to use those phone numbers to send promotions. This is a **different purpose**. Availability of the phone numbers does not prove marketing needs or is permitted to use them.

Review should follow these questions:

1. **Do old and new purposes differ?** Document each purpose and intended outcome separately.
2. **Does data scope change?** Do fields, volume, retention, or recipients expand?
3. **Is there a less intrusive option?** E.g., group trend analysis instead of individual contact details.
4. **Are processing conditions met?** Authorized teams evaluate bases, notices, individual choices, and other conditions under applicable rules.
5. **How does risk change?** Assess behavioral inference, classification, technical safeguards, and risks when sending to external tools.
6. **Who approves and how do systems enforce?** Record decisions, update access policies, data maps, retention, and tests.

There is no valid basis to assume "the new purpose looks similar to the old purpose" suffices. **Purpose compatibility** and processing conditions must be judged against actual policies, agreements, and legal frameworks; systems must never auto-approve new purposes merely because column names match.

## 11. Decision roles and responsibilities

| Role | Share of work in necessity assessment |
| --- | --- |
| **Business owner / Product owner** | Describe features, desired outcomes, and impact if data is not processed |
| **Data owner** | Accountable for purpose and usage scope within delegated authority; approve or escalate appropriately |
| **Data steward** | Maintain purpose records, field/flow mappings, coordinate surplus-data reviews and audits |
| **Security / Privacy / Legal** | Assess risks and applicable obligations; guide measures, bases, limits, or exceptions per expertise |
| **Engineering / Data team** | Propose low-data technical options, enforce permissions/DTOs/TTLs/deletion, and provide test evidence |
| **Data consumer / partner** | Demonstrate data need, adhere to approved scope, and obey onward-sharing rules |

In small setups, one person may wear multiple hats; still, **proposer, approver, and implementer** must be distinguished, especially for sensitive processing or major purpose shifts.

### 11.1. Criteria for accepting a decision

A business necessity request should be closed only when:

- A **specific purpose and output** exist with a clear owner.
- **Every field and operation** maps to a business need.
- **Lower-data alternatives** have been examined and documented.
- **Recipient/record/time scopes**, data labels, and controls are defined.
- **Processing conditions and approvals** from authorized parties are verified.
- **Enforcement evidence**, review deadlines, and re-evaluation triggers exist.

If evidence is missing, mark "pending clarification / pending approval" and **do not infer that processing is permitted**.

## 12. Measuring business necessity effectiveness

A filled-out form does not prove data has been minimized. Observe metrics and practical tests:

| Metric | How to track | Limitation when interpreting |
| --- | --- | --- |
| **% of fields with purpose mapping** | Fields with valid purpose & owner / total in-scope fields | Must verify purposes are specific and realistic |
| **Unused fields** | Fields collected/stored lacking confirmed consumers | Low query frequency does not prove no retention duty exists |
| **Sensitive fields in APIs/BI** | Compare schemas before and after changes | Requires context, not just column counts |
| **Purposeless copies** | Copies missing recipient, rationale, or retention | Must verify before deleting required recovery data |
| **% of flows with enforced retention** | Flows with schedules and TTL/deletion evidence / total managed flows | Policy name alone does not prove enforcement |
| **Unreviewed purpose changes** | Count proposals adding fields, partners, or use cases without decision | Prioritize by impact and sensitivity |
| **Purpose/field scope test results** | API tests rejecting wrong rights, omitting out-of-contract fields | Must also test batch, export, and admin paths |

For instance, cutting fields sent to BI from 20 to 5 **does not automatically reduce risk by 75%**. Risk reduction depends on remaining fields, permissions, volume, re-identification potential, and copy locations. The most meaningful indicator pairs with evidence that **business outcomes still succeed** while surplus data is genuinely removed from processing points.

## 13. Commonly misjudged scenarios

| Flawed argument | Why insufficient | Proper assessment direction |
| --- | --- | --- |
| "Used for business, so collect it" | Goal is overbroad and fails to state per-field need | Separate concrete purposes, evaluate lower-data options |
| "User consented, so collect anything" | Consent does not erase other boundaries; consent scope may be narrow | Check processing conditions and minimization independently |
| "Need to debug, so log full requests" | Debugging can usually use events, request IDs, error codes | Design minimal logs; omit tokens or raw sensitive data |
| "Encrypted, so keep copies" | Encryption creates neither usage need nor retention period | Require separate purpose, owner, and retention per copy |
| "Data already exists, so reuse it" | New purpose may exceed approved scope | Review purpose, conditions, and permissions before reuse |
| "Hashing email makes it anonymous" | Hashes can be guessed/matched and linked | Assess re-identification; handle derived data appropriately |
| "Just counting records, so BI needs raw table" | Counting can happen at source | Aggregate before sharing; evaluate small groups |
| "Campaign ended, delete everything immediately" | Record-keeping obligations or dispute needs may exist | Define approved schedules and exceptions; stop unpermitted processing |
| "Staging needs all of production to test" | Most features work with fake data and edge test cases | Synthetic data; time-bound, protected exceptions |

## 14. Case study: demonstrating business necessity

**Context:** An e-commerce app is adding a "Delivery Performance" screen. Analytics proposes syncing the entire orders table nightly to a third-party BI service. The table has order ID, recipient full name and phone number, full address, order value, payment method, order timestamp, delivery timestamp, and status. The dashboard will show **successful delivery count, average delivery time, and return rate by province/month**. Engineering wants to keep the BI copy indefinitely to avoid recomputing, and also copy it to staging for testing.

Answer the following:

1. Rewrite the processing purpose as one specific sentence and define required outputs.
2. Classify which fields can be **omitted** from BI and which can be replaced by derived data.
3. Propose a lower-data architecture, specifying permissions and suitable retention.
4. List open questions needed before confirming sharing with the BI provider.
5. State how to verify the dashboard still meets functional requirements while sensitive data stays absent from BI, staging, and logs.

### 14.1. Reference solution guide

**Specific purpose:** "Generate monthly provincial reports on completed orders, return rates, and average delivery durations to monitor delivery operational efficiency." This purpose does not require report viewers to know who received each order.

**Fields that can be omitted:** full name, phone number, full address, and payment info are unneeded for the described aggregated output. Order ID and order value can also be omitted if not serving those metrics. At the source, use province, order/delivery timestamps, status, and required calculations, then **transfer only aggregated results**.

**Lower-data option:** compute metrics by province/month at the source or in a controlled processing tier; BI receives columns like month, province, completed order count, returned/total order counts as appropriate, and total or average delivery duration. Evaluate small-group thresholds and inference risks. Configure dashboard viewer roles, export limits, and retention aligned with actual analytical needs rather than defaulting to infinite retention.

**Recipient questions:** where does the BI service store data, which fields does it receive, does it keep caches/extracts/logs, who has access, is onward sharing allowed, what deletion mechanism runs when cooperation ends, and are processing/sharing conditions approved?

**Verification:** check pipeline schemas/contracts and sanitized sample outputs; test dashboard metric accuracy; review BI permissions; verify staging uses synthetic data and logs omit sensitive payloads; check cleanup schedules for copies, exports, and deletion mechanisms.

### 14.2. Pre-approval checklist for a processing purpose

- [ ] Purpose is written **specifically**, with verifiable outputs and an accountable owner.
- [ ] Every field, record, and operation is mapped to a business need.
- [ ] Ways to **avoid collecting**, reduce precision, aggregate, or compute at source were evaluated.
- [ ] Decisions exist on **classification labels, permission scopes, and recipients**.
- [ ] Processing conditions/bases and approvals under policy and obligations are verified.
- [ ] Onward-sharing rules and export limits suit the recipient.
- [ ] Retention covers raw data, derived data, caches, logs, backups, and related test environments.
- [ ] Triggers exist to halt use and delete/de-identify when purpose and retention obligations expire.
- [ ] Unnecessary data is verified absent from APIs, BI, logs, tests, and export files.
- [ ] Evidence, approver, verification date, and re-evaluation trigger events exist.

**Takeaway:** business necessity is an **evidence-based test** linking business purpose to actual processing scope. Organizations must explain why each data category is required, why less intrusive alternatives do not suffice, who receives it, and until when it is kept. Results carry value only when translated into collection limits, authorization, masking, retention, deletion, and copy controls across the entire lifecycle.
