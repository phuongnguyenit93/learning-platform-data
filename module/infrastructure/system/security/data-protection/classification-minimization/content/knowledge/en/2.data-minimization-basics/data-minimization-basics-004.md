# Limited Data: Restricting Data by Intended Purpose

## 1. What Does "Limited Data" Mean?

In the **Minimization Concepts** lesson, **limited data** refers to the approach of **restricting data to what is necessary for a defined purpose**: collecting the right fields, processing the right subjects, using the right granularity, granting access to the right people, sharing within the right scope, and retaining only for an appropriate duration. This operationalizes the **data minimization** principle across the entire lifecycle, rather than merely limiting the number of fields on a form.

For example, the delivery function needs the recipient's address, whereas staff viewing regional revenue reports may only need **province and aggregated revenue**, without full names, phone numbers, and street addresses. Given the same data source, **different purposes lead to different permitted processing scopes**.

The term "limited data" may carry specialized meanings in certain industries or regulations. Within the scope of lessons in the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, this term denotes **the practice of restricting data based on defined processing needs**; it is not automatically synonymous with a specific dataset category defined in a particular statute.

### Learning Objectives

After this lesson, learners will be able to:

- Identify the **defensible minimum data need** for a feature or workflow.
- Distinguish limiting data from merely masking display output, encrypting, or controlling access.
- Design boundaries at collection, querying, transmission, logging, backup, testing, and deletion.
- Define verification criteria to know whether a system genuinely reduces data scope.

## 2. Why Restrict Data?

The more data a system retains and replicates, the more locations must be protected, inventoried, and deleted. Excess data can appear in forms, APIs, queues, reports, exports, and partner systems. Even when current access permissions are correct, copies and new features can still introduce new risks.

**Limiting data** helps:

1. **Reduce impact upon exposure or misuse:** if logs only record transaction status, a log leak incident is far less likely to disclose identifying information than logs containing full requests.
2. **Shrink the surface area requiring protection:** fewer copies containing sensitive data mean fewer access permissions, storage locations, and sharing channels to govern.
3. **Keep processing purposes clear:** any data field not tied to a specific requirement becomes a candidate for removal or replacement with less detailed data.
4. **Support the data lifecycle:** knowing what data serves helps determine when it is no longer needed and deletion conditions aligned with retention obligations.
5. **Lower operational overhead:** less unnecessary data can reduce storage, transmission, testing, permission reviews, and data-request handling effort.

Reducing data does not mean deleting blindly. Some data must be retained for incomplete transactions, incident handling, system safety, or retention obligations. Sound decisions balance demonstrable need, protection requirements, accuracy, and applicable rules.

## 3. Along Which Dimensions Should Data Be Limited?

Many designs only ask "which columns are needed?". An effective policy must set boundaries across all **six dimensions** below:

| Limiting Dimension | Design Question | Example |
| --- | --- | --- |
| **Attribute types** | Which exact fields does the feature need? | Sending a confirmation email only needs an email address; do not ask for date of birth by default. |
| **Record scope (subjects/rows)** | Whose data or which transactions are needed? | Delivery couriers access only assigned orders, not all customers. |
| **Granularity** | Can aggregated, regional, or status values replace raw data? | Regional reports use order counts per province, not home addresses. |
| **Time** | Which period's data is needed and until when is it kept? | Tracking screens use recent events rather than loading full history if unnecessary. |
| **Purpose and recipients** | Who or which system needs it for what task? | Shipping partners receive required delivery details, not purchase history. |
| **Copies and channels** | Does the data need to be sent, logged, or replicated? | Events send order ID and status without attaching the full customer profile. |

**Note:** a record with many fields that is access-controlled may still contain excess data; conversely, few fields sent to every system may also exceed necessary scope. All dimensions must be evaluated together.

### Design Rule

> For every field, record, copy, or recipient, require a rationale serving the stated purpose. Without a confirmed rationale, prioritize removing, restricting, or replacing with less detailed data.

## 4. Turning Business Needs into a "Minimum Data Contract"

Before building forms, APIs, or sync jobs, development teams should write down a **minimum data contract** for each purpose. This can be a design document or metadata attached to a schema; what matters is that decisions are documented and verifiable.

### Example: Order Placement Workflow

Suppose an online store has three functions: payment, delivery, and business reporting.

| Function | Data Genuinely Serving the Purpose | Data to Avoid or Restrict |
| --- | --- | --- |
| **Order creation** | Item ID, quantity, price at order time, contact/delivery details matching fulfillment method. | Do not automatically collect ID numbers, birth dates, or contact lists if unused by the function. |
| **Delivery** | Order ID, recipient name and contact method, delivery address, necessary delivery notes. | Do not forward purchase history, payment methods, or other account data to the carrier. |
| **Revenue report by province** | Province, timeframe, total orders, and total amount. | Do not include email, phone number, or full address in the summary table. |

For forms, **mandatory/optional** requirements must be decided per flow. For instance, in-store pickup orders may not need a shipping address. "Convenient to use later" is not sufficient evidence to collect upfront.

### Sample Processing Contract

~~~yaml
# Illustrative policy document; not an executable configuration.
data_flow: delivery_assignment
purpose: deliver_assigned_order
owner: order_operations
source: order_service
recipient: contracted_delivery_provider
allowed_fields:
  - order_reference
  - recipient_name
  - delivery_contact
  - delivery_address
  - delivery_instructions
row_scope: only_orders_assigned_to_recipient
granularity: only_details_required_for_delivery
allowed_use: delivery_and_related_support
retention_rule: approved_delivery_data_schedule
logs: metadata_only_without_recipient_details
on_purpose_end: delete_or_deidentify_under_approved_policy
review_trigger: provider_or_purpose_change
~~~

The core of this contract is the **permitted scope**. Which fields are received, how many records, for what use, after how long they must be deleted, and which triggers force a review are all described. Classification labels, such as "confidential" for a shipping address, are inputs for control selection but **do not replace a purpose contract**.

## 5. Enforcing Limits from System Design Onward

### 5.1. Limiting at Input

On forms and APIs, request only fields that genuinely serve the task. The server side must validate against an allowlist of permitted fields, because hiding an input on the UI does not stop clients from sending extra data.

For example, a newsletter subscription API only allows email and opt-in preference:

~~~json
{
  "email": "customer@example.test",
  "newsletter_opt_in": true
}
~~~

If a client also sends an address, birth date, or free-text note, the server needs explicit handling rules (e.g., rejecting undeclared attributes). This prevents accumulating excess data through unconscious schema sprawl.

In forms with free-text fields, users may enter unexpected sensitive information. Therefore, designs should minimize free-text inputs, provide clear guidance, and apply appropriate controls to ingested data.

### 5.2. Limiting at Query Time

Queries should select **the right columns and the right records** serving the operation, rather than selecting everything and filtering at the UI layer.

~~~sql
-- Illustrative example: minimum information to handle assigned orders.
SELECT order_reference, recipient_name, delivery_address
FROM delivery_assignments
WHERE assigned_operator_id = :current_operator_id
  AND status = 'READY_FOR_DELIVERY';
~~~

The filter condition in the example only illustrates the concept. Production implementations must ensure the operator's identity is authenticated and per-record authorization is enforced in a trusted layer; never trust identity parameters sent by the client. Depending on architecture, field projection, service-layer authorization, row/column-level controls, and query scoping can be used.

### 5.3. Limiting When Sending via APIs, Messages, and Partners

Instead of passing full customer objects between services, use purpose-specific DTOs or payloads. In an "order delivered" event, subscribers might only need order ID, timestamp, and status. Every extra field added to a payload increases the number of parties that can store and reuse that field.

For third parties, limit **data fields, subject scope, permitted purposes, retention duration, and onward sharing**. Appropriate controls, agreements, and evidence are required; sending little data without governing the recipient still leaves risk unresolved.

### 5.4. Limiting in Analytics and Display

When the need is solely trends, consider aggregated data instead of per-individual data. When cross-referencing is needed, reference identifiers with separate mapping permissions can be used. A support screen might display only a partial phone number, while a delivery-call feature still needs controlled access to the full number.

**Masking** reduces displayed information; **pseudonymization** reduces direct linkability but does not guarantee anonymity; **anonymization** must be assessed based on re-identification likelihood in the real context. These techniques help limit granularity or exposure; they do not justify collecting unnecessary data in the first place.

An aggregated report with overly small buckets can sometimes still allow inferring information about an individual. Group thresholds, access permissions, and joinability with other data sources must be reviewed before expanding sharing scope.

### 5.5. Limiting Logs and Observability Data

Logs need sufficient information for diagnostics and investigation, while avoiding recording full request/response bodies, headers containing tokens, or personal data fields.

~~~json
{
  "event": "delivery_assignment_failed",
  "order_reference": "ORD-EXAMPLE-104",
  "error_code": "PROVIDER_TIMEOUT",
  "trace_id": "trace-example-01"
}
~~~

This is an example of logging that intentionally restricts recipient details. However, **order references and trace IDs must also be assessed**, as they can be used to trace back to an individual through other systems. Define who can read logs, log retention periods, and redaction rules before writing. If deep details are needed to investigate an incident, use an approved, time-bounded supplemental collection mechanism rather than enabling full sensitive logging by default.

### 5.6. Limiting Copies, Backups, and Test Data

- **Copies and analytics warehouses:** replicate only fields needed for the purpose; review staging tables, queues, CSV files, and caches. Do not clone entire production tables by default.
- **Test data:** prefer synthetically generated data; if de-identified real data is used, evaluate linkability risks and required scope. Avoid putting real keys, real tokens, or raw clones into test environments.
- **Backups:** restrict creation/read/restore permissions, configure retention/deletion cycles, and control the risk of deleted data reappearing after restoration. Deleting single records immediately in every backup may not be feasible; appropriate policy mechanisms are needed so expired data is handled on restore and backups age out on schedule.

## 6. Limited Data Across the Data Lifecycle

Effective data limitation must be applied at **every processing step**. A field never collected cannot be leaked inside the system; a field already collected still requires restrictions on usage, copying, and retention.

~~~mermaid
flowchart TD
    A["Define purpose and necessity"] --> B{"Is this data needed?"}
    B -- "No" --> C["Do not collect or exclude from flow"]
    B -- "Yes" --> D["Limit fields, records, granularity"]
    D --> E["Classify sensitivity and attach purpose-based permissions"]
    E --> F["Limit queries, sharing, logs, copies"]
    F --> G{"Does purpose or retention obligation remain?"}
    G -- "Yes" --> H["Protect, audit, and re-evaluate"]
    H --> G
    G -- "No" --> I["Delete or process per approved policy"]
~~~

**Collection:** every field has a clear rationale; optional data is genuinely optional. **Storage and processing:** choose appropriate granularity, record volume, and permissions. **Sharing:** limit recipients and purposes, avoid bundling excess data into payloads. **Maintenance:** check unused data lingering in caches, logs, reports, and exports. **Termination:** delete, anonymize, or handle according to approved retention and active requirements.

### Retention: Limiting Time Is Also Limiting Data

A table with only three fields that retains every record forever can still violate the minimization principle. A retention policy must define:

1. **Clock start trigger:** at creation, order completion, case closure, or an appropriate milestone.
2. **Conditions for continued retention:** ongoing business processing, applicable obligations, active incident investigation, or approved legal/operational holds.
3. **Action upon expiration:** deletion, evaluated anonymization, or state transition per policy.
4. **Enforcement scope:** primary stores, caches, search indexes, reports, exports, logs, and backups in an implementable manner.
5. **Evidence:** job execution records, count of processed records, deletion failures, remediation, and post-restore checks.

Do not assign the same arbitrary timeframe to every dataset. Duration must stem from purpose, operational needs, applicable obligations, and approved policies. **Sensitivity classification and retention are related but distinct decisions.**

## 7. Measuring Whether a System Truly Uses "Limited Data"

With only a slogan like "collect less data," outcomes are hard to evaluate. For each processing flow, define observable criteria:

| Verification Question | Collectable Evidence |
| --- | --- |
| Why does this field exist? | Field linked to business requirement, purpose, and owner. |
| Can clients submit data outside the contract? | Schema checks and rejection/stripping results for unauthorized fields. |
| Do APIs return too many records or fields? | Object-level authorization tests, payload and DTO inspections. |
| Does sensitive data enter logs? | Inspection of sample logs generated from test cases with dummy values. |
| Do partners receive strictly needed data? | Data contracts, sample payloads, and approved recipient lists. |
| Is expired data processed? | Overdue record rate, retention job results, errors, and remediation time. |
| Do copies and test environments hold out-of-scope data? | Source-destination inventory, sample data checks, copy deletion cycles. |

Teams can track metrics such as **percentage of fields with a documented purpose**, **number of sensitive fields in payloads**, **number of unused exports**, **number of overdue unprocessed records**, and **frequency of sensitive data detected in logs**. Metrics are tools for spotting issues; fewer fields alone should not be assumed to mean the system is secure or compliant.

## 8. Mistakes to Avoid

| Mistake | Problem | Remediation |
| --- | --- | --- |
| "It's encrypted so we can collect more." | Encryption protects certain data states but does not create a valid processing purpose. | Establish need first, then protect permitted data. |
| "Just hide the field on the UI." | APIs, backend stores, and logs may still contain full values. | Restrict data at source, queries, payloads, and server-side permissions. |
| "Using only a few columns means it's minimized." | Can still access too many customers or retain too long. | Evaluate fields, records, granularity, time, recipients, and copies together. |
| "Hashed data is definitely anonymous." | Hashes can be brute-forced or linked with other sources. | Assess re-identification risk; apply appropriate permissions and purposes. |
| "Deleting from the primary database is enough." | Data may persist in caches, search indexes, export files, logs, or backups. | Map all copies and plan lifecycle handling. |
| "Less data is always better in every case." | Dropping mandatory data can break business logic, hinder audits, or violate retention obligations. | Keep the exact necessary level with documented rationale. |
| "Once shared, partners can use it however they want." | Reuse may exceed the original purpose. | Constrain usage scope, onward sharing, retention time, and audit periodically. |

## 9. Applied Scenario: Standardizing a Customer Support Flow

A customer care team is struggling because the support system stores full delivery details, purchase history, phone numbers, emails, and free-text notes on every ticket. Staff only need to answer "has the order been delivered?" yet the support page loads the entire customer profile.

**Limited data analysis:**

1. **Set purpose:** confirm delivery status of a specific order and assist with related issues.
2. **Select right data:** order ID, delivery status, update timestamp, and error indicators. Access the appropriate contact channel only when contact is needed.
3. **Limit by record:** query only the order for which the customer requested support; staff permissions must match task scope.
4. **Limit granularity:** mask contact numbers by default; do not display full addresses if the issue only concerns status.
5. **Limit secondary channels:** logs record only reference IDs and appropriate error codes, not full profile contents.
6. **Limit time:** support records, attachments, and exports must follow approved retention schedules; closing a ticket does not automatically mean deleting all evidence immediately.
7. **Verify:** test APIs, screens, logs, exports, and test data using accounts with different privilege levels.

Suppose an error requires deep diagnostics. Operations can design an elevated-access mechanism with justification, time limit, and monitoring, instead of making full-data viewing the default. This still satisfies business needs while reducing daily exposure to sensitive data.

## 10. Practice Exercise

**Prompt.** An analytics team wants to evaluate on-time delivery rates by province over the past 90 days. Source data has columns: order ID, full name, phone number, full address, province, order timestamp, delivery timestamp, status, total amount, and courier ID. The team proposes copying the entire table to the analytics warehouse and storing it indefinitely.

Design a limited data approach, clarifying:

- Which fields and records are genuinely needed to calculate the on-time rate.
- Whether per-order data needs to be kept in the analytics warehouse or can be aggregated earlier.
- Access permissions, report exports, logs, retention, and deletion conditions.
- How to verify data accuracy without accidentally expanding processing scope.

**Reference approach.** First establish the approved definition of "on-time" and timeframe. Read only records within the relevant period and statuses; calculate metrics from province, timestamps, and relevant delivery status/conditions. Do not include full name, phone number, detailed address, or total amount in the warehouse by default if only analyzing on-time rates. Aggregation by province and time period can happen at the source or a secure processing layer, sharing only required counts afterward; check for small groups and individual inference risks. Define separate retention periods for intermediate data and reports, verify figures using test data or controlled queries, and purge intermediate copies on the approved schedule.

**Self-check question:** If dropping a field prevents accurate metric calculation, how long will you keep that field, at which layer, and for whom? If you cannot explain those boundaries, the design is not yet specific enough.

A design achieves the spirit of **limited data** when every processing flow can explain and enforce boundaries around **what data, whose data, at what granularity, for what purpose, who receives it, and for how long**. Setting these boundaries upfront reduces masking needs, curbs copying, and turns classification, masking, retention, deletion, and data protection policies into consistent decisions across the lifecycle.
