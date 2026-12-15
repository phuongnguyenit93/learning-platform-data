# Legal obligation: legal obligations and accountability in data processing

> **Chapter:** Legal Basis and Accountability  
> **Scope:** Designing data classification and minimization policies from inventory, sensitivity labeling, purpose definition, and sharing scope to masking, collection restriction, retention, deletion, and protection of logs, copies, and test data across the entire lifecycle.

## Learning objectives

After this lesson, learners can:

1. Explain **legal obligation** as a reason or, in appropriate legal frameworks, a lawful basis for processing data; distinguish it from commercial contracts and internal policies.
2. Identify the elements that must be verified before invoking an obligation: applicable regulation, obliged entity, mandatory action, necessary data, recipients, and execution timing.
3. Demonstrate that having a retention or reporting obligation **does not mean** collecting, copying, or using all data is permitted.
4. Design an `obligation → purpose → data → recipient → retention` matrix linked to classification, masking, access restrictions, and data deletion.
5. Resolve apparent conflicts between deletion requests, retention schedules, data disclosure requests, and operational needs.
6. Produce auditable evidence: source of obligation, legal/business decisions, policies, and actual control results.
7. Apply these principles to APIs, reports, logs, backups, test environments, and partner systems.

## 1. What is a legal obligation?

A **legal obligation** is a **duty imposed by a valid, applicable source of law on a specific entity**. The obligation may require the organization to record, process, preserve, or disclose certain data for a defined task. In some data protection legal systems, processing *necessary for compliance with a legal obligation to which the controller/accountable party is subject* can serve as a distinct processing ground.

Conceptual example: a business may have to retain specific records and information fields to fulfill accounting, tax, or reporting obligations under applicable regulations. That does not automatically grant permission to store all browsing history, all customer communications, or data unrelated to the records required to be kept.

The key point is to **pinpoint the exact obligation and demonstrate that each processing activity is genuinely necessary to comply with it**. Merely setting `legal_obligation=true` in a catalog does not explain which data is mandatory, who may view it, or when it may be deleted.

### 1.1. Why does this topic belong in data classification and minimization?

Across the data lifecycle, an organization often must decide:

- Is it **mandatory to collect** a particular field, or is there only a duty to retain information that has already arisen validly?
- Must the information be stored in **raw form**, as a formal record, a summary, or a reduced-granularity record?
- Does the obligation apply to **all users**, or only specific cases, products, transaction types, or subjects?
- Must data be **transferred** to an agency, receiving organization, or partner, and under what authority-verification procedure?
- Once the service purpose has ended, which data **must still be retained** under another obligation and which should be deleted?
- Do logs, caches, backups, and test data genuinely fall within the **mandatory retention scope**?

Each answer helps narrow data scope while ensuring appropriate fulfillment of the obligation.

## 2. Distinguishing legal obligation from closely related concepts

| Concept | Nature | Example | Design consideration |
| --- | --- | --- | --- |
| **Legal obligation** | Duty imposed by an applicable, valid source of law on an organization/entity | Retaining a mandatory record type under applicable law | Record source, conditions, and strictly necessary data |
| **Contractual obligation** | Commitments between parties in an agreement | A vendor asks for full customer profiles to be sent | A contract alone does not turn every vendor request into a legal obligation under this ground |
| **Internal policy** | Rules issued by the organization itself | "Keep all logs for 5 years for convenient lookup" | Must assess purpose, necessity, and applicability conditions; do not invoke as law |
| **Lawful basis** | Condition permitting processing under the relevant legal framework | Legal obligation may be a basis in certain frameworks | Not identical to purpose or having access permissions |
| **Processing purpose** | Concrete outcome to be achieved | Generating and retaining records for reporting duties | Must be specific enough to select relevant data and systems |
| **Access permission** | Capability for a role to read/modify/export data | Accounting department account | Technical permission does not prove necessity on every transaction |
| **Data disclosure request** | A request from an agency/organization/individual | Formal written request for records | Must verify ground, authority, scope, and procedure; a request is not automatically valid |
| **Legal hold / preservation** | Retaining data due to litigation/dispute or a specific duty | Pausing deletion of evidence related to a case | Must have separate scope, owner, release condition, and access controls |

An agreement between a business and a service provider may contain contractually binding clauses, yet **one must not assume** that contractual duty qualifies as a "legal obligation" basis under every data protection framework. Similarly, a business decision like "keep all data to avoid risk" does not describe a specific legal obligation.

### 2.1. Example from the GDPR framework

Under the European Union's GDPR, **Article 6(1)(c)** addresses processing necessary for compliance with a legal obligation to which the **controller** is subject. **Article 6(3)** relates to the basis in Union or Member State law, as applicable. This is an example to understand how one legal framework models the ground; you cannot apply a `GDPR_6_1_C` label to legitimize an obligation that fails those conditions.

For systems deployed in Vietnam or across multiple countries, you must assess **regulations in effect at the time of processing, territorial scope, sector, and the organization's role**. Structure, rights, retention periods, and applicability conditions may differ; do not mechanically copy a ground from the GDPR into another legal system.

## 3. Conditions to verify before invoking an obligation

An obligation is useful for design only when each of these questions can be answered:

1. **Source:** Which statute, decision, or legally binding requirement creates the obligation? What version and effective date?
2. **Obliged entity:** To which legal entity/department/role does the obligation apply? Is the organization a controller, processor, or simply a service provider?
3. **Trigger:** Which transaction type, user, jurisdiction, event, reporting period, or scenario triggers the obligation?
4. **Mandatory action:** Collecting, recording, preserving, verifying, reporting, or disclosing upon request? Do not lump these actions together.
5. **Minimum data:** Which fields are needed to perform the action; is the raw original required, or is a summary/appropriate record sufficient?
6. **Recipients and permissions:** Which authority, role, or unit may receive it; through what channel and access limits?
7. **Timing:** Start point, retention duration, end milestone, valid exceptions, and deletion conditions?
8. **Accountability:** Who approves the interpretation, who implements it, and what evidence confirms compliance?

If the source is missing or applicability conditions remain undetermined, record status `pending_legal_review` instead of definitively assigning one ground across all data.

### 3.1. Necessary for compliance does not mean useful later

Necessity must tie to the **identified obligation**. For example, a transaction recordkeeping obligation may require specific document attributes, yet does not necessarily require:

- every buyer's profile photo and date of birth;
- continuous GPS location of customers;
- full request/response bodies and access tokens in logs;
- copying entire customer profiles to test environments;
- blanket read access for every employee in the organization.

A very broad dataset may be convenient for operations while still exceeding what is necessary to fulfill the obligation.

## 4. From legal obligation to explicit processing purpose

An **obligation** is the requirement to satisfy; a **processing purpose** describes the activity and outcome to produce from data.

Insufficient description example: "Store info per law".  
Sufficiently specific description: "Retain mandatory transaction record types and required fields for the duration required by applicable regulation, in order to prepare reports and provide records under proper authority."

A purpose statement can link to an **obligation ID**, **trigger event**, **data subjects**, **processing scope**, and **retention policy**.

```text
Valid source of obligation
    -> Obliged entity and applicability conditions
    -> Mandatory action
    -> Explicit processing purpose
    -> Sufficient and necessary data
    -> Authorized users / recipients
    -> Lifecycle and termination method
    -> Verification and accountability evidence
```

A system may process the same field for multiple purposes—for instance, email for sending transaction confirmations and as a contact detail on a mandatory document in a specific case. Purposes must have **separate evaluations and lifecycles**. Do not attach "legal obligation" to an entire profile simply because a small part of the profile must be kept.

## 5. The obligation → purpose → data → retention matrix model

A reference table clarifying how data is selected:

| Attribute | Question to answer | Illustrative example |
| --- | --- | --- |
| `obligation_id` | By what code is the obligation identified? | `FINANCIAL_RECORD_KEEPING` |
| `source_reference` | Which legal source and version? | Reference to evaluated statutory text/clause |
| `applicable_entity` | Which legal entity or transaction class bears the duty? | Applicable legal entity and transaction type |
| `trigger` | When does the obligation arise? | Transaction completes and record is generated |
| `purpose_id` | Processed to produce which concrete outcome? | `RETAIN_REQUIRED_TRANSACTION_RECORD` |
| `required_records` | Minimum required documents/fields? | Fields actually prescribed or needed for the record |
| `sensitivity` | Which sensitivity category does the data belong to? | Label per internal taxonomy |
| `recipient` | Who may access/receive under what conditions? | Authorized finance role; valid recipient upon verified request |
| `retention_rule` | Duration calculation rule, retention period, and exceptions? | Rule approved by responsible function |
| `deletion_action` | What happens once processing is no longer needed? | Delete, minimize granularity, or retain under valid exception |
| `owner` / `reviewed_at` | Who is accountable and when was it last reviewed? | Obligation owner; review date |
| `evidence_ref` | What evidence supports the decision? | Assessment record ID and control check ID |

Do not store full personal records inside the matrix just to show which category a field belongs to. Metadata on field names, rationale, sources, and evidence references is usually sufficient for governance.

### 5.1. Example YAML policy metadata

This is an **illustrative structure** for discussing design. It is not an executable config file for an engine and does not represent the law of any specific country.

```yaml
obligation_id: FINANCIAL_RECORD_KEEPING
obligation_state: legal_review_required
source_reference: "REGULATION-REFERENCE-TO-BE-CONFIRMED"
applicable_to:
  entity: "relevant_legal_entity"
  transactions: "qualifying_transactions_only"
purpose:
  id: RETAIN_REQUIRED_TRANSACTION_RECORD
  description: "Retain mandatory records for a confirmed obligation"
data:
  required_fields_ref: "approved_record_schema"
  classification_ref: "transaction_record_classification"
recipients:
  - role: "authorized_finance"
    condition: "assigned_accountability_task"
retention:
  policy_ref: "approved_record_retention_schedule"
  trigger: "defined_record_event"
  exception_review: true
controls:
  prevent_reuse_for_unrelated_analytics: true
  exclude_raw_record_from_debug_logs: true
  prohibit_unreviewed_production_copy_to_test: true
accountability:
  owner: "finance_and_legal_reviewers"
  status: "pending_confirmation"
```

When source and validity remain unconfirmed, preserving a pending-review status is more important than filling in guessed numbers of years or statutory clauses.

## 6. End-to-end example: orders, records, and shipping

Suppose a commerce platform handles three activities:

1. **Delivery** for orders of physical goods.
2. **Issuing and retaining transaction records** under an applicable obligation.
3. **Aggregating order counts by region** for operational reporting.

Each activity has its own purpose and dataset:

| Activity | Potentially sufficient data | Why it may fit | Should not pass by default |
| --- | --- | --- | --- |
| Delivery | Order ID, recipient name, sufficient delivery address; contact if conditional | Performing parcel delivery | Full browsing history, demographic data |
| Retaining mandatory records | Record fields required by the applicable obligation source | Fulfilling a confirmed obligation | Raw shipping payloads, login tokens, unrelated support chat |
| Regional statistics | Region code, timestamp, aggregated figures | Capacity planning | Full names, phone numbers, exact street addresses of all buyers |

Mandatory record fields must be determined **from the genuinely applicable obligation**, not inferred from this example. A field appropriate for delivery is not automatically mandatory in an accounting record and vice versa.

### 6.1. Separating obligation-serving data from broad profiles

A normalized record-retention dataset can be designed with its own access permissions and retention schedule. Only records/fields confirmed as needed for the obligation flow into this path.

```mermaid
flowchart LR
    A[Order created] --> B[Delivery service]
    A --> C[Confirmed-obligation record flow]
    A --> D[Regional statistics]
    B --> E[Carrier partner receives approved fields]
    C --> F[(Record store with retention and authorization)]
    D --> G[Aggregated reports]
    A --> H[Logs with schema and minimal diagnostic data]
```

Once an order completes, certain fields may no longer be needed for delivery, whereas other record entries may continue to be retained under a valid obligation. Manage **the exact records and copies that must be kept**, rather than extending the entire table's lifecycle just because another purpose remains active.

### 6.2. Retaining the right amount of data

If the system only needs a record ID, issue date, and prescribed elements, dumping the full `Customer` entity is a design flaw. With ORMs and databases, use explicit projections/data contracts and avoid `SELECT *` or serializing entire entities into the record archive.

Illustrative boundary pseudocode:

```text
eligible = applicabilityPolicy.applies(transaction, legalEntity)
if eligible:
    approvedFields = obligationCatalog.getRequiredFields(obligationId)
    record = projectAndValidate(transaction, approvedFields)
    retainedRecordStore.save(record, retentionRuleId)
else:
    skipLegalObligationRetentionForThisPurpose()
```

This logic illustrates only the relationship; production implementation requires defining exact rules, timing, permissions, and error handling. A rule returning `false` does not automatically permit deleting data if another valid purpose/obligation remains.

## 7. Which data is needed and at what granularity?

An obligation may prescribe exact fields, document types, record templates, or solely reportable outcomes. Granularity must be assessed from the applicable source.

| Question | Adjustment example |
| --- | --- |
| Is direct personal information needed? | If a report only needs totals, prefer aggregated figures unless the obligation requires detailed records |
| Is a document scan needed or a verification status? | Store scans only when genuinely required or separately grounded with appropriate controls |
| Is full history needed or only a reporting period? | Select the exact period and record type instead of pulling everything |
| Must unprocessed data be kept? | If a validated record suffices, limit retaining raw requests or temporary copies |
| Must recipients be specified? | Grant access only to functions/parties authorized to receive under concrete conditions |
| Must test data also be identifiable? | Usually synthetic data works; do not conflate test environments with record-keeping obligations |

For fields that are **genuinely mandatory yet sensitive**, the solution combines strictly scoped collection with protective controls: classification, restricted permissions, appropriate encryption, display masking, auditing, and governed retention periods.

## 8. Legal obligation and data classification

Labels can carry multiple independent attributes:

| Metadata dimension | Example | Meaning |
| --- | --- | --- |
| `data_category` | `transaction.financial` | Which category the data belongs to |
| `sensitivity` | `confidential` | Protection tier under internal taxonomy |
| `purpose_id` | `RETAIN_REQUIRED_TRANSACTION_RECORD` | Activity using the data |
| `legal_basis_ref` | `obligation_registry:FINANCIAL_RECORD_KEEPING` | Reference to verified obligation record |
| `retention_rule` | `finance_record_schedule` | Conditional retention/deletion schedule |
| `allowed_recipients` | `authorized_finance` | Conditional recipients |
| `classification_state` | `confirmed` / `pending_review` | Confidence and status of decision |

A `legal_basis_ref` label alone does not prove the regulatory source remains in force or applies to a given record. When conditions change, the system must re-evaluate against the **exact user, transaction type, timestamp, and jurisdiction**.

### 8.1. Labeling a legal ground does not permit changing purpose

A record retained to comply with a legal obligation is not automatically cleared for reuse in **marketing, behavioral analytics, model training, or product experimentation**. New activities must be evaluated separately for purpose, processing conditions, and necessary data level.

Even when a system has database access, a report export function should receive only the fields needed for that report. **Permissible retention does not make every downstream use permissible.**

## 9. Legal obligation and data access and sharing

Three cases must be distinguished:

1. **Internal staff using data to fulfill the obligation:** grant permissions by task, asset, and processing state.
2. **Recipients designated by law or identified through valid procedure:** verify request, authority, scope, timeframe, transmission channel, and disclosure evidence.
3. **Third parties providing technical services:** a processing contract or support function does not automatically entitle them to receive all information; restrict field sets and purposes.

If a letter asks for "all customer information", do not treat that request as a technical instruction to immediately run `SELECT *`. Competent functions in the organization must verify the legal ground, legal scope, subjects, timeframe, proportionality/validity of the request, and approval workflow.

### 9.1. Controlled data disclosure workflow model

```mermaid
flowchart TD
    A[Receive reporting/data disclosure request] --> B[Verify source and authority]
    B --> C[Cross-check obligation, subjects, timeframe, and scope]
    C --> D{Is request valid and sufficiently detailed?}
    D -->|No| E[Escalate for review or request clarification]
    D -->|Yes| F[Select exact matching records and necessary fields]
    F --> G[Authorized approver signs off per workflow]
    G --> H[Transmit over controlled channel]
    H --> I[Record minimal evidence of decision and scope]
```

Audit evidence should record **request ID, verified basis, approver, data categories, timestamp, recipient, and outcome**, rather than duplicating entire personal profiles into the audit log.

## 10. Retention obligations and deletion requests

A deletion request should not be handled by either extreme: **deleting everything immediately regardless of obligations** or **rejecting everything because "we must keep per law"**.

Evaluate per data group, purpose, and obligation source:

- Which fields are needed for the identified obligation, in which records, and for how long?
- Has the original service purpose ended?
- Is there a retention exception permitted/required by applicable law?
- Can **use be restricted** during mandatory retention?
- Which data in caches, analytics copies, test systems, and logs **does not belong to the mandatory retention scope**?
- When the retention condition expires, how are deletion/minimization and copy verification triggered?

Workflows for handling data subject rights and exceptions depend on the applicable legal framework. **Never declare that all deletion requests must be granted or all are exempt** without verifying the grounds and data categories.

### 10.1. Separating data by retention need

Suppose:

- A mandatory document record must continue to be kept.
- Phone numbers in the delivery cache are no longer useful.
- Operational dashboard interaction histories exceed what is necessary.
- A production copy in test has no valid reason to persist.

The answer can be **retain the record strictly within scope, narrow access permissions, and prohibit out-of-purpose use**, while **deleting or minimizing copies no longer needed**. There is no need to extend one retention period across every piece of data tied to the order.

## 11. Retention and exception records

A retention schedule can be accurate only when it specifies:

| Element | What must be recorded |
| --- | --- |
| **Source** | Verified regulation/obligation and version |
| **Scope** | Record types, transactions, subjects, and affected systems |
| **Start trigger** | Event starting the clock, e.g., record issuance or period close |
| **Duration** | Specific rule approved after evaluation, not a default guess |
| **Exceptions** | Active holds, disputes, or other valid remaining obligations |
| **Final action** | Delete, reduce granularity, archive, or disable access under conditions |
| **Copies** | Databases, export files, caches, DLQs, logs, backups, test environments |
| **Evidence** | Execution logs, verification results, and accountable owner |

### 11.1. Legal holds are not infinite retention

When a valid hold applies to a matter, the system must record: **matter ID, affected records/assets, authorized requester, rationale, effective date, release condition, and access permissions**. Keep scope narrow; avoid freezing entire data stores for a narrow claim.

Once a hold ends, evaluate any other still-valid retention schedules before deleting. Do not default to deleting everything immediately or extending retention indefinitely.

### 11.2. Backups and recovery

A system may not be able to edit/delete individual records inside immutable backups immediately. That does not mean backups may be kept arbitrarily; define a separate lifecycle, restrict who can access them, define backup expiry destruction workflows, and design how to **prevent expired or restricted data from re-entering active systems after restore**.

When invoking a retention obligation, distinguish **mandatory document records** from full-system backups containing lots of unrelated data. Invoke the obligation only for the portion genuinely in scope.

## 12. Legal obligations do not legitimize excessive logging

A system may need auditing to prove data disclosures, transaction processing, or access controls. However, an audit purpose **does not automatically require storing raw bodies of every request/response**.

Example record-check event log:

```json
{
  "event": "record.access.authorized",
  "recordRef": "DOC-DEMO-001",
  "actorRole": "finance_reviewer",
  "obligationRef": "FINANCIAL_RECORD_KEEPING",
  "decision": "ALLOW",
  "correlationId": "CORR-DEMO-017",
  "occurredAt": "2026-01-01T08:00:00Z"
}
```

This is only synthetic example data and a log model. Fields like `recordRef` or `correlationId` may still link to individuals, so they require appropriate access controls and retention.

| Secondary source | Common pitfall | Control direction |
| --- | --- | --- |
| Application logs | Logging bodies with full identifiers/documents | Event schema allowlist; drop unnecessary values |
| API gateway / proxy | URLs, query strings, tokens in access logs | Avoid sensitive info in URLs; limit headers/logs |
| APM / tracing | Span attributes or baggage containing PII | Use only necessary diagnostic metadata |
| Error tracking | Exception messages echoing raw user data | Standardize error codes; do not echo input data |
| DLQ / retries | Storing multiple payload copies for long periods | Minimize fields and TTL; restrict replay |
| Export files | Saving complete profiles when only a summary list is needed | Obligation-scoped projection, permissions, and expiry |
| Test data | Copying production records for testing | Synthetic data or specially reviewed exception process |

If a regulation genuinely requires keeping specific audit records, define what must be retained per that regulation; do not turn auditing into an excuse to collect arbitrary unrelated data.

## 13. Test data, analytics, and other purposes

### 13.1. Test environments

An obligation to keep production records does not mean copying real records into dev/test. A test suite typically only needs **synthetic data matching structure and business edge cases**.

If real data must be used for an approved reason, evaluate the separate testing purpose, de-identification scope, access permissions, copies, logs, time limit, and deletion conditions. Replacing names with fake ones while retaining linkable attributes **does not necessarily create anonymous data**.

### 13.2. Analytics and reporting

A report requiring only monthly transaction counts can use aggregated data. If a regulation or valid business need requires granular records, document the rationale and matching permissions. Do not use the existence of a mandatory record store as grounds to build marketing pipelines or train models across the entire store.

### 13.3. Data processing partners

Hosting, backup, or document-processing providers may assist in fulfilling an obligation. Determine **roles, processing contracts, permitted fields, storage regions, operational permissions, retention durations, and return/deletion procedures at contract end** depending on applicable conditions.

## 14. Accountability: proving processing complies with the obligation

**Accountability** in this context is the ability to state clearly **who made the decision, based on which source, which policy was applied, and what evidence proves the system operates within scope**.

Useful evidence includes:

1. Obligation assessment record, source and applicability scope, date, and approver.
2. Purpose catalog and mapping table from record types/fields to mandatory activities.
3. Sensitivity labels, data owners, access permissions, and recipient lists.
4. API/event/export contracts and purpose-aligned field allowlists.
5. Retention configs, exceptions, rule versions, and job execution outputs.
6. Data disclosure workflow with basis verification, approvals, and scope logging.
7. Positive/negative tests for logging, masking, deletion, and backup restore.
8. Change records whenever legal sources, business rules, data sources, or partners change.

To keep accountability records from introducing new risk, record only **evidence sufficient to trace decisions**, rather than attaching raw data copies to every ticket, dashboard, or audit pipeline.

### 14.1. Suggested role allocation

| Role | Typical responsibilities |
| --- | --- |
| **Legal / compliance** | Verify sources, applicability scope, exceptions, and legal changes |
| **Business owner** | Interpret operational steps, which records need retention/reporting, and triggers |
| **Data owner / data steward** | Link inventory, classification, purpose labels, and ownership |
| **Security / privacy** | Review permissions, sharing, data protection, and drift |
| **System engineers** | Implement schemas, policies, egress, retention, and testability |
| **Operations** | Monitor jobs, backups, logs, disclosure requests, and exception states |

Each obligation should have someone accountable for final confirmation; role splits may vary across organizations.

## 15. Handling regulatory changes or uncertainty

A legal source may be amended, replaced, repealed, or applied differently across transaction classes. Therefore, treat obligations as **versioned metadata with effective dates**.

Update workflow:

1. Monitor official sources and identify new/changed regulations.
2. Check effective dates, transition scope, obliged entities, data categories, and retention requirements.
3. List purposes, schemas, policies, retention rules, permissions, logs, and partners linked to the old obligation.
4. Assess whether to add/remove collected fields, adjust forms, change retention durations, or handle existing records.
5. Approve changes through competent functions, version metadata, and update tests.
6. Reconcile actual configs/data paths against new decisions and track drift.
7. Retain point-in-time decision evidence to explain how rules applied to historical records.

When a source is unclear, do not fabricate grounds, clauses, or retention periods. You may **temporarily restrict access or data exports proportional to risk** while awaiting review, provided the specific choice aligns with obligations and system continuity.

## 16. Testing accurate obligation scope

A test case can verify that the system keeps the right records without expanding scope to unrelated stores.

```text
Given:
  - a transaction confirmed as triggering a record-retention obligation
  - the system holds additional delivery attributes and customer info
When:
  - the transaction completes and the record-retention workflow runs
Then:
  - only mandatory fields in approved_record_schema are saved
  - read access is granted only to roles/recipients with matching duties
  - sensitive values are not additionally logged to application logs or traces
  - retention is bound to the corresponding event, policy, and exceptions
  - caches/test/exports do not automatically inherit the record's retention period
  - minimal evidence exists to verify the workflow executed
```

Additional cases to include:

| Scenario | Expected outcome |
| --- | --- |
| Transaction outside obligation scope | Do not attach this obligation's retention policy; evaluate other purposes if any |
| New field appears in source profile | Do not auto-expand record set; trigger a review request |
| Unauthorized person tries to view archive | Access denied or handled per policy, with appropriate audit |
| Disclosure request lacks authority details | Do not export data; route to clarification/verification |
| Deletion request arrives while partial obligation remains | Evaluate per dataset, keep strictly necessary subset, handle the rest |
| Legal hold ends | Check other retention schedules, lift hold, and apply appropriate action |
| Deletion job fails or old backup restores | Detect drift, inspect/remediate, prevent expired data reuse |
| Developer enables debug log dumping full records | Tests/monitoring detect and fix configuration |
| Production dataset proposed for test | Require synthetic data or separate review if genuinely necessary |
| Legal source or effective date changes | Trigger policy version review and impact assessment on records |

A metric like "100% of records labeled legal obligation" does not prove compliance. You must verify **accurate scoping of labels, accurate runtime fields, appropriate durations, and no excessive duplication along secondary paths**.

## 17. Common mistakes

**Mistake 1 — "Law requires keeping data" without identifying the source.**  
Reference the regulation, entity, record type, and applicability conditions; if grounds are missing, escalate for review rather than tagging `legal_obligation` across every field.

**Mistake 2 — Confusing legal obligations with a partner's contractual demands.**  
A vendor clause asking for extra data does not automatically become a "legal obligation" basis across every framework. Assess necessity and legal conditions separately.

**Mistake 3 — An obligation applies to a set of documents, yet the whole customer profile is kept intact.**  
Separate projections, permissions, and retention per data group; excess fields do not become necessary merely by sitting in the same row.

**Mistake 4 — Retention obligation means every employee can view the records.**  
Permissions must align with duties, status, and asset type. A duty to retain does not broaden user scope or usage purposes.

**Mistake 5 — Using an obligation as an excuse to log raw bodies or copy to test.**  
Auditing, debugging, and testing are distinct activities; assess sufficient data levels for each.

**Mistake 6 — Rejecting every deletion request with "we must keep by law".**  
Identify the exact subset requiring retention, schedule, and corresponding rights/handling; unneeded portions may need deletion or minimization under applicable law.

**Mistake 7 — Setting one default retention period across all countries and records.**  
Effective dates, document types, start triggers, and exceptions can vary. Never make a guessed number the system-wide standard.

**Mistake 8 — Deleting from the primary DB and assuming the lifecycle is over.**  
Inspect exports, caches, DLQs, logs, archives, backups, and test systems; control copies that survive or return after restore.

**Mistake 9 — Policy docs are approved so runtime checks aren't needed.**  
Schemas, events, logging, partner APIs, and jobs evolve. Runtime reconciliation and testing provide evidence that policies remain effective.

## 18. Case study exercise with guided solution

An electronics retailer stores: `order_id`, `invoice_ref`, `buyer_name`, `delivery_address`, `recipient_phone`, `product_items`, `payment_reference`, `support_chat`, and `web_activity`. The accounting team says "we must keep transaction records per regulations", then asks the app to store **all fields above for 10 years** in the database, send monthly CSVs to an archival vendor, and keep an intact production copy in staging for bug investigation. When buyers ask to delete their info, operations plans to refuse everything.

**Task:** Identify what has not been substantiated; propose an auditable design that fulfills genuine obligations while minimizing data.

### Guided solution

1. **Verify the obligation.** Ask legal/compliance to document the applicable regulatory source, document types, legal entity, qualifying transactions, effective date, retention clock start trigger, and exceptions. Do not accept "10 years" as a valid parameter merely because accounting proposed it.
2. **Separate purposes.** Delivery, mandatory recordkeeping, customer support, bug investigation, and behavioral analytics are distinct activities requiring separate purposes/conditions.
3. **Define an approved record schema.** Select only fields confirmed as needed to issue/retain mandatory records; `support_chat` and `web_activity` do not automatically fall under the obligation just because they exist in the system.
4. **Classify and control access.** Label identifying/transaction fields by sensitivity; restrict who can view records and control access to raw profiles.
5. **Assess the storage partner.** If using an external processor, clarify roles, data types they need, sharing terms, protections, and contract termination; do not export broader CSVs than needed.
6. **Handle staging.** Use synthetic data suited for investigation; cases genuinely needing real data require approved justification, permissions, scope, de-identification level, and time limit.
7. **Design separate retention.** The record store uses its confirmed rule. Delivery caches, logs, backups, exports, and support chats follow purpose-specific schedules; do not raise everything to the same retention period.
8. **Handle deletion requests.** Evaluate each data group: subsets still under retention duty are handled under appropriate exceptions with restricted use; subsets without remaining purpose/duty follow applicable deletion or minimization rules.
9. **Define evidence.** Store obligation source records, schemas, permissions, sharing decisions, job results, and copy reconciliations; do not copy raw personal values into audit tickets.
10. **Test before deployment.** Verify transactions inside/outside obligation scope, new fields, log errors, exports, backup restores, and deletion requests with exceptions.

### Self-check questions

1. Why does a contractual clause not automatically become a "legal obligation" across every data protection framework?
2. When a field must be retained due to a legal obligation, can another department reuse it for marketing?
3. If an obligation requires keeping records, what must you do to justify each chosen field and retention period?
4. When receiving a request from an external authority, what must be verified before exporting data?
5. Why does retaining a mandatory record not grant the right to keep tokens, raw logs, and test copies indefinitely?
6. How does a legal hold affect deletion jobs and when must the hold be lifted?
7. When laws or applicability conditions change, which metadata and runtime controls must be re-evaluated?

## 19. Key takeaways

A **legal obligation** must be a duty with an **identifiable source, obliged entity, trigger conditions, and mandatory action**, evaluated under the genuinely applicable legal framework. Even when used as a processing ground, you must still prove **clear purpose, necessity, sufficient yet non-excessive data, appropriate recipients, and a controlled lifecycle**.

In a data classification and minimization system, an effective workflow is **record the obligation in an owned catalog → map to record types and data fields → enforce via dedicated schemas, permissions, and retention → protect logs/copies/tests → verify through operational outcomes**. Accountability is created by consistency among the legal source, design decisions, and the data actually existing at runtime.
