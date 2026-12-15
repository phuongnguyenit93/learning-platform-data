# Finding Data Across Multiple Systems

A learner submits a request: “Tell me what data the platform stores about me.” Support opens the profile table, finds an email and name, and replies that only those two fields exist. Yet that same learner also has assignments in object storage, quiz results in a separate service, interaction logs in the analytics warehouse, support tickets, queued events, and data sent to a notification vendor. **Finding one valid record does not mean you found all data relevant to the request.**

This lesson belongs to the **Request Intake and Handling** chapter of the **SECURITY_DATA_PROTECTION_PRIVACY** module. Its focus is **cross-system personal data discovery** to fulfill data subject rights: access, provision, rectification, restriction, objection, erasure, and other rights under applicable law. It connects with processing purposes, minimization, transparent notices, *Privacy by Design*, sharing governance, retention, and privacy impact assessments.

> **Principle:** To fulfill a rights request, you must first know **where data may reside and which keys link it to the subject**. Searches must be **person-accurate, scoped, cover all relevant destinations, backed by evidence, and avoid creating unnecessary copies of personal data**. “No results found” is meaningful only when you know **which sources were searched, how, and with what limitations**.

## 1. Learning Objectives

After this lesson, you can:

1. Explain why querying a single database is insufficient for rights requests in distributed architectures.
2. Define search scope by **subject, right, processing purpose, activity, system, recipient, timeframe, and applicable law**.
3. Use data inventories, data-flow diagrams, and data lineage to plan data discovery.
4. Resolve multiple identifier types: account ID, student ID, external ID, tenant-scoped ID, legacy email, pseudonym, session, and linkage keys.
5. Design scoped queries across databases, object storage, search indexes, events/logs, warehouses, and unstructured data.
6. Distinguish between found, retrievable, relevant, in-scope for fulfillment, and permissible to disclose.
7. Coordinate connectors and vendors, handling retries, snapshots, reconciliation, and evidence.
8. Spot scope gaps, false negatives, cross-subject ID collisions, and risks in derived data.
9. Build multi-system tests and completion criteria without making unfounded claims of absolute coverage.

## 2. Why Does One Person’s Data Live in Multiple Places?

In an online learning platform, each feature may maintain its own store:

| Processing Activity | Where Data May Appear | Typical Linkage Keys |
| --- | --- | --- |
| Enrollment | Identity DB, Enrollment DB, email service | `accountId`, `studentId`, `email` |
| Learning & submissions | Learning DB, object storage, grading service | `studentId`, `submissionId` |
| Notifications | Notification DB, queue, mail provider | `recipientId`, `email`, `messageId` |
| Support | Helpdesk SaaS, ticket storage, attachments | `ticketId`, `requesterId` |
| Progress analytics | Event bus, ETL, warehouse, BI, feature store | `eventSubjectId`, `pseudonymId` |
| Anti-fraud | Auth logs, alert systems, devices | `accountId`, `sessionId`, `deviceId` |
| Payments | Payment provider, invoices, ledgers | `customerId`, `transactionId` |
| Marketing (if applicable) | CRM, mailing lists, marketing SDKs | `contactId`, `email`, `advertisingId` |

Data is not merely **copied**—it is also **transformed**: email → recipient ID; learning events → completion rates; submissions → grades; activity history → predictive labels. A map listing only origin sources while ignoring derived data causes incomplete discovery.

### 2.1. Three Distinct “Not Found” Situations

- **No data at checked destination:** connector worked, query scope was accurate, and zero matches returned.
- **Cannot determine whether data exists:** target unreachable, insufficient filters, missing linkage key, or vendor unresponsive.
- **Out of scope for the specific request:** data exists, yet the right, data category, or legal conditions require analysis before providing or acting on it.

Never collapse all three into `not_found` and close the case.

## 3. Discovery Is Exploration, Not a Fulfillment Decision

A user request might state:

- “Let me see data about me.”
- “Where is my old email stored so I can fix it?”
- “Delete my data when I close my account.”
- “Stop using my study progress for ads.”
- “Why does the partner school have my grades?”

Identical search findings can lead to **different actions**:

| Stage | Question to Answer | Example |
| --- | --- | --- |
| **Discovery** | Where might relevant data reside? | Records exist in `learning_db` and CRM |
| **Identity matching** | Does the record belong to this exact person? | Mapping `studentId` to `accountId` |
| **Scope assessment** | Which data relates to the requested right? | One ticket contains three people’s data |
| **Legal/policy assessment** | Do exceptions or conditions apply? | Invoices required to be retained under separate duty |
| **Execution** | View, edit, restrict, delete, or notify recipients? | Erase marketing purpose, keep valid records |
| **Reconciliation** | Can outcomes be proven? | DB updated; vendor still pending |
| **Response** | What should we tell the subject? | Scoped results and reasoned exceptions |

**Finding data never equals permission to publish or delete it immediately.** Handlers must check permissions, identity, third-party data, and applicable limits.

## 4. Starting from the Request: Subject, Right, and Scope

Before querying dozens of systems, define a **search scope**:

| Attribute | Must Determine | Example |
| --- | --- | --- |
| Subject | Which individual exercises the right? | Learner with verified reference ID |
| Representative | Is there a valid authorized agent? | Parent/representative under applicable conditions |
| Request type | Access, provision, edit, delete, restrict… | `access` |
| Activity scope | All related activities or one purpose? | Only `marketing_personalization` |
| Organizational scope | Which controlling entity and tenant? | Platform A / training org B |
| Time window | Are time conditions relevant? | Account lifetime since signup |
| Governing law | Which regulations actually apply? | Evaluated by jurisdiction and activity |
| Verification assurance | Sufficient to search/disclose or edit? | Verified prior to export |
| Reply channel | Secure delivery method | Authenticated user portal |

### 4.1. Verify Before Sensitive Actions

Someone knowing only another learner’s email must never download all grades, submissions, or support history of that learner. To protect privacy:

- Use the **verified user’s** identifier; never trust raw `studentId` values supplied by the client.
- Separate permission to **search internal metadata** from permission to **read contents or disclose data**.
- Apply verification proportionate to risk; avoid demanding sensitive ID scans for simple requests.
- Where the requester no longer has an account, provide a suitable alternative verification workflow.
- For children or representatives, assess authority and scope under applicable law.

Verification acts as a safety gate, never as an arbitrary barrier blocking intake.

## 5. Data Inventory, Data Map, and Lineage: The Planning Trio

These three artifacts answer distinct questions:

1. **Data inventory:** Which datasets does the organization hold, in which systems, under which owners?
2. **Data-flow map:** How does data move from source to destination, across which parties, for which purposes?
3. **Data lineage:** Which sources and transformations produced a derived field or table?

Example diagram:

```mermaid
flowchart LR
    U["Learner"] --> W["Learning Web"]
    W --> ID[("Identity DB")]
    W --> L[("Learning DB")]
    L --> O["Object Storage: submissions"]
    L --> E["Event Bus"]
    E --> A["ETL / Stream Processor"]
    A --> WH[("Analytics Warehouse")]
    WH --> BI["Dashboard / Derived Score"]
    ID --> N["Email Provider"]
    ID -. "If present & permitted" .-> C["CRM"]
    L --> T["Support Ticket Service"]
```

For a learning-data request, searching only `Learning DB` falls short. Trace `Event Bus → ETL → Warehouse → Dashboard`, check submission files in object storage, and check whether partners received copies.

### 5.1. Minimum Metadata Each System Should Provide

| Field | Purpose |
| --- | --- |
| `systemId` | Stable system identifier |
| `owner` | Technical/business accountable owner |
| `purposeIds` | Associated processing activities |
| `dataClasses` | Data classes likely present |
| `subjectLookupKeys` | Supported subject lookup keys |
| `tenantBoundary` | How data is partitioned |
| `lineageLinks` | Upstream sources and downstream targets |
| `searchConnector` | Safe query method |
| `retentionRuleRef` | Retention period/criteria |
| `rightsActions` | Supported rights/operations |
| `recipientRole` | Processor, independent controller, or relevant role |
| `lastVerifiedAt` | Last reconciliation against live system |
| `evidenceRef` | Audit evidence and verification version |

Never build a catalog solely from outdated architecture diagrams. **Stale maps are a leading cause of missed data during discovery.**

## 6. Building an Identity Key Graph (*Identity Resolution*)

One individual can carry many identifiers:

- `accountId` in Identity Service;
- `studentId` in Learning Service;
- `enrollmentId` per course;
- `externalLearnerId` from a partner school;
- `paymentCustomerId` at payment processors;
- `supportRequesterId` at helpdesk;
- `recipientId` at email providers;
- `analyticsPseudonymId` in the warehouse;
- **current or historical** emails and phone numbers.

When searching, never run only `WHERE email = currentEmail`. Learners change emails, multiple people share contact addresses, and legacy records retain earlier emails.

### 6.1. Which Keys Are Trustworthy?

| Key Type | Utility | Limits / Risks |
| --- | --- | --- |
| Immutable internal person + tenant ID | Exact lookup within defined boundary | Can break if poorly designed, reused, or mislinked |
| Account ID | Reliable for account-bound data | One person can hold multiple accounts |
| Enrollment ID | Locates data for one enrollment | Does not span full profile |
| External ID | Links to processors/partners | Requires managed mapping, owner, and contract |
| Email | Human-readable, useful secondary key | Changes, duplicates, aliases, shared, or recycled |
| Phone number | Assists verification/lookup | Reassigned across owners; not globally unique |
| Device/cookie ID | Detects specific event telemetry | Shared devices, rotates over time |
| Pseudonym ID | Locates linkable records | Not anonymized data |
| Name & birth date | Supports manual review when appropriate | High collision rate; wrong-person risk |

**Safety rule:** Use verified canonical keys and **governed joins**. Never assume “two records with the same name belong to the same person,” and never conclude “different emails mean unrelated records.”

### 6.2. Controlled Mapping Table

```yaml
subjectRef: verified-subject-demo
tenantScope: learning-tenant-A
aliases:
  - systemId: identity_service
    keyType: account_id
    valueRef: secure-key-ref-001
    confidence: verified
  - systemId: learning_service
    keyType: student_id
    valueRef: secure-key-ref-002
    confidence: verified
  - systemId: email_provider
    keyType: recipient_id
    valueRef: secure-key-ref-003
    confidence: validated_mapping
  - systemId: analytics
    keyType: pseudonym_id
    valueRef: secure-key-ref-004
    confidence: requires_lineage_check
mappingVersion: 12
lastVerifiedAt: "YYYY-MM-DD"
```

Here `valueRef` is a **fictional pointer to a protected key**, not advice to dump raw IDs and emails into a readable YAML file. Mapping tables themselves enable re-identification and require strict access controls, encryption where appropriate, auditing, and retention.

## 7. Link Confidence: Avoiding Wrong-Person Merges

An identity link needs **source, method, and confidence**. Examples:

- **Verified:** key issued by a trusted identity system with controlled mapping.
- **Validated:** external ID reconciled through a verified relationship.
- **Candidate:** legacy email or namesake that might match without sufficient proof.
- **Unresolved:** missing data or conflicting attributes.

During discovery, you may **record candidates** within authorized investigation scope, yet never include candidate data in user exports or delete candidate records simply because they “look likely.”

### 7.1. Example Incident from Identity Confusion

Learners A and B once shared a family contact email. Analytics holds events tagged with that email but no student ID. Querying all events by email and exporting to A leaks B’s data.

Appropriate handling:

1. Confirm A’s account/student IDs within tenant scope.
2. Check whether event sources carry timestamped user-level mappings.
3. Classify unverified events as `unresolved`.
4. Neither disclose nor act on others’ events; investigate within authorized bounds.
5. Document evidence limitations in the review log instead of pretending discovery was complete.

## 8. Building a Search Plan from the Data Graph

From the map and identifier set, produce a **search plan** listing mandatory targets, lookup methods, risks, and verification rules.

| Plan Component | Example |
| --- | --- |
| `requestId` | `DSAR-EXAMPLE-2026-006` |
| `subjectRef` | Verified internal reference ID |
| `rightsScope` | Access to learning and account data |
| `systemsToCheck` | Identity, Learning, Object, Support, Warehouse, Email |
| `lookupMethod` | Verified ID → mapping → approved query |
| `timeScope` | Scope matching request and law |
| `expectedDataClasses` | Profiles, grades, submissions, tickets, events |
| `evidenceLevel` | Query outcome, row count, version, intent |
| `responseFormat` | Decided only after scope/exception assessment |
| `fallback` | Controlled investigation if mapping is missing or connector fails |

### 8.1. Beyond a Flat List of Systems

A thorough search plan includes **derived data paths**:

```text
account_id
  ├─ student_id -> enrollments -> submissions -> object files
  │                        └-> assessments -> certificates
  ├─ support_requester_id -> tickets -> attachments
  ├─ analytics_subject_id -> events -> features -> reports
  ├─ notification_recipient_id -> message history
  └─ payment_customer_id -> payment transactions
```

Actual paths depend on the platform. Never mark a branch “checked” if no connector or retrieval method exists for it yet.

### 8.2. Scoping by Purpose

If a learner only asks to stop using data for **marketing**, you still must find every store, job, and recipient serving marketing. You may not need to extract full essay contents for every operation, yet you must check whether submission data was copied **into marketing pipelines**. This supports **minimizing data exposure** during rights fulfillment.

## 9. Minimal, Safe, Verifiable Discovery Principles

Searching data for privacy compliance is itself a **processing activity**. If operations dump entire databases and support files onto a shared laptop, “finding data” elevates risk.

Prioritize:

1. **Search metadata first:** existence/non-existence, data classes, paths, record counts, timestamps, and reference IDs.
2. **Separate search rights from read rights:** connectors return locators/counts; authorized handlers retrieve contents only post-assessment.
3. **Query by verified ID:** enforce exact tenant/unit, purpose, and permission bounds.
4. **Limit returned columns:** never run `SELECT *` to check existence when keys and counts suffice.
5. **Never log payloads:** store status outcomes and controlled check evidence.
6. **Govern temp files:** encryption, access controls, TTL deletion, copy/export limits.
7. **Reconcile with evidence:** record where you searched, with which connector/query version, and status.
8. **Track blind spots:** unstructured files, secondary environments, recipients, and legacy tools.

A query returning zero rows **never proves no data exists in unchecked stores**.

## 10. Structured Databases: Querying with Exact IDs and Tenants

In relational databases, enforce **parameterized queries and backend scope checks**. Educational PostgreSQL example:

```sql
-- Step 1: metadata lookup by verified student ID.
SELECT
    enrollment_id,
    course_id,
    created_at
FROM enrollments
WHERE tenant_id = :authorized_tenant_id
  AND student_id = :verified_student_id
ORDER BY created_at;

-- Step 2: locate submissions via verified relational keys.
SELECT
    s.submission_id,
    s.object_storage_key,
    s.submitted_at
FROM submissions AS s
JOIN enrollments AS e
  ON e.enrollment_id = s.enrollment_id
 AND e.tenant_id = s.tenant_id
WHERE e.tenant_id = :authorized_tenant_id
  AND e.student_id = :verified_student_id;
```

**Technical notes:**

- `:authorized_tenant_id` and `:verified_student_id` must derive from trusted backend state, never raw URL inputs.
- A returned `object_storage_key` is a **locator**, not a file ready for immediate disclosure.
- If a table lacks `tenant_id`, verify ownership via another relational key/permission rather than inventing fake predicates.
- For access/export rights, run subsequent checks for third-party data, permissions, and exceptions.
- Distributed systems may hold data in soft-delete, audit, versioned history, or archive tables; whether to search them depends on request scope and law.
- Avoid full-table scans by email or wildcards when verified keys and proper indexes exist.

### 10.1. Checking Multi-Versioned Data

`student_profiles` may hold only the current email, history tables hold prior emails, and event tables preserve values at emission time. Querying solely by current email misses older records. Traverse **relationships from subject ID and versioned mappings** instead of treating current email as the sole identifier.

## 11. Object Storage, Attachments, and Unstructured Data

Not all personal data lives in structured columns. It can sit inside:

- PDF/Word submissions, images, videos, audio, and scans;
- Ticket, chat, and email attachments;
- Free-text application logs;
- CSV exports, instructor spreadsheets, grade rosters;
- Buckets holding AI outputs or extracted documents;
- Legacy files in staging, archives, or conversion buckets.

### 11.1. Search Metadata First

Traverse preferably via:

```text
object owner / subjectRef
  -> enrollmentId / submissionId
  -> object metadata (key, class, version, size, owner)
  -> check access policy
  -> read content only when needed to scope rights
```

If object storage lacks owner metadata, use lineage from reference tables or upload manifests. Scanning all files via regex/AI for email strings creates **false positives, false negatives, and newly derived personal data**, requiring an approved, bounded, risk-assessed scan workflow.

### 11.2. Multi-Person Files

A group assignment carries names, photos, or answers from several learners. Locating the file via A’s `submissionId` does not prove **all contents** can be handed to or erased for A. Separate:

- Record owner;
- Subjects mentioned in content;
- Others’ rights and retention obligations;
- Redaction, extraction, or partial handling where appropriate.

**Found ≠ permitted to disclose in full.**

## 12. Search Indexes and Caches: Easily Forgotten Copies

Search indexes store names, ticket snippets, and profile details for fast lookup. Caches hold summaries or stale snapshots. Both remain personal data if linkable to a subject.

Verify:

- Which indexes hold personal fields, which fields, and which query keys?
- Are records partitioned cleanly per tenant?
- Is there a link back to authoritative sources and versions?
- When sources edit/delete/restrict records, how do indexes and caches update?
- Do CDN, edge service, or local app caches hold copies within your responsibility?
- Can an old search index still surface unauthorized data?

Avoid querying arbitrary cache keys if key construction could expose others’ data. Rely on **data manifests and cache policies** to identify in-scope items.

## 13. Logs, Telemetry, and Event Systems

Logs and events are often overlooked as “not user tables,” yet they frequently hold:

- Account IDs, emails, IPs, device IDs, session IDs;
- Lesson views or file download events;
- Over-logged request/response bodies;
- Retry queues, dead-letter queues, audit pipelines;
- Correlation IDs linking back to user behavior.

### 13.1. Searchability Varies Across Systems

| Source | Searchable By | Specific Limitations |
| --- | --- | --- |
| Authentication logs | Account ID, session, timeframe | Rotating logs, short retention, high security |
| API logs | Request ID, token ref, subject ID | Payloads may be redacted or dropped |
| Event bus | Partition key, message ID, subject ref | Not all brokers support historical queries |
| Dead-letter queue | Message/correlation ID | Failed messages may hold unexpected payloads |
| Tracing | Trace/span ID linked to request | May lack direct subject identifiers |
| Security alerts | Account/device/event | May contain others’ details or investigation data |

“Not found in logs” may mean **logs rotated out or lacked a subject index**, not proof an event never happened. Record timeframe and searchability limits explicitly.

### 13.2. Preserving Security Purpose

Security logs may require special safeguards, and disclosure/deletion depends on applicable rights, exceptions, and duties. Never turn rights log-search into dumping raw multi-user log archives. Extract only assessed in-scope items with redaction and channel controls.

## 14. Analytics, Warehouses, and Derived Data

Warehouses often hold transformed or aggregated records. A row lacking an email is not automatically anonymous:

- `student_id` replaced by a persistent pseudonym;
- Scores and progress linked to device events;
- Datasets with one person or tiny cohorts;
- Features like `dropout_risk_score` inferred from study history;
- Course summary tables with rare class codes identifying individuals.

### 14.1. Tracing via Lineage

```mermaid
flowchart LR
    S["Learning DB: student_id"] --> E["LearningEvent"]
    E --> P["Pseudonymization mapping"]
    P --> W[("Raw Event Warehouse")]
    W --> F["Feature Pipeline"]
    F --> D["Derived engagement score"]
    W --> G["Aggregate Report"]
    D --> M["Marketing/Support model if applicable"]
```

When a learner submits a request, check derived data **still linkable back to them** if in scope. Equally distinguish **truly non-linkable aggregate statistics** from datasets that merely stripped names.

### 14.2. Low-Exposure Querying

Instead of dumping whole warehouses:

- Take verified `subjectRef` and governed pseudonym mappings;
- Query metadata first: table, column, data class, version, row counts, owner;
- Extract only fields required to assess or fulfill rights;
- Trace derived pipelines and computation timestamps;
- Check whether source edits/deletions require recomputing derived outputs;
- Check data retention, backfill/replay jobs, and downstream sharing.

**A backfill job running after erasure can regenerate personal data** if raw event sources and exclusion rules were not updated.

## 15. Pseudonymization, Anonymization, and Re-Linkability

**Pseudonymization** replaces direct identifiers with codes or other techniques while data remains linkable to an individual via mapping tables or auxiliary data.

**Anonymization** requires evaluating residual identifiability given reasonable means and context. Never assume `SHA256(email)` is automatically anonymous.

| Data Form | Must Consider Subject Search? | Example |
| --- | --- | --- |
| Email, phone, name | Directly linkable | `email_provider` |
| Internal student ID | Linkable via mapping | `learning_db` |
| Persistent pseudonym | Linkable where mapping table exists | `analytics_warehouse` |
| Unsalted or lookup-able email hash | Re-identifiable | `marketing_export` |
| ID-keyed personal feature | Potentially derived personal data | `risk_score_by_student` |
| Properly protected aggregates without reasonable identifiability | Assess actual context | `monthly_completion_count` |

Never claim data is “anonymized” while maintaining a lookup table enabling instant ID re-identification. Accurately document **transformation method, auxiliary sources, and linkage risks**.

## 16. Backups, Snapshots, Archives, and Recovery

Backups are rarely built for fast per-record querying. That does not erase their existence or exempt them from lifecycle mapping.

For rights requests, determine:

- Which systems are backed up, including object storage and derived stores;
- Backup/snapshot types, retention windows, record-level searchability;
- Where data can be restored and under whose permissions;
- Safeguards preventing **reinstating stale state** after edits/deletions/restrictions;
- Legal conditions and exceptions for backups, retention, or statutory records.

### 16.1. “Snapshot Not Queryable” Must Be Recorded Accurately

Example search manifest entry:

```text
target=backup_archive
data_class=identity_and_learning
searchability=not_record_indexed
coverage=snapshots_of_identity_and_learning
retention_rule=BACKUP-RETENTION-APPROVED
rights_handling=restricted_restore_and_reapply_rights_events
verification=backup_inventory_reviewed
```

This is not proof every snapshot record was inspected; it documents **backup coverage and lifecycle controls**. Compliance with a given right must be evaluated under applicable law and actual backup architecture.

### 16.2. Restore Drills Test the Data Map

In a test environment using synthetic data:

1. Create a profile and events.
2. Take a snapshot.
3. Execute approved edits or deletions.
4. Restore the snapshot into an isolated environment.
5. Replay post-snapshot rights/rules before allowing system queries.
6. Verify invalid prior states do not resurface.

Relying solely on tasks marked `completed` without testing restores misses critical failures.

## 17. Processors, Partners, and SaaS Systems

An email provider, helpdesk SaaS, CRM, or payment processor may hold data copies inaccessible via direct SQL.

Record in the data map:

| Item | Example |
| --- | --- |
| Recipient name/ID | `notification_processor` |
| Role and purpose | Sending notifications on instructions |
| Transferred fields | Email and required template ID |
| Recipient’s ID | `providerContactId` |
| Search capability | API/export by identified subject |
| Rights request channel | API or contractual contact |
| Reconciliation method | Execution outcomes and confirmation evidence |
| Retention / contract end | Per agreement and applicable law |

**Sending a search request ≠ vendor returned all data.** Distinguish `requested`, `acknowledged`, `search_completed`, `verified`, and `failed`.

### 17.1. Distinguishing Processors from Independent Controllers

Where recipients process on your instructions, coordinate via processor contracts and workflows. Where they independently determine purposes and means for their own activities, they may act as independent controllers carrying separate duties.

Never promise “we can directly search and delete everything at every partner” if you lack control. Conversely, never cite “independent partner” to shirk transparency, responsibility assessment, or required coordination.

## 18. Legacy Systems, API-Less SaaS, and Manual Searches

Real environments include sources lacking APIs:

- Excel/CSV sheets kept by academic ops;
- Report files inside permissioned folders;
- Legacy support tools without APIs;
- Scheduled exports sent to partners;
- Terminated vendors whose data has not yet been returned/erased;
- Systems lacking owners or subject keys in metadata.

### 18.1. Controlled Investigation Approach

1. Identify the source owner and potentially implicated scope.
2. Inspect file catalogs/metadata without downloading bulk contents unnecessarily.
3. Use approved, permission-restricted search tools or procedures.
4. Record evidence: source, timestamp, search rules, and confidence level.
5. Distinguish “searched and not found” from “unable to search.”
6. Escalate high-risk blind spots to owners for remediation planning.
7. Update the data inventory and searchability records for future requests.

**Lacking an API does not make data disappear.** It signals higher fulfillment cost and architectural debt needing remediation.

## 19. Cross-System Discovery Orchestration Architecture

A *rights request orchestrator* builds a search plan, dispatches connector tasks, and aggregates statuses.

```mermaid
flowchart TD
    A["Subject request"] --> V["Verify & define scope"]
    V --> M["Data Map + Identity Alias Registry"]
    M --> P["Versioned Search Plan"]
    P --> D["Dispatch / Job Queue"]
    D --> C1["Identity + Learning connectors"]
    D --> C2["Object + Search connectors"]
    D --> C3["Event + Analytics connectors"]
    D --> C4["Vendor / Manual task connectors"]
    C1 --> R["Metadata results + evidence"]
    C2 --> R
    C3 --> R
    C4 --> R
    R --> Q{"Coverage, identity & errors clear?"}
    Q -->|"No"| X["Investigate, retry, refine mapping"]
    X --> P
    Q -->|"Clear"| S["Scope/legal assessment per finding"]
    S --> F["Execute rights & respond"]
```

### 19.1. Per-Target Status Design

| Status | Meaning |
| --- | --- |
| `planned` | Target included in plan |
| `queued` | Task awaiting execution |
| `running` | Connector executing |
| `found` | Verified matching locators/records exist |
| `searched_no_match` | Searched right scope with zero matches |
| `identity_unresolved` | Insufficient evidence linking records to this person |
| `partial_search` | Only partially searched, with explicit limits |
| `failed` | Search failed due to technical/contract error |
| `not_searchable` | Source identified, currently lacks per-person lookup |
| `not_applicable` | Verified target outside request scope |
| `verified` | Outcome/limits and evidence checked by reviewer or trusted rules |

**Never mark the whole search `completed` just because one target returns `searched_no_match`.** Orchestration must account for all planned targets plus newly discovered ones.

### 19.2. Distributed Fault Resilience

- Tag jobs with `requestId`/`planVersion` to prevent stale-scope runs.
- Make connectors idempotent or enforce dedupe keys.
- Retry boundedly, separating transient glitches from intervention-needed failures.
- Never let stale messages overwrite verified outcomes of newer plan versions.
- Grant each connector read rights strictly within its target system and purpose.
- Separate metadata discovery results from edit/delete execution outcomes.
- Assign owners to track exceptions and unverified items.

## 20. Connector Contract: Find Locators, Do Not Dump Raw Data

A clean connector interface returns **dataset locators and search statuses** prior to executing rights actions.

Conceptual example:

```ts
type SearchStatus =
  | "found"
  | "searched_no_match"
  | "identity_unresolved"
  | "partial_search"
  | "failed"
  | "not_searchable";

type SubjectKey = {
  systemId: string;
  keyType: string;
  secureValueRef: string;
  confidence: "verified" | "validated_mapping";
};

type SearchScope = {
  requestId: string;
  planVersion: number;
  tenantId: string;
  purposeIds: readonly string[];
  approvedSystemIds: readonly string[];
  subjectKeys: readonly SubjectKey[];
};

type SearchFinding = {
  dataClass: string;
  locatorRef: string;
  recordCount?: number;
  containsOtherSubjects?: boolean;
  sourceVersion?: string;
};

type SearchResult = {
  systemId: string;
  status: SearchStatus;
  findings: readonly SearchFinding[];
  evidenceRef: string;
  limitations: readonly string[];
  searchedAt: string;
};

interface PersonalDataSearchConnector {
  readonly systemId: string;
  search(scope: SearchScope): Promise<SearchResult>;
}
```

**Note:** This is an educational contract, not permitting readable raw `locatorRef` leaks. Locators should be opaque references with bounded expiry/permissions. Fields like `planVersion` and `purposeIds` must originate from **backend-approved plans**, never client payloads.

## 21. TypeScript Example: Orchestrating Without Masking Failures

The snippet below illustrates running approved connectors concurrently while **preserving error states instead of returning false “not found” results**.

```ts
type ConnectorOutcome =
  | { systemId: string; ok: true; result: SearchResult }
  | { systemId: string; ok: false; errorCategory: "connector_failed" };

async function searchSystems(
  scope: SearchScope,
  connectors: readonly PersonalDataSearchConnector[],
): Promise<ConnectorOutcome[]> {
  const allowed = new Set(scope.approvedSystemIds);
  const selected = connectors.filter((c) => allowed.has(c.systemId));

  const outcomes = await Promise.all(
    selected.map(async (connector): Promise<ConnectorOutcome> => {
      try {
        const result = await connector.search(scope);
        if (result.systemId !== connector.systemId) {
          return {
            systemId: connector.systemId,
            ok: false,
            errorCategory: "connector_failed",
          };
        }
        return { systemId: connector.systemId, ok: true, result };
      } catch {
        // Never log payloads, emails, tokens, or sensitive stack details.
        return {
          systemId: connector.systemId,
          ok: false,
          errorCategory: "connector_failed",
        };
      }
    }),
  );
  return outcomes;
}

function needsInvestigation(
  expectedSystemIds: readonly string[],
  outcomes: readonly ConnectorOutcome[],
): boolean {
  const known = new Map(outcomes.map((o) => [o.systemId, o]));

  return expectedSystemIds.some((id) => {
    const outcome = known.get(id);
    if (!outcome || !outcome.ok) return true;
    const status = outcome.result.status;
    return (
      status === "identity_unresolved" ||
      status === "partial_search" ||
      status === "failed" ||
      status === "not_searchable"
    );
  });
}
```

**Code limitations:**

- Omits auth, tenant enforcement, and object-level checks, which must run before invoking connectors.
- Omits timeouts, rate limits, concurrency caps, pagination, retries, batching, and durable logging.
- Configured connector lists may **omit targets**; compare against the data map beforehand to catch gaps.
- Even `found` may include **candidate** or partial data requiring identity and scope checks.
- `searched_no_match` requires trustworthy query/scope evidence; never emit it on connector errors.
- Avoid keeping `SearchResult` forever; metadata itself can remain linkable to the subject.
- Never invoke this interface directly from frontends or let clients supply target system lists.

The point of the example is **preserving uncertainty**, a principle far more valuable than forcing UIs to stay green.

## 22. Evidence Ledger: Proving Where Searches Ran

A discovery ledger entry can look like:

```yaml
requestId: DSAR-DEMO-006
planVersion: 3
subjectRef: verified-subject-demo
scope:
  tenantId: learning-tenant-A
  rightsType: access
  purposeFilter: all_relevant_purposes_under_review
searchWindow:
  startedAt: "2026-11-20T08:00:00Z"
  completedAt: "2026-11-20T09:00:00Z"
targets:
  - systemId: identity_service
    status: found
    locatorCount: 1
    evidenceRef: evidence-identity-006
  - systemId: learning_service
    status: found
    locatorCount: 12
    evidenceRef: evidence-learning-006
  - systemId: analytics
    status: partial_search
    limitations:
      - pseudonym_mapping_under_review
    evidenceRef: evidence-analytics-006
  - systemId: email_provider
    status: failed
    limitations:
      - provider_api_unavailable
    evidenceRef: evidence-vendor-006
overallStatus: investigation_required
```

Here, **you cannot claim “all data found”**, since analytics was partial and the vendor failed. This illustrates structure with mock data; live records require query/connector versions, owners, timestamps, and access-protected evidence.

### 22.1. Strong Evidence vs. Weak Evidence

| Evidence | Supports What Conclusion? | Limitation |
| --- | --- | --- |
| Parameterized query with scope and row count | Searched by key set in one DB/version | Does not cover other systems |
| Versioned map and connector manifest | Planned target list | Map may be outdated |
| Verified identity mapping | Higher confidence records match person | Unmapped data may still exist |
| Scoped vendor output | Vendor searched/handled one request | Does not prove all subprocessors |
| Unstructured data scan | Flags signs of data inside files | False positives/negatives |
| Post-request restore drill | Data did not reappear in tested drill | Does not prove every backup behaves identically |
| “Nobody remembers any data” | Purely subjective opinion | Insufficient to prove absence of data |

Document **what could not be verified** alongside remediation plans rather than mistaking tool limits for facts about underlying data.

## 23. Measuring Search-Plan Coverage

Useful governance metrics:

- **Planned coverage:** relevant systems/flows included in plans vs. approved inventory.
- **Search execution coverage:** percentage of scoped targets queried successfully.
- **Identity resolution coverage:** percentage of targets with high-confidence linkage keys.
- **Data-class coverage:** which classes were checked vs. blind spots.
- **Vendor response coverage:** which recipients responded/verified.
- **Evidence completeness:** percentage of tasks carrying query/connector version and outcome proof.
- **Search latency:** time from intake to assessable discovery output.
- **Reopened findings:** cases where extra data surfaced post-response.
- **Drift findings:** newly discovered sources absent from the map.

### 23.1. 100% Execution Does Not Mean “Every Byte Worldwide Found”

If your inventory knows only 10 systems and all 10 responded, execution coverage hits 100% **across the 10 known systems**, without proving an 11th system does not exist. Audit **inventory completeness**, new product triggers, manual exports, and unlisted recipients.

An honest conclusion reads like:

> Completed reconciliation across the systems listed in Plan Version X, comprising A, B, and C. Limitations covering unstructured files, unresolved aliases, or unconfirmed recipients remain recorded in the case file for ongoing handling.

Never say “no other data exists anywhere” unless supported by verification matching the breadth of that claim.

## 24. Moving from Discovery Findings to Specific Rights

Send the locator list through **policy assessment** before acting:

| Right / Request Type | After Finding Data, What Next? |
| --- | --- |
| Access / provision | Filter relevant data, protect third parties, select format and delivery channel |
| Rectification | Identify authoritative source, error evidence, sync targets, and versions |
| Erasure | Assess grounds/exceptions, design deletion/restriction, track targets and resurrection |
| Restriction | Locate active pipelines and block/narrow processing within scope |
| Objection | Determine purpose and applicable right; evaluate flows to halt or review |
| Consent withdrawal | Find all consent-dependent activities and recipients without halting valid unrelated purposes |
| Sharing explanation | Identify recipients, payloads, purposes, roles; check history and contracts as needed |

Discovered data may be **retained under valid obligations and conditions**, yet never cite that retention to continue unrelated purposes whose legal grounds expired.

### 24.1. Never Retain Search Outputs Too Long

Case files may need accountability evidence without storing **all discovered personal dossier contents** forever. Retain locators, metadata, decisions, and minimal outcomes; restrict content-heavy exports, enforce permissions, and purge temp files per policy.

## 25. Securing Discovery: Preventing DSARs from Becoming a Backdoor

Cross-system search demands broad reach; poorly secured, it becomes a query engine for curious insiders or attackers.

### 25.1. Mandatory Controls to Evaluate

- **Separation of duties:** identity verifiers differ from unilateral approvers of sensitive exports when heightened control is needed.
- **Least privilege:** connectors query only approved systems, data classes, and actions.
- **Per-record/tenant isolation:** enforce on backend and data layers, never solely via UI filters.
- **Purpose binding:** search plans bind to a request ID and rights-handling purpose.
- **Query allowlists and parameterization:** block arbitrary queries or user-injected commands.
- **Rate limits and monitoring:** detect bulk scraping or abuse.
- **Secure evidence/exports:** encryption, TTLs, and trusted reply channels where suitable.
- **No payload logging:** keep emails, tokens, grades, and sensitive values out of orchestration logs.
- **Vendor credential/scope hygiene:** never paste admin tokens into tickets.
- **Gap review workflows:** inspect unowned targets and broken connectors.

**Never run `WHERE email LIKE '%...%'` across every tenant and dump results into support** as a shortcut around subject verification.

## 26. Cross-System Discovery Test Matrix

| ID | Scenario | Expected Result |
| --- | --- | --- |
| FIND-01 | Search profile by verified account ID | Exact record/tenant, backed by evidence |
| FIND-02 | Search only current email after email changes | Test catches missed historical alias records |
| FIND-03 | Two learners share a contact email | No auto-merging or cross-disclosure |
| FIND-04 | One person owns two linked accounts | Evidence-backed mapping required; no guessing |
| FIND-05 | Reused user ID or wrong tenant | No cross-subject query or merge |
| FIND-06 | Learning DB holds submission row, object store holds file | Object lookup occurs alongside DB metadata |
| FIND-07 | Group assignment includes three learners | Findings flagged for scope/redaction review |
| FIND-08 | Support ticket carries attachments | Related attachments discovered too |
| FIND-09 | CRM uses external ID differing from internal ID | Verified mapping or marked unresolved |
| FIND-10 | Email provider searches only one of several accounts | Marked partial, never falsely complete |
| FIND-11 | Warehouse stores pseudonyms | Resolved via governed crosswalk if authorized; no guessing |
| FIND-12 | Hashed email still linkable | Never treated as anonymous by default |
| FIND-13 | Aggregate table with tiny cohort | Re-identification risk evaluated |
| FIND-14 | Event bus lacks history queries | Limitation logged; archive/consumers checked as appropriate |
| FIND-15 | DLQ holds failed personal payloads | Target flagged as still holding personal data |
| FIND-16 | Logs expired prior to queried timeframe | Time window limitation logged instead of “never existed” |
| FIND-17 | Search index holds stale snapshot | Copy and source version verified |
| FIND-18 | Cache absent from inventory | Map drift detected; search plan updated |
| FIND-19 | Connector network error | Outcome is `failed`, never `searched_no_match` |
| FIND-20 | Connector returns single page only | Pagination traversed; never falsely complete early |
| FIND-21 | Duplicate search job triggered | Idempotent; no duplicate exports/storage |
| FIND-22 | Stale search event arrives after newer plan version | Never overwrites reconciled result |
| FIND-23 | Vendor acknowledges search request | Not yet marked search-completed |
| FIND-24 | Independent recipient holds data | Roles distinguished; appropriate coordination applied |
| FIND-25 | Backup lacks per-record queryability | Searchability and restore/retention policy documented |
| FIND-26 | Restore recreates edited/deleted data | Post-snapshot rights reconciliation verified |
| FIND-27 | Export file sits on personal workstation | Risk flagged and remediated per policy |
| FIND-28 | Staff searches broad tenant-wide wildcard | Query controls and audit alert catch abuse |
| FIND-29 | Data found spans representative and child | Authority verified; data scope bounded |
| FIND-30 | Sensitive data in free-text fields | Avoid raw export; scope and safeguard review applied |
| FIND-31 | New service missing from data map | Plan marked incomplete; investigation required |
| FIND-32 | Target returns zero due to wrong lookup key | Reconciliation test catches false negative |
| FIND-33 | Marketing opt-out request searches exams yet skips CRM | Purpose scope calibrated without mis-targeting |
| FIND-34 | Others’ results inside shared file | Others’ records never disclosed or deleted blindly |
| FIND-35 | All connectors succeed yet alias remains unresolved | Overall status requires review, not absolute completion |

**Evaluation criteria:** Each test requires preconditions, synthetic data, tenant/permission boundaries, action, expected outcome, evidence, and failure handling—never merely `HTTP 200` on an orchestration API.

## 27. Synthesis Scenario: A Learner’s Access Request

### 27.1. Context

Learner A used the platform for three years, changed email twice, completed four courses, opened three tickets, earned certificates, and entered the CRM for a separate marketing purpose while eligible.

Systems:

| System | Data Key | Data Category |
| --- | --- | --- |
| Identity DB | `accountId` | Profile and current email |
| Learning DB | `studentId` | Enrollments, progress, grades |
| Object storage | `submissionId` | Submissions and files |
| Support SaaS | `requesterId` / creation email | Tickets, attachments, free text |
| Warehouse | `analyticsSubjectId` | Events, derived scores |
| Email Provider | `recipientId` | Send history, contacts |
| CRM | `contactId` | Segments, campaigns |
| Backups | Snapshot-based | Lifecycle copies |

### 27.2. What Went Wrong on the First Search?

Support queried `accountId` in Identity DB and `currentEmail` in Support SaaS. They found the profile and one ticket, yet:

- Two tickets opened under legacy emails did not appear.
- Object storage was never queried via `submissionId`.
- Warehouse used a pseudonym missing from ticket mappings.
- CRM API was failing, yet the UI showed “no results.”
- Nobody documented backup scope or other copies.

Reporting “all data found” here is **completely unfounded**.

### 27.3. Remediation Plan

1. Verify Learner A and tenant; obtain trusted account/student IDs.
2. Query versioned mapping tables for historical emails, requester IDs, and recipient IDs.
3. Pull course, submission, and file lists relationally from Learning DB.
4. Query Support SaaS by verified IDs instead of current email alone.
5. Assess Warehouse pseudonym mapping; if unverified, mark `unresolved` and assign an owner.
6. Retry CRM with backoff; engage owner/vendor rather than assuming “no data.”
7. Record backup scope, queryability, and restore/reconciliation safeguards.
8. Route findings into rights-scope, third-party redaction, and legal review.
9. Deliver response file securely; never dump raw data to unverified emails.
10. Save evidence and limitations; update the data map after uncovering two gaps.

### 27.4. Illustrative Outcomes Table

| Target | Initial Result | Post-Investigation | Evidence |
| --- | --- | --- | --- |
| Identity | Found | Verified | ID and tenant scope |
| Learning | Not searched | Found | Enrollment/submission locators |
| Object | Not searched | Found | Object metadata and permissions |
| Support | Partial | Found via legacy alias | Time-bounded requester mapping |
| Warehouse | Unresolved | Pending pseudonym review | Crosswalk review |
| Email | Not searched | Found/zero per actual state | Provider response |
| CRM | Failed | Retried or remains failed | Vendor API evidence |
| Backup | Unknown | Inventory reviewed; not record-queried | Snapshot policy & restore controls |

While Warehouse and CRM remain unverified, overall status must reflect **incomplete / under investigation**, never marking done just because many results arrived.

## 28. Common Anti-Patterns and Fixes

| Anti-Pattern | Risk | Improvement |
| --- | --- | --- |
| “Searching the users table is enough.” | Misses learning, support, analytics, vendors | Cross-system data map and search plan |
| “Email is a user’s sole unique key.” | Misses legacy emails or mismerges | Source- and time-aware identity mapping |
| “Not found means nonexistent.” | False negatives from wrong keys/errors | Distinguish zero, partial, failed |
| “Find everything with `SELECT *`.” | Unnecessary data exposure | Minimal queries, metadata first |
| “Hashed emails are anonymous.” | Misses linkable data | Evaluate real pseudonym vs. anonymization |
| “Analytics only holds numbers—skip it.” | May hold per-person scores/labels | Trace lineage and cohort sizes |
| “Only APIs need checking.” | CSVs, files, logs, legacy SaaS missed | Inventory and controlled manual workflow |
| “Vendor confirmed receipt = done.” | No search/execution evidence | Track per-recipient status |
| “An access request means dump every ticket.” | Exposes third-party data | Scope, redaction, rights protection |
| “Backups aren’t searchable—ignore them.” | Misses lifecycle and restore risks | Document searchability, policy, restore tests |
| “100% known systems searched = 100% org.” | Blind to map drift | Measure inventory coverage and limits |
| “Paste all results into support tickets.” | Creates new sensitive copies | Store metadata/locators; protect temp files |
| “Report shows zero errors = no work left.” | Unverified aliases, classes, recipients | Evidence ledger and unresolved statuses |
| “Access viewers can delete everything.” | Confuses discovery with execution | Separate legal evaluation and actions |

## 29. Pre-Closure Checklist for the Discovery Step

- [ ] Subject or representative verified at an appropriate level.
- [ ] Right type, purpose, tenant, organization, and governing law classified.
- [ ] Data inventory, DFD, and lineage sufficient for implicated systems.
- [ ] Primary ID and verified aliases gathered, including historical emails/IDs where needed.
- [ ] Mapping never infers identity solely from names, shared emails, or device IDs.
- [ ] Search plan lists targets, query methods, owners, versions, and evidence.
- [ ] Structured DBs, objects, search indexes, caches, events/logs, analytics, and vendors checked.
- [ ] Linkable derived data and pseudonyms evaluated.
- [ ] Unstructured files, CSV/exports, and API-less systems covered.
- [ ] Queries use parameterization and backend auth with tenant/record isolation.
- [ ] Metadata search rights separated from content read/disclosure rights.
- [ ] Targets carry accurate statuses: found, zero, partial, failed, unresolved, or unsearchable.
- [ ] Pagination, retries, stale events, vendor errors, and timeouts handled.
- [ ] Backup/restore impact and resurface potential assessed.
- [ ] Findings separate subject data from third-party data.
- [ ] Discovered data never auto-disclosed or auto-deleted prior to scope/legal review.
- [ ] Temp files, logs, and evidence ledgers exclude excessive personal data.
- [ ] Unverified targets carry owners, risk ratings, remediation plans, and honest statuses.
- [ ] Search outputs feed cleanly into rights fulfillment and accountable replies.
- [ ] Data map updated whenever missed stores or sharing flows emerge.

## 30. Self-Check Questions and Practice Exercise

### Questions

1. Why does a successful Identity DB query fail to prove all of a learner’s data was found?
2. Distinguish `searched_no_match`, `partial_search`, `failed`, and `identity_unresolved`.
3. Why should email never be the sole linkage key when searching by subject?
4. A learner changed email twice. Which keys help find tickets and messaging history?
5. Do warehouse records replacing names with pseudonym IDs still require evaluation?
6. When a group PDF contains three people’s data, whose rights must be considered before export?
7. How does an outdated data map undermine search-plan quality?
8. What must be documented about backups lacking per-record searchability?
9. A vendor API fails with HTTP 500. Why can’t you record “no data”?
10. What benefits come from separating metadata locators from actual payload data?
11. Why are `SELECT *` and full database exports unsuitable defaults?
12. When must scope/legal assessment happen after locating records?
13. What constitutes sufficient accountable search evidence; can you claim “no data exists anywhere”?
14. Logs retain only 30 days. What does finding zero matches from last year prove?
15. If a backfill job regenerates deleted data, which control layers need fixing?

### Exercise

Suppose a platform has:

- `identity_db` — account ID and current email;
- `learning_db` — student ID, enrollments, grades, submissions;
- `files_bucket` — files keyed by submission ID;
- `support_saas` — tickets by requester ID or historical email;
- `analytics_warehouse` — pseudonym IDs and features;
- `notification_provider` — recipient IDs;
- `partner_crm` — contact IDs;
- `backup_archive` — scheduled immutable snapshots.

Learner A requests: **“Please provide my personal data and explain who received it.”** The learner previously changed emails, studied across two organizations, has group assignments, and one vendor API is currently failing.

Complete the following:

1. Define the **search scope** and list checks required before retrieving raw content.
2. Draw the **identity graph** from account ID to student ID, submission ID, support requester ID, pseudonym ID, and external IDs.
3. Create a **search plan**: systems, keys, queries, tenant scope, owners, confidence levels, and evidence logging.
4. Identify which records may involve third parties requiring scope/redaction review.
5. Write at least **eight test cases** covering legacy email, two tenants, pseudonyms, group work, vendor outage, object attachments, retries, and backups.
6. Design an **evidence ledger** distinguishing found, zero, failed, partial, and unresolved states.
7. Explain how to avoid creating redundant copies during discovery.
8. Explain how to hand results into rights evaluation and reply to the learner **without overclaiming beyond evidence**.
9. Propose one *Privacy by Design* improvement making future requests easier to handle.

**Grading criteria:** A strong answer demonstrates **where data may live, why records bind to the right person, which findings are verified, which blind spots remain, how others are protected, and the next steps to fulfill rights**.

## 31. Key Takeaways and References

- **Finding personal data means traversing a graph**, not querying one table. Purposes, systems, lineage, copies, and recipients all matter.
- **Identifiers need proof.** Account IDs, student IDs, legacy emails, external IDs, and pseudonyms require scoped, time-aware mappings.
- **Found does not mean disclosable or deletable.** Always assess rights, grounds/exceptions, and third-party data.
- **Not found differs from unable to search.** Separate zero, partial, failed, and unresolved outcomes.
- **Metadata and locators first, contents second.** Minimal queries, narrow rights, protected temp files, and auditing.
- **Partners, unstructured files, and backups must not vanish from maps** simply because connectors are hard to build.
- **Accountable evidence documents scope and limits**, never claiming 100% while inventory gaps exist.
- ***Privacy by Design* makes discovery safer and easier** through stable IDs, purpose-aware schemas, data lineage, retention bounds, per-record permissions, and subject-ready connectors.

**Official Reference Sources:**

1. [Personal Data Protection Law No. 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — data subject rights and related obligations (Vietnam Government Legal Portal).
2. [Decree No. 356/2025/ND-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — implementation guidelines for the Personal Data Protection Law and rights-handling procedures where applicable.
3. [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — especially Chapter III on rights, Article 5 on principles, and Article 28 on processors where applicable.
4. [European Data Protection Board — Data Subject Rights](https://www.edpb.europa.eu/topics/key-gdpr-concepts/data-subject-rights_en) — GDPR guidance resource.

This lesson is an educational and architectural guide, not legal advice for specific live requests. When implementing, verify currently effective law, jurisdiction, party roles, conditions/exceptions, and real data systems.

Ask this final question before closing discovery: **“Which locations did we trace using which keys and evidence, which targets remain unchecked, and do we have a sound basis to hand off the request without leaking anyone else’s data?”**
