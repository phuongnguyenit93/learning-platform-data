# Legitimate purpose: Defining a legitimate data processing purpose

## Learning objectives

After studying this lesson, learners will be able to:

1. Explain **legitimate purpose** in data governance and protection; distinguish it from **lawful basis** and the term **legitimate interests** in certain legal frameworks.
2. Write a purpose statement that is **specific, clear, verifiable, and tied to actual activities**, replacing vague descriptions like "improve the product."
3. Evaluate a proposed purpose based on business need, transparency, policy and regulatory alignment, impact on affected individuals, lower-data alternatives, and enforceability.
4. Link each purpose to **necessary data**, classification, labeling, access permissions, masking, sharing scope, retention, deletion, and party responsibilities.
5. Recognize when a secondary-use activity or purpose change must be re-assessed, approved, and re-tested before deployment.

> **Core principle:** A purpose that appears commercially useful is not enough to permit collecting and using any and all data. An organization must define **what the actual purpose is, why it is appropriate, what conditions permit processing, how much data is needed, and what technical limits must be enforced**.

## 1. What is a legitimate purpose in data protection?

In the context of classification and minimization, **legitimate purpose** refers to a **processing purpose with a justifiable, accountable rationale**: a clearly defined purpose aligned with permitted activities, evaluated under applicable policies/regulations, and sufficiently bounded so the organization can be held accountable for how data is used.

A system may have an entirely reasonable purpose such as **delivering physical orders** or **detecting unauthorized access**. Yet that reasonableness does not mean the system may collect every data field, share with any partner, or retain data indefinitely. Purpose must be evaluated alongside **processing conditions, necessity, proportionality, and lifecycle controls**.

Example with **delivery address** data:

- **Deliver order to destination**: clear purpose; requires determining an address accurate enough for delivery and the right recipient.
- **Regional delivery performance statistics**: can be a distinct purpose; typically requires only region and totals, not plaintext addresses in the output.
- **Tracking residential behavior to sell data to unspecified partners**: description fails to state recipients and usage clearly, posing significant risk; it cannot be treated as approved merely because data already exists in the system.

Evaluating legitimate purpose is not checking "valid" by intuition. It must yield an **evidenced decision**, an owner, and concrete processing conditions. Compliance with legal requirements must be examined by jurisdiction, sector, data type, and context; this lesson provides a design/governance methodology and does not substitute for specific legal assessment.

### 1.1. "Purpose" must describe outcomes, not merely technology

| Vague statement | Why insufficient | Clearer purpose example |
|---|---|---|
| "Use AI to improve experience" | Does not state problem, data, output, impact, or recipients | "Recommend help-center question groups from de-identified questions to reduce time spent finding answers" |
| "Analyze customer data" | Could encompass dozens of vastly different uses | "Aggregate completed order counts by week and product category for operational reporting" |
| "Business optimization" | Lacks verifiable criteria or field boundaries | "Measure failed delivery rates by district to adjust delivery routes" |
| "Security" | Broad purpose; easily causes logs and retention to expand indefinitely | "Detect anomalous logins using session signals, IP, and authentication events within an approved window" |
| "Share with partners" | Sharing is an action, not a statement of what for | "Send necessary order details to the assigned delivery partner to deliver the right parcel" |

A good purpose statement makes it testable: **which fields are genuinely needed**, who needs them, at which point, at what granularity, and when it ends.

## 2. Distinguishing legitimate purpose, lawful basis, and legitimate interests

These three terms are easily conflated, yet the questions they answer differ.

| Concept | Core question | Example |
|---|---|---|
| **Legitimate purpose** | What outcome does processing aim for; is the purpose justifiable, clear, and appropriate? | Deliver goods to the customer's requested address |
| **Lawful basis / processing condition** | On what basis or condition under applicable rules is processing permitted for that purpose? | A basis related to transaction fulfillment or an applicable legal condition |
| **Legitimate interests** | Under certain frameworks, is this a specific basis relying on legitimate interests and associated balancing assessments? | An organization evaluates processing for a specified interest under applicable rules |
| **Data necessity** | To achieve that purpose, which fields and granularity are genuinely needed? | Delivery location for home delivery; date of birth not needed by default |
| **Authorization / access** | Are the specific user, system, and operation allowed to access the data? | Only the delivery service and assigned staff may view the required address portion |

In some legal systems—such as the European Union's GDPR framework—**legitimate interests** is the name of a specific processing basis with distinct assessment conditions. **Do not translate or equate every "legitimate purpose" as "legitimate interests,"** nor assume a self-declared legitimate purpose automatically establishes a processing basis.

Conditions concerning notices, consent, data subject rights, sensitive data, children, secondary processing, data transfers, or record-keeping obligations vary by applicable framework. In system design, record **purpose** and **processing basis/conditions** as two separate attributes with designated approvers.

### 2.1. Two common false conclusions

**Mistake 1 — "We have consent, so any purpose is legitimate."** Consent, where it is an appropriate condition, must be examined within the specific scope it covers. It does not by itself make unbounded collection or shifting data to another purpose necessary.

**Mistake 2 — "Serving business interests means legitimate."** Having a business benefit is one factor, not the final determinant. You must consider affected individuals, reasonable expectations, sensitivity, processing methods, boundaries, and applicable authorization conditions.

## 3. Attributes of an assessable purpose

A purpose should be designed so business, information security, and engineering teams interpret it identically.

### 3.1. Specific with measurable outcomes

"Resolve support requests related to an assigned order" is clearer than "customer support." You can verify whether a support request relates to the order, the handler, and the data being accessed.

### 3.2. Defined business rationale or obligation

The purpose must serve a clear organizational activity or identified valid requirement. Proposers must state **why** the objective is needed and what would happen without processing the data.

### 3.3. Transparent and aligned with collection context

Examine when the data was provided, for which feature, how affected individuals were informed, and whether a new purpose would cause significant surprise. Information collected for delivery does not inherently suit profiling or marketing.

### 3.4. Proportionate data scope and granularity

A clear purpose can still lead to excessive processing. A daily order count report may need dates and counts, but typically does not need emails, plaintext addresses, or support notes for every customer in the output.

### 3.5. Bounded by time, recipients, and operations

Document **until when** results are used, who uses them, for which operations, with whom data is shared, and whether source data must be kept after outputs are produced.

### 3.6. Verified processing conditions and risks

The purpose must be checked against policies, contracts, and applicable rules; evaluate impact on security, privacy, fairness, re-identification risk, or consequential decisions. If conditions are unclear, mark **NEEDS_REVIEW** rather than defaulting to APPROVED.

### 3.7. Assigned owner and decision history

The organization must define who proposes, who assesses, who holds approval authority, and when reviews occur. A purpose existing only in slides without links to systems and technical policies is difficult to govern as things change.

## 4. Writing a purpose statement from a template

You can use this structure:

> **[Who/processing actor]** uses **[minimum data types]** from **[source]** to **[operation]**, in order to **[specific outcome]** for **[subject/function]**, under **[conditions and duration]**, and shares only with **[necessary recipients]**.

Example:

> The order management service uses the drop-off location and contact channel provided by the buyer when selecting home delivery to create a delivery request for the right order and make contact if needed during delivery; the service transfers only necessary fields to the designated shipping partner under approved contracts and policies.

This statement is a **purpose description**; it does not by itself prove all legal conditions are satisfied. The remainder of the record must document required checks and controls.

### 4.1. Minimal purpose record

| Attribute | Question | Illustrative example |
|---|---|---|
| purpose_id | Stable ID for policies and systems to reference? | PHYSICAL_DELIVERY |
| purpose_statement | What concrete output must be achieved? | Deliver order to chosen drop-off point |
| business_owner | Who is accountable on the business side? | Fulfillment Product Owner |
| data_owner | Who approves data scope? | Order Data Owner |
| source | Where does the data originate? | Checkout for physical orders |
| necessary_fields | Which fields are required/conditional? | Order ID, drop-off location, contact channel when needed |
| processing_operations | Which operations are used? | Create delivery request, update status |
| recipients | Which recipients are approved? | Fulfillment Service, designated partner |
| sensitivity | Assessed protection level? | CONFIDENTIAL for address/contact point |
| permitted_conditions | Which conditions permit processing? | Valid order selecting home delivery |
| lawful_basis_reference | Reference to assessment of legal conditions under applicable rules? | Approved compliance record ID |
| retention_policy_id | Under which rule is data kept? | RET_DELIVERY_V1 |
| review_state | Assessed and approved yet? | DRAFT / NEEDS_REVIEW / APPROVED |
| policy_version | History and effective period? | v1.0, reviewed_at |

These values are **illustrative**; no single field list or retention code applies universally across all organizations.

## 5. Process for evaluating a new purpose

~~~mermaid
flowchart TD
    A["Propose purpose and desired outcome"] --> B["Identify source, data, tasks, and recipients"]
    B --> C["Compare against approved purposes"]
    C --> D{"Within current scope?"}
    D -- "Yes" --> E["Review change impact, necessity, and permissions"]
    D -- "No or unclear" --> F["Assess rationale, processing conditions, transparency, and risk"]
    F --> G{"Sufficient basis to proceed?"}
    G -- "No" --> X["Reject or redesign purpose/approach"]
    G -- "Yes" --> E
    E --> H["Determine minimum data and classification/labels"]
    H --> I["Design permissions, masking, sharing, retention, and deletion"]
    I --> J{"Approved by owner and authorized parties?"}
    J -- "No" --> X
    J -- "Yes" --> K["Record in purpose registry and policy version"]
    K --> L["Implement controls, testing, and monitoring"]
    L --> M{"Purpose, data, or recipients changed?"}
    M -- "Yes" --> A
    M -- "No" --> L
~~~

### Step 1 — State the problem and substantive purpose

Require proposers to describe the product/feature, beneficiaries, outputs, and success criteria. Avoid vague purpose names that can disguise an entirely different activity, such as using "operational analytics" to enable individual scoring.

**Check question:** If you strip away technology or project names, can a reader understand what outcome the data will be used to produce?

### Step 2 — List data categories, sources, and operations

Include both user-entered data and generated data: behavioral history, logs, location, transaction data, inferred data, linked profiles, and embeddings. Receiving systems may include APIs, databases, ETL, BI, SaaS, partners, AI systems, and test environments.

**Check question:** Are there undocumented paths copying data beyond the original feature boundary?

### Step 3 — Verify processing conditions

Determine whether the purpose is covered by existing notices, records, contracts, and conditions. If reusing data from an old purpose, evaluate **compatibility or an appropriate basis for the new purpose** under applicable requirements.

Distinguish clearly: **internal approval** is a governance step; it cannot substitute for real legal obligations or conditions. When needed, escalate the review to privacy/compliance specialists or designated roles.

### Step 4 — Analyze necessity and lower-data alternatives

For each field:

1. Which exact part of the outcome does it serve directly?
2. If omitted, does the purpose genuinely fail?
3. Can derived, aggregated, or masked values be used?
4. Can it be collected later, only when a condition occurs?
5. Is per-individual data required, or are group statistics enough?
6. Must the raw record be kept after producing the output?
7. When sharing with a recipient, does that party need plaintext and the full record set?

This is where **legitimate purpose** connects to **data minimization**: an appropriate purpose does not remove the duty to limit data.

### Step 5 — Assess classification, labels, and impact

Examine what category the collected info falls into, its sensitivity level, whether combining data creates new inferences, who is affected, and whether the intended model affects privacy or consequential decisions.

Create/adjust **data_category**, **sensitivity**, **purpose_id**, **recipient**, **retention_policy_id**, and **review_state** labels after an appropriate decision is made. Labels do not enforce policy by themselves.

### Step 6 — Design enforcement constraints

Place rules on the server and at data-handling points: field allowlists, task-scoped outputs, purpose-based permissions, masking, export controls, partner sharing controls, log redaction, retention jobs, and copy deletion.

### Step 7 — Approve, test, and review

Store evidence, owner, timestamp, effective window, and limiting conditions. Test attempts to pass unapproved purposes, access outside assigned roles, fetch non-allowlisted fields, or use data after the purpose ends.

## 6. Practical example: one e-commerce platform, multiple purposes

Assume an e-commerce app has **order_id**, products, quantities, email, shipping address, payment reference, purchase timestamp, and support notes. Each purpose needs a different dataset.

| Proposed purpose | Output | Potentially needed data | Items to verify |
|---|---|---|---|
| **ORDER_FULFILLMENT** | Fulfill physical order | Order ID, items, destination, contact if needed | Address sufficient to deliver; only handler receives |
| **PAYMENT_CONFIRMATION** | Confirm transaction processed | Order ID, appropriate payment reference/status | Do not collect/log unnecessary sensitive payment data |
| **ORDER_SUPPORT** | Resolve inquiry for assigned order | Order ID, status, select issue-related fields | Authenticate requester and restrict visible record scope |
| **DELIVERY_OPERATIONS_REPORT** | Weekly/regional failed delivery stats | Region, week, status, aggregated counts | Re-identification risk, report permissions, retention |
| **ACCOUNT_SECURITY** | Detect anomalous sessions | Auth metadata, timestamps, necessary event signals | Limit IP/device/logs and set appropriate retention |
| **PROMOTIONAL_CAMPAIGN** | Send offers to eligible selected audience | Contact channel and necessary segment criteria, if permitted | Separate purpose and processing conditions, audience scope, opt-out options |
| **AI_MODEL_TRAINING** | Train model for defined task | Depends on problem; prefer less sensitive, minimal data | Whether training use of source data is permitted, recipients, inference risk |
| **TEST_AUTOMATION** | Test workflows and edge cases | Synthetic data matching contracts and test cases | Avoid copying full production data out of convenience |

This table does not assert that any purpose is automatically "lawful" in a real organization. These are **candidate purposes** to evaluate. Only once sufficient decisions, conditions, controls, and approvals are in place may they be marked APPROVED.

### 6.1. Scenario A: using address to deliver an order

Clear purpose: deliver products to the customer's chosen spot. For home delivery, address may be **CONDITIONAL REQUIRED**; for pickup-point orders, home address may be wholly unnecessary for delivery.

Defining the purpose leads to these controls:

- Collect address only when the user chooses a method requiring an address.
- Send the partner only information serving that exact delivery.
- Restrict viewing and exporting address history for unrelated orders.
- Do not put addresses into logs, ad payloads, or test data by default.
- Apply retention aligned with delivery purpose policy and other defined obligations.

### 6.2. Scenario B: using address for regional reporting

The output is solely order counts per district/week. An authorized pipeline can derive **delivery_zone** from the address inside a privileged environment and emit **aggregated metrics**, avoiding plaintext addresses in the reporting warehouse.

Risks must still be assessed: very small groups, rare regions, or multi-table joins can enable individual inference. Do not default aggregated datasets to PUBLIC.

### 6.3. Scenario C: using email for advertising

An email collected for order confirmations is **not automatically** usable for a new marketing campaign. Clarify campaign purpose, suitable processing conditions, disclosures provided to affected individuals, applicable mechanisms to restrict or opt out when needed, eligible recipients, and list retention duration.

Even when a campaign meets processing conditions, the system should pass only the **minimal customer set and fields** to the messaging service, avoiding full transaction histories or support notes.

### 6.4. Scenario D: using customer support content to train AI

Support text can contain addresses, contact numbers, and sensitive details entered voluntarily by users. Using it to resolve a ticket and using it to train a model are **two potentially very different processing activities**.

Required checks: what the actual training task is, whether synthetic/redacted data works, what the model provider receives, whether data is reused out of scope, retention of prompts/datasets/checkpoints/embeddings, re-identification potential, and deletion mechanisms. While conditions remain unclear, **block the new pipeline from accessing real content**.

## 7. Purpose registry: storing decisions in structured form

A multi-service system should maintain a store or catalog linking **purpose IDs** to **assets**, recipients, tasks, and approved policies.

**Hypothetical** YAML example for a purpose that passed internal review:

~~~yaml
purpose_id: PHYSICAL_DELIVERY
purpose_name: "Physical delivery to chosen drop-off location"
statement: "Create delivery requests and update status for confirmed orders"
purpose_owner: order_fulfillment_owner
decision:
  state: APPROVED
  version: "1.0"
  approval_reference: PURPOSE-REVIEW-EXAMPLE-001
processing_condition_reference: BASIS-ASSESSMENT-EXAMPLE-001
source_assets:
  - sales.orders
field_rules:
  - field: order_reference
    necessity: REQUIRED
    permitted_operations: [READ_FOR_DELIVERY]
  - field: shipping_address
    necessity: CONDITIONAL
    required_when: "fulfillment_method == HOME_DELIVERY"
    permitted_operations: [READ_FOR_ASSIGNED_DELIVERY]
  - field: customer_contact
    necessity: CONDITIONAL
    required_when: "delivery_workflow_requires_contact"
    permitted_operations: [CONTACT_FOR_ASSIGNED_DELIVERY]
excluded_fields:
  - full_date_of_birth
  - authentication_secret
  - full_purchase_history
permitted_recipients:
  - fulfillment_service
  - approved_delivery_partner_for_assigned_order
sensitivity: CONFIDENTIAL
retention_policy_id: RET_DELIVERY_V1
sharing_policy_id: SHARE_DELIVERY_V1
review_trigger:
  - NEW_RECIPIENT
  - NEW_FIELD
  - PURPOSE_CHANGE
  - RETENTION_CHANGE
~~~

These IDs, roles, durations, and states are **design examples**, not real approval decisions. Never put real addresses, emails, passwords, or tokens into labels or metadata key names. The **processing_condition_reference** points to an independent assessment record; it does not imply all purposes share the same basis.

### 7.1. What is a Purpose ID used for?

A stable ID enables:

- Tracing why each field is collected and used.
- Mapping APIs, jobs, events, and recipients to approved decisions.
- Determining whether querying data from a source is permitted.
- Selecting projections containing only required fields.
- Attaching retention and purpose-based deletion.
- Checking impact when a purpose changes or is revoked.

With only a **sensitivity=CONFIDENTIAL** label, a system knows how strongly to protect data but not **whether it may be used for marketing or AI training**. Purpose ID and decision state resolve that question.

## 8. Enforcing purpose at access points

You cannot rely solely on a caller setting **purpose=PHYSICAL_DELIVERY** in a request. Workload identity and permissions, business events, assigned order records, and approved decisions must be verified server-side.

Pseudocode example:

~~~text
function authorizeDataUse(actor, asset, purposeId, operation, context):
    purpose = purposeRegistry.get(purposeId)

    if purpose is missing or purpose.decision.state != APPROVED:
        return DENY_AND_REQUEST_REVIEW

    if not isEffective(purpose.decision.version, context.time):
        return DENY

    if not verifyTrustedWorkflow(actor, purposeId, context):
        return DENY

    if not actor.canPerform(operation, asset, context):
        return DENY

    if not purposeAllows(purpose, asset, operation, context):
        return DENY

    fields = allowedFieldProjection(purpose, asset, context)
    return ALLOW_WITH_PROJECTION_AND_AUDIT(fields)
~~~

This pseudocode illustrates required mechanisms, not a complete security library. Real systems must also implement authentication, record-level authorization, claim anti-spoofing, policy integrity protection, and enforcement points across databases, object storage, ETL, BI, and export paths.

### 8.1. Purpose-scoped API control example

~~~text
Endpoint: GET /orders/{orderId}/delivery-view
Purpose: PHYSICAL_DELIVERY
Allowed client: approved fulfillment workload
Conditions:
  - workload authenticated
  - order assigned to requested partner
  - order still in relevant delivery state
  - approved purpose policy active

Allowed fields:
  - order_reference
  - delivery_destination_for_assigned_order
  - necessary_contact_channel

Excluded fields:
  - customer_date_of_birth
  - all_historical_orders
  - payment_secret
  - support_conversation_history
~~~

Both **operation authorization** and **output field filtering** are required. Even if a service is allowed to read an order, it is not entitled to receive the entire customer profile or pass the full object to another vendor.

### 8.2. Do not overlook paths outside main APIs

Points that typically require equivalent controls include:

- Direct database or data warehouse queries.
- Batch ETL, scheduled jobs, and analytics notebooks.
- Event buses, queues, dead-letter queues, file exports, webhooks.
- Logging, monitoring, and crash reporting platforms.
- Snapshots/backups and restore workflows.
- Staging, development environments, and test datasets.
- AI training or evaluation pipelines and third-party services.

A purpose registry is useful only when systems **use its decisions for enforcement**, rather than storing decorative metadata.

## 9. Legitimate purpose and data minimization

A clear purpose is a vital input to checking **necessary data**. Yet recognizing a purpose does not confer a right to collect any data that "might be useful."

| Situation | Purpose | Illustrative sufficient data | Data to review or avoid |
|---|---|---|---|
| Send transaction confirmation | Notify order placed | Order ID, status, one suitable contact channel | Both email and phone when one suffices; date of birth |
| Confirm age threshold met | Verify eligibility | Pass/fail result and minimal evidence if needed | Storing full date of birth without basis |
| Monthly order count report | Business aggregation | Month, category, order count | Email, address, support notes |
| Detect unauthorized access | Account/system protection | Authentication events and necessary risk signals | Full request bodies or passwords |
| Test order processing rules | Logic testing | Synthetic data covering edge cases | Full production snapshots |
| Deliver parcel | Shipping | Location and contact channel needed for that parcel | Customer's transaction history |

Necessity assessments should be done **per field, purpose, operation, and recipient**. For instance, an address may be needed for delivery but not for aggregated reporting. When building a new dataset from multiple sources, also evaluate re-identification risk and output classification.

### 9.1. Classification, labeling, and purpose must work together

An asset may carry illustrative metadata:

| Attribute | Value | Meaning |
|---|---|---|
| asset_id | sales.orders.shipping_address | Data identifier |
| data_category | PERSONAL_LOCATION | Data category |
| sensitivity | CONFIDENTIAL | Assessed protection level |
| collection_purpose | PHYSICAL_DELIVERY | Why the data was collected |
| allowed_purposes | List of approved purposes | Permitted uses |
| necessity_by_purpose | REQUIRED/CONDITIONAL/... | Whether field is needed for each purpose |
| recipient_scope | Approved recipients | Who may receive the relevant data |
| retention_policy_id | Policy duration ID | Until when and under what rules it is kept |
| review_state | APPROVED/NEEDS_REVIEW/... | Whether the decision remains valid |

A field may be classified **INTERNAL** yet be **NOT_NECESSARY** for a purpose. In that case, do not transmit it just because its sensitivity is low. Conversely, a **RESTRICTED** field genuinely needed for a task must still be protected and access-restricted as required.

## 10. Changing or expanding an existing purpose

A purpose change can occur **without changing the data schema**. For example, customer emails previously used only for order confirmations are later used to build advertising profiles. The column is still email, but the processing meaning and impact have changed.

Changes that should trigger review:

1. **New outputs:** moving from aggregated stats to individual ranking.
2. **New recipients:** adding partners or SaaS data processors.
3. **New sources:** combining purchase history with location or social media data.
4. **New data types:** adding date of birth, photos, precise location, free-text notes.
5. **New granularity:** moving from broad region to exact street address.
6. **New environments:** moving production data to test, AI vendors, or warehouses.
7. **New durations:** keeping raw records longer to serve a secondary purpose.
8. **New operations:** moving from read-for-support to profiling, prediction, or automated decision-making.

### 10.1. Change handling workflow

~~~mermaid
flowchart LR
    A["Current purpose"] --> B["Propose change"]
    B --> C["Review permitted conditions and impact"]
    C --> D["Assess necessity / classification / sharing"]
    D --> E{"Approved?"}
    E -- "No" --> F["Do not open new flow"]
    E -- "Yes" --> G["Update policy and data contract"]
    G --> H["Test permissions, masking, retention, and deletion"]
    H --> I["Deploy, monitor, review"]
~~~

If data has already been routed to a new purpose without review, the organization must scope the executed flow, recipients, copies, and timeframe; apply appropriate incident/deviation handling procedures, halt unapproved paths as needed, and handle surplus data per authorized decision. Never simply edit labels to retroactively legitimize past processing.

## 11. Legitimate purpose, retention, and deletion

Setting a purpose helps identify the **point where necessity ends**. However, different activities may require distinct durations and carry retention obligations separate from daily operations.

Examples:

- **Temporary verification codes:** needed during verification; once expired, raw codes should not be kept merely for debugging convenience.
- **Order delivery details:** may be needed during delivery; afterward the delivery purpose ends, yet records may still need restricted retention for disputes or other identified obligations.
- **Marketing campaign lists:** when a purpose ceases or processing conditions no longer apply, continued sending or retention must be reviewed.
- **Aggregated reports:** may carry a different retention policy than detailed source data, depending on risk and business need.

Do not hardcode a single fixed day count across all fields in this lesson. **Retention policies** must be issued by record type, purpose, applicable requirements, and approval history.

### 11.1. Purpose-based lifecycle model

| State | Meaning | Action |
|---|---|---|
| **ACTIVE** | Actively serving an approved purpose | Process within necessary scope |
| **REVIEW_REQUIRED** | Purpose/conditions/policy changed or unclear | Re-evaluate; do not expand usage without permission |
| **PURPOSE_COMPLETED** | Outcome achieved and routine processing no longer needed | Stop usage under that purpose |
| **RESTRICTED_RETENTION** | Separate basis exists for restricted ongoing retention | Restrict permissions and operations |
| **DELETE_OR_DEIDENTIFY** | No remaining basis to keep corresponding data | Execute deletion or appropriate transformation and verify |
| **HOLD_EXCEPTION** | Approved specific hold requirement exists | Record reason, scope, owner, and review date |

**A newly introduced purpose B does not automatically extend the retention of all data belonging to purpose A.** If purpose B only needs aggregated metrics, consider producing minimal outputs rather than keeping the source table indefinitely.

### 11.2. Copies, backups, and recovery

Deleting from the primary database does not mean copies have disappeared. Assess caches, queues, events, data warehouses, exports, logs, backups, test environments, and external recipients. For backups, deletion and post-restore handling depend on policy, technical capability, and applicable obligations; mechanisms are needed to prevent data whose basis expired from re-entering out-of-scope use.

## 12. Data commonly misused out of purpose

### 12.1. Logs and telemetry

**Incident diagnosis purposes** do not inherently require logging full request bodies, cookies, tokens, message contents, or addresses. Specify which fields suffice for error tracing: error codes, timestamps, routes, trace IDs, processing states, and necessary technical signals.

If logs will be used for **individual behavioral analytics** or a new scoring model, that may constitute a new purpose requiring separate assessment. Do not extend log retention for a new proposal before a decision is made.

### 12.2. Test data

**Software testing** is a purposeful activity, yet it does not require production copies containing real customers by default. For testing pricing or shipping rules, synthetic data matching schemas and edge cases can suffice. If real data is truly required, document why, who may view it, which environment, and when it is deleted.

### 12.3. Backups and recovery

Backups serve operational recovery. Mining a backup snapshot for marketing or AI training is a distinct use requiring review; you cannot cite "the backup already exists" to treat it as valid.

### 12.4. Derived data, AI, and analytics

An aggregated table or embedding may retain linkability, inference risk, or re-identification capability. Specify the transformation's purpose, necessary data, receiving systems, duration, and potential information leakage from outputs. **Having names removed or vectors generated does not mean data is automatically anonymous.**

### 12.5. Partner sharing

A partner authorized to deliver one order is not automatically entitled to receive full purchase history. Establish **purpose-scoped data contracts**, field allowlists, and limits on assigned accounts/orders; verify return flows, retries, logs, and retention at the recipient.

## 13. Testing and monitoring approved purposes

### 13.1. Access-point test scenarios

~~~text
GIVEN purpose = PHYSICAL_DELIVERY
AND   actor = approved_fulfillment_workload
AND   order is assigned to actor
WHEN  actor requests delivery information
THEN  return only fields permitted for that order and purpose
AND   audit the access

GIVEN purpose = PROMOTIONAL_CAMPAIGN
AND   decision_state = NEEDS_REVIEW
WHEN  a marketing job requests customer_email
THEN  deny access for the proposed purpose
AND   require review before enabling the job

GIVEN purpose = OPERATIONS_REPORTING
AND   approved_output = daily_aggregate
WHEN  analytics executes the report
THEN  output does not contain raw email or shipping address
AND   derived dataset is classified and retained according to its policy

GIVEN a purpose has ended
WHEN  a background job attempts to reuse related data
THEN  enforce current policy and deny any operation lacking authorization
~~~

### 13.2. What to verify in real systems

- APIs do not accept client-asserted purposes to bypass authorization.
- Direct database, BI, export, and batch read paths carry permissions matching the purpose.
- Events do not include fields outside the permitted list.
- Logs, traces, and APMs do not automatically capture data unneeded for diagnosis.
- External recipients receive the exact fields, exact orders, and exact contracts.
- Secondary data maintains lineage, labels, and separate retention.
- When a purpose is revoked, associated jobs, tokens, roles, and copies are handled per policy.

### 13.3. Tracking metrics

| Metric | Governance question |
|---|---|
| % of assets/fields with an approved purpose | Is any data retained without a clear reason why? |
| % of purposes with an owner and decision reference | Who is accountable for usage? |
| Number of NEEDS_REVIEW proposals running live data flows | Are paths bypassing the review process? |
| Number of payloads containing fields outside purpose allowlist | Is surplus data being transmitted? |
| Number of blocked out-of-purpose requests | How effectively is enforcement operating? |
| % of decisions reviewed upon schema or recipient changes | Does the purpose registry still reflect reality? |
| Retention/deletion success rate by purpose | Does data end its lifecycle as decided? |

A 100% rate of records carrying a **purpose_id** label does not prove sound protection if labels are arbitrary, unapproved, or unenforced by systems.

## 14. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Calling any business interest a legitimate purpose | Legitimizes vague purposes and unassessed impacts | Write concrete outcomes, evidence, and processing conditions |
| Confusing legitimate purpose with legitimate interests | Misuses terminology and skips assessments required by applicable rules | Separate purpose, basis, and assessment records |
| "We already have the data, so we can use it" | Reuse outside original collection scope | Verify new purpose and compatibility |
| "Consent lets us collect anything" | Skips data minimization and purpose scope | Assess necessity per field |
| Marking APPROVED before defining recipients | Sharing flows can exceed purpose | Explicitly record recipient, operation, and limits |
| Purpose exists only in docs | APIs, SQL, exports, and jobs do not enforce policy | Link purpose registry to permissions and data contracts |
| Treating all INTERNAL data as usable | Low sensitivity does not equal necessity | Apply purpose-scoped field projection |
| Using sensitivity labels instead of purpose | Unclear which uses are permitted | Add metadata by purpose and state |
| Changing purpose while keeping old policy | Unexpected increases in data, access, and retention | Trigger review and testing before deployment |
| Forgetting logs, tests, backups, AI | Data used out of scope via side channels | Inventory full lifecycle and copies |
| Attaching retention ID without deleting | Data outlives necessity | Enforce execution and capture evidence |
| Overwriting labels and losing decision history | Cannot audit past activities | Version, record effective dates, audit |

## 15. Practical exercise

A delivery platform collects **order ID, delivery address, email, phone number, product category, delivery status, and support notes** to complete deliveries. Three teams submit proposals:

1. **Operations** wants to build a chart of late delivery rates by district and week.
2. **Marketing** wants to send offers based on address, product history, and customer notes.
3. **Engineering** wants to move all customer data into a development environment to test a delivery-time prediction algorithm.

### Requirements

1. Write a specific purpose statement for each proposal.
2. Distinguish which purpose can be evaluated to proceed and which lacks sufficient justification and needs redesign.
3. List required, conditional, and unnecessary fields; propose lower-data alternatives.
4. State at least four conditions/controls to verify before moving any new flow to production.
5. Describe impacts on classification, labeling, sharing, retention, and deletion.
6. Write two test cases ensuring an unapproved purpose cannot retrieve data.

### Reference solution guide

| Proposal | Specific purpose | Suggested data/controls |
|---|---|---|
| **1. Late delivery report** | Calculate late delivery rates by district/week to adjust delivery route allocation | Only region, week, status/delay, and aggregated order counts needed; derive region inside an allowed boundary, check small groups, and classify derived dataset |
| **2. Personalized offers** | Build offer recipient groups by defined criteria using permitted contact channels | Requires assessing secondary purpose, processing conditions, segmentation criteria, impact; support notes may contain sensitive info and should not be used by default; include only genuinely needed fields if approved |
| **3. Algorithm testing** | Verify the delivery prediction algorithm handles data and edge cases properly | Prefer synthetic datasets matching structure/distribution without copying real data verbatim. If an exception is needed, justify and limit scope, permissions, environment, and retention |

**Minimum controls to verify:** purpose and processing conditions assessed; owner approval; recipient-scoped field allowlist; output labels and classification; access and masking controls; retention/copy limits; logging and bypass testing.

**Two illustrative test cases:**

~~~text
GIVEN marketing_purpose.state = NEEDS_REVIEW
WHEN  marketing_job queries support_notes for targeting
THEN  access is denied

GIVEN analytics_purpose.state = APPROVED
AND   approved_output = weekly_zone_summary
WHEN  analytics_job publishes a dataset
THEN  dataset excludes raw_shipping_address, customer_email and support_notes
~~~

A purpose may deliver clear benefits yet **the proposed collection and usage approach must still be adjusted**. Legitimate purpose evaluation and data minimization must proceed together before deployment.

## 16. Legitimate purpose design checklist

- [ ] Concrete outcome-based purpose statement exists, avoiding blanket descriptions.
- [ ] **Purpose** is separated from **processing basis/conditions** and documented accordingly.
- [ ] Data origin, original collection purpose, and any secondary use are known.
- [ ] Appropriateness, impact, and data-reduction options were assessed where needed.
- [ ] Each field has necessity defined by purpose, condition, and operation.
- [ ] Classification, sensitivity labels, and data category are updated to match context.
- [ ] Recipients, trust boundaries, permissions, masking, and export limits are defined.
- [ ] Retention policy, purpose end point, deletion method, and copy handling exist.
- [ ] Logs, queues, backups, tests, and AI/analytics are included in the inventory.
- [ ] Purpose registry records owner, status, evidence, version, and review date.
- [ ] DRAFT/NEEDS_REVIEW/REJECTED states do not trigger unapproved flows.
- [ ] Actual access points—including APIs, SQL, events, and exports—have been tested.
- [ ] A review mechanism exists when purpose, fields, recipients, environments, or durations change.

**Takeaway:** **Legitimate purpose** is the foundation for explaining **why data is processed**, yet responsible decisions go further: verifying processing conditions, limiting the amount of data used, classifying and labeling appropriately, enforcing permissions and masking, and governing recipients, retention, and deletion wherever copies exist. Every purpose requires a traceable record that is reviewed whenever data usage changes.
