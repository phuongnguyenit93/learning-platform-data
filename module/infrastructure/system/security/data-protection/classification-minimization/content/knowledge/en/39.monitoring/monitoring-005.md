# Excess retention

## 1. What Is Excess Retention and Why Monitor It Continuously?

**Excess retention** occurs when **data or derived copies remain stored, accessible, or actively used beyond the approved retention duration, purpose, or scope**. Examples include database records remaining past expiration, old object versions in a bucket, uncleaned messages in a dead-letter queue, logs containing personal data, restorable backups, vector indexes retaining embeddings from deleted records, or vendor-held data after contract termination without disposition evidence.

Configuring a TTL does not guarantee **every copy was erased on time**. A TTL may apply only to a single collection while excluding replicas, caches, event logs, backups, or user-downloaded copies. Conversely, an aging record **is not necessarily a violation** if a **legal hold, statutory/contractual retention obligation, or approved preservation exception** applies. Effective monitoring must distinguish between **genuinely overdue, lawfully held, access-restricted, pending disposition, and unverified**.

The **"Excess retention"** lesson sits in the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's objective is designing data classification and minimization policies spanning **inventorying, sensitivity labeling, usage purposes, and sharing scopes**, followed by enforcing **masking, collection limits, retention, deletion, and protection of logs, copies, and test data** across the entire lifecycle. Monitoring focuses on **detecting divergence between approved retention policies and actual state across systems and copies**, rather than merely writing a deletion cron job.

**Convention:** All timeframes, configurations, KPI thresholds, and workflows in examples are **technical illustrations**. Actual retention periods, legal bases, exceptions, reporting duties, and handling authorities must be determined according to **record class, purpose, contracts, applicable law, legal holds, and organizational authority**. Never assume a fixed number of days across all data types.

### Learning Outcomes

Learners will be able to:

1. Distinguish **excess retention**, timely retention, lawful archiving, access restriction, logical deletion, and physical disposition.
2. Design **retention schedules by record class, purpose, event anchor, and jurisdiction/recipient**.
3. Map **data/copy lineage** from sources to logs, snapshots, caches, exports, AI systems, CI, and third parties.
4. Model **retention clocks**, expiry, holds, corrections, reinstatement, and disposal obligations.
5. Identify **silent persistence paths** such as object versions, WAL, CDC, DLQs, immutable backups, and model context.
6. Design monitoring for **policy drift, overdue copies, failed purges, unknown copies, and active post-expiry access**.
7. Distinguish **verifiable evidence** from TTL configuration, deletion API ACKs, or unverified claims.
8. Apply **data minimization, restricted holds, deletion propagation, and restore-time reconciliation**.
9. Author **retention registries, policy-as-code, SQL queries, and pseudocode** for detection/disposition.
10. Build **test coverage, false positive/negative handling, SLOs/KPIs, and remediation runbooks**.
11. Balance **privacy, security, auditability, legal preservation, and business utility** without permitting indefinite retention.
12. Practice through a case study, exercises, and an operational checklist.

## 2. Key Concepts to Separate

| Term | Meaning | Do Not Equate With |
| --- | --- | --- |
| **Retention requirement** | Policy specifying how long data may/must be kept per purpose/record class | One global TTL for every table |
| **Retention anchor** | Event that starts or alters the retention clock | Always `INSERT` timestamp |
| **Expiry/due date** | Milestone requiring review or disposition execution | Instant disappearance of all bytes |
| **Excess retention** | Keeping or continuing to process data beyond valid scope | Every record with a high age |
| **Legal hold** | Authorized preservation scoped to a matter/case | Permission for ordinary viewing/sharing |
| **Archive** | Stored copy with dedicated purpose, IAM, and retention | A deletion-exempt dumping ground |
| **Soft delete** | Marking a record inactive for ordinary use | Physical erasure on disk/backups |
| **Hard delete** | Removing a record from a logical store or physical target depending on engine | Erasure across all replicas/snapshots |
| **Backup expiry** | Backup aging out per schedule | Immediate per-subject erasure across all backups |
| **Cryptographic erasure** | Making data undecryptable when key/copy isolation guarantees hold | Disabling a single shared key |
| **Data subject erasure** | Rights/deletion workflow subject to law and exceptions | Deleting every record regardless of lawful holds |
| **Disposition evidence** | Evidence that an in-scope copy underwent disposition | A `"DELETE requested"` log line |
| **Unknown status** | Insufficient visibility to verify | Automatically compliant or confirmed breach |

### 2.1. Overdue Differs from Missing Evidence

If an object is past its due date yet its connector is unreachable, the status may be **SUSPECTED_OVERDUE/UNKNOWN**. Neither claim the object was deleted nor conclude all data leaked. Run **reconciliation and scoped verification** with risk-prioritized alerting.

### 2.2. Unreachable Does Not Mean Erased

Revoking a database role reduces exposure, yet tables, pages, and backups still hold bytes. **Access restriction** is a protective control while awaiting disposition, not proof of disposal.

### 2.3. One Asset Can Have Multiple Clocks

A source record may be created on day A, its contract closed on day B, a support case resolved on day C, a legal hold issued on day D, and released on day E. Policies must specify **authoritative event anchors** and corresponding hold/retention logic rather than basing expiry on `created_at` for every purpose.

## 3. Why Is Excess Retention Dangerous?

The longer data and its copies persist, the larger the **window of unauthorized exposure**, though risk cannot be inferred from days alone. Stale data can also become **inaccurate for business use** once status, permissions, and purposes shift.

| Consequence | Example | Monitoring Signal |
| --- | --- | --- |
| Expanded attack surface | Old customer dump sitting in S3/CI | Inventory and expiry mismatch |
| Leakage via legacy credentials | Backup still decryptable by admin role | KMS and grant review |
| Undermined erasure rights | Deleted source still in search/vector index | Lineage reconciliation failure |
| Stale profiles | Old credit/fraud score reused by AI | Reuse after expiration |
| Exposure to former recipients | Partner retains CSV after contract end | Vendor disposition overdue |
| Cost/operational drag | Unbounded DLQs/logs | Storage bytes, aging distribution |
| Flawed analytics | Queries reading archived raw history out of purpose | Queries against expired sources |
| Hard to prove compliance | Only TTL config exists, no readback | Missing evidence coverage |
| Amplified incident blast radius | Breach exposes years of legacy data | Volume and age of exposed records |
| Missed legal hold | Purge accidentally wipes preserved evidence | Hold-aware purge test failure |
| Faulty backup restore | Resurrects deleted subjects | Restore-time ledger test |
| Debug oversharing | Heap dump stored at SaaS vendor | Diagnostic retention mismatch |

### 3.1. "Few People Can See It" Is Insufficient

A restricted archive can still hold data beyond its purpose. Proper IAM does not replace lawful retention; **justification and disposition** remain necessary. Conversely, valid archives require **restricted permissions, fixed purposes, and blocks on marketing/AI reuse**.

### 3.2. Excess Retention Spans the Entire Lineage

If the source DB deletes records while analytics extracts, caches, AI traces, or external processors keep them, minimization and deletion goals remain incomplete. **Data lineage and copy registers** must be first-class monitoring components.

## 4. How Data Classification Shapes Retention Monitoring

Labels like **PUBLIC/INTERNAL/CONFIDENTIAL/RESTRICTED/UNKNOWN** provide useful input yet **do not dictate retention duration on their own**. Two CONFIDENTIAL datasets can carry entirely different retention reasons and timelines.

| Category | Examples | Monitoring Risk |
| --- | --- | --- |
| Personal contact | Email, phone, address | Linkability, extra copies |
| Identity evidence | ID scan/OCR, contextual biometrics | Hidden raw files, derived artifacts |
| Financial records | Invoices, payment metadata | Statutory retention vs. reuse |
| Authentication secrets | Tokens, keys, recovery codes | Expired credentials still active |
| Free-text support | Chat/ticket notes | Hidden PII/health/payment content |
| Operational metadata | Safe status codes, counters | Can become linkable when paired with IDs |
| Audit/security events | Incident logs/forensics | Legal/security need vs. data minimization |
| Analytics | Cohorts, raw exports, inferred scores | Small groups, attribution/history |
| AI-derived | Embeddings, summaries, tool traces | Source deletion/ACL/consent propagation |
| Test data | Synthetic vs. copied real fixtures | Provenance and CI artifact lifetimes |
| Encrypted backups | Source categories inside ciphertext | Not automatically lower classification |
| Unknown assets | Binaries, obsolete ZIPs, unlabeled buckets | REVIEW, never assume clean |

### 4.1. Classification at Both Instance and Container Levels

A topic labeled INTERNAL that previously carried RESTRICTED events requires retention scanning across **effective content history** and source provenance; never downgrade a topic archive merely because the current schema dropped sensitive fields.

### 4.2. Pseudonymized Data Still Requires Retention Controls

Hashed emails, tokenized customer IDs, or embeddings can still permit linkage; never treat them as anonymous based on variable names alone. Track **derived-data categories and copy lineage** to know when deletion or recomputation is required.

### 4.3. Secret Expiry Is Not Data Expiry

An expired access token loses authentication utility, yet the raw token string in logs remains a secret-like artifact and risk indicator. **Revoke/rotate** on exposure while addressing raw log copies; audit metadata retention follows a different lifecycle from keys.

## 5. Building a Verifiable Retention Schedule

A retention schedule should capture **policy ID/version, record class, data category, purpose, source authority, anchor event, interval/trigger, scope, dispositions, holds, derived copies, review owners, and evidence requirements**.

### 5.1. Illustrative Schedule Model

| Record Class | Trigger Anchor | Decision Rule | Action When Due |
| --- | --- | --- | --- |
| Active order | Transaction/contract close per rule | Purpose/business + applicable retention | Archive/restrict/dispose per approved schedule |
| Support case | Case closure/final action | Ticket purpose, dispute/hold status | Redact/delete nonessential attachments |
| System API logs | Event time | Safe diagnostics retention | Rotate/purge verified sinks |
| User session cache | Session end/revocation | Short operational need | Expire active cache and replicas |
| Fraud evidence | Case disposition/legal hold | Restricted investigative purpose | Scoped hold/review; no general reuse |
| CI test artifact | Job completion | Debugging purpose and fixture type | Automatic artifact expiry |
| AI prompt trace | Request processing/retention contract | Provider/consumer purpose | Delete/disable further use and copies |
| Partner export | Delivery task/window end | Contract/purpose and recipient duties | Revoke shares, partner follow-up |
| Backup snapshot | Snapshot creation with DR schedule | Disaster recovery purpose | Backup expiry plus restore-time filter |
| Dataset UNKNOWN | Discovery time | No verified schedule | Restrict/quarantine, owner review |

Never apply illustrative rows as **hardcoded statutory day counts**. Actual timeframes come from **approved record class policies**, backed by legal/contractual authorities where required.

### 5.2. Rules Must Specify Units and Time Zones

A frequent pitfall is writing `retention=30` without clarifying **days vs. months, time zones, inclusive vs. exclusive bounds, end-of-day vs. exact timestamps, or calendar vs. elapsed duration**. Policies should store **UTC timestamps and semantic anchors**, handle **clock skew**, and use verified calendar rules when business rules demand them.

### 5.3. Anchors Are Business Events, Not DB Updates

Fixing a typo in a support case must not reset a 3-year clock anchored to **case closed**. Using `updated_at` as an anchor allows background jobs to extend retention indefinitely. Separate **last modified** from **last qualifying event**, backed by provenance/versioning.

### 5.4. Never Let Users Extend Retention via Payloads

Never trust a client sending `retention_until=2099`. Expiry derives from **approved policies and verified event states**, never an arbitrary JSON field without strict authorization and validation.

## 6. Retention Clocks and Disposition States

An object can move through **CREATED → ACTIVE → PURPOSE_ENDED → DUE → RESTRICTED → DISPOSITION_PENDING → VERIFIED**, with **HOLD** or **EXCEPTION** branches. Clear states let monitoring separate **overdue action**, **not yet due**, and **lawfully preserved**.

~~~mermaid
stateDiagram-v2
    [*] --> INVENTORIED
    INVENTORIED --> ACTIVE: source and purpose verified
    INVENTORIED --> UNKNOWN: unverified source/policy
    ACTIVE --> DUE: approved retention clock expires
    ACTIVE --> HOLD: authorized case-scoped preservation
    HOLD --> ACTIVE: hold released; recompute current clock
    HOLD --> REVIEW: rule changed or hold expired
    DUE --> RESTRICTED: disable ordinary access
    DUE --> REVIEW: conflict/exception requiring authority
    RESTRICTED --> DISPOSITION_PENDING: approved deletion/return/archive
    DISPOSITION_PENDING --> VERIFIED_IN_SCOPE: observed store/recipient evidence
    DISPOSITION_PENDING --> UNKNOWN: failure, missing provider proof
    REVIEW --> RESTRICTED: decision pending
    REVIEW --> HOLD: approved preservation
    UNKNOWN --> REVIEW: owner and lineage investigation
    VERIFIED_IN_SCOPE --> [*]
~~~

### 6.1. Retention Due vs. Operational Grace Windows

Systems running batch purge workers experience **lag** between due dates and confirmed disposal. Allowable SLOs/grace windows must be **approved by the record owner/Legal/Privacy** rather than padded by 90 days in monitoring config to turn overdue items compliant.

### 6.2. States Must Store Reasons and Versions

A `HOLD` record needs **hold_ref, authority, case scope, effective window, and review/release events**; `VERIFIED` needs **store/copy ref, operation, observed state/time, and evidence level**. Never store raw personal values inside monitoring state tables.

### 6.3. Reclassification and Purpose Changes

When a category becomes more sensitive or recipient/purpose shifts, re-evaluate **retention/deletion controls, current access, and copies**. Never silently edit `due_at` without a versioned review event.

## 7. Data Inventory Is the Monitoring Denominator

Excess retention cannot be measured across unknown stores. Inventories must span **production sources, caches, file stores, message brokers, analytics, developer environments, and external processors**.

| Inventory Field | Meaning |
| --- | --- |
| asset_safe_ref | Safe technical identifier, no raw PII |
| source_and_owner | Source of truth, business/data owner |
| field_category/label | Verified sensitivity and category |
| purpose/record_class | Applicable rule |
| policy_version | Effective time and authority |
| anchor_event/ref | Retention calculation milestone with provenance |
| due_at/review_at | Disposition or review deadline |
| current_state | Active, due, held, pending, or unknown |
| store_kind/location | DB, bucket, Kafka, vector, SaaS, backup |
| recipient/processor | Who can read or hold copies |
| copy_parent/ref | Lineage back to source |
| last_observed_at | Freshness of scan/readback |
| expiry_mechanism | TTL, lifecycle rule, batch purge, vendor process |
| access_guard | Whether normal reads are blocked post-due |
| hold_ref | Valid hold if applicable |
| disposition_ref/status | Evidence of action and outcome |
| verification_scope | Which systems were actually checked |
| exception_owner/expiry | Time-bounded exception authority |

### 7.1. Discover Unknown Assets Too

Cloud inventories, schema registries, broker topics, CI artifacts, file indexes, and vendor registers uncover **unowned buckets, orphan datasets, undocumented exports, and empty policy fields**. These belong to **UNKNOWN** and require owner review; never drop them from the denominator.

### 7.2. Inventory Metadata Is Also Sensitive

A map detailing identity-evidence sources, KMS paths, and recipients exposes architecture; apply **IAM, access auditing, restricted details, and metadata-only identifiers**. Do not put raw record IDs or full signed object URLs into dashboards.

### 7.3. Avoid One-Off Scans

Sources and copies continuously emerge via **new integrations, customer exports, schema changes, SaaS apps, logs, and backups**. Discovery must be **periodic and trigger-based**, tracking visibility age against deployment/processing reality.

## 8. Copy Graph: Finding Where Retention Gets Extended

A single record can spawn numerous artifacts, each with independent retention and restoration capabilities.

~~~mermaid
flowchart TD
    SRC[(Verified source record)] --> API[Task-specific API response]
    SRC --> CDC[(CDC and outbox events)]
    SRC --> LOG[(Application logs and traces)]
    SRC --> OBJ[(Object/file versions)]
    SRC --> EXPORT[(Approved export artifacts)]
    CDC --> QUEUE[(Broker topic, retries and DLQ)]
    QUEUE --> CACHE[(Cache/materialized read model)]
    QUEUE --> WAREHOUSE[(Analytics/BI lake)]
    API --> AI[(AI prompts, summaries, vectors)]
    OBJ --> BACKUP[(Snapshots/backup/DR)]
    EXPORT --> PARTNER[(Third-party processor)]
    WAREHOUSE --> BACKUP
    CACHE --> BACKUP
    LOG --> MONITOR[(SIEM/APM vendor)]
    AI --> PARTNER
    LEDGER[Policy, expiry, hold and deletion ledger] --> SRC
    LEDGER --> QUEUE
    LEDGER --> OBJ
    LEDGER --> CACHE
    LEDGER --> WAREHOUSE
    LEDGER --> AI
    LEDGER --> PARTNER
    LEDGER --> BACKUP
~~~

### 8.1. Lineage Edges Matter as Much as Nodes

A deleted source record can be **re-indexed or re-exported** if an ETL job misses the deletion event. Monitor **copy creation/updates/replays, source versions, and propagation acknowledgments**, not merely point-in-time store checks.

### 8.2. One-Way Transfers

When a partner holds downloaded copies outside your systems, you may only have **contractual attestations/requests** rather than byte-level readback. Evidence must reflect **actual observation scope** instead of marking physical deletion verified.

### 8.3. Transformed Data Retains Its Origin Obligations

Masking, aggregation, embeddings, or tokenization may establish a **new record class** with different retention; however, if still linkable or derived from a subject, **deletion/correction and recomputation obligations** still need evaluation. Never default all derived data to PUBLIC.

## 9. Threat Model for Retention Monitoring

| Threat / Gap | Scenario | Control |
| --- | --- | --- |
| Orphaned dataset | Unowned folder or bucket | Inventory discovery + quarantine |
| Wrong clock | `updated_at` reset on every batch | Versioned business anchor |
| Held data reused | Legal hold kept, marketing reads it | Restricted purpose and access policy |
| Silent TTL failure | Purge worker crashes silently for days | Expiry-vs-observed reconciliation |
| Wrong timezone | `due_at` shifted by 7 hours | UTC/time semantics tests |
| Hidden object versions | Current version deleted, old versions persist | Version-aware inventory |
| WORM confusion | Immutable copy kept past due | Approved schedule and exception |
| Queue growth | DLQ without TTL | Retention, bounded retries, and monitoring |
| CDC replay | Deleted then recreated by consumer | Current deletion/ACL ledger |
| Stale search index | Source deleted yet index keeps doc | Search purge/rebuild reconciliation |
| AI memory | Embeddings/summaries retain data | Derived-copy lifecycle |
| Logs contain secrets | Debug logging captures full payload | Source minimization and log retention |
| External processor | Contract ended without disposition | Vendor follow-up and evidence states |
| Backup restore | Restores stale ACLs and deleted rows | Isolated restore and reapply |
| Oversized audit store | Forensics keeps raw data forever | Minimal evidence and scoped hold |
| Rule downgrade | Class switched to PUBLIC to skip purge | Trusted approval/provenance |
| Permission bypass | Overdue data readable via admin API | Access-after-due tests |
| Sensor blind spot | Encrypted archive unreadable | UNKNOWN/unscannable handling |
| Bad automation | Purge deletes legally held data | Hold checks + approval |
| Scanner data exposure | Scan logs raw values | Metadata-only inspection |
| Clock tampering | Client extends `due_at` | Trusted rule/event authority |
| Denominator cheating | Measuring only systems with TTLs | Include discovered/unknown in KPIs |

### 9.1. Tampering with Retention Is Also a Policy Change

An attacker or misbehaving process could push `expires_at` far into the future, attach fake holds, or move data into an exempt archive. Enforce **immutable/audited policy change logs, approver reviews, and reconciliation to actual purpose**.

### 9.2. Do Not Measure Age Naively

A 5-year-old record might legitimately remain under statutory retention, whereas a 3-day-old session token can be critically overdue. Compare **approved applicable due dates/retention states** against observed copy statuses, factoring in role, category, and risk context.

## 10. Legal Holds, Preservation, and Exceptions

A legal hold may mandate preserving data past its ordinary retention clock, strictly within **case scope, authority, and valid timeframe**. Holds **do not grant normal processing permissions**.

### 10.1. Minimum Hold Record Fields

- `hold_safe_ref`, case/scope, requester/approver authority.
- Record class, subject/asset set, legal purpose, and effective window.
- How ordinary policies/retention rules are paused or overridden.
- Restricted access rights, allowed processors, and no-onward-share guards.
- Owner, periodic review date, and release/expiry conditions.
- Post-release disposition actions and readback requirements.

### 10.2. Holds Must Block Erroneous Purges Without Hiding from Monitoring

Dashboards must count **valid held copies** separately from **holds overdue for review or missing owners**, instead of lumping them into "not overdue." An unverified hold must never mask a retention violation.

### 10.3. Recalculate Due Dates Upon Hold Release

Do not automatically add the entire hold duration onto retention unless policy specifies doing so. The due date may have **already passed before the hold ended**; upon release, evaluate **current applicable rules, retention anchors, and disposition obligations** rather than assuming the clock restarts.

### 10.4. Preservation During Security Incidents

Incident response may require keeping restricted evidence for forensics/reporting. **Preserve only needed categories/fields and restrict access** instead of retaining entire production dumps for one small request. Once the exception ends, transition to **approved disposition**.

## 11. Erasure Rights and Excess Retention

A valid erasure/correction request (subject to law, exceptions, and identity verification) may require **handling sources and derived copies** within applicable scope. Retention monitoring must subscribe to **deletion/correction/revocation ledgers**, not just TTL schedules.

### 11.1. Two Trigger Types

1. **Time/purpose trigger:** Approved duration expires.
2. **Rights/lifecycle trigger:** Verified subject request, purpose ended, contract closed, access revoked, or privacy request.

These can intersect; policy engines must resolve **applicable rules alongside legal holds and sectoral obligations**, rather than blindly picking the earliest `due_at` and wiping everything.

### 11.2. "Source Delete" Is Not "Consumer Delete"

A CDC consumer may retain columns in a warehouse; a RAG index may hold stale chunks; backups hold snapshots; vendors hold downloads. Track **per-copy disposition plans** across states **QUEUED, ACK, CONFIRMED_IN_SCOPE, RESTRICTED_PRESERVATION, UNKNOWN**.

### 11.3. Proof of Request vs. Proof of Result

An email requesting a processor to delete data is **REQUESTED**. An HTTP 202 is **ACCEPTED**. Only appropriate in-scope evidence justifies **CONFIRMED/VERIFIED**; even then, unobserved backups or external downloads may remain.

### 11.4. Never Expose Subject Data Through Monitoring

Privacy dashboards must use **safe case refs, categories, statuses, and overdue intervals**—never broadcasting full customer names, emails, or identity documents to all SREs simply to display compliance.

## 12. Database Retention: Tables, Partitions, WAL, and Indexes

Primary databases typically run purge jobs, yet copies persist across **history tables, temporal versions, materialized views, archive schemas, replicas, WAL/binlogs, snapshots, and exported data marts**.

### 12.1. Checks for Overdue Database Data

Monitors can evaluate:
- Are there rows whose **applicable `due_at`** precedes the cutoff?
- Do those rows have **valid holds/exceptions**?
- Are they still readable via **ordinary APIs/roles**?
- Did the purge worker run with the **right partitions, filters, and versions**?
- Are history DBs, replicas, and warehouses tracked?
- Has transaction/replication lag stalled due-state propagation?
- Would restoring from backup resurrect deleted rows?

### 12.2. Row Count Zero Is Insufficient

An empty table after `DELETE` does not prove **physical pages, WAL, snapshots, or backups** are cleared; compaction, VACUUM, and MVCC behavior vary by engine. Never report "physical erasure verified" solely from `COUNT(*)=0`. Explicitly state **logical current-table disposal** alongside separate store statuses.

### 12.3. Partitioning Supports Policy, Never Replaces It

Date-based partitioning speeds up window drops, yet if retention anchors to **case closure** rather than event creation, dropping partitions by `created_at` causes premature loss or lingering retention. Compute **anchors, purposes, and holds** first, then select partitioning strategies.

### 12.4. Read Models and Audit Tables

An app may write historical records into `audit_history` for forensics while blocking normal status APIs from reading history freely. History tables need **separate purposes, access policies, schedules, retention, and disposition**; never assume audit tables are exempt from cleanup.

## 13. Object Storage, Versioning, and Lifecycle Rules

File/object storage introduces **noncurrent versions, delete markers, cross-region replication, multipart uploads, temporary presigned URLs, and object-lock retention**. Issuing a delete API call may leave noncurrent versions untouched.

### 13.1. States to Observe

| State | Risk / Gap | Check |
| --- | --- | --- |
| Current object overdue | Active over-retention | Rule/hold/last-seen |
| Current deleted, old versions kept | Hidden copy | Version listing and policy |
| Delete marker created | Invisible via ordinary GET | Noncurrent versions may remain |
| Replicated object still present | Cross-region residual | Replica lifecycle/evidence |
| Abandoned multipart upload | Temporary data persists | Incomplete upload expiry |
| Presigned URL still valid | Access despite pending delete | Token TTL and object status |
| Object lock/WORM active | Deletion blocked | Authorized hold/retention reason |
| Lifecycle transition to archive | Data still stored | Archive schedule, purpose, and restore |
| Unknown bucket owner | No retention governance | Discovery/quarantine |
| Cross-account copy | Processor or account residual | Transfer/copy graph |

### 13.2. Lifecycle Configuration Is Not Execution Evidence

A bucket rule stating "expire after N days" is **policy intent**. Observe **actual object versions, rule status, last successful run, replication lag, exception counts, and holds**, particularly because noncurrent versions carry separate lifecycles.

### 13.3. Signed URLs Are Not Identity Policies

Expiring a URL prevents future link downloads but neither erases the object nor deletes downloaded copies. Combine **object existence + recipient/share grants + download evidence where available + copy lifecycle**.

### 13.4. Object Metadata Contains Data Too

Filenames such as `customer-name-incident-2026.pdf`, object tags, and audit trails can contain personal data. Inspect metadata indexes and logs alongside object bodies, each with its own retention.

## 14. Logs, Traces, SIEM, and Diagnostic Artifacts

A common failure occurs when **logs outlive business records**, occasionally capturing raw HTTP bodies, SQL bind parameters, headers, tokens, customer IDs, or full stack traces. Even after primary data deletion, SIEM/APM tools remain identifying copies.

### 14.1. Measure the Entire Log Pipeline

Application stdout → collector → central log service → SIEM → cold archive → vendor support exports span multiple **retention domains**. Policies must map **app fields, collector transforms, index retention, archives/snapshots, external recipients, and DR**, not just node log files.

### 14.2. Minimize Data Before Logging

Sending raw request bodies to external collectors before redacting already writes raw copies into collector ingest buffers. Emit **safe structured event codes, route templates, count/latency buckets, policy refs, and minimal correlation** at the source; collector redaction acts only as defense-in-depth.

### 14.3. Security Audits Differ from Debug Logs

Incident evidence may legitimately outlast operational debug traces; that never justifies dumping **full requests/responses** into immutable audit stores. Use **metadata-only audits and scoped restricted evidence** where required.

### 14.4. Watch Snapshots and Metric Tags

Log indexes may have short retention while object-storage snapshots live far longer. Metric labels holding emails, full URLs, or raw customer IDs also create linkable data. Monitor **source logs, indexes, archives, snapshots, metrics stores, and provider copies** independently.

## 15. Queues, CDC, Retries, Compacted Topics, and DLQs

Brokers enforce age- or size-based retention, while **retry topics, DLQs, compacted topics, local connector spools, and stream state stores** frequently hold payloads past expiration.

| Component | Excess Retention Risk | Signal |
| --- | --- | --- |
| Main topic | Retention config increased | Effective config/policy drift |
| Compacted topic | Latest value retained long-term | Tombstone/compaction lag |
| Retry queue | Retries extend copy lifetime | Oldest message age |
| DLQ | Poison messages without owners | Age, TTL, backlog |
| CDC | Full before/after images | Field/copy category |
| Outbox | Published entries unpurged | `delivered_at` vs. `due_at` |
| Replica/archive | Copies persist elsewhere | Region/version inventory |
| Stream state | Deleted subject still in state store | State TTL/refresh status |
| Connector spool | Failed uploads retain raw events | Last-seen age/owner |

### 15.1. Tombstones Do Not Prove Global Erasure

Compacted logs follow specific semantics; old segments, replicas, consumer stores, and backups can still hold old bytes. Distinguish **tombstone produced, compaction observed, consumer state reconciled, and historical copy disposition**.

### 15.2. DLQs Are Not Retention-Exempt Vaults

DLQs often capture raw failed payloads and stack traces. Assign **category, restricted access, owner, disposition window, bounded retries/redrive, and safe error metadata**. When payloads cannot be inspected, hold them in controlled quarantine for review rather than marking CLEAN.

### 15.3. Retries Can Falsely Reset TTLs

If every retry constructs a fresh event with `created_at=now`, TTL stretches indefinitely. Preserve the **original purpose/record anchor and `first_seen_at`**, preventing requeues from extending legal or business retention.

### 15.4. Replay After Deletion

Rebuilding state from historical CDC or event logs must apply the **current deletion/correction/ACL/retention ledger**; historical publish authority does not permit reuse today.

## 16. Caches, Materialized Views, Search, and Vector Indexes

Caches maintain independent TTLs; if TTL resets on read or invalidation skips a consumer, expired data continues to be served.

### 16.1. Cache Expiry Must Not Exceed Source Authority

For sensitive cached entries, enforce `cache_expire_at = min(cache_rule_expiry, source_authorized_expiry)` alongside **on-read authorization** where appropriate. Never let cache refreshes extend retention beyond the approved anchor.

### 16.2. Search and Materialized Read Models

A source DB `DELETE` does not guarantee removal from search indexes. Monitor **source deletion events → index update ACKs → query visibility readbacks**, and test **backfills, reindexing, and DR restores** for data resurrection.

### 16.3. Vector Embeddings and Chunks

Embedding/chunk text, metadata, and source refs can remain linkable; assign **classification, source version, purpose, expiry, access, deletion, and provider copy mapping**. Never mark float vectors anonymous solely by format.

### 16.4. Browser, CDN, and Offline Caches

Client caches, service workers, mobile offline stores, and CDNs limit direct observability. Combine **minimal payloads, `Cache-Control/no-store` where required, short-lived capabilities, origin auth checks**, and transparent reporting of uninspectable client copies.

### 16.5. Two Separate Questions

**"Do bytes still exist?"** and **"Can ordinary users read them?"** test different controls. Denying an application role does not verify storage deletion; an empty current table does not verify empty snapshots or backups.

## 17. Analytics, BI, Lakehouses, and Machine Learning Datasets

Raw/bronze, clean/silver, aggregate/gold, feature stores, notebook exports, training/evaluation sets, and data marts represent **distinct copies** with separate purposes and retention schedules.

### 17.1. Low Storage Cost Is Not a Retention Rationale

Cold archives of raw PII remain vulnerable to access or restoration. Audit **dataset owners, purposes, source/subject linkage, partition expiries, warehouse time-travel, lake object versions, query result exports, and backups**.

### 17.2. Aggregation Is Not Automatically Anonymous

Small cohorts, repeated slicing, or rare attribute combinations can still identify individuals. Aggregate datasets may qualify for distinct retention **only after formal assessment**, never auto-labeled PUBLIC because a table is named `daily_counts`.

### 17.3. ETL Can Resurrect Deleted Data

Catch-up jobs reading snapshots predating erasure can reload deleted customers into the gold layer. Filter against the **current deletion ledger and source access states** before publishing; trace lineage from raw inputs to derived assets.

### 17.4. Model Training Copies

Old training datasets linger in feature stores, evaluation sets, checkpoints, and downloaded notebooks. Lifecycle tracking must evaluate **model/provider controls, training-source versions, retraining/unlearning feasibility, and evidence limits**, rather than assuming deleting a CSV erased model memory.

## 18. AI Agents, Prompt Traces, and Memory Retention

An AI application can persist **raw prompts, tool outputs, chat histories, uploaded files, retrieved chunks, vector indexes, long-term agent memory, evaluation traces, and provider caches/backups**.

### 18.1. Prompt Inputs and Outputs Follow Different Lifecycles

Redacting an output does not undo sending raw input to a model. Minimize data at **source queries/tool projections**, and inspect stored prompts, traces, and provider recipient policies.

### 18.2. Agent Memory Needs Anchors, Tenant Scope, and Purpose

Memory entries require **safe source refs/versions, categories, tenant/actor ACLs, purposes, last authorized uses, expiries, and deletion lineage**. Completing a task must not turn customer notes into perpetual personalization memory.

### 18.3. Provider Features and Account Tiers Alter Retention

A vendor may separate API inference, enterprise tenants, file uploads, evaluation stores, and consumer accounts; "no training" does not imply zero retention. Verify **exact tenant/provider/feature/region, data-use terms, expiry, deletion controls, and subprocessors**.

### 18.4. Never Claim Guaranteed Model Erasure Without Basis

Deleting input data may not erase influence from trained models; apply **applicable assessments, vendor inquiries, model lineage, and technical remediation** per case. Report verified, pending, and unknown scopes honestly.

## 19. Local Development, CI, and Test Data

Development pipelines include **local DBs, Docker volumes, IDE histories, Git/LFS history, test snapshots, CI logs, issue tickets, and cloud sync**.

### 19.1. Synthetic-First

Test fixtures should use **synthetic data covering edge cases**; a filename like `sample.csv` does not guarantee synthetic content. Track **provenance, file categories, permitted dev workspaces, and artifact expiries**.

### 19.2. CI Runners and Artifacts

CI reports may be downloaded locally or uploaded to third-party test platforms. Monitor **runner teardown, caches, artifact retention, remote copies, screenshots, and support exports**.

### 19.3. Stopping Containers Does Not Delete Volumes

Docker/Podman named volumes, VM snapshots, and local databases outlive stopped containers. Cleanups must be **scoped, owner-verified, and hold-aware**; never use blanket purges just to polish KPIs.

### 19.4. Incident Evidence Attached to Tickets

HAR files, stack traces, heap dumps, screenshots, and notebook outputs frequently hold real PII or credentials. Monitor **ticket closure → attachment expiry, user downloads, vendor access, metadata-only reporting**, and restricted case evidence when authorized.

## 20. Third Parties, SaaS, and Cross-Border Copies

Source retention schedules do not automatically synchronize with **processors, subprocessors, backup vendors, AI providers, remote support, and external exports**.

### 20.1. External Evidence States

| Evidence Status | Meaning |
| --- | --- |
| TRANSFER_APPROVED | Sharing authorized within scope |
| SENT | Transmission attempted |
| ACKNOWLEDGED | Transport/recipient accepted request |
| DISPOSITION_REQUESTED | Disposition requested |
| PROVIDER_ATTESTED | Provider attested per contract |
| VERIFIED_IN_SCOPE | Supported by appropriate readback/evidence |
| RESTRICTED_PRESERVATION | Valid hold/retention obligation applies |
| UNKNOWN_RESIDUAL | Insufficient visibility to verify |

An HTTP 202 does not equal verified deletion; even a provider attestation may not verify that offline downloads disappeared.

### 20.2. Onward Processors

Vendors rely on external storage, analytics, AI, support, and DR services. Transfer/copy maps must track **exact entities, categories, purposes, retention, subprocessor changes, and follow-ups**, never stopping at the first-hop vendor endpoint.

### 20.3. Contract Termination

When a contract ends, **block new exports, revoke keys/share grants, request return/deletion, verify preservation duties and backups, and track receipts/evidence**. Never treat contract expiration itself as proof that bytes vanished.

### 20.4. Legal Requirements Must Come from Designated Owners

Legal/Privacy determine retention mandates, exceptions, and cross-border duties per **record type, jurisdiction, recipient, and effective date**—never hardcode universal TTLs by country name in application logic.

## 21. Architecture for Excess Retention Monitoring

Separate the **policy control plane, metadata collectors, comparison engine, triage, approved disposition workers, and evidence ledger**.

~~~mermaid
flowchart TD
    CATALOG[Trusted data classification inventory] --> PDP[Retention policy decision engine]
    RULES[Approved schedules and business anchors] --> PDP
    HOLDS[Hold, exception and rights ledgers] --> PDP
    DB[Database metadata collector] --> OBS[Observed copy inventory]
    OBJ[Object versions and backup inventory] --> OBS
    MQ[Broker, retries, DLQ, CDC] --> OBS
    IDX[Cache, search, AI, analytics] --> OBS
    EXT[External processor evidence] --> OBS
    PDP --> DIFF[Expected vs observed retention state]
    OBS --> DIFF
    DIFF -->|Compliant/held| DASH[Coverage and risk dashboard]
    DIFF -->|Overdue/unknown| TRIAGE[Owner review and severity]
    TRIAGE --> RESTRICT[Restrict normal access as appropriate]
    TRIAGE --> PLAN[Approved scoped disposition plan]
    PLAN --> WORKER[Least-privileged store-specific worker]
    WORKER --> VERIFY[Readback and residual-copies review]
    VERIFY --> EVIDENCE[Metadata-only evidence ledger]
    EVIDENCE --> DASH
~~~

### 21.1. Scanning Without Repeatedly Reading Raw Payloads

Rely primarily on **asset refs, classes/categories, anchor/due times, owners, copy types, last observations, holds, storage TTLs, source versions, and disposition states**. Inspect content only when necessary under strict authorization in restricted environments to prevent building a monitoring PII lake.

### 21.2. Separation of Duties

Collectors hold **metadata-read** access only; purge workers hold **scoped IAM/plan/version checks**; dashboard viewers need no raw record access. For external vendors, execute via approved contractual/API workflows rather than assuming direct delete privileges.

### 21.3. Never Hide Coverage Gaps

Unsupported stores, expired connectors, or unverified providers must report **UNKNOWN** with an owner and review deadline. Never mark unscannable targets COMPLIANT.

## 22. Detection Signals and Alert Categorization

| Signal | Source | Meaning |
| --- | --- | --- |
| `active && due_at` passed | Source/catalog | Candidate overdue; check holds |
| Purge worker `last_success` too old | Scheduler | Stalled disposition |
| Overdue backlog size/age | Queue/worker | SLO breach risk |
| Noncurrent object versions | Storage | Hidden copies |
| Oldest DLQ/retry message | Broker | Forgotten payloads |
| Source deletion absent in index | Search/CDC | Copy propagation lag |
| Stale vector memory | AI pipeline | Source-derived data persists |
| API read observed past purpose end | Access audit | Active unauthorized reuse |
| Hold review overdue | Hold registry | Stale preservation exception |
| Unknown owner/assets | Inventory | Coverage/authority gap |
| Cross-region backup copy | DR catalog | Long retention/recipient scope |
| External erasure request pending | Vendor register | Third-party residual |
| Policy/config drift | IaC/runtime | TTL disabled/modified |
| Missing scan freshness | Collector health | Incomplete coverage |
| Schema/category upgrade | Data catalog | New retention requirements |
| Restore resurrected record | DR test | Current ledger not reapplied |

### 22.1. Alerts Need Severity and Confidence

An active overdue CONFIDENTIAL raw dataset takes priority over a synthetic fixture awaiting cleanup. Score using **classification, overdue duration, volume, actor accessibility, copies/recipients, and confidence**. Scores guide triage rather than serving as legal rulings.

### 22.2. Track Valid Holds Separately

Do not hide held records from dashboards; measure **valid scoped holds, overdue reviews, missing authority, and ordinary-access violations**. Preservation holds never authorize normal business processing.

### 22.3. "Read After Expiry" Alerts

Expired data **actively read or fed into AI, marketing, or exports** is higher urgency than restricted data merely awaiting cleanup. Log safe event codes, actor/task refs, and purposes for incident triage.

## 23. Cadence, Sensor Freshness, and UNKNOWN Handling

No single cadence suits every store. Short-lived session caches benefit from **event-driven invalidation**; DR backups rely on scheduled checks and restore drills; vendor confirmations align with contracts.

| Asset | Event-Driven | Scheduled |
| --- | --- | --- |
| DB records | Case close/subject erasure | Overdue rows vs. approved rules |
| Redis/cache | Access revoke/deletion | TTL drift |
| Object versions | Delete/replicate/version events | Version age and lifecycle readback |
| DLQ/retries | Error/requeue | Oldest age/owner/TTL |
| AI memory/index | Purpose end/source correction | Provenance and expiry audit |
| Analytics | ETL/rebuild | Layer/partition lifecycle |
| CI artifacts | Job end | Aging inventories |
| Backup/DR | Snapshot/restore | Retention and revalidation drills |
| External vendors | Rights/contract end | Attestation and residual review |
| Hold ledger | Issue/release | Authority/review deadlines |

### 23.1. Alert Fatigue and SLOs

Use risk-based severity, aggregation, owner routing, and re-alerting only on meaningful state shifts. Permissible operational lag must have an **approved scope/SLO** rather than silently raising thresholds to turn dashboards green.

### 23.2. UNKNOWN Requires Aging and Accountability

Track **last_observed_at, failure reason, owner, expected cadence, review_due, and last approval**. Never count unknowns inside the "compliant" numerator. For high-risk assets, **restrict further exports or require manual review** until visibility returns.

## 24. Illustrative SQL: Finding Overdue Copies Without Reading Raw PII

Monitoring queries should run against a **controlled metadata retention index** instead of executing `SELECT *` on customer tables and pushing raw values to dashboards. An illustrative index stores `asset_safe_ref`, `source_version`, `record_class`, `policy_ref`, `anchor_at`, `due_at`, `store_kind`, `copy_parent_ref`, `observed_state`, `last_observed_at`, `disposition_state`, and `owner_safe_ref`.

### 24.1. Candidate Overdue Assets Excluding Valid Holds

~~~sql
-- Illustrative PostgreSQL-style SQL on a retention metadata store.
-- :as_of and :min_observed_at must be trusted bound parameters.
-- This query generates candidate alerts ONLY; it never executes DELETE.
SELECT
    a.asset_safe_ref,
    a.record_class_code,
    a.policy_ref,
    a.store_kind,
    a.due_at,
    a.owner_safe_ref,
    a.observed_state,
    a.last_observed_at
FROM retention_asset_index AS a
WHERE a.due_at IS NOT NULL
  AND a.due_at < :as_of
  AND a.last_observed_at >= :min_observed_at
  AND a.observed_state IN ('PRESENT', 'READABLE', 'COPY_PRESENT')
  AND a.disposition_state NOT IN ('VERIFIED_IN_SCOPE')
  AND NOT EXISTS (
      SELECT 1
      FROM authorized_retention_hold AS h
      WHERE h.asset_safe_ref = a.asset_safe_ref
        AND h.hold_state = 'ACTIVE'
        AND h.valid_from <= :as_of
        AND (h.valid_until IS NULL OR h.valid_until > :as_of)
        AND h.approval_state = 'VERIFIED'
  )
ORDER BY a.due_at ASC, a.asset_safe_ref ASC
LIMIT :approved_batch_size;
~~~

**Limitations:** This query neither validates **row-level schedule/categorization accuracy** nor sees external vendor copies absent from the index. `valid_until IS NULL` is valid only if policy allows indefinite holds with periodic reviews; missing expiration or approval should route to **UNKNOWN** rather than assuming permanent holds.

### 24.2. Finding Assets Missing Rules, Owners, or Observations

~~~sql
SELECT
    asset_safe_ref,
    store_kind,
    record_class_code,
    policy_ref,
    owner_safe_ref,
    last_observed_at
FROM retention_asset_index
WHERE policy_ref IS NULL
   OR owner_safe_ref IS NULL
   OR due_at IS NULL
   OR last_observed_at IS NULL
   OR last_observed_at < :freshness_cutoff
ORDER BY last_observed_at NULLS FIRST
LIMIT :approved_batch_size;
~~~

This result set represents a **coverage gap requiring triage**, never a default deletion list. A policy triggered by a future business event can validly have an empty `due_at`, provided it carries an **approved pending-anchor state** distinct from missing classification.

### 24.3. Detecting Lag Between Source Deletion and Derived Copies

~~~sql
SELECT
    c.copy_safe_ref,
    c.source_safe_ref,
    c.store_kind,
    c.last_observed_at,
    s.deletion_request_safe_ref
FROM derived_copy_index AS c
JOIN source_lifecycle_ledger AS s
  ON s.source_safe_ref = c.source_safe_ref
WHERE s.current_state = 'DELETED_OR_RESTRICTED'
  AND c.current_state IN ('PRESENT', 'READABLE')
  AND NOT EXISTS (
      SELECT 1
      FROM authorized_retention_hold AS h
      WHERE h.asset_safe_ref = c.copy_safe_ref
        AND h.hold_state = 'ACTIVE'
        AND h.approval_state = 'VERIFIED'
  )
ORDER BY c.last_observed_at ASC
LIMIT :approved_batch_size;
~~~

Production systems require **matching tenant/source version/scope joins, destination-specific retention rules, and preservation exceptions**, avoiding the assumption that every held source requires wiping derived copies.

### 24.4. Never Trust Client Timestamps as Source of Truth

A client application may send a `last_modified` timestamp misaligned with business clocks. Queries must read from a **trusted retention index** fed by approved source events and policy registries. Historical migrations should record **timestamp provenance** and never conflate `migration_time` with `created_at`.

### 24.5. Minimize Access Inside Monitoring Queries Too

Monitoring needs no full customer IDs, bodies, passport numbers, or record payloads. Use **opaque safe refs**, grant read-only access on retention metadata, store **safe aggregations**, and isolate restricted case evidence. Never print bind parameters containing sensitive identifiers in SQL diagnostic logs.

## 25. Policy-as-Code for Excess Retention Monitoring

The YAML below is an **illustrative internal registry model**, not vendor syntax for PostgreSQL, S3, Kafka, Redis, Elasticsearch, Azure, OpenTelemetry, or DLP tools. A declaration alone neither enables TTLs nor erases bytes; it requires **per-store adapters, approved owners, runtime enforcement, and readback verification**.

~~~yaml
policy_id: excess-retention-monitoring-v3
policy_version: 3
state: APPROVED_POLICY
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
topic: Excess retention

sources_of_truth:
  data_inventory: verified-asset-source-field-and-copy-registry
  classification: approved-category-label-and-provenance-catalog
  processing_purpose: current-purpose-and-recipient-authority
  retention_schedule: records-approved-versioned-rules
  business_anchor: trusted-record-lifecycle-events
  legal_hold: case-scoped-authorized-hold-ledger
  deletion: current-erasure-correction-revocation-ledger
  role_authorization: approved-actuator-and-operator-permissions
  transfer_ledger: approved-processor-subprocessor-copy-register

defaults:
  unknown_asset_owner: RESTRICT_AND_REVIEW
  missing_classification: UNKNOWN_NOT_COMPLIANT
  missing_retention_rule: UNKNOWN_NOT_COMPLIANT
  ambiguous_anchor: REVIEW_NO_AUTO_DELETE
  absent_or_stale_store_observation: UNKNOWN
  unverified_hold: REVIEW_NO_AUTO_DELETE
  verified_hold: PRESERVE_WITH_RESTRICTED_ACCESS
  active_use_after_expiry: ALERT_HIGH_AND_CONTAIN
  expired_without_hold: DISPOSITION_REVIEW
  scan_failure: REPORT_COVERAGE_GAP
  deletion_ack_only: NOT_VERIFIED
  provider_attestation_only: ATTESTED_NOT_RAW_BYTE_PROOF
  hard_delete_outside_approved_scope: DENY
  raw_payload_log_on_error: DENY
  restore_without_current_policy_replay: DENY_SERVING

record_class_rules:
  - id: session-cache
    owner_ref: identity-session-owner
    data_category: linkable_session_state
    purpose_ref: active-session-only
    anchor_event: verified-session-expiry-or-revocation
    retention_rule_ref: approved-session-lifecycle
    permitted_store_classes:
      - app-cache
      - session-index
    prohibited_long_term_copies:
      - general-debug-logs
      - generic-data-lake
    disposition:
      source: EXPIRE_OR_REVOKE
      dependent_caches: INVALIDATE
      monitoring: VERIFY_NON_READABLE_AND_EXPIRY

  - id: support-case
    owner_ref: approved-support-records-owner
    data_categories:
      - personal_contact
      - unstructured_personal_content
    purpose_ref: resolve-scoped-customer-support-case
    anchor_event: verified-case-closure
    retention_rule_ref: approved-case-record-schedule
    special_checks:
      - free-text-and-attachments-provenance
      - separate-evidence-hold-ledger
      - restricted-external-vendor-copy-register
    disposition:
      normal_copy: DELETE_OR_REDACT_ACCORDING_TO_RULE
      held_copy: PRESERVE_RESTRICTED
      search_and_ai: DELETE_OR_REBUILD_APPROVED_DERIVED
      evidence: VERIFY_PER_STORE

  - id: operational-logs
    owner_ref: observability-owner
    data_category: operational-metadata
    anchor_event: event-written-to-approved-source-log
    retention_rule_ref: approved-diagnostics-log-schedule
    field_contract:
      allow:
        - safe-event-code
        - route-template
        - error-class
        - duration-bucket
        - policy-version
      deny:
        - raw-http-body
        - live-authentication-secret
        - full-sql-bind-values
        - identity-document
        - raw-signed-url
    copies:
      - node-agent
      - log-index
      - cold-archive
      - siem-processor
    monitoring: CHECK_EVERY_COPY_AND_LOG_SCHEMA

  - id: ai-support-derived
    owner_ref: approved-ai-product-owner
    data_categories:
      - derived-sensitive
      - linkable-identifier
    anchor_event: verified-source-purpose-or-conversation-end
    retention_rule_ref: approved-ai-request-and-memory-schedule
    copy_types:
      - prompt
      - tool-response
      - model-trace
      - vector-chunk
      - agent-memory
      - provider-cache
    disposition:
      on-source-revocation: RECHECK_ACL_AND_DELETE_OR_RESTRICT
      on-purpose-end: APPLY_APPROVED_RULE
      external_copies: FOLLOWUP_AND_REPORT_EVIDENCE_LEVEL

  - id: backup-snapshot
    owner_ref: disaster-recovery-owner
    purpose_ref: approved-disaster-recovery
    anchor_event: snapshot-creation
    retention_rule_ref: approved-backup-rotation
    required_checks:
      - source-category-and-key-access
      - region-and-copy-location
      - immutability-and-hold
      - full-and-incremental-dependency
      - restore-reapplies-current-deletion-ledger
    disposition:
      expire_according_to_backup_policy: true
      no_claim_per-subject-physical-delete_without_evidence: true

copy_inventory:
  required_fields:
    - asset_safe_ref
    - source_safe_ref_and_version
    - record_class_and_category
    - approved_purpose_ref
    - store_kind_and_location_ref
    - copy_parent_ref
    - owner_safe_ref
    - expiry_rule_and_anchor_ref
    - hold_ref_if_applicable
    - last_observed_at
    - disposition_state_and_evidence_ref
  discovery_sources:
    - database-tables-and-archive-manifests
    - object-version-inventories
    - broker-topic-retry-dlq-catalog
    - cache-and-search-index-metadata
    - analytics-feature-and-ai-asset-catalog
    - ci-artifact-and-developer-copy-register
    - cloud-backup-and-snapshot-inventories
    - vendor-processor-register

monitoring:
  expected_check_types:
    - expiry-versus-observed-present
    - current-access-after-purpose-end
    - scheduler-job-health-and-purge-lag
    - invalid-or-unreviewed-legal-holds
    - object-noncurrent-versions-and-replicas
    - dlq-oldest-age-and-retry-reset
    - source-to-copy-deletion-propagation
    - restore-data-resurrection
    - retention-policy-config-drift
    - unverified-processor-disposition
    - inventory-and-connector-freshness
  risk_factors:
    - effective-data-category
    - overdue-duration
    - accessible-after-expiry
    - data-volume
    - number-and-type-of-recipients
    - evidence-confidence
    - unknown-copies
  cadence:
    event_triggers:
      - source-purpose-ended
      - account-or-token-revoked
      - privacy-rights-request-verified
      - new-copy-created
      - legal-hold-issued-or-released
      - backup-restore-or-replay
    periodic:
      - owner-approved-risk-based-schedule
  unknown_state:
    never_report_as_compliant: true
    assign-owner-and-review-deadline: true
    block-sensitive-new-use-if-risk-requires: true

disposition_enforcement:
  require-current-owner-and-task: true
  require-rule-version-and-source-anchor: true
  require-verified-hold-check: true
  require-exact-target-and-record-scope: true
  require-store-specific-worker-grants: true
  require-idempotency-and-concurrency-fencing: true
  prevent-global-wildcard-cleanup: true
  require-observed-post-action-state: true
  keep-raw-payload-out-of-audit: true
  unknown-external-copies-remain-open: true

evidence_states:
  - DISCOVERED
  - ACTIVE
  - DUE
  - RESTRICTED
  - DISPOSITION_REQUESTED
  - ACKNOWLEDGED
  - VERIFIED_IN_SCOPE
  - RESTRICTED_PRESERVATION
  - PENDING_EXTERNAL
  - UNKNOWN_RESIDUAL

change_review:
  triggers:
    - new-record-class-category-or-source
    - new-expiry-anchor-or-retention-rule
    - new-object-versioning-backup-region-or-snapshot-policy
    - new-schema-log-field-broker-topic-or-dlq
    - new-analytics-ai-feature-or-provider
    - new-data-export-processor-or-subprocessor
    - new-legal-hold-or-data-rights-rule
    - scan-connector-visibility-degraded
    - retention-breach-or-restore-resurrection
~~~

### 25.1. Policy-as-Code Requires Compiled Enforcement

Each `retention_rule_ref` must map to an **approved schedule with duration, anchor, and conditions**; adapters for object stores, DBs, brokers, and vendors carry differing semantics. Never treat `state: APPROVED_POLICY` as runtime proof that TTL jobs are running.

### 25.2. Scope by Source, Recipient, and Purpose

One record class can span multiple copies with distinct schedules: **operational copies, archived financial evidence, restricted legal holds, backups, and external recipients**. Never apply a global `expire_at` without clear source, purpose, and authority.

### 25.3. UNKNOWN Is a Valid Outcome, Not an Error to Force Green

When policies are missing, sensors lose access, encrypted objects are unreadable, or vendors have not confirmed, record **UNKNOWN** and trigger review. Never flip `"compliant=true"` just to silence alerts.

## 26. Pseudocode: Detecting Excess Retention from Metadata

The Python pseudocode below uses illustrative service interfaces and is not meant for production execution. It clarifies **trusted time/retention authorities, observation freshness, hold authority, actor access, and policy versions**. Real implementations require transaction isolation, distributed scheduling, error retries, and authentication.

~~~python
def classify_retention_observation(asset, now_utc, services):
    catalog = services.data_catalog.verified_current(asset.safe_ref)
    if catalog is None:
        return {"state": "UNKNOWN", "reason": "catalog_missing"}

    owner = services.owners.current_for(catalog)
    if owner is None:
        return {"state": "UNKNOWN", "reason": "owner_missing"}

    rule = services.retention_rules.current_approved_rule(
        catalog.record_class, catalog.purpose_ref, catalog.source_ref
    )
    if rule is None:
        return {"state": "UNKNOWN", "reason": "schedule_missing"}

    anchor = services.lifecycle.trusted_anchor(
        catalog.source_ref, rule.anchor_event_ref
    )
    if anchor is None:
        return {"state": "REVIEW", "reason": "anchor_unverified"}

    observed = services.store_observations.current_metadata(asset.safe_ref)
    if observed is None or not services.sensors.is_fresh(
        observed, rule.monitoring_cadence_ref, now_utc
    ):
        return {"state": "UNKNOWN", "reason": "observation_stale"}

    hold = services.holds.current_verified_hold(
        asset.safe_ref, catalog.source_ref, now_utc
    )
    if hold is not None:
        if not services.holds.is_scoped_and_reviewed(hold):
            return {"state": "REVIEW", "reason": "hold_review_required"}
        return {
            "state": "RESTRICTED_PRESERVATION",
            "safe_hold_ref": hold.safe_ref,
        }

    if services.holds.has_unverified_hold_candidate(asset.safe_ref):
        return {"state": "REVIEW", "reason": "hold_authority_unknown"}

    expiry = services.retention_rules.calculate_applicable_expiry(
        rule=rule,
        trusted_anchor=anchor,
        source_state=catalog.lifecycle_state,
        now_utc=now_utc,
    )
    if expiry is None:
        return {"state": "REVIEW", "reason": "clock_unresolved"}

    if services.rights.current_restriction_requires_earlier_action(
        catalog, asset, now_utc
    ):
        # Never bypass legal holds or record-specific obligations;
        # erasure rights require authorized determination.
        expiry = services.rights.approved_earlier_disposition_date(
            catalog, asset, expiry
        )

    if now_utc < expiry:
        return {"state": "WITHIN_APPROVED_RETENTION"}

    if observed.state in ("ABSENT_VERIFIED", "DISPOSED_VERIFIED"):
        return {"state": "VERIFIED_IN_SCOPE",
                "evidence_ref": observed.safe_evidence_ref}

    if observed.state in ("PRESENT", "READABLE", "COPY_PRESENT"):
        risk = services.risk.assess_metadata_only(
            category=catalog.categories,
            overdue_duration=now_utc - expiry,
            recipient_count=asset.recipient_count,
            accessible=observed.readable_by_normal_role,
            evidence_confidence=observed.confidence,
        )
        return {
            "state": "OVERDUE_PRESENT",
            "risk_tier": risk.safe_tier,
            "owner_ref": owner.safe_ref,
            "rule_ref": rule.safe_ref,
        }

    return {"state": "UNKNOWN", "reason": "observation_ambiguous"}
~~~

### 26.1. Compute Calendars and Laws Accurately

`calculate_applicable_expiry` is an **abstraction**, not `anchor + 30*86400`. Rules may depend on **calendar months, local business dates, contract closures, or legal hold releases**. Test time zones, DST transitions, leap years, and rule versions.

### 26.2. Readback Applies Strictly Within Scope

`ABSENT_VERIFIED` from object store A does not prove SaaS B erased its copy. Evidence must identify **copy IDs, region/store, observation timestamp, and verifier identity/permission scope**, leaving unverified external copies in separate states.

### 26.3. Never Auto-Delete Immediately When the Engine Returns OVERDUE_PRESENT

Detection yields a **candidate finding**. It must pass **owner/hold checks, approved disposition plans, store-specific execution, concurrency/version revalidation, and evidence readback** before marking completion.

## 27. Pseudocode: Scoped Disposition with Hold Checks and Readback

Detection and deletion must remain separate workflows. An automated purge worker can destroy legally required records if **a hold arrives between scan and purge**, a record class shifts, tenants collide, or an incident requires forensic preservation.

~~~python
def execute_approved_retention_disposition(
    actor, approved_plan_ref, services
):
    identity = services.identity.require_authenticated(actor)
    plan = services.disposition_plans.current_approved(approved_plan_ref)
    if plan is None:
        return {"status": "DENIED", "reason": "plan_not_approved"}

    if not services.authz.can_execute_scoped_disposition(identity, plan):
        return {"status": "DENIED", "reason": "actor_not_authorized"}

    asset = services.copy_ledger.get_verified_asset(plan.asset_safe_ref)
    if asset is None:
        return {"status": "REVIEW", "reason": "asset_not_found"}

    # Fencing: never execute a plan after the record, policy,
    # owner, or store/tenant scope has changed.
    if not services.disposition_plans.still_matches_current_state(
        plan=plan,
        asset=asset,
        expected_source_version=plan.source_version,
        expected_policy_version=plan.policy_version,
        exact_store_ref=plan.store_ref,
        exact_tenant_ref=plan.tenant_ref,
    ):
        return {"status": "REVIEW", "reason": "plan_stale"}

    # Final check before destructive action.
    if services.holds.has_verified_or_unresolved_candidate(
        asset, plan.evaluation_time_utc
    ):
        services.copy_ledger.restrict_normal_processing_if_approved(asset)
        return {"status": "PRESERVE_OR_REVIEW", "reason": "hold_present"}

    if not services.retention_rules.disposition_currently_due(
        asset, plan, services.clock.trusted_now_utc()
    ):
        return {"status": "REVIEW", "reason": "due_state_changed"}

    if not services.stores.exact_target_is_owned_and_in_scope(
        asset.safe_ref, plan.store_ref, plan.tenant_ref
    ):
        return {"status": "DENIED", "reason": "target_scope_unknown"}

    if plan.action not in services.disposition.allowed_actions(asset, plan):
        return {"status": "DENIED", "reason": "action_unapproved"}

    with services.operations.idempotent_scoped_operation(
        operation_ref=plan.safe_operation_ref
    ) as operation:
        if operation.readback_verified_in_scope:
            return {"status": "ALREADY_VERIFIED_IN_SCOPE"}

        services.access.restrict_normal_access_if_applicable(asset, plan)
        requested = services.store_specific_worker.execute_exact_action(
            asset_ref=asset.safe_ref,
            store_ref=plan.store_ref,
            action=plan.action,
            expected_version=plan.source_version,
            delete_scope=plan.explicit_targets,
        )
        services.copy_ledger.record_request_metadata_only(
            asset.safe_ref,
            requested.safe_operation_ref,
            requested.safe_result_code,
        )

    # Never treat request.ack as proof of disposal.
    observed = services.store_observations.readback_in_approved_scope(
        asset.safe_ref, plan
    )

    if observed is None:
        services.copy_ledger.mark_pending_or_unknown(asset.safe_ref)
        return {"status": "PENDING_VERIFICATION"}

    if services.evidence.confirmed_disposition_in_scope(plan, observed):
        services.copy_ledger.mark_verified(
            asset.safe_ref, observed.safe_evidence_ref
        )
        services.derived_copies.queue_reconciliation(
            asset.source_safe_ref, plan
        )
        return {"status": "VERIFIED_CURRENT_TARGET_ONLY"}

    services.copy_ledger.mark_residual_or_failed(
        asset.safe_ref, observed.safe_status_code
    )
    return {"status": "RESIDUAL_OR_FAILED"}
~~~

### 27.1. Pseudocode Does Not Implement Secure Erasure by Itself

Every store behaves differently: **SQL logical delete/MVCC, object version delete, queue tombstone, cache invalidation, provider API, cryptographic erasure**. Store-specific adapters must define approved operations, safeguards, and limits instead of using one generic `delete(path)` for everything.

### 27.2. Re-Check Holds Immediately Before Action

If a hold is placed after scanning, a scheduled purge must never proceed on stale approval. Architectural **atomicity/fencing** is needed to avoid races between hold issuance and deletion; this often requires transactions, locks, or coordination beyond two simple `if` checks.

### 27.3. Never Let Monitoring Self-Elevate Privileges

A dashboard must never hold wildcard storage deletion APIs. Purge workers use **least-privileged service identities** scoped to exact stores, tenants, record classes, and owner-approved operations, keeping metadata-only traces.

### 27.4. External Processors Need Separate Workflows

For vendor copies, `execute_exact_action` may merely issue a **contractual deletion request**, not erase bytes on disk. Separate **request sent, provider acknowledged, evidence verified, and residual unknown**, never assigning `VERIFIED` from HTTP 200 alone.

### 27.5. Idempotency Is Essential

Jobs retry after timeouts. Use **stable operation refs, expected versions, and completion states** to prevent deleting out-of-plan targets or double-reporting. Retries must never reset due dates.

## 28. Evidence Model: Knowing Exactly What Was Verified

A strong retention system records **intended rule, observed state, action, and evidence confidence**. You cannot rely on a boolean `deleted=true`.

### 28.1. Evidence Levels

| Level | Example | Reasonable Conclusion |
| --- | --- | --- |
| POLICY_INTENT | Bucket has lifecycle rule | Intended configuration exists |
| REQUESTED | Purge API accepted request | Action requested |
| ACKNOWLEDGED | Store returned accepted | Request accepted under store semantics |
| LOGICAL_READBACK | Ordinary query returns no row | Current logical view no longer serves row |
| STORE_VERSION_READBACK | Checked versions/targets absent | Verified within object/version scope |
| COPY_CHAIN_RECONCILED | Identified derived stores checked | Mapped scope processed |
| PROVIDER_ATTESTED | Vendor confirmed via process | Relies on provider attestation, no direct byte visibility |
| RESTORE_REVALIDATED | DR test reapplied deletion/ACL ledger | No resurrection inside test scope |
| RESIDUAL_UNKNOWN | Unchecked externals/downloads/backups | Cannot claim all copies erased |

### 28.2. Illustrative Evidence JSON Sample

~~~json
{
  "evidence_id": "retention-check-safe-00017",
  "asset_safe_ref": "copy-opaque-214",
  "source_safe_ref": "record-opaque-933",
  "record_class_ref": "support-case-record",
  "policy_ref": "approved-retention-schedule-v8",
  "anchor_event_ref": "verified-case-close-event",
  "applicable_due_at": "2026-09-30T00:00:00Z",
  "evaluation_as_of": "2026-11-30T00:00:00Z",
  "store_class": "search-index",
  "observed_state": "ABSENT_IN_APPROVED_READBACK_SCOPE",
  "disposition_operation_ref": "safe-disposition-op-88",
  "disposition_status": "VERIFIED_IN_SCOPE",
  "verification_method": "scoped-query-and-source-version-check",
  "last_observed_at": "2026-11-30T00:00:00Z",
  "remaining_copy_states": {
    "primary_search_index": "VERIFIED_IN_SCOPE",
    "backup_snapshot": "RESTRICTED_RETENTION_REVIEW",
    "external_processor": "UNKNOWN_RESIDUAL"
  },
  "safe_owner_ref": "approved-support-records-owner",
  "evidence_access_class": "INTERNAL_RESTRICTED_METADATA"
}
~~~

Dates in this JSON are **illustrative values**, not mandatory retention periods or real subject records.

### 28.3. Risk-Based Integrity and Signatures for Evidence

For critical compliance evidence, protect **integrity, time sources, auditor access, versioned sources of truth, and tamper-evident logs** per policy. Evidence need not store raw data; **safe refs, stable content-free hashes where fitting, and signed operation metadata** suffice without turning evidence stores into a new PII archive.

### 28.4. When Concluding VERIFIED_IN_SCOPE

Explicitly document **which copies, stores, and APIs were actually inspected**, readback timestamps, verifier permissions, and known omissions. "Verified at primary DB" does not mean "all backups and vendor copies verified."

### 28.5. Evidence Retention Also Needs a Schedule

An audit ledger holding monitoring records indefinitely becomes a fresh excess retention risk. Define **minimal fields, categories, purposes, retention, and scoped preservation**; never save full SQL payloads or screenshots merely to prove deletion.

## 29. Monitoring Dashboards and Alert Triage

A valuable dashboard drives decisions rather than displaying simplistic red/green counts. Surface **observed scope, overdue levels, accessibility, data categories, holds, owners, and copy states**.

### 29.1. Recommended Views

1. **Retention coverage:** % of assets/flows with rules, categories, owners, anchors, and fresh observations.
2. **Due/overdue:** Count and age of undisposed assets grouped by store/class/risk.
3. **Active data reuse:** Post-expiry reads, exports, and AI processing via safe event codes.
4. **Copy lineage gaps:** Deleted sources with derived copies still present or pending.
5. **Purge worker health:** Errors, oldest pending item age, retries, and last successful run.
6. **Hold governance:** Valid holds, stale reviews, and unverified holds.
7. **External copies:** Due processors, vendor attestations, pending, and unknown items.
8. **Restore risk:** Backups/DR copies and source deletion replay status.
9. **Policy drift:** Disabled/extended TTLs, reclassified schema fields, and new stores.
10. **Unknown visibility:** Stale sensors, unowned datasets, and vendor/region gaps.

### 29.2. What Should an Alert Answer?

Safe example:

~~~json
{
  "event_code": "RETENTION_OVERDUE_PRESENT",
  "safe_asset_ref": "asset-opaque-93",
  "store_class": "dlq",
  "record_class": "support-case-event",
  "category_code": "unstructured_personal_content",
  "policy_ref": "approved-case-retention-v8",
  "overdue_age_bucket": "30_to_90_days",
  "copy_status": "PRESENT",
  "accessibility": "RESTRICTED_REQUIRED",
  "owner_safe_ref": "messaging-records-owner",
  "hold_status": "NO_VERIFIED_HOLD",
  "sensor_freshness": "WITHIN_APPROVED_WINDOW",
  "next_action": "REVIEW_AND_RESTRICT",
  "payload_included": false
}
~~~

Alerts contain no raw message bodies, phone/email values, signed URLs, or personal identifiers. Where safe refs remain linkable, dashboard permissions and retention still require governance.

### 29.3. Prioritizing Alerts by Incident Potential

- **Critical/high:** Active secrets/identity evidence readable post-due, uncontrolled recipient exports, active bypass of source deletion.
- **Elevated:** Large overdue raw PII archives, repeated purge failures, massive DLQ backlogs, external processors past approved periods.
- **Review:** UNKNOWN sources/holds, stale sensors, minor low-risk late jobs within approved windows.
- **Informational:** Within-window lag, valid preservation, scheduled archives with proof.

These tiers are **illustrative sketches**, not rigid organizational mandates. Exact thresholds are chosen by data owners, Security, and Privacy.

### 29.4. Avoiding Duplicate Alerts via Issue Correlation

One source record with 10 copies may produce 10 findings, yet should correlate under a **parent incident/asset lineage** for coordination while retaining **per-copy disposition evidence**. Never suppress an UNKNOWN vendor copy merely because the primary database deleted the record.

### 29.5. Dashboards Must Show UNKNOWN Separately

A "green" view covering 99% observed assets while dropping unknown backup locations creates false assurance. Display **coverage denominators, last-checked times, data owners, and pending external confirmations**.

## 30. KPIs, SLOs, and Calculation Examples

| KPI | Calculation | Interpretation Limit |
| --- | --- | --- |
| **Retention policy coverage** | Assets with verified applicable rule / discovered assets | UNKNOWNs must stay in denominator |
| **Anchor provenance coverage** | Assets with trusted anchors / applicable assets | Missing future business events may be validly pending |
| **Observed-copy coverage** | Copies with fresh observations / discovered copies | Does not prove all copies were discovered |
| **Overdue-present rate** | Verified overdue copies still present / observed due copies | Keep held copies separate |
| **Overdue data age** | Percentiles/days past due for due copies | Severity needs category/access context |
| **Purge lag** | Time from approved due to verified disposition | Operational grace must be approved |
| **Failed disposition rate** | Failed/unknown ops / attempted ops | Request ACK is not success |
| **Post-expiry access events** | Authorized/unauthorized ordinary use post-due | Subject to sensor blind spots |
| **Hold freshness** | Valid reviewed holds / active holds | Holds never grant normal processing rights |
| **Copy propagation completion** | Source deletions with derived-copy reconciliation / scoped deletions | Unknown recipients remain open |
| **DLQ/queue overdue share** | Messages past rule / inventoried messages | Compaction/retry semantics differ |
| **Object noncurrent backlog** | Old versions beyond approved policy | Lifecycle config ≠ actual state |
| **Backup restore compliance** | DR drills reapplying deletion/ACL / tested drills | One drill does not cover every snapshot |
| **Processor disposition latency** | Request → provider confirmation/readback | Provider ACK is not always verified |
| **Unknown asset rate** | Missing category/owner/purpose/rule/observation / discovered | Zero while blind is wrong |
| **False positive rate** | Valid exceptions mislabeled overdue / reviewed alerts | Requires adjudication labels |
| **Sensitive copy volume** | Bytes/objects by category past due | Tiny byte counts can still hold credentials |
| **Rule drift detection time** | Change → observed alert | Runtime paths may bypass |
| **Business task correctness** | Valid archival/finance/incident workflows succeed | Deny-all is not compliance |
| **Evidence completeness** | Tracked copies with verified/pending/unknown states / tracked copies | Must cite proof class |

### 30.1. Example of Honest Coverage Denominator

Suppose inventory discovers **500 data-copy classes/assets**: **300** have owners, policies, classifications, trusted anchors, and fresh observations; **80** have rules without verified TTL/job checks; **50** vendor/AI copies rely on stale attestations; **40** legacy datasets lack owners; **30** encrypted/unsupported assets have unknown content. **Verified monitoring coverage = 300/500 = 60%**. Never report 300/300 = 100% by dropping the 200 unverified assets from the denominator.

### 30.2. Example Separating Overdue and Holds

Among **200 due copies** (assuming non-overlapping states), **120** have verified disposition, **25** carry valid restricted holds, **30** remain PRESENT past due, **15** are pending verification, and **10** are UNKNOWN due to sensor failure. Do not report "145/200 disposed." Report **120 verified**, **25 lawfully preserved**, **30 overdue present**, **15 pending**, and **10 unknown**; compliance interpretation depends on each class's policy.

### 30.3. Lag Must Be Paired with Category

A job delayed 12 hours on anonymous synthetic fixtures carries very different risk from an identity scan accessed 10 minutes past expiration. Weigh **overdue age, data category, accessibility, copy count, and recipient risk** rather than ranking strictly by day counts.

### 30.4. Operational SLOs Are Not Legal Authority

An operational SLO like "run purge within approved maintenance window" never overrides legal retention deadlines. SLOs **approved by business/Records/Legal** must align with real obligations; if an SLO conflicts with law, fix the control rather than loosening dashboard thresholds to rationalize it.

### 30.5. Cumulative Copies

One source record with 12 downstream copies creates far larger exposure. Measure **copies per source, % with owner/retention, % due/verified, and % external unknown**, avoiding counting source rows alone.

## 31. False Positives, False Negatives, and Monitoring Data Quality

Monitoring errs when retention mappings are incomplete or sensors lack visibility. Pair automation with **confidence scoring and human review** before destructive actions.

### 31.1. False Positives

- Records lawfully retained yet missing a **verified hold** in metadata.
- Anchors differing from `created_at`, such as still-open cases.
- Backup objects retained due to incremental dependencies under approved schedules.
- Sensors observing delete markers/versions differently from actual effective copies.
- Timezone/calendar calculation errors.
- Owner-approved exceptions not yet synced to the registry.
- APM index purged while the metadata catalog holds a stale observation.

Mitigate using **trusted source-of-truth events, hold/exception reconciliation, and store-specific evidence**, never by disabling the entire policy.

### 31.2. False Negatives

- Raw data sitting in **new SaaS/CI/AI tools** outside inventory.
- Deleted records lingering in **noncurrent object versions** or backups.
- Masked datasets labeled PUBLIC despite re-identification risks.
- DLQ requeues resetting creation timestamps.
- Purge workers reporting SUCCESS prior to readback.
- Connectors lacking permissions to list object versions or archives.
- Log collectors holding raw payloads prior to redaction.
- Old backup restores re-injecting deleted data.
- One-off exports in Downloads or personal cloud drives lacking lineage.

Mitigate via **expanded discovery, integration tests, authorized sampling, copy graphs, and UNKNOWN reporting**; never equate 0 detected issues with 0 risk.

### 31.3. Human-in-the-Loop

Reviewers need **approved schedules, owners, purposes, holds, data categories, observed store/copy states, and impact**. Minimize raw data exposure in review UIs; when content inspection is unavoidable, enforce an **authorized restricted workflow**.

### 31.4. Calibration with Synthetic Cases

Generate fixtures covering **valid holds, expired holds, missing anchors, overlapping rules, noncurrent versions, stale DLQs, deleted sources with live search documents, delayed provider ACKs, and UTC boundary cases** to measure detector precision/recall. Never pull raw production personal data into monitoring CI.

### 31.5. Sampling Must Declare Its Scope

When sampling just 1% of a data lake, zero violations inside the sample do not prove 100% compliance. Dashboards must publish **sampling strategy, coverage, confidence, and last scan time**, distinguishing policy enforcement from probabilistic checks.

## 32. Incident Response When Excess Retention Is Detected

When sensitive data is found stored past purpose, execute controlled response to **reduce exposure, preserve valid evidence, and eliminate root causes**. Never trigger indiscriminate deletion if legal holds or incident preservation apply.

### 32.1. Ten-Step Runbook

1. **Confirm signal:** Safe asset/copy refs, record class, actual applicable rule/version, and anchor.
2. **Check classification:** Personal identifiers, identity evidence, secrets, financial data, and linked derived data.
3. **Check holds/authority:** Legal holds, statutory/contractual obligations, and active exceptions.
4. **Contain risky use:** Restrict ordinary access and disable unapproved exports/AI use where justified.
5. **Map lineage:** Primary DB, replicas, caches, search, queues, AI, logs, backups, and vendors.
6. **Assess exposure:** Who accessed, read, or exported post-due, and what sensor coverage existed.
7. **Plan disposition:** Owner/Legal/Privacy/Security approve store-specific actions.
8. **Execute/reconcile:** Target-by-target scoped purge, redaction, return, or restriction as applicable.
9. **Verify outcomes:** Readbacks in supported stores, vendor confirmations, restore tests, and residual tracking.
10. **Fix cause:** Policy mappings/TTLs, schemas, logging, worker bugs, permissions, and orphan copy pathways.

### 32.2. Secret-Specific Response

If expired archived logs contain **live credentials**, evaluate **revocation/rotation, access/usage logs, and copy exposure**; erasing the log alone does not invalidate the secret. Never paste live secrets into incident chats "for illustration."

### 32.3. Data Subject and Legal Notifications

Notification/reporting obligations under law or contract depend on circumstances. **Privacy/Legal/IR** decide—neither automatically label every over-retention a notifiable breach nor assume it is not one. Report **facts, uncertainties, impacted categories, actions, and evidence**.

### 32.4. Architectural Root Causes

Even with a valid retention rule, data lingers when **consumers ignore deletion events, IAM blocks purge workers, topics copy payloads to DLQs, restore jobs skip deletion ledgers, or vendor contracts omit backup expiry**. Fix the entire **source-to-copy lifecycle**, not just re-running `DELETE`.

### 32.5. Post-Incident Confirmation

Closure requires clear **verified/pending/held/unknown copy statuses, access restrictions, owners, timelines, and re-test results**. Never close a case simply because an alert vanished when a sensor disconnected.

## 33. Governance and Ownership

| Role | Responsibility |
| --- | --- |
| **Data owner** | Record class, purpose, necessity, approved retention/disposition |
| **Records/Legal/Privacy** | Retention mandates, holds, exceptions, rights requests |
| **Data steward** | Inventory, lineage, classifications, and schedule versions |
| **Engineering owner** | Source lifecycle events, accurate anchors, app behavior |
| **DBA/Storage team** | SQL/object versions, backup/compaction semantics |
| **Messaging team** | Kafka/queue/DLQ retention, replays, state stores |
| **Analytics/AI owners** | Derived datasets, embeddings, prompts, and training copies |
| **Cloud/Platform** | Regions, IAM, snapshots, lifecycle rules, and DR |
| **Vendor/Procurement** | Processor/subprocessor copies, contractual disposition |
| **Security/IAM** | Access restrictions, credential incidents, abuse detection |
| **SRE/Monitoring** | Collectors, alerting, freshness, SLOs, and dashboards |
| **Compliance assessor** | Evidence scope, auditability, exception governance |
| **Incident response** | Containment and follow-up across distributed copies |

### 33.1. Retention Rule Changes Require Approval

Never lengthen retention because "storage is cheap" or switch anchors from **case closure** to **last modified** just to make dashboards green. Changes require **owner, business purpose, legal/records review, affected datasets, existing copies, versioning, and a migration plan**.

### 33.2. Separate Scan and Actuator Privileges

Monitoring collectors do not need full customer payload read permissions. Purge workers must only erase owner-approved targets; legal hold authority belongs strictly to authorized teams. Audit all roles, exceptions, and privileged actions—avoid one superuser script governing every system.

### 33.3. Review Triggers

- Data categories, labels, schemas, or sources change.
- New SaaS tools, third-party exports, cloud regions, AI features, or backup/DR strategies launch.
- DLQ retention, object versioning, or log pipelines change.
- New legal holds, rights requests, record purposes, or legal/contractual obligations arise.
- Connectors lose permissions or scan coverage drops.
- Purge lag breaches approved SLOs or incidents occur.
- Data is restored or replayed from historical snapshots.
- Data owners depart or assets become orphaned.

### 33.4. Never Create Shadow Retention to Dodge Incidents

When monitoring uncovers old copies, teams must not rename datasets to `archive_legacy` to hide them. **Register, restrict, assign an owner, triage, and remediate** with fact-based reporting.

## 34. Positive/Negative Test Matrix for Excess Retention

Tests must span **policy lookup → anchor resolution → hold validation → observation → alert → restriction → disposition → readback → copy propagation → restore**. Testing that a `DELETE` job exits cleanly is far from enough. Use synthetic fixtures—never load production personal data into CI just to test detectors.

| ID | Scenario | Expected Result |
| --- | --- | --- |
| T01 | ACTIVE record with future due date | WITHIN_APPROVED_RETENTION |
| T02 | PRESENT past due without hold | OVERDUE_PRESENT |
| T03 | Old record whose business anchor has not occurred | No auto-delete |
| T04 | Typo edit post case closure updates `updated_at` | Clock does not reset |
| T05 | Record missing owner or approved schedule | UNKNOWN/REVIEW |
| T06 | Classification UNKNOWN | Not counted compliant |
| T07 | Client submits `retention_until=2099` | Untrusted override ignored |
| T08 | Rule version mismatch post-migration | REVIEW/no destructive action |
| T09 | New field holds identity document | Reclassification/retention review |
| T10 | Verified legal hold issued before due | RESTRICTED_PRESERVATION |
| T11 | Hold lacks approval or scope | REVIEW, no auto-purge |
| T12 | Hold past review deadline | Governance alert |
| T13 | Hold released after due date passed | Recompute applicable expiry |
| T14 | Hold issued between scan and delete | Fencing prevents purge |
| T15 | Held evidence read by marketing | Access denied |
| T16 | Overlapping statutory/contractual rules | Correct authoritative resolution |
| T17 | Calendar month differs from 30 elapsed days | Accurate clock semantics |
| T18 | Leap year/timezone/DST boundary | Accurate time handling |
| T19 | Worker clock skew | Trusted time controls |
| T20 | Current DB row deleted, archive table retains row | Derived copy alert |
| T21 | Primary DB row deleted, replica keeps row | Separate replica readback |
| T22 | `COUNT=0` yet WAL/snapshots retain copies | No physical-erasure claim |
| T23 | Current object deleted, noncurrent version remains | Version-aware detection |
| T24 | Lifecycle rule configured yet worker disabled | Runtime drift alert |
| T25 | Cross-region replica not yet expired | Separate copy state |
| T26 | Abandoned multipart upload | Surfaced in object inventory |
| T27 | Valid object lock hold | Restricted preservation |
| T28 | Object lock lacking approved authority | Escalate/review |
| T29 | Kafka tombstone issued yet archive persists | Partial only |
| T30 | DLQ holds raw event past retention | Overdue alert |
| T31 | Retry creates new event resetting timestamp | Original source anchor wins |
| T32 | Main topic expired, stream state store keeps row | Lineage residual |
| T33 | Prolonged CDC before/after payloads | Sensitive transport review |
| T34 | Outbox retains delivered rows unpurged | Due detection |
| T35 | Cache hit resets TTL beyond source due | Reject/bound by min source expiry |
| T36 | Search index still serves deleted customer | Active-exposure finding |
| T37 | Reindex from old snapshot resurrects record | Current deletion ledger filter |
| T38 | Vector chunks survive source deletion | Derived disposal pending |
| T39 | AI agent memory keeps case post-purpose | Retention review |
| T40 | Provider accepted delete request without readback | Pending/attested |
| T41 | Clean AI output yet prompt input logged raw | Input retention violation |
| T42 | Gold aggregate cohort too small/linkable | Classification review |
| T43 | Overdue raw lake sits in cold storage | Overdue despite archive tier |
| T44 | Old training dataset on external notebook | Copy register finding |
| T45 | CI artifact holds real support screenshot | Sensitive test-data exposure |
| T46 | Docker container stopped, named volume remains | Volume still present |
| T47 | Clean Git working tree, LFS/history holds file | Residual copy |
| T48 | Vendor contract expired, copy un-disposed | External pending/overdue |
| T49 | Vendor adds subprocessor off-registry | Recipient drift |
| T50 | Scanner loses IAM permissions | UNKNOWN, never green |
| T51 | Encrypted archive cannot be inspected | UNKNOWN/restricted review |
| T52 | Normal API denies row yet disk copy remains | ACCESS_RESTRICTED, not erased |
| T53 | Post-expiry read succeeds | High-priority containment |
| T54 | Job exits 0 yet readback shows PRESENT | Failed or residual |
| T55 | Delete API returns HTTP 202 | ACK only |
| T56 | Duplicate retry of same purge op | Idempotent and version-fenced |
| T57 | Wrong tenant asset inside plan | Target rejected |
| T58 | Wildcard cleanup across all buckets | Denied |
| T59 | Source/policy shifted after plan creation | Stale plan rejected |
| T60 | Unverified identity on rights request | No unauthorized erasure |
| T61 | Corrected source yet stale search index | Propagation alert |
| T62 | DR restore carries revoked permissions | Current ACL reapplied |
| T63 | Backup kept due to documented incremental chain | Valid preservation review |
| T64 | Monitoring metric label holds real email | Privacy telemetry failure |
| T65 | Alert payload holds raw SQL bind values | Fails metadata-only contract |
| T66 | New store lacks monitoring connector | Coverage UNKNOWN |
| T67 | Synthetic fixture cleaned properly per task/session | Verified positive cleanup |
| T68 | Valid held financial evidence, restricted access | Positive preservation |
| T69 | Source and derived copies verified in scope | Positive reconciliation |
| T70 | Vendor supplies clear evidence scope | Accurate attested/verified label |
| T71 | Legitimate archive remains queryable under policy | Positive business utility |
| T72 | Rule change with approval/version/tests | Positive governance |
| T73 | Legacy records lacking anchor mapping | UNKNOWN, no mass deletion |
| T74 | Monitoring scanner requests full raw personal data | Deny excessive collection |
| T75 | Parent source has one downstream UNKNOWN | Global case stays open |

### 34.1. Fixtures and Negative Tests

Prepare **two synthetic tenants, ACTIVE/DELETED/HELD source states, multiple retention anchors, expired holds, object versions, DLQs, stale indexes, AI memory, external provider ACKs, timezone edges, DR restores, and orphan datasets**. Secret-like test values must be inert synthetic markers, never live credentials.

### 34.2. Concurrency Tests

Simulate holds issued **mid-deletion**, source records updated post-approval, duplicate retries, reused tenant record IDs, partial batch connector failures, and restores overlapping deletions. Outcomes must be **version-fenced**, preventing accidental erasure and withholding VERIFIED until readback confirms.

### 34.3. Positive Tests Protecting Business Utility

- Financial archives stay preserved per approved obligations while normal APIs block out-of-purpose reads.
- Security/forensic evidence stays lawfully held, restricted, and scheduled for review.
- Short-lived session caches invalidate on revocation.
- Analytics reports stay accurate using permitted aggregates instead of raw history.
- Deletion propagation to search/AI/derived stores completes within test scope.
- DR restores services cleanly without resurrecting revoked data.
- Legitimate business workflows do not break merely because monitoring flags record age.

### 34.4. Test Reports Must State Boundaries

Testing only the database source does not certify Kafka, object stores, Redis, AI, or vendors. Report **adapter versions, store scopes, verification methods, test coverage, effective permissions, and unknown paths**; zero findings never equates to 100% compliance.

## 35. Phased Implementation Plan

### 35.1. Phase A — Inventory and Policy

1. Define **record classes, categories, owners, purposes, and schedules**.
2. Standardize **business anchors, approved due semantics, legal holds, and exceptions**.
3. Map the full copy graph across **DBs, file/object versions, queues, logs, AI, CI, SaaS, and backups**.
4. Tag **safe asset refs, source versions, recipients, and classes/labels**.
5. Flag UNKNOWN/unsupported stores and assign owners.
6. Approve **metadata-only evidence fields and evidence retention**.
7. Prioritize sensitive sources and paths allowing post-expiry normal reads.

### 35.2. Phase B — Observe-Only

1. Deploy read-only collectors avoiding unnecessary raw PII reads.
2. Resolve **approved retention rules + trusted anchors**.
3. Compare **expected due states vs. observed copy states**.
4. Separate **within-retention, held, overdue, pending, and unknown**.
5. Monitor **sensor freshness/permissions** and purge worker health.
6. Test false positives/negatives against synthetic fixtures.
7. Baseline coverage, overdue rates, unknowns, lag, and operational impact.

### 35.3. Phase C — Controlled Disposition

1. Restrict risky ordinary access under proper authority.
2. Verify holds and overlapping obligations just prior to action.
3. Generate **exact asset/store/tenant/version scoped plans**.
4. Execute via least-privileged store-specific workers.
5. Record requests/ACKs separately from verified outcomes.
6. Read back results and reconcile derived copies.
7. Track vendor requests, attestations, pending states, and unknowns.
8. Route all failed, residual, or held copies to owners.

### 35.4. Phase D — Continuous Assurance

1. Extend coverage to object versions, DLQs, backups, vectors, and external SaaS.
2. Re-evaluate whenever **purpose, source, classification, schema, recipient, or hold** changes.
3. Drill DR restores/replays to block data resurrection.
4. Track post-expiry access and policy config drift.
5. Review schedules, holds, exception approvals, and aging.
6. Report coverage denominators including unknowns.
7. Verify business workflow correctness and prevent shadow retention.
8. Maintain risk-based owner/Records/Legal/Security reviews.

### 35.5. Never Enable Global Auto-Purge Before Mapping Completes

Start with **detect/restrict/review**; automate only after store semantics, target scopes, business anchors, and hold-race protections are verified. Never unleash wildcard cleanup scripts on old files—they risk destroying legally preserved records.

## 36. Case Study: Delivery Data Persisting After Deletion

### 36.1. Background

An e-commerce platform runs Spring Boot, PostgreSQL, Redis, Kafka, object storage, OpenSearch, an analytics warehouse, AI Support, and cloud DR. Data owners defined approved retention schedules per **order/claim/identity record class**, yet teams applied inconsistent mechanics:
- PostgreSQL primary orders table ran scheduled batch purges.
- Redis order details refreshed TTL on every read.
- Kafka DLQ held raw failed events with no TTL.
- Object storage ID scans retained noncurrent versions after delete.
- Search indexes kept customer addresses.
- Analytics raw layers kept full order exports "for future analysis."
- AI tool traces/vectors retained free-text support notes.
- SIEM captured HTTP bodies and SQL bind parameters.
- Carrier SaaS retained CSVs after delivery completion.
- DR backups held old records and ACLs without replaying a deletion ledger.

A data subject submitted a valid erasure request. The team ran `COUNT(*)=0` on the primary DB and closed the task—yet the search API kept returning old customer notes.

### 36.2. Detection and Remediation Diagram

~~~mermaid
flowchart TD
    SRC[(Verified order source)] --> RET[Approved record-class retention]
    SRC --> DB[(PostgreSQL current and history)]
    SRC --> MQ[(Kafka, retries and DLQ)]
    SRC --> OBJ[(Object versions/replicas)]
    SRC --> IDX[(Redis, search and vector)]
    SRC --> BI[(Analytics/AI traces)]
    SRC --> LOG[(SIEM and HTTP logs)]
    SRC --> EXT[(Carrier processor)]
    SRC --> DR[(DR backups)]
    RET --> MON[Expected-vs-observed monitor]
    DB --> MON
    MQ --> MON
    OBJ --> MON
    IDX --> MON
    BI --> MON
    LOG --> MON
    EXT --> MON
    DR --> MON
    MON --> CHECK[Holds, source authority and purpose checks]
    CHECK --> PLAN[Per-copy restricted disposition plan]
    PLAN --> VERIFY[Readback, vendor follow-up and restore test]
    VERIFY --> REPORT[Verified, held, pending and unknown]
~~~

### 36.3. Detection Matrix

| Copy | Observation | Status | Control Direction |
| --- | --- | --- | --- |
| Primary DB | Row absent | LOGICAL_VERIFIED_IN_SCOPE | Audit history/WAL/backups separately |
| Redis | Returns data post-due | ACTIVE_EXPOSURE | Restrict + TTL/source-deletion invalidation |
| Kafka DLQ | Raw order event present | CANDIDATE_OVERDUE | Hold/owner check, scoped cleanup |
| Object versions | ID scan version persists | REVIEW/OVERDUE | Version/lock/replica-aware handling |
| Search index | Old address/note searchable | POST_EXPIRY_READ | Remove/reindex and test |
| Warehouse | Raw full exports past purpose | RETENTION_REVIEW | Minimize, dispose/hold per rule |
| AI vector/trace | Source-derived content remains | DERIVED_PENDING | Source-to-copy reconciliation |
| SIEM | Raw request/SQL parameters | LOGGING_VIOLATION | Fix logging + retention cleanup |
| Carrier SaaS | Missing confirmation | UNKNOWN_EXTERNAL | Contractual follow-up |
| DR backup | No restore test run | UNKNOWN_RESTORE_RISK | Revalidate before serving |

These statuses are **illustrative**; final overdue conclusions require **verified rules/anchors, source categories, holds, and actual evidence**.

### 36.4. Root Cause

Primary DB used a **business closure anchor**, Redis used time since last read, DLQ used time of last retry, object versions used a separate lifecycle, and vendor tracking lacked follow-up. Without **copy lineage** and centralized retention policy/evidence tracking, each team assumed "enabling TTL was enough."

### 36.5. Remediation Plan

1. Verify rules, holds, and rights requests with owners/Privacy.
2. Contain **post-expiry search/cache/AI serving**.
3. Inventory every copy, including backups and external processors.
4. Cap **cache expiry at no longer than source-authorized due**.
5. Assign DLQ owners, TTLs, and quarantine without resetting anchors on retry.
6. Clean noncurrent object versions accounting for versioning, locks, and replication.
7. Purge indexes/vectors and test reindexing against resurrection.
8. Fix logging at sources to omit full bodies and bind parameters.
9. Apply retention and copy lineage across analytics/AI snapshots.
10. Track provider CSV return/deletion/hold with evidence.
11. Validate DR restores against current deletion/ACL/label ledgers.
12. Add synthetic end-to-end tests, owner follow-ups, and KPIs.
13. Close the case only when every copy clearly states **verified/held/pending/unknown**.

### 36.6. Sample Status Report

"Out of 12 identified copy groups, 7 have verified disposition in scope, 2 are under restricted preservation for valid holds, 1 awaits provider confirmation, and 2 remain UNKNOWN due to backups and a legacy connector. Tested normal API routes no longer serve the deleted record. The TTL-reset bug has been fixed and DLQ retention enforced." **Never claim every byte was erased** while provider or backup copies remain unverified.

## 37. Practice Exercise and Guided Answers

### 37.1. Scenario

An online learning platform operates the following sources and copies:

- **A — Student profiles:** email, phone, date of birth, identity evidence.
- **B — Enrollments:** course ref, completion, cancellation, state transitions.
- **C — Billing:** invoices, refunds, disputes, and payment metadata.
- **D — Support:** ticket text, chat attachments, screenshots.
- **E — Sessions:** refresh tokens, caches, login audits.
- **F — Messaging:** Kafka events, CDC, retries, DLQs, state stores.
- **G — AI/Search:** embeddings, learning progress, prompt/tool traces.
- **H — Analytics:** raw activity, aggregate cohorts, feature datasets.
- **I — Development/CI:** synthetic fixtures, imported real cases, build artifacts.
- **J — Third parties/DR:** CRM, vendor support, backups, and replicas.

Owners defined approved schedules anchored to **course completion, case closure, invoice finalization, or session revocation**—not necessarily `INSERT`. A student submits a valid erasure request; simultaneously, a **legal hold applies strictly to one disputed invoice**, not the student's entire profile. The primary profile has been processed in scope, yet search/vectors, object versions, DLQs, CI artifacts, and vendor copies await checks. During a DR restore drill, the old student profile reappears.

**Tasks:**

1. Distinguish **excess retention, lawful archive, access restriction, logical deletion, and physical disposition**.
2. Build a **copy lineage graph** spanning A–J.
3. Assign category/label/owner/purpose and copies for at least 8 assets.
4. Pick the right business **retention anchor** per record class.
5. Explain why `updated_at` can erroneously reset retention.
6. Design a **narrow hold scope** covering invoice evidence without opening normal access.
7. Design a metadata register holding source version, rule, due, hold, last observation, and evidence.
8. Write metadata-only SQL to find due copies **lacking verified holds**.
9. Separate candidate overdue, confirmed overdue, and sensor UNKNOWN.
10. Audit object versions, locks, replication, multipart uploads, and archives.
11. Explain why Kafka tombstones do not equal erasing consumer stores.
12. Design a TTL/retry policy that never resets original business anchors.
13. Cap Redis cache expiry so it never exceeds source-authorized due.
14. Verify deletion/correction propagation to search, vector, BI, and AI.
15. Separate vendor REQUESTED, ACKNOWLEDGED, ATTESTED, VERIFIED, and UNKNOWN.
16. Write a DR restore test blocking deleted subject resurrection.
17. Outline an exact-target disposition plan with hold/version/tenant rechecks.
18. Choose at least 20 negative tests and 5 positive tests.
19. Construct KPIs for coverage, lag, post-expiry access, and unknown backlog using honest denominators.
20. Draft a status report separating verified, lawful preservation, pending, and residuals.

### 37.2. Guided Answers

**Questions 1–4:** Old data is not automatically overdue; resolve **approved rules/record classes, purposes, sources/anchors, applicable exceptions, and observed copies**. The graph covers DB history, object versions, CDC, DLQs, Redis, search/vector/AI, analytics, CI, vendors, and backups.

**Questions 5–7:** Fixing a typo post-closure must not extend retention. The hold retains only **dispute-scoped invoice artifacts/copies**, carrying owner, legal authority, and review date. The metadata index uses **safe refs, classification codes, and timestamps**, avoiding raw `StudentEntity` rows.

**Questions 8–10:** Metadata SQL returns candidates, never executing `DELETE`. Stale sensors yield UNKNOWN. Absence of a current object does not verify absence of noncurrent versions or replicas.

**Questions 11–14:** Tombstones, cache TTLs, and source deletion act on distinct controls. Requeues must preserve the original anchor. Search, AI/vectors, and analytics require **deletion/correction ledgers, producer-to-copy lineage, and readbacks**.

**Questions 15–17:** Provider ACK differs from verified in scope. Restores must **reapply current deletion/ACL/label/retention ledgers prior to serving**. Purge workers recheck exact target, tenant, source version, and holds idempotently.

**Questions 18–20:** Test race conditions, wrong tenants, orphan copies, stale connectors, DLQs, AI, backup restores, and holds. Keep UNKNOWN inside KPI denominators; report per-store evidence without claiming universal erasure.

## 38. Common Misconceptions

| Misconception | Why It Is Wrong | Right Approach |
| --- | --- | --- |
| "Configuring TTL achieves retention." | Jobs fail or cover only one store | Actual readback |
| "Old records are always overdue." | Business anchors and holds vary | Approved schedules |
| "One limit fits all PII." | Legal/record purposes differ | Per-record-class rules |
| "`updated_at` is always the right clock." | Minor edits extend forever | Trusted qualifying events |
| "CONFIDENTIAL means erase after X days." | Labels alone do not set durations | Category + purpose |
| "Legal holds allow normal processing." | Preservation ≠ ordinary use | Restricted preservation |
| "Holds never need review." | Authority/scope can expire | Hold governance |
| "Deleting current object deletes all versions." | Noncurrent/replicas persist | Version-aware inventory |
| "Delete markers equal secure erase." | Only hides current view | Store-specific evidence |
| "DB COUNT=0 means all bytes gone." | WAL/MVCC/snapshots/backups differ | Scope-based proof |
| "Stopping containers wipes the DB." | Named volumes survive | Volume readback |
| "Kafka tombstones erase every copy." | Consumers/replicas/archives persist | Lineage tracking |
| "DLQs are error queues needing no TTL." | Raw payloads stay sensitive | Owner and expiry |
| "Cache refresh on read is always good." | Can exceed source due date | Bounded expiry |
| "Invisible on API means erased." | Access restriction ≠ deletion | Track both independently |
| "Embeddings are not personal data." | Often remain linkable | Source classification |
| "Clean model output means no prompt stored." | Input logs/traces can be raw | Prompt minimization |
| "Vendor HTTP ACK = deleted." | Request ≠ actual outcome | Evidence levels |
| "Immutable backups are governance-exempt." | Still need approved schedules/holds | DR lifecycle |
| "Destroying a key erases all plaintext." | Surviving copies/keys vary | Crypto-erasure analysis |
| "0 alerts = 0 excess retention." | Scanner blind spots | Coverage/freshness |
| "UNKNOWN should count as compliant." | Missing evidence | Review/escalate |
| "Monitor primary DB only." | Downstream copies persist | Copy graph |
| "Red alert means delete immediately." | False positives/holds exist | Fenced approval |
| "Exit code 0 means erasure finished." | No readback performed | Verify outcome |
| "Source deletion auto-clears search/AI." | Propagation can fail | Consumer tests |
| "Superuser scanners are easiest." | Huge blast radius/privacy risk | Least privilege |
| "Capturing raw evidence is necessary." | Creates new sensitive copies | Metadata-only |
| "Raising SLOs fixes overdue backlogs." | Obligations remain unmet | Fix controls |
| "Aggregates are always harmless." | Small groups enable inference | Risk review |
| "Contract end makes vendors auto-delete." | Residual downloads/backups remain | Follow-up |
| "Blocked normal access means disposed." | Storage still holds bytes | State separation |
| "Archives are not subject to retention." | Archives still hold data | Dedicated policy |
| "Reclassification alters content." | Changing labels leaves bytes intact | Provenance/approval |
| "Invoice hold preserves the full profile." | Holds apply strictly in case scope | Narrow preservation |
| "Restores preserve current ACLs." | Backups carry stale permissions | Reapply ledgers |
| "YAML policies auto-run cleanup." | Needs store adapters/PEPs | Runtime tests |
| "Days overdue is the only risk." | Category/actor/recipient matter | Risk tiers |
| "Fix once and you're done." | New copies continuously appear | Continuous assurance |

## 39. Excess Retention Monitoring Implementation Checklist

- [ ] Record classes carry owners, approved purposes, and versioned retention schedules.
- [ ] Classifications/categories and provenance are verified.
- [ ] Business anchors are explicitly defined; never misuse `created_at`/`updated_at`.
- [ ] UTC/calendar rules, leap-year, and timezone boundaries are tested.
- [ ] Authorized legal hold/exception registry includes scope, approver, and review/release.
- [ ] Held data is blocked from ordinary business/AI/export reuse by default.
- [ ] UNKNOWN owners/sources/rules/anchors are never marked compliant.
- [ ] Inventory spans primary/history DBs, replicas, WAL, and snapshots.
- [ ] Inventory spans object versions, delete markers, locks, and replication.
- [ ] Inventory spans CDC, broker topics, retries, DLQs, and connector spools.
- [ ] Inventory spans Redis, search/materialized read models, and vector stores.
- [ ] Inventory spans AI prompt/tool traces, memory, datasets, and provider copies.
- [ ] Inventory spans logs/APM/SIEM, metric tags, and crash artifacts.
- [ ] Inventory spans dev/CI/test data, Docker volumes, Git/LFS, and cloud sync.
- [ ] Inventory spans analytics warehouses, archive layers, backups, and DR.
- [ ] Inventory spans external SaaS/subprocessors/exports and contract copies.
- [ ] Each copy records parent source/version, category, location, owner, due, hold, and recipient.
- [ ] Sensors track `last_observed_at`, permissions/coverage, and freshness checks.
- [ ] Collectors stay metadata-only, avoiding raw monitoring PII lakes.
- [ ] Comparators rely on trusted rules + anchors + holds, not asset age alone.
- [ ] Alerts separate overdue present, post-due access, valid hold, pending, and unknown.
- [ ] Alerts omit raw values, secrets, signed URLs, and full error payloads.
- [ ] Alert prioritization reflects category, access, volume, duration, and confidence.
- [ ] Post-expiry access/AI processing/exports trigger containment reviews.
- [ ] Object version lifecycles are verified via live readback, not config alone.
- [ ] Kafka tombstones do not mark all downstream copies verified.
- [ ] Cache TTLs never extend past source-authorized due dates.
- [ ] Reindexing, backfills, and replays never resurrect deleted sources.
- [ ] AI and analytics copies implement source-to-copy deletion propagation.
- [ ] Vendor ACK, attested, and verified statuses remain distinct.
- [ ] Backups/restores reapply current deletion/ACL/label ledgers prior to normal serving.
- [ ] Purge workers run under least privilege with exact targets and owner-approved plans.
- [ ] Pre-deletion checks re-verify source/policy version, tenant, and holds immediately before execution.
- [ ] Disposition operations are idempotent and concurrency-fenced.
- [ ] No wildcard cleanups or auto-deletions when anchors are ambiguous.
- [ ] API success does not mark VERIFIED without store-specific readback.
- [ ] Evidence records copy IDs, scope, timestamp, and method while remaining metadata-minimal.
- [ ] Monitoring evidence itself carries dedicated IAM and retention policies.
- [ ] Coverage KPI denominators include unowned, legacy, UNKNOWN, and unsupported assets.
- [ ] Hold preservation, overdue, pending, and verified counts are reported separately.
- [ ] False positives/negatives are tested with synthetic fixtures, never raw prod data.
- [ ] Concurrency tests cover hold/delete races, wrong tenants, timestamp resets, and stale sensors.
- [ ] Tests cover backup restores, DLQ replays, noncurrent object versions, and AI memory.
- [ ] Positive tests verify legitimate finance, forensic, and archival workflows stay intact.
- [ ] Governance reviews trigger on new data sources, SaaS, AI features, backups, or schemas.
- [ ] Incident runbooks distinguish legal/rights duties from technical remediation.
- [ ] Exceptions specify authority, purpose, timebox, owner, and post-expiry disposition.
- [ ] Reports never declare global erasure while external/download/backup copies remain unknown.

## 40. Summary: Retention Monitoring Must Rely on Ground Truth and Evidence

**Excess retention monitoring** is far more than querying `NOW() - created_at > N`. Old records may be lawfully preserved under a case or statutory mandate, while recent records may already lack a valid purpose. You must resolve **record class, approved schedule, trusted anchor, category, owner, hold, source version, and full copy lineage** before comparing **expected state** against **observed state**.

Coverage must span **source DBs, history tables, object versions, brokers/CDC/DLQs, caches, search/vectors/AI, logs, analytics, CI, third-party processors, and backups**. When records pass expiration, **check holds/authority, restrict normal access where needed, build scoped disposition plans, execute with least privilege/idempotency, and run readbacks**, rather than marking COMPLETED on a clean `DELETE` exit code. Unchecked targets must report **UNKNOWN** with owners and follow-ups instead of vanishing from denominators.

**Remember:** **TTLs, lifecycle configs, job exit codes, and HTTP ACKs do not by themselves prove data was erased.** Reconcile **retention policies with actual per-copy states, enforce purposes and legal holds, detect post-expiry access**, and separate **VERIFIED_IN_SCOPE, RESTRICTED_PRESERVATION, PENDING, and UNKNOWN**. Claim completion strictly within **observed evidence bounds**, while maintaining governance over remaining unverified copies and recipients.
