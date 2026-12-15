# Relevant Data – Data Relevant to the Processing Purpose

**Relevant data** is data that has a clear, explainable relationship to **a specific processing purpose**. When deciding whether to collect, read, retain, or share a data field, an organization must answer: *Which business step does this field support? Without using this field, can the stated purpose still be reasonably achieved?*

For example, to send a delivery status update notification, a system may need an order ID and a contact channel chosen by the customer. Date of birth, an ID document photo, or full purchase history are usually not directly relevant to sending this notification. That information might be useful for **another purpose**, but that does not automatically authorize its use in the current flow.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, identifying *relevant data* is a cornerstone of **data minimization**. Data is inventoried, classified for sensitivity, tagged with processing purposes, and bounded in sharing scope so that only what is genuinely needed is collected, processed, and retained. This decision also impacts masking, retention periods, data deletion, and protection of logs, copies, and test data across the entire lifecycle.

## 1. What "Relevant" Means and Does Not Mean

A field is considered relevant when there is a **specific business rationale or applicable obligation**, a defensible basis showing that using the field directly supports the declared purpose, and the usage is proportionate to the need.

| Easily Confused Concept | Meaning | Why It Differs from Relevant Data |
| --- | --- | --- |
| **Available data** | The system already stores the field. | Availability does not equate to permission to reuse across every feature. |
| **Useful data** | May provide insights in certain analyses. | "Might be needed later" is not a specific purpose. |
| **Accurate data** | Factually reflects reality. | An accurate date of birth can still be irrelevant to sending an order status email. |
| **Sensitive data** | Exposure or misuse could cause high impact. | Sensitivity and relevance are independent dimensions; low-sensitivity data can still be excess. |
| **Required field** | Software forces the user to enter it. | Marking a field required in code does not prove business necessity. |
| **Authorized access** | Subject has been granted technical read permission. | Broad read privileges do not prove every read is relevant to the current purpose. |

Relevance is **context-dependent**. The same shipping address may be relevant to a re-delivery task, irrelevant to a monthly order-count report, and only need to be displayed in masked form to staff tracking status.

Data classification answers *"if misused or exposed, how severe is the impact?"*; a relevant data assessment answers *"is this field needed for the purpose under review?"*. Both questions should be answered together.

## 2. Role of Relevant Data in Minimization

A common principle in data protection design is: processed data must be **adequate to fulfill the purpose, relevant to the purpose, and limited to what is necessary**. These three properties are related but not interchangeable:

| Criterion | Verification Question | Example for Handling a Delivery Inquiry |
| --- | --- | --- |
| **Adequate** | Does the data enable accurate and complete handling? | Having the order ID to locate the right transaction and issue type for routing. |
| **Relevant** | Does each field make a real contribution to this purpose? | Order ID is relevant; date of birth is usually irrelevant. |
| **Limited to what is necessary** | Can the goal be reached with fewer fields, lower granularity, fewer viewers, or shorter duration? | Fetch only delivery status instead of loading the full customer profile. |

Reducing **field count** alone does not guarantee minimization. A single free-text field containing private details can pose greater risk than multiple aggregated numeric fields. Conversely, removing an essential transaction identifier can cause misrouted orders.

A sound assessment balances two requirements: **sufficient data to perform the defined purpose** and **no collection or processing of additional data without valid justification**.

## 3. Intended Purpose Is the Starting Point

It is impossible to determine which data is relevant if the purpose is described too vaguely, such as "to improve service" or "for operations." A purpose must be concrete enough to map to an action and a set of data fields.

| Vague Description | Description Specific Enough to Assess |
| --- | --- |
| Process orders | Identify the order a customer is disputing and send re-delivery status. |
| Customer support | Route delivery-error tickets to the right team and reply via the registered channel. |
| Business analytics | Calculate weekly delayed orders by region at an aggregated level. |
| Ensure security | Detect abnormal failed login counts per account within a defined timeframe. |

From a concrete purpose, the design team can determine required input fields, granularity, recipients, and retention periods. Where laws or contracts require keeping certain data, document the **specific obligation** and that retention scope; do not expand it into a blanket excuse to retain every field.

A new purpose—such as reusing customer support data to build a behavioral prediction model—requires a **new assessment** of relevance, processing basis, access controls, and whether aggregated/anonymized data can be used. Data validly collected for purpose A is not automatically relevant to purpose B.

### Questions for Each Field

1. **Why is it needed?** Which decision or operation does this field serve?
2. **At which step is it needed?** At signup, verification, delivery, or only in an exceptional scenario?
3. **Who needs it?** Which user, function, role, or service needs to read it?
4. **How detailed must it be?** Full value, partially masked, a single attribute, or an aggregated value?
5. **Is there a less intrusive option?** Can a reference code, boolean check, or existing data be used?
6. **When is it no longer needed?** Upon transaction completion, end of dispute window, or per a specific obligation?
7. **What is the decision evidence?** Which data owner approved it and which policy version applies?

If question #1 cannot be answered, treat the field as a **candidate for removal or review**, rather than keeping it by default.

## 4. Scenario: Delivery Support Form

Suppose an e-commerce platform has a **report delivery issue** feature. The purpose of this flow is to identify the right order, categorize the error, and return the result to the requester.

| Proposed Field | Relevant? | Illustrative Design Decision |
| --- | --- | --- |
| Order ID | **Yes** | Locate the exact order; verify the order belongs to the signed-in account before returning data. |
| Issue type (delayed, wrong address, lost) | **Yes** | Selection list enables routing and reduces need for free-text input. |
| Registered contact channel | **Conditional** | Prefer existing choice; only ask for an additional channel when needed. |
| Additional contact email | **Conditional** | Request only if unable to reply via existing channel or user selects another channel. |
| Full delivery address | **Conditional** | Access only when verification or re-delivery is needed; do not return by default in every API. |
| Date of birth | **Usually no** | No clear role when handling routine delivery issues. |
| Identity document image | **Usually no** | Do not collect by default; special verification flows require separate rationale and controls. |
| Full purchase history | **No** | The problematic order ID usually suffices; full history creates overly broad access scope. |
| Free-text description | **Conditional** | Limit length, instruct users not to submit secrets; manage sensitive content if submitted. |

"Conditional" reflects that **a field may only be needed in a specific business branch**. The system should request or retrieve that field only when the branch is triggered, instead of collecting everything upfront.

### Two Ways to Design the Same API

**Over-collection:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY",
  "fullName": "Nguyen Van A",
  "dateOfBirth": "1995-01-01",
  "citizenIdImage": "<tep-dinh-danh>",
  "fullPurchaseHistory": ["..."],
  "description": "Đơn hàng chưa được giao"
}
~~~

For reporting a delivery delay, date of birth, ID image, and full purchase history lack demonstrated necessity. Accepting them in the API also sends excess data through validation, telemetry, queues, storage, and risks exposing them in logs or test data.

**Collecting only what is needed for the standard branch:**

~~~json
{
  "orderId": "ORD-1024",
  "issueType": "DELIVERY_DELAY"
}
~~~

In the second design, the system uses the authenticated session and order ID to verify permission to submit the request, then fetches needed status details from the order service. If the customer needs re-delivery, a subsequent step checks whether address confirmation is needed.

This is a design illustration, not a mandatory field list for every organization. Actual fields must be grounded in processes, risks, and applicable obligations.

## 5. Method for Deciding Whether a Field Is Relevant

A **purpose – operation – data field – necessity rationale – scope** matrix can serve as design documentation and a periodic audit artifact.

| Purpose | Operation | Data to Consider | Recipient Scope |
| --- | --- | --- | --- |
| Issue intake | Locate and attach request to an order | Order ID, issue type, account from authenticated session | Support service and assigned staff |
| Status reply | Send update | Order ID, status, appropriate contact channel | Customer authorized for the order |
| Re-delivery | Determine drop-off point | Order ID, confirmed delivery address when needed | Assigned delivery team |
| Delay rate report | Aggregate by week/region | Week, region at appropriate granularity, order count and delayed count | Analytics team |

Each row should include **data owner**, classification level, processing basis, retention period, and review date. Crucially, document *why* each field was chosen.

~~~mermaid
flowchart TD
    A["Define specific purpose"] --> B["List operations and target outcomes"]
    B --> C["Examine each field / dataset"]
    C --> D{"Serves specific operation or obligation?"}
    D -->|No| E["Do not collect or retrieve"]
    D -->|Yes| F{"Is there a lower-data way that remains sufficient?"}
    F -->|Yes| G["Use reference ID, reduced field, or aggregate"]
    F -->|No| H["Keep genuinely needed granularity"]
    G --> I["Define recipients, access rights, and retention"]
    H --> I
    I --> J["Record approval and deploy controls"]
    J --> K["Review when purpose or workflow changes"]
~~~

"Might be useful in the future" is not proof of relevance. If a genuine future purpose exists, describe, assess, and approve it before expanding processing.

## 6. Enforcement at Technical Boundaries

Relevance should be enforced at **every point where data is requested or transmitted**. Trimming fields on a form is one step; the system can still over-fetch from the database, push excess data onto queues, or dump entire objects into logs.

### 6.1. API: Accept Only Declared Fields

A simple TypeScript example illustrating allowlisting and validation. User identity comes from the authenticated session; the order ID must still be checked for ownership by the sender.

~~~ts
type DeliveryIssueInput = {
  orderId: string;
  issueType: "DELIVERY_DELAY" | "WRONG_ADDRESS" | "MISSING_PACKAGE";
};

const allowedFields = new Set(["orderId", "issueType"]);
const allowedIssueTypes = [
  "DELIVERY_DELAY",
  "WRONG_ADDRESS",
  "MISSING_PACKAGE"
];

function parseDeliveryIssue(raw: unknown): DeliveryIssueInput {
  if (raw === null || typeof raw !== "object" || Array.isArray(raw)) {
    throw new Error("Invalid request body");
  }

  const input = raw as Record<string, unknown>;

  // Block out-of-scope data right at the API boundary.
  if (Object.keys(input).some(key => !allowedFields.has(key))) {
    throw new Error("Unexpected field");
  }

  if (
    typeof input.orderId !== "string" ||
    !/^ORD-[0-9]{1,12}$/.test(input.orderId) ||
    typeof input.issueType !== "string" ||
    !allowedIssueTypes.includes(input.issueType)
  ) {
    throw new Error("Invalid field value");
  }

  return {
    orderId: input.orderId,
    issueType: input.issueType as DeliveryIssueInput["issueType"]
  };
}

// Next step: verify orderId belongs to the signed-in account
// before reading order data.
~~~

This is only a **schema restriction** example; real applications also need authentication, resource authorization, request size limits, and safe error handling. Do not dump the entire failed request into logs just to inspect extra fields.

### 6.2. Queries: Read Only Needed Columns

Instead of loading an entire customer profile to check delivery status, query only required columns and scope by account:

~~~sql
SELECT order_id, delivery_status
FROM orders
WHERE order_id = :orderId
  AND customer_id = :authenticatedCustomerId;
~~~

Querying all columns with `SELECT *` typically pulls unneeded data into memory, serialization, and intermediate components. However, selecting fewer columns is **still insufficient** if the query does not scope records by the requester's permissions.

### 6.3. Responses and Sharing: Send Only Fields Serving the Recipient

A support screen might need order status and a contact identifier; a summary reporting screen only needs counts and rates. Define dedicated DTOs, views, or responses for each purpose:

- **Tracking staff:** order ID, status, and estimated time; view customer data only if needed to resolve an assigned case.
- **Reporting team:** weekly or regional aggregated metrics; evaluate re-identification risk for overly small groups.
- **Delivery partners:** shipping details needed for the assigned task, under corresponding access permissions and agreements.

**Masking** reduces displayed data, yet the underlying value still requires protection per its classification. If a feature only needs to confirm a customer meets an age requirement, a boolean result may be more appropriate than passing the full date of birth, provided the calculation and processing basis satisfy business needs.

### 6.4. Logs and Monitoring: Store Just Enough Event Information

Logs may need correlation IDs, event types, statuses, processing durations, and outcomes. Logs usually **do not need** full request bodies, tokens, identity documents, or private content.

~~~json
{
  "event": "delivery_issue_created",
  "correlationId": "req-abc123",
  "issueType": "DELIVERY_DELAY",
  "result": "accepted",
  "durationMs": 42
}
~~~

In production systems, correlation IDs can still be linked back to an individual via other data sources, so logs must be classified, access-restricted, and given appropriate retention. Removing names/emails from logs does not automatically yield anonymous data.

## 7. Relevant Data Changes Across the Lifecycle

A field relevant at **collection time** is not automatically relevant to **every subsequent read** or **every future point in time**.

| Stage | Question to Ask | Handling Approach |
| --- | --- | --- |
| **Design/collection** | Which fields serve the active business branch? | Drop excess fields, collect progressively, apply data-protecting defaults. |
| **Storage** | Is full granularity still needed? | Store only approved fields; consider reference IDs or reduced values. |
| **Usage** | Does this role/feature need the field? | Restrict permissions, columns, rows, and objects by purpose. |
| **Analytics** | Are individual records needed or just statistics? | Aggregate, de-identify when appropriate, check re-identification risk. |
| **Sharing** | What does the recipient need for their part of the work? | Restrict exported fields and export conditions. |
| **Logging** | What is needed for diagnosis or investigation? | Log just enough event metadata, avoid secrets and raw payloads. |
| **Testing** | Is production data truly necessary? | Prefer synthetic/dummy data; exceptions require rationale and dedicated safeguards. |
| **Backups** | Which recovery does the copy serve, and for how long? | Restrict permissions, set expiry, and prevent uncontrolled replication. |
| **Retention/deletion** | Does the purpose or retention obligation still hold? | Apply duration per data category, delete or reduce granularity when appropriate. |

**Temporal relevance** is especially critical. A full address may be relevant during delivery, but not necessarily relevant in trend reports years later. When a purpose ends, evaluate specific retention obligations and the option of keeping lower-granularity data.

Do not set retention solely by classification label: sensitivity labels indicate protection levels, whereas retention periods derive from purpose, obligations, and policy. When deleting, account for primary records, exports, caches, logs, and backup lifecycles; deleting one row in a database is not enough to claim deletion everywhere.

## 8. Free-Text Fields and Combined Data

For structured data like email, phone number, or date of birth, fields can be evaluated individually via data catalogs and API schemas. Yet a **problem description** field, even if necessary, can contain irrelevant user-submitted content: national ID numbers, financial details, passwords, or third-party information.

To reduce risks with free text, combine:

- Clear instructions guiding users to describe only the relevant issue.
- Limits on length, format, and attachment permissions.
- Evaluating mechanisms to detect, mask, or handle unnecessary sensitive info, alongside exception workflows.
- Avoiding automatic copying of full descriptions into logs, notification emails, secondary tickets, or test environments.

No automated filter guarantees catching all sensitive data. A procedure is still needed for when users accidentally submit excess info.

**Derived, inferred, or combined data** must also be assessed against the new purpose. Two tables lacking direct identifiers can create identifiability when joined together. For example, a report by district and week with only one delayed order could expose information about a single customer; consider grouping regions, widening reporting periods, publication thresholds, or restricting viewers.

## 9. Documenting and Governing Decisions

The decision "this field is needed" must have an **accountable owner** and enough detail for re-audit. It can be recorded in design docs, a data catalog, or a policy system:

~~~yaml
dataUseId: delivery_issue_report
purpose: "Link error report to order and route for handling"
dataOwner: delivery_operations
allowedFields:
  - name: orderId
    reason: "Identify transaction being reported"
    requiredAt: "submission"
  - name: issueType
    reason: "Route to handling team"
    requiredAt: "submission"
excludedFields:
  - name: dateOfBirth
    reason: "Not needed when handling routine delivery issues"
  - name: citizenIdImage
    reason: "Only considered in a separate justified verification flow"
reviewTriggers:
  - new_business_purpose
  - new_data_field
  - new_external_recipient
  - retention_change
retentionPolicyRef: DELIVERY_ISSUE_RETENTION
~~~

This metadata only describes the decision; by itself it **does not prove** the system enforces it. Schemas, APIs, access permissions, logs, backups, and deletion workflows must match approved constraints.

Parties that must coordinate include: **data owner** defines purpose and approves exceptions; **engineering team** implements schemas, query limits, and responses; **security/privacy** assesses risks and sharing scope; **operations/data** governs logs, copies, testing, and retention.

When adding a new field or sending data to a new partner, re-evaluate relevance before deploying the change. Maintain decision versions to know which fields were authorized at any given time.

## 10. Verifying Design Compliance

| Audit Area | Sign of Compliance | Sign Needing Review |
| --- | --- | --- |
| **Clear purpose** | Each field group has a specific purpose and operation. | Generic description "for business use." |
| **Field-by-field rationale** | Field → reason → usage step matrix exists. | Field kept merely because the database has it. |
| **Contextual collection** | Standard branches ask only for essential fields. | Form requires ID documents even for rare scenarios. |
| **Bounded retrieval** | Queries/responses return only allowed fields and rows. | Fetching full records then broadcasting them to other systems. |
| **Controlled derived data** | Logs, queues, exports, and test data match approved scope. | Copies contain information not serving the purpose. |
| **Time-bounded** | Retention and review/deletion processes exist. | Kept indefinitely because "we might analyze it later." |
| **Change-reviewed** | New purposes, fields, or recipients trigger review. | Reused automatically because an API already exists. |

Some **practical test cases**:

1. Submit an extra date-of-birth field to the delivery issue API: the system handles it per defined policy without storing excess data.
2. Submit an order ID belonging to another account: the system rejects it before returning any order data.
3. Log in with a report-viewer-only role: response contains no email, address, or full ticket text.
4. Send a malformed request: error logs do not contain the full request body, tokens, or ID documents.
5. Export weekly statistics: output file contains only approved aggregated figures.
6. Provision test environment: synthetic tickets are used instead of production data copies.
7. Retention period expires: data is processed per retention policy, including related copies.

The goal is verifying that relevance decisions are **enforced on real data flows**, not merely documented.

## 11. Applied Exercise

A product team wants to build a report **counting support requests by week, issue type, and district**. The proposed source contains:

~~~text
ticketId, customerId, fullName, email, phoneNumber,
fullAddress, district, issueType, createdAt,
customerMessage, identityDocumentImage
~~~

**Requirement:** Select fields relevant to the reporting purpose, identify at least two risks, and propose a lower-data approach.

**Suggested solution:**

1. The output may only need **week, issue type, district, and ticket count**. Source data used for calculation may need creation timestamp, issue type, district, and an appropriate way to count tickets. There is no need to include name, email, phone number, private descriptions, or ID images in the report.
2. `ticketId` may be needed during processing to prevent double-counting, but that **does not mean** `ticketId` must be published in the summary table.
3. District buckets with very few tickets may allow inferring individuals; consider aggregating districts/reporting periods and restricting viewers.
4. Aggregate in an environment with appropriate permissions; store only needed results, avoid logging source data or copying it to test environments, and set retention periods.
5. If the team wants age-based analysis in the future, that is a **new purpose** requiring a separate evaluation; it does not justify adding date of birth for the current purpose.

### Self-Check

- Can you state the purpose specifically enough and justify which operation each field serves?
- Can you reduce field count, granularity, readers, storage locations, and retention time while still fulfilling the purpose?
- When data is exported or placed into logs, backups, reports, or test environments, are data-limiting decisions still enforced?
- When a new purpose emerges, is there a re-evaluation mechanism rather than allowing reuse by default?

**Expected learning outcome:** learners can start from a specific business purpose, identify relevant data, explain why each field is needed, choose lower-data alternatives, and translate those decisions into verifiable technical controls in real systems.
