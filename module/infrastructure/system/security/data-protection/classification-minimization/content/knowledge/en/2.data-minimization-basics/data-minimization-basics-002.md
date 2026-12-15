# Adequate Data: Sufficient Data for the Intended Purpose

> **Chapter:** Minimization Concepts  
> **Scope:** Data classification and minimization in information systems, from purpose definition, collection, processing, and sharing through retention, deletion, and copy control.

## Learning Objectives

After this lesson, learners will be able to:

1. Explain **adequate data** and distinguish adequacy from relevance, necessity, and accuracy.
2. Identify the minimal dataset that is **still sufficient** to fulfill a specific, verifiable purpose.
3. Pinpoint data fields, granularity levels, collection timing, recipients, and retention periods that exceed actual needs.
4. Apply this principle to APIs, databases, logs, backups, and test data.
5. Build defensible justification evidence for decisions to collect, use, and eliminate a data field.

## 1. Where Does Adequate Data Fit in Data Minimization?

**Adequate data** is data containing **enough information at an appropriate level of granularity** to accomplish a defined processing purpose. If core information is missing, the process may fail, produce wrong decisions, or force users to provide unexpected follow-up inputs. If too much is collected, the system expands the data surface that must be protected without providing necessary benefit for that purpose.

The data minimization principle is often expressed as three interrelated requirements:

| Requirement | Verification Question | Consequence of Violation |
| --- | --- | --- |
| **Adequate** | Is there enough data to complete the task and prove the outcome? | Missing information, faulty processing, forced re-collection. |
| **Relevant** | Does each field have a direct, explainable connection to the purpose? | Collecting information that does not serve the stated activity. |
| **Limited to what is necessary** | Can the same goal be achieved with fewer fields, less detail, fewer recipients, or shorter duration? | Excessive copying, sharing, or retention. |

For example, to ship a physical product, a system typically needs destination and recipient details. Adding a date of birth or national ID number simply because the registration form already includes those fields does not make delivery data more "adequate." Conversely, if an address required for routing is missing, the system still lacks *adequate* data even though very few fields were collected.

**Adequate data does not mean collecting more is safer.** Nor is it synonymous with *data quality*: an address containing all components that is factually wrong is an **accuracy** issue; an accurate address that lacks sufficient detail for delivery is an **adequacy** issue. Both issues must be controlled in parallel.

### 1.1. "Adequate" Is Always Tied to a Specific Purpose

There is no universal list of fields "always required" for every system. The same piece of information may be essential in one workflow yet redundant in another:

- **Digital products:** Delivery links can be sent via email or account, not necessarily requiring a physical shipping address.
- **Physical delivery:** Data is needed to deliver to the right place; a phone number is only requested when the delivery method genuinely needs that contact channel or has a specific operational basis.
- **Age eligibility check:** A "meets/does not meet age requirement" result may suffice for a decision. Exact date of birth or an ID document scan is only appropriate when the verification workflow or applicable obligation truly demands it.
- **Sector-specific identity verification:** A workflow governed by identity verification requirements may require stronger evidence than ordinary account registration. Necessity must be explicitly documented for that specific workflow.

A good practical rule is: **state the decision or action to be performed before naming the data fields to collect**.

## 2. Adequacy Assessment Model

Consider processing purpose `P` and dataset `D`. `D` is considered *adequate* for `P` when it satisfies the business conditions and applicable obligations of `P` in defined scenarios. Next, `D` must continue to be evaluated for whether it contains irrelevant attributes, excessive granularity, or unnecessarily retained/shared data.

This can be expressed as a design rule:

```text
Purpose P + execution conditions of P
    -> Mandatory information to execute P
    -> Least sensitive representation that still satisfies P
    -> Right time, right recipients, right retention
    -> Testing: Does P operate accurately and securely?
```

For a data field to be included in a design, answer all six questions:

1. **Purpose:** Which specific activity or decision requires this field?
2. **Necessity:** If this field is removed, in which valid case will the workflow fail? Is there a less intrusive alternative?
3. **Granularity:** Is the raw value needed, or a range, boolean flag, reference code, or aggregate?
4. **Timing:** Is it needed right at account creation, at transaction time, or only when an exception occurs?
5. **Access scope:** Which department, service, or partner genuinely needs to see the info, and in what form?
6. **Lifecycle:** When does the purpose end, are there other retention obligations, and what is the deletion or detail-reduction mechanism?

Merely citing "it might be useful later" does not establish a sufficiently specific purpose. If a new purpose emerges, re-evaluate before using or collecting additional data.

### 2.1. Fields, Records, and Datasets

Adequacy must be examined across multiple levels, because checking column counts alone misses practical issues:

| Level | Question | Adjustment Example |
| --- | --- | --- |
| **Attribute** | Is an ID document number needed or just an internal customer ID? | Use a reference ID when the business process does not need the document. |
| **Granularity** | Are exact GPS coordinates needed or just province/city? | Store only geographic region for regional statistics. |
| **Record volume** | Is the entire history needed or a specific timeframe? | Query by required period instead of loading full history. |
| **Timing** | Does the user need to be asked right now? | Ask for the address only when starting delivery. |
| **Recipients** | Does the partner need the full profile or a subset of data? | Send shipping details instead of the complete customer profile. |
| **Retention duration** | After processing completes, is the raw value still needed? | Delete/mask raw values upon expiration, accounting for valid exceptions. |

"Adequate" can shift by **phase**. An address is essential for the delivery service during transit; after completion and the end of valid post-processing needs, the system may only need the order code, status, and proof of delivery at an appropriate level.

## 3. End-to-End Example: Orders and Delivery

Suppose an e-commerce platform needs to create a shipping request for an order of physical goods. The purpose is stated specifically as:

> "Deliver the package to the correct destination, allow the carrier to contact the recipient if delivery encounters an obstacle, and provide delivery status to the customer."

The design only considers data needed to accomplish this purpose. Billing, customer support, and behavioral analytics systems have separate purposes and must have separate assessment tables.

### 3.1. Building a Field-by-Field Decision Matrix

| Proposed Data | Assessment for Delivery Purpose | Rationale and Handling |
| --- | --- | --- |
| Order reference code | **Needed** | Links delivery status to the order; avoids sending full purchase details. |
| Recipient name | **Usually needed** | Assists handoff; restricted to the carrier fulfilling the order. |
| Delivery address | **Needed at appropriate granularity** | Sufficient for routing and accurate delivery; address structure varies by region and delivery method. |
| Delivery contact channel | **Conditional** | Only collect or forward a phone number if the delivery method genuinely requires it; intermediary contact options may exist. |
| Detailed product list | **Usually not needed in full** | Send only necessary shipping attributes such as package type, dimensions, or handling constraints. |
| Date of birth | **Not needed in normal scenarios** | Consider only when a specialized delivery requirement exists, justified and verified. |
| National ID number | **Not needed in normal scenarios** | If specialized workflows or verification obligations require it, design a separate exception flow. |
| Browsing history | **Irrelevant** | Do not use as input for delivery tasks. |

These assessments are **not a mandatory checklist for every business**. They illustrate the reasoning process: each field needs a verifiable purpose, necessity condition, and handling method.

### 3.2. Limiting Data in APIs

Below is an example payload for delivery, using entirely dummy data:

```json
{
  "orderRef": "ORDER-DEMO-001",
  "recipient": {
    "name": "Nguoi Nhan Mau",
    "deliveryAddress": "Dia chi giao hang gia lap"
  },
  "deliveryContact": {
    "channel": "phone",
    "value": "<SO_DIEN_THOAI_GIA_LAP>"
  }
}
```

`deliveryContact` is **conditional** data. If the carrier can notify via the platform or does not need direct contact, omit this block entirely from the request. If they do require a phone number, forward it only to the right service at the right stage. The order reference code should also resist guessing or unauthorized lookup; using a reference code does not automatically confer anonymity.

Instead of sending every column of a customer profile to the shipping service, the application layer should construct an explicit **projection**:

```sql
-- Conceptual example: fetch only fields serving shipping request creation.
SELECT order_ref, recipient_name, delivery_address
FROM shipping_orders
WHERE order_ref = :order_ref;
```

Querying explicit columns makes the transmitted dataset easier to review than selecting all columns. However, selecting fewer columns is **not enough** if full data is still pushed into logs, message queues, test systems, or analytics tables.

### 3.3. Identifying Insufficient and Excessive Data via Scenarios

| Scenario | Diagnosis | Remediation |
| --- | --- | --- |
| Address contains only city name; carrier cannot locate drop-off | **Insufficient** | Add address components genuinely needed for that specific delivery route. |
| Delivery form mandates date of birth for all orders | **Irrelevant/excessive** | Remove field from standard flow; open a separate flow if justified for specialized goods. |
| Shipping service receives full purchase history | **Exceeds sharing scope** | Transmit only shipping info and package handling instructions. |
| Logs store raw name, address, and phone on every API call | **Excessive duplication** | Log only correlation IDs, error codes, timestamps; restrict or mask personal values. |
| Address data kept indefinitely "just in case lookup is needed" | **Exceeds retention need** | Define retention schedule by purpose, obligations, and deletion/detail-reduction mechanism. |

## 4. From Principle to System Design

### 4.1. Creating a Defensible Data Inventory

For each proposed data field, document at minimum the attributes below in design docs or a data catalog:

| Inventory Attribute | Meaning | Example |
| --- | --- | --- |
| `field` and source | Where does data come from; is it a copy? | `shipping_orders.delivery_address` from checkout details. |
| `purpose` | Sufficiently specific purpose | Deliver the package for the current order. |
| `necessity` | What happens without the data? | Cannot determine delivery destination. |
| `granularity` | Minimum detail level | Address sufficient for regional carrier. |
| `classification` | Sensitivity label per internal policy | Personal data, restricted access. |
| `access/recipient` | Who may use it, and in what form? | Delivery service authorized per order. |
| `collection_trigger` | When must it be collected? | When buyer requests physical delivery. |
| `retention/deletion` | Conditions to keep, delete, mask, or aggregate | Per delivery lifecycle and applicable obligations. |
| `owner/review` | Accountable person and review trigger | Delivery process owner, upon partner changes. |

**Sensitivity classification** and **adequacy** are two distinct evaluation dimensions: a field may be genuinely necessary yet highly sensitive, thus requiring stronger access controls and safeguards. Conversely, a low-sensitivity field must still not be collected by default if irrelevant to the purpose.

### 4.2. Progressive Collection

Split data collection by time of use instead of asking for everything upfront:

1. **Account registration:** Collect only what is needed to create and secure the account for the chosen registration method.
2. **Creating a delivery order:** Request recipient and destination details at the required level.
3. **Exception handling:** Only request additional evidence or contact methods when a defined situation arises with proper justification.
4. **Processing completion:** Narrow access scope, delete raw data, or apply the established data retention policy.

Do not turn fields that *might be needed in rare cases* into mandatory fields for **every** user. However, progressive collection also needs clear UX design so it does not disrupt workflows or create unexpected data prompts.

### 4.3. Choosing Lower-Data Representations That Remain Adequate

| Defined Need | Potentially Adequate Representation | When to Consider More Detailed Data? |
| --- | --- | --- |
| Age threshold check | `age_eligible` flag from a trusted verification source | When the workflow strictly requires verifying birth date or specific evidence. |
| Regional customer count report | Regional aggregate counts | When statistics legitimately require higher precision with clear rationale. |
| Order status tracking | Order code and status | When delivery troubleshooting requires supplemental details. |
| Application authorization | Assigned roles and permissions | When a specific access decision requires extra attributes. |
| Partner reconciliation | Transaction reference code and amount to reconcile | When valid discrepancies must be investigated under proper authority. |

Note: **hashes, tokens, pseudonymous IDs, or partially masked data are not inherently anonymous**. If they can still be linked to an individual via keys, mapping tables, or auxiliary data, they must still be governed according to the corresponding risk level. Switching to aggregated data also requires checking for re-identification risk in overly small groups.

### 4.4. Enforcing Rules at Component Boundaries

A system may need full data at one processing point while downstream components only need the result. Flows can be structured as follows:

```mermaid
flowchart LR
    U[User] --> A[Application: validate purpose and input data]
    A --> D[(Controlled data store)]
    A --> P[Shipping carrier: necessary field subset]
    P --> E[Status and reference code]
    E --> A
    A --> L[Logs: correlation ID, events, filtered errors]
```

In this design, each arrow must answer: **what data passes through, what does the recipient need it for, who is allowed to view it, how long is it kept, and how is it verified?** Least-privilege access, API gateway/service field filtering, purpose-based authorization, appropriate encryption, access auditing, and per-destination deletion policies can be applied.

## 5. Adequacy Across the Entire Data Lifecycle

Minimization does not stop at collection forms. "Secondary" data paths can inadvertently create copies more detailed than the primary system.

| Lifecycle Location | Sign of Exceeding Need | Recommended Control |
| --- | --- | --- |
| **Forms and APIs** | Unjustified required fields; server accepts arbitrary unknown fields | Purpose-driven schema design, strip extra fields; server-side input validation. |
| **Databases** | Copies of identifying info across multiple tables | Normalize or use controlled references; restrict queried columns. |
| **Services and event buses** | Events contain the entire user object | Use dedicated event schemas carrying only recipient-needed data. |
| **Logs and telemetry** | Recording raw requests/responses, tokens, addresses, sensitive content | Filter and mask before writing; limit log viewing permissions and retention. |
| **Analytics and reporting** | Distributing row-level detail when only statistics are needed | Aggregate, reduce granularity, restrict extracts. |
| **Test environments** | Copying full real customer data to dev/test | Prefer synthetic or dummy data; if real copies must be used, control access and reduce identifiability appropriately. |
| **Backups** | Retaining backups past deadlines; restores revive deleted data | Enforce backup expiration schedules, access scopes, and post-restore data handling procedures. |
| **External partners** | Transferring whole profiles without limiting recipient purpose | Data sharing contracts/rules, minimal field sets, downstream and deletion controls. |
| **End of purpose** | Data persists indefinitely with no valid processing task left | Retention schedules, deletion/masking/aggregation, execution proof; account for active retention obligations. |

For example, the support team only needs `orderRef`, error type, and status to begin lookup. When a delivery dispute arises, authorized staff can then access the relevant address portion. This still supplies **adequate data at the right time** while avoiding exposing the entire profile from the start.

### 5.1. Does Masking Reduce Collection?

Masking obscures displayed values, such as `***1234`, which is useful when viewers do not need the full information. However, UI masking **does not solve excessive collection or storage of raw data**. Unnecessary fields must first be eliminated at the source, followed by applying masking/access restrictions to fields that genuinely must exist.

### 5.2. How Long Is Long Enough to Retain Data?

There is no single day count suitable for all data types. Retention periods must be based on when the purpose ends, applicable obligations, ability to handle valid requests, and needs to protect related rights. Each data group should have a retention start trigger, extension conditions, an owner, and a post-expiry deletion/masking method.

When deleting data in primary systems, also address caches, search indexes, long-lived events, analytics warehouses, logs, test copies, and backups. Not every system can mutate an immutable backup immediately; in such cases, backup lifecycle policies, usage restrictions, and procedures to prevent reintroducing expired data into production after a restore are required.

## 6. Common Confusions

**Confusion 1 — "Less data is always more compliant."**  
If it is insufficient to deliver orders, support users, or meet valid requirements, the solution lacks adequacy. Confirm valid use cases and error scenarios before trimming data.

**Confusion 2 — "User consent allows collecting everything."**  
Having a legal basis or consent does not by itself justify the necessity of each field for the stated purpose. Relevance and limitation to what is necessary must still be checked.

**Confusion 3 — "Needed by one department means needed by all departments."**  
An identity system may require detailed evidence, whereas a login-rate analytics service only needs events and aggregate metrics. Evaluate need at each sharing boundary.

**Confusion 4 — "Hiding information on the UI equals minimization."**  
Raw values may still appear in payloads, logs, debug traces, or snapshots. Actual data flows and copies must be inspected.

**Confusion 5 — "Data once needed will always be needed."**  
Requirements change with processing state, partners, features, and retention periods. Re-evaluate necessity periodically; maintain only justified exceptions with assigned owners.

## 7. How to Conduct an Adequate Data Review

An effective review should include the business process owner, data designer, systems engineer, and privacy/security representatives per the organizational model. The following sequence can be used:

1. **Lock scope:** Write a single sentence defining purpose, actors, outputs, normal cases, and exceptions.
2. **List decisions:** Identify each minimum decision, action, or piece of evidence required.
3. **List fields:** Record derived data, third-party data, and copies—not just user-entered fields.
4. **Test removing each field:** If removing a field still achieves the purpose at acceptable quality, mark it for removal or replacement with a lower-granularity form.
5. **Test missing cases:** Verify valid paths when values are missing, incorrect, partial, or when users choose alternative methods.
6. **Check timing and recipients:** Defer collection until needed and transmit only the adequate dataset to each recipient.
7. **Establish safeguards:** Sensitivity classification, access control, masking, log filtering, and controlled break-glass access if truly needed.
8. **Finalize lifecycle:** Specify retention conditions, deletion/masking/aggregation, and copy handling across all related systems.
9. **Record decisions:** Document rationale, owner, residual risks, and review triggers.
10. **Verify upon change:** Re-review when expanding purposes, adding fields, onboarding partners, or changing data sources or processing obligations.

### 7.1. Testable Acceptance Criteria

| Criterion | Expected Evidence |
| --- | --- |
| Every collected field has a specific purpose and rationale | Field → purpose → necessity matrix with an assigned owner. |
| Missing critical fields trigger pre-designed behavior | Missing-field and exception test cases for critical operations. |
| Payloads to each component contain only approved fields | API schemas, event contracts, log leakage tests. |
| Recipients do not see out-of-scope data by default | Permission matrices, authorization tests, data export configuration checks. |
| Retention limits and end-of-life actions are enforced | Retention rules, deletion job results, audit logs. |
| New purposes trigger a re-evaluation | Change review process, approvers, and decision history. |

Teams can track metrics such as **percentage of fields with documented rationale**, **number of redundant fields removed**, **number of copy destinations**, **number of sensitive fields appearing in logs**, and **number of records past retention**. Metrics should be read alongside business completion rates, missing-data error rates, and user feedback; do not mechanically optimize solely for fewer fields.

## 8. Worked Case Study

An event management app wants to display statistics on "how many attendees belong to each age group." The development team proposes collecting date of birth, full name, residential address, and ID document photos from all attendees, then exporting the full list to the reporting system.

**Analysis:**

- **Direct purpose:** Count attendees by age group, not verify each person's identity.
- **Potentially adequate data:** Age group or birth year processed into appropriate buckets, plus a record ID if needed to prevent double-counting. Source reliability and bucket widths should be assessed against statistical goals.
- **Hard-to-justify data:** Address, ID photos, and full name do not directly serve counting by age group. Do not collect those fields based solely on this statistical requirement.
- **Sharing scope:** The reporting system typically only needs counts per group, with safeguards against publishing groups small enough to infer individuals.
- **Exceptions:** If the event has a separate age-verification workflow under valid rules or safety requirements, it must be documented as a **separate purpose**, justifying the genuinely required data and evidence, restricting viewers, and setting retention limits.

The lesson is **each field must be adequate for a defined decision; each decision should demand only the necessary level of data**. Data needed at a verification step does not automatically gain permission to flow into a reporting step.

## 9. Design Takeaways

**Adequate** answers "is there enough to do the right job?" **Relevant** answers "does it genuinely serve that job?" **Limited to what is necessary** asks "can the goal be met with less data at any step?" All three requirements apply together to each purpose and each stage of the data lifecycle.

For data classification and minimization, the desired result is not just forms with fewer fields: it is **an explainable data flow**, where purpose, granularity, access rights, sharing scope, and retention duration are all defined and verified.
