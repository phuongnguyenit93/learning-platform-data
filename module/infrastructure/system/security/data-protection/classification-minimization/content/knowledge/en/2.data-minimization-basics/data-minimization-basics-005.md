# Necessary Data: Identifying Truly Essential Data

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **necessary data** within the **data minimization** principle and distinguish "necessary" from "useful," "collectible," and "already available."
2. Evaluate field usage needs by purpose, operation, subject, business condition, accuracy, scope, and duration.
3. Design a **purpose → minimal data → recipients → retention** matrix with evidence, owners, and review rules.
4. Enforce data limits across API contracts, queries, masking, events, logs, backups, and test data.
5. Build test cases to prevent over-collection, over-retention, or over-sharing as the product evolves.

## 1. What Is Necessary Data?

**Necessary data** is data genuinely required to achieve a **defined processing purpose** in a specific context, at an appropriate level of granularity and scope. In data security governance, necessity is not a fixed property of a column or data type. A conclusion is only meaningful alongside **purpose, operation, timing, processor, alternatives**, and practical constraints.

For example, a **shipping address** may be necessary to deliver a physical order to a customer's home. That same address is unnecessary for a **daily total orders** report. A **full date of birth** may be unnecessary when business logic only needs to know whether a user meets an age threshold, provided a suitable verification method exists and applicable requirements allow it.

**Principle:** collect, use, share, and store only what is genuinely needed for a specific purpose. Data no longer needed for a purpose must be evaluated to cease usage, delete, or restrict storage per defined obligations and policies.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, necessity underpins both classification/labeling and minimization activities. **Classification** indicates protection level, **labeling** describes attributes/policies, while **necessity** helps decide whether data should appear in a workflow, recipient, or lifecycle stage at all.

### 1.1. Distinguishing Easily Confused Concepts

| Statement | Does It Prove Data Is Necessary? | Rationale |
|---|---|---|
| "Data might help future analytics" | No | No specific purpose and defined scope exist yet |
| "The form marks it required" | No | That is a design choice requiring justification |
| "The customer provided it voluntarily" | No | Voluntary submission does not automatically make every use necessary |
| "The column already exists in the database" | No | Availability does not create a new need |
| "The data is already encrypted" | No | Encryption protects existing data; it does not explain why it must be stored |
| "Without a destination, home delivery cannot occur" | Potentially yes | Depends on delivery method, granularity, and alternatives |
| "Records must be kept under a defined obligation" | Potentially yes | Must verify basis, mandatory fields, retention period, and access scope |

"Necessary" does not strictly mean no alternative exists. Assessment must examine feasible **lower-data** alternatives that still satisfy the purpose, reliability, safety, specific obligations, and operability.

### 1.2. Evaluating by Purpose, Not Column Name

The same customer email can be:

- **CONDITIONAL** when the customer opts into email notifications.
- **NOT_NECESSARY** for counting daily orders.
- **Displayed masked** for staff confirming the right record in a support step.
- **Retained with restrictions** in another business record when justified by a separate basis and retention policy.

There is no single list of always-mandatory fields for every service. A rule that "every user must enter email, phone number, and address" often ignores differences between digital products, physical delivery, and contact preferences.

## 2. Dimensions That Must Be Minimized

Minimization goes beyond dropping columns from a table.

| Dimension | Question to Ask | Example |
|---|---|---|
| **Data field** | Is this field needed for the business outcome? | Do not ask for birth date on every order |
| **Granularity** | Is raw info needed or just an attribute? | Use an age-threshold flag if sufficient |
| **Accuracy/precision** | What precision level is needed? | Regional reports do not need exact GPS coordinates |
| **Record count** | Is the full set needed or a subset? | Fetch assigned orders, not all customers |
| **Collection timing** | Ask immediately or when the feature triggers? | Ask for address when home delivery is selected |
| **Frequency** | Capture once or continuously? | Do not collect continuous location if only one drop-off spot is needed |
| **Purpose** | Is data being reused for another purpose? | Do not feed delivery data into ads by default |
| **Recipients** | Which team/service needs which field? | Shipping partners do not need full purchase history |
| **Plaintext visibility** | Who needs to see original content? | Reporting staff view aggregated metrics only |
| **Retention duration** | When does data cease to be needed per purpose? | Delete short-lived tokens on expiration per policy |
| **Copies** | Are logs, events, backups, test sets holding extra data? | Log only needed error codes and trace IDs |

**Masking a field on the UI is not full-lifecycle minimization.** The field may still exist in databases, caches, logs, exports, and backups. Conversely, omitting a field from a form is insufficient if SDKs or middleware silently record it.

## 3. Six-Step Necessity Assessment

### Step 1 — Define a Sufficiently Specific Purpose

Purposes like "to improve product," "for business," or "for future use" are too broad to decide field sets.

Specific purposes look like:

- "Create a shipping request for a physical order to the chosen destination."
- "Grant access rights to a digital product after payment confirmation."
- "Send order status change notifications via a customer-selected channel."
- "Aggregate completed orders by day and product category."
- "Record error events needed for diagnostics and unauthorized access detection."

For each purpose, define **outputs to generate**, **decision owner**, and **business conditions**. Do not bundle marketing, delivery, analytics, and fraud prevention into one generic purpose.

### Step 2 — List All Data Actually Processed

Inventory user-entered fields alongside automatically generated/collected data: cookies, network addresses, device info, events, attachments, request payloads, inferred data, logs, and queries from other systems.

For each field, record **source**, **data type**, **sensitivity classification**, **storage location**, **receiving systems**, and **usage**. Do not infer necessity solely from a field name.

### Step 3 — Ask Counterfactual Questions

For each data field, answer:

1. Without this field, **which business step fails**? Is there evidence or merely habit?
2. Can a **reference code**, verification result, aggregated set, rounded value, or masked value replace the original?
3. Can this field be collected **when the need arises** instead of at account creation?
4. Can existing data with proper permissions and purpose be used instead of re-asking?
5. Must it be kept after the operation finishes, or is only the final outcome needed?
6. Is there any **specific** legal, contractual, anti-fraud, or safety obligation requiring different collection/retention?
7. If data is transferred to another recipient, does that recipient need **each field** to complete their task?

A claim that "the partner system prefers receiving the full profile" is insufficient evidence. Analyze inputs genuinely required by function and contract.

### Step 4 — Assign Status per Field and Purpose

| Illustrative Decision | Definition | Action |
|---|---|---|
| **REQUIRED** | Needed for the defined purpose under current conditions | Mandatory in the relevant flow |
| **CONDITIONAL** | Needed only under a defined business condition | Collect when the condition arises |
| **OPTIONAL_FOR_SEPARATE_PURPOSE** | Serves a clearly described separate feature/purpose | Separate the flow, restrict out-of-purpose use |
| **NOT_NECESSARY** | Insufficient rationale or a lower-data alternative fits | Do not collect, transfer, or store for this purpose |
| **NEEDS_REVIEW** | Missing evidence / conflict exists | Escalate to owner for evaluation; do not assume permission to collect |

Status must include a **purpose ID**. Assigning a global **REQUIRED** label to a field system-wide leads to errors: data needed for shipping may be unneeded for analytics.

### Step 5 — Establish Enforcement Boundaries

A decision should document:

- Start conditions and collection timing.
- Minimum granularity and permitted substitutions.
- Who sees plaintext, who sees masked values only.
- Authorized systems and third parties; which fields may be exported.
- Storage purpose, retention policy ID, expiration trigger, and deletion workflow.
- Retention exceptions due to separate bases, approver, and review deadline.
- Decision version, owner, rationale, and evidence.

### Step 6 — Review When Context Changes

Re-evaluate when introducing **new features, new APIs, new partners, new AI/analytics pipelines, schema changes, verification flow changes, retention updates, or traffic shifts**. Data needed at ingestion time is not automatically needed at every subsequent point.

## 4. End-to-End Example: Necessary Data in an E-Commerce System

Consider three purposes: **physical order delivery**, **digital product entitlement**, and **daily order count reporting**.

| Field | Physical Delivery | Digital Product | Summary Reporting |
|---|---|---|---|
| order_id | REQUIRED to reconcile order | REQUIRED to reconcile transaction | Individual order IDs unnecessary in final output |
| item_id, quantity | REQUIRED to prepare items | Needed for entitlement/plan granted | Only product category and aggregated counts needed |
| shipping_address | CONDITIONAL: needed for home delivery; unnecessary for pickup if workflow does not use home address | Unnecessary for digital provisioning, unless a separate justified purpose exists | NOT_NECESSARY |
| contact_channel | CONDITIONAL by delivery and contact method | CONDITIONAL for sending access/notifications | NOT_NECESSARY |
| full_date_of_birth | Not needed by default | Not needed by default; assess separately if age check needed | NOT_NECESSARY |
| payment_reference/status | Corresponding portion needed to confirm transaction | Corresponding portion needed to confirm transaction | Period totals may suffice |
| precise_device_location | Usually unnecessary to dispatch delivery to entered address | NOT_NECESSARY | NOT_NECESSARY |
| completed_date | Useful if tracking completion | Useful for reconciliation | Date/time bucket needed, not full record details |

**Note:** this table is an illustrative technical proposal. Invoicing, payments, fraud prevention, verification, and recordkeeping obligations may introduce separate purposes. Never automatically assume those fields are always redundant or always mandatory.

### 4.1. Contextual Collection

A non-minimal design asks customers to enter **date of birth, gender, phone number, email, home address** at account creation "just in case."

A better design:

1. Request only information genuinely needed for the chosen account creation and maintenance mechanism.
2. When a customer buys a physical product, prompt for details required by the actual delivery method.
3. If multiple suitable notification channels exist, prefer letting the user choose **one channel meeting the purpose**, rather than mandating all of them by default.
4. If age verification is needed, assess whether a **threshold pass result** suffices or if minimal evidence must be kept.
5. For advertising/separate analytics data, design and evaluate a dedicated purpose rather than bundling it into order completion conditions.

### 4.2. Auditable Decision Matrix

| Asset/field | Purpose ID | Necessary | Condition | Minimum Data | Permitted Recipients |
|---|---|---|---|---|---|
| orders.order_id | ORDER_PROCESSING | REQUIRED | Order exists | Reference code | Order service and authorized tasks |
| orders.shipping_address | PHYSICAL_DELIVERY | CONDITIONAL | Home delivery | Address sufficient for delivery | Delivery service, approved shipping partner |
| orders.contact_method | DELIVERY_NOTIFICATION | CONDITIONAL | Notification/contact needed | Selected channel | Relevant notification sender |
| reports.daily_count | OPERATION_REPORTING | REQUIRED | Daily report generation | Date, appropriate group, total count | Authorized operations team |
| orders.customer_email | OPERATION_REPORTING | NOT_NECESSARY | Count reporting | Do not output email | No recipient for this purpose |

Retention codes, owners, versions, evidence, and review deadlines must be added in the metadata system. Sensitive fields, even when needed for business, still require access controls and retention limits.

An illustrative metadata record:

~~~yaml
asset: orders.shipping_address
purpose_id: PHYSICAL_DELIVERY
necessity: CONDITIONAL
required_when: "fulfillment_method == HOME_DELIVERY"
minimum_granularity: "Address sufficient to complete delivery"
collection_point: "Home delivery confirmation step"
sensitivity: CONFIDENTIAL
allowed_recipients:
  - fulfillment_service
  - approved_delivery_partner
retention_policy_id: RET_DELIVERY_ADDRESS_V1
decision_owner: order_data_owner
review_state: APPROVED
~~~

This is not a mandatory format of any standard. Codes and policy IDs must be defined, governed, and connected to enforcement teams. Merely declaring **retention_policy_id** does not automatically delete data.

## 5. Applying to APIs, Databases, and Event Flows

### 5.1. Conditional Collection Contract

Pseudocode example for checkout:

~~~text
function validateCheckout(input):
    require input.items is not_empty
    require input.fulfillment_method in ALLOWED_METHODS

    if input.fulfillment_method == HOME_DELIVERY:
        require input.shipping_address is sufficient_for_delivery
        collect only approved_delivery_fields
    else:
        do_not_collect shipping_address_for_delivery_purpose

    if input.delivery_notification_enabled:
        require one supported_contact_channel
    else:
        do_not_require extra_contact_information

    do_not_request full_date_of_birth_by_default
    do_not_request continuous_device_location

    return normalized_approved_checkout_fields
~~~

In real implementations, **enforce the contract server-side**. Hiding fields on the UI does not prevent API callers from sending extra payloads. Either **reject fields outside the allowlist** or handle them without storing them; the choice must be consistent and tested.

Payment, fraud prevention, or obligation-driven verification tasks must be modeled with separate purposes/conditions so mandatory fields do not sprawl across all customers.

### 5.2. Transmit Only Data Needed by the Recipient

Do not use the entire **Customer** or **Order** object as the default payload for analytics, shipping partners, or logs. Create **purpose-built projections**, selecting exact required fields.

Example shipping request structure using dummy data:

~~~json
{
  "event_type": "DELIVERY_REQUEST_CREATED",
  "order_reference": "EXAMPLE-ORDER-001",
  "delivery_location": {
    "address_fields_required_for_delivery": "example-only"
  },
  "contact_method": {
    "channel_type": "selected_channel",
    "value": "only_if_required"
  }
}
~~~

Recipients of **daily order count** reports should only receive aggregated sets checked for re-identification risk. The raw shipping payload cannot be reused for reporting simply because both relate to orders.

### 5.3. Data Control Checkpoint Diagram

~~~mermaid
flowchart LR
    A["Data source / user"] --> B["Collect by purpose and condition"]
    B --> C["Normalize, strip non-allowlisted fields"]
    C --> D["Business service"]
    D --> E["Store operationally required fields"]
    D --> F["Minimal projection for recipient"]
    F --> G["Authorized partner or service"]
    D --> H["Aggregate before analytics"]
    H --> I["Reporting warehouse"]
    D --> J["Technical logs with redaction"]
    E --> K["Retention and deletion"]
    G --> K
    I --> K
    J --> K
~~~

Every edge in the flow may pass data to another department/system. Check **which data actually crosses each edge**, along with destination policies and lifespans. Diagrams do not replace actual inventories of logs, queues, caches, and backups.

### 5.4. Raw Data vs. Derived Outcomes

| Purpose | Potentially Excessive Raw Data | Adequate Data for Purpose |
|---|---|---|
| Age threshold check | Full birth date / ID scan | Threshold pass result, with minimal evidence if required |
| Display delivery status | Plaintext address and contact number | Order ID, status |
| Error rate report | Full request body and tokens | Normalized route, error code, timestamp, safe trace ID |
| Purchase region report | List of detailed addresses | Aggregates by sufficiently large regions, evaluated for re-identification |
| Verification result diagnostics | Plaintext verification code / OTP | Check status, timestamp, and appropriate event identifier |

**Hashing, tokenization, masking, and encryption** help reduce risk, but do not automatically render data anonymous or prove collection was minimal. When an evaluation outcome is needed, sensitive evidence stores (if retention is required) can be separated from APIs that return only the result.

## 6. Necessary Data Across the Entire Lifecycle

### 6.1. Collection and Use

- Gather data only when needed to perform a function, at the required granularity.
- Clearly define **required**, **conditional**, and optional-purpose info.
- Treat SDKs, cookies, telemetry, and inferred data as real data sources.
- Review data users can self-enter into free-text fields, uploads, or image attachments.
- Grant plaintext access only to people/systems needing it for the exact task; use masking if sufficient.

An organization may need to retain order records for operations, yet staff viewing order counts **do not need to see shipping addresses**. "Need to store" and "need to view plaintext" are two separate decisions.

### 6.2. Sharing and Scope Restriction

Limit each outbound data package: carriers receive info sufficient to deliver the right order; statistics teams receive aggregated data; support receives records assigned to them. Enforce controls via field allowlists, role-based, purpose-based, and record-scoped permissions.

Every export, API, webhook, CSV file, data warehouse, or event must be treated as a **processing/sharing point** with its own necessity decision. Never assume a service receiving a copy is entitled to use it for every function.

### 6.3. Retention and Deletion

Information may be needed at order creation yet become unnecessary after a subsequent step. Distinguish:

- **Active use:** serving an ongoing purpose.
- **Restricted retention:** operational need ended, but a specific retention purpose or obligation remains; restrict viewers and processing.
- **Deletion/de-identification:** retention basis ended; execute deletion or appropriate transformation per workflow and policy.
- **Hold/exception:** defer deletion for an established reason, with owner, scope, and review date.

Do not arbitrarily pick one day count for all data types. Durations must align with purpose and applicable requirements. Deletion workflows need scheduled jobs, defined clock-start events, failure monitoring, and execution evidence.

### 6.4. Logs, Backups, Caches, and Test Environments

**Logs:** Prefer error codes, processing status, trace IDs, timestamps, and controlled identifiers. Avoid verbatim request bodies, tokens, passwords, shipping addresses, or personal profiles unless covered by a dedicated purpose and policy. Apply redaction wherever sensitive data could be logged.

**Backups:** Copies may persist after primary data expires. Manage access permissions, encryption, retention cycles, restoration, and rules preventing expired data from reappearing after restore, aligned with policy and system capabilities.

**Caches, queues:** Temporary stores also have lifecycles. Define TTLs, purge expired data, and inspect queue payloads to prevent spreading excess fields.

**Testing:** Prefer synthetic or reduced-identifiability data; evaluate re-identification risk. Copying entire production databases into test solely for developer convenience can expand recipients and data lifespans beyond purpose.

## 7. Relationship Between Necessity, Classification, Labeling, and Retention

| Concept | Question | Example with Customer Email |
|---|---|---|
| **Classification** | What protection level is required? | CONFIDENTIAL per organizational assessment |
| **Labeling** | What metadata represents the attribute? | `data_category=PERSONAL_CONTACT` |
| **Necessity** | Is it needed for this specific purpose? | Conditional if customer selects email channel |
| **Masking/access** | Who needs to see plaintext? | Only services/staff with the exact task |
| **Retention** | Until when is there a basis to keep it? | Per purpose-specific policy |
| **Deletion** | When basis ends, how to delete and verify? | Deletion jobs and copy management |

**RESTRICTED** data can be **NOT_NECESSARY** for a purpose: the best way to reduce risk is not bringing it into that workflow at all. **INTERNAL** data can also be over-collected if completely unnecessary for the purpose.

Do not mark **necessary=true** globally for a column. Treat necessity as a **relationship between data, purpose, conditions, and processing stage**.

## 8. Testing and Measuring Effectiveness

### 8.1. Example Acceptance Scenarios

~~~text
GIVEN fulfillment_method = DIGITAL
WHEN  checkout payload has no shipping_address
THEN  validation does not require shipping_address

GIVEN fulfillment_method = HOME_DELIVERY
WHEN  checkout payload lacks a valid delivery destination
THEN  validation rejects the request

GIVEN destination = ANALYTICS_DAILY
WHEN  order data are projected to the report
THEN  output contains only approved aggregation fields
AND   output contains no customer_email, shipping_address, auth_token

GIVEN a customer cancels a notification subscription
WHEN  its data no longer has a valid retention purpose
THEN  deletion/restriction follows the approved policy
AND   logs and queued copies follow the applicable lifecycle rules
~~~

Test on the server and in real integrations; do not merely verify that a form hid a field. Especially inspect fields automatically logged by middleware or observability libraries.

### 8.2. Tracking Metrics

| Metric | Interpretation |
|---|---|
| Percentage of fields with approved purpose ID and necessity decision | Assessment coverage |
| Number of REQUIRED fields lacking business rationale | Design debt needing review |
| Amount of data collected before need arises | Sign of over-collection |
| Number of payloads containing fields outside recipient allowlist | Over-sharing risk |
| Number of logs/test datasets containing out-of-policy data | Data sprawl risk |
| Deletion/retention job success rate | Lifecycle execution capability |
| Number of stale decisions after feature or partner changes | Stale necessity risk |

Counting fewer columns does not by itself prove good design: dropping genuinely needed fields can cause delivery, safety, or valid obligation compliance to fail. The goal is **enough data to do the job right, limiting what exceeds need**.

## 9. Common Mistakes

| Mistake | Consequence | Remediation |
|---|---|---|
| Treating existing fields as necessary | Reusing data for unrelated purposes | Re-evaluate per purpose |
| Equating UI `required` with actual need | Forcing customers to enter excessive info | Trace back to business steps and conditions |
| Collecting early "just in case" | Extends data lifespan, adds copies | Collect when need arises |
| Assuming permitted processing means all fields are needed | Ignores minimization limits | Evaluate necessity independently of permission |
| Encryption alone is enough | Unnecessary data still persists | Reduce data first, protect the rest |
| Hiding data only on the UI | APIs, exports, logs still hold plaintext | Audit storage and sharing points |
| Using raw customer data for all reports | Increases risk of tracing back to individuals | Aggregate and assess re-identification risk |
| Tagging retention without deletion jobs | Retaining data past expiration | Build execution, alerts, and evidence |
| Forgetting logs/backups/tests | Excess data persists outside primary systems | Inventory copies and deletion conditions |
| Not reviewing when features change | Necessity rules become outdated | Mandate reviews when flows or recipients change |

## 10. Practice Exercise

A team is building an **order status notification subscription** feature. The initial form asks for: order ID, email, phone number, full name, delivery address, date of birth, and gender. Users select only **one channel** to receive notifications. The system also wants to log notification deliveries for troubleshooting.

**Requirements:**

1. Write the exact purpose of the feature and specify target outputs.
2. Classify fields as REQUIRED, CONDITIONAL, or NOT_NECESSARY; explain why.
3. Define minimal log data, data visible to support staff, and data lifecycle after unsubscribing.

**Suggested solution:**

- **Purpose:** send status updates for an order to a person authorized to receive the info via their chosen channel. Permission to receive updates must be verified; merely knowing an order ID is not necessarily sufficient.
- **Potentially needed data:** order reference; authorization verification info; **one contact channel** matching the user's choice, unless a valid channel is already tied to the account. Email and phone number are conditional choices, not automatically mandatory simultaneously.
- **No basis to collect:** date of birth and gender. Full name and delivery address are only needed if serving a specific evaluated verification step, not needed by default for sending notifications.
- **Logs:** timestamp, delivery outcome, error code, channel type, and controlled event/trace IDs. Avoid storing OTPs, tokens, and full contact details.
- **Support:** view subscription status, delivery events, and errors; identifying info should be masked if sufficient for lookup.
- **Unsubscribe:** stop sending, evaluate deleting data serving only the cancelled subscription, review logs, caches, queues, copies, and backups; any retained purpose if still needed must have a specific basis and retention period.

## 11. Necessary Data Evaluation Checklist

- [ ] Each collection activity has a specific purpose and verifiable output.
- [ ] Each field has a per-purpose, conditional decision with rationale and owner.
- [ ] Considered reducing granularity, substituting derived outcomes, aggregating, masking, or deferring collection.
- [ ] Required/conditional fields on UI and API match real conditions.
- [ ] Events, logs, APIs, exports, and partner payloads have appropriate allowlists.
- [ ] Role-based, purpose-based, and record-scoped permissions exist for retained data.
- [ ] Retention policy, deletion mechanisms, and exception management exist, including for copies.
- [ ] Caches, queues, backups, telemetry, and test data have been inventoried.
- [ ] Necessity is re-reviewed when schemas, purposes, or recipients change.
- [ ] Practical tests exist to detect non-allowlisted and overdue data.

**Takeaway:** Necessary data is not "everything useful." It is **the least amount of data that remains sufficient** to fulfill a verifiable purpose, under clear conditions and timeframes. Asking the necessity question at every stage enables organizations to support business operations while reducing risks of unnecessary collection, leakage, and retention.
