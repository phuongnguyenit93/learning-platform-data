# Data Map Established

## 1. What does “Data map established” mean when preparing for production?

A **data map** is a structured body of information describing **what data exists, where it is collected, for what purpose it is processed, which systems and recipients it traverses, what copies are stored, who has access, which retention/deletion policies apply, and how that information can be verified**.

In the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, learners design data classification and minimization from **inventorying, sensitivity labeling, defining usage purposes and sharing scope** to **masking, collection restriction, retention, deletion, and protecting logs, copies, and test data across the entire lifecycle**. “Data map established” belongs to the **Production Checklist** chapter and is a **pre-deployment and ongoing operational condition**, not the name of an architecture diagram meant to decorate documentation.

A diagram showing “Web → API → Database” may reflect network topology accurately, yet **is insufficient** to answer whether a customer's phone number also resides in **HTTP traces, Kafka DLQs, CRM exports, AI tool requests, test databases, noncurrent object versions, and backups**. A production-ready data map must link **data assets → processing flows → copies → purpose/recipient → policy/owner → evidence**.

**Acceptance question:** “Starting from a defined sensitive data category, can the team trace all known critical processing paths, explain why they are valid, govern the resulting copies, and explicitly identify unobservable or unverified areas?” If there is only a DB table list or an outdated diagram, the answer does not pass.

### Learning Objectives

After this lesson, learners will be able to:

1. Distinguish **data map, data inventory, data-flow diagram, lineage, catalog, processing record, and copy registry**.
2. Design a data map with **source, field/record class, category/label, processing purpose, actor, recipient, storage, lifecycle, and owner**.
3. Distinguish **business source of truth, derived store, transient cache, log, snapshot, backup, vendor copy, AI/vector, and test data**.
4. Define **canonical identifiers, node/edge semantics, tenant/region/trust boundaries**, avoiding double counting and missing flows.
5. Set **complete enough, current, verified, attributable, actionable** criteria for a production gate.
6. Build an **evidence ledger** recording which facts are declared by config, discovered by scans, observed in traces, or verified by owners.
7. Report **UNKNOWN, inaccessible, unsupported, stale, shadow data** honestly.
8. Apply the data map to **purpose limitation, minimization, masking, access control, retention, legal holds, deletion/DSAR, and incident response**.
9. Use **policy-as-code, SQL/pseudocode, test suites, KPIs, and change-trigger reviews**.
10. Evaluate a case study and produce an auditable sign-off checklist.

## 2. How does a data map differ from commonly confused artifacts?

| Tool/artifact | Answers best | Insufficient on its own |
| --- | --- | --- |
| **Asset inventory** | Which systems, datasets, buckets, tables, SaaS exist? | Does not show all paths/destinations |
| **Field catalog** | What are the field's schema, category, owner, label? | Does not prove to whom the field was transmitted |
| **Data-flow diagram** | From which node to which node does data move? | May lack purpose, retention, and runtime evidence |
| **Lineage graph** | Which data/transform/copy originated from where? | Does not itself prove lawful authorization |
| **Record of processing** | Which activities/purposes/subjects/recipients are governed? | May not be reconciled against deployed pipelines |
| **CMDB/cloud inventory** | Infrastructure resources and environments | Does not capture contents/sensitive categories |
| **DLP discovery** | Where scanners suspect/verified sensitive data | Sees only sources the scanner is permitted to inspect |
| **API schema registry** | DTO/event contracts and versions | Insufficient for shadow exports/SDKs/logs |
| **Copy registry** | Copies and lifecycles of snapshots/exports/backups | Insufficient for purpose and business source |
| **Consolidated data map** | Connects the layers above via node/edge/evidence/owner | Still bounded by known coverage |

A data map should be a **living model** linking sources via stable references and updated whenever the system changes. Buying a single product is not mandatory; one can combine **catalog, IaC, schemas, service ownership, cloud discovery, lineage metadata, DLP scans, runtime telemetry, and human review**, provided there is a **unified data model and accountability**.

### 2.1. “Documented” differs from “verified data”

A wiki page listing “Customer data in DB A” may help, but if the live pipeline just added a **SaaS marketing export** not recorded on the map, the data map does not reflect production. **Deployed-source discovery, validation timestamps, and drift alerts** are required.

### 2.2. Do not conflate data with infrastructure

A PostgreSQL instance can contain PUBLIC contact metadata tables, secret reset tokens, and restricted identity evidence across different schemas. Applying a single INTERNAL label to the whole instance loses information. **Appropriate granularity by store, dataset, field/category, and context** is needed, plus effective protection for mixed data.

### 2.3. A data map does not replace business decisions

A data map shows that customer email is sent to an AI prompt. It **does not self-validate** that doing so is necessary or lawful. It must link to **approved purpose, necessity evidence, lawful/contractual authorization, recipient, and controls**.

## 3. Modeling units: asset, data class, flow, and copy

A map can use a graph of **nodes** and **edges**, each with its own evidence state.

### 3.1. Primary node types

- **Source/collection node:** form, mobile sensor, client SDK, API ingress, batch import.
- **Business processing node:** Spring Boot service, Kafka consumer, ETL job, AI/RAG tool.
- **Primary storage node:** transactional DB, object store, authoritative identity store.
- **Derived storage node:** search index, feature store, warehouse, vector index, cache.
- **Telemetry storage node:** logs, traces, crash reports, SIEM, metrics series.
- **Transit/retry node:** queue, broker topic, DLQ, CDC stream, temporary worker disk.
- **Backup/restore node:** snapshot, immutable archive, object noncurrent version, DR copy.
- **External recipient node:** carrier, SaaS CRM, cloud observability provider, AI provider.
- **Developer/test node:** staging, local DB, CI artifacts, synthetic fixture store.
- **Governance/control node:** data owner, policy, retention/holds ledger, identity grants.

### 3.2. Primary edge types

| Edge | Meaning | Example |
| --- | --- | --- |
| COLLECTS | Receives data from subject/client/partner | Mobile app → API |
| READS | Processes from source | Support service → customer DB |
| WRITES | Creates/updates records | API → DB |
| TRANSFORMS | Alters data per contract | ETL → masked mart |
| PUBLISHES | Emits event/message | API → Kafka |
| CONSUMES | Receives event/message | Consumer → status store |
| EXPORTS_TO | Transfers to recipient | Billing → vendor |
| LOGS_TO | Creates telemetry copy | Service → APM |
| CACHES_IN | Creates cache | API → Redis |
| DERIVES | Creates embedding/aggregate | RAG pipeline → vector store |
| BACKS_UP_TO | Snapshot/backup | DB → DR archive |
| RESTORES_TO | Restores into destination | Backup → restore sandbox |
| DELETES_OR_RESTRICTS | Propagates lifecycle actions | Rights ledger → store |

An edge requires **data category/field scope, purpose, actor/system identity, action, recipient, location, transform, frequency, trigger, policy version, and evidence**. Do not merely draw an arrow labeled “sends data”.

### 3.3. Canonical ID of a copy

One source can generate thousands of backups, CSVs, and vendor imports. Use **copy-safe-ref, source-safe-ref, restricted storage locator, tenant/region, run/time/version, category, owner, retention/hold, and disposition state**. Never use raw email/phone as a graph ID or public dashboard label.

### 3.4. When to split nodes?

Two data stores with **different access policies, retention, processors, regions, or backup lifecycles** should usually be separated, even under the same vendor. A primary DB and read replica may need separate nodes to evaluate rights/retention/region—do not write a single “DB” if policies differ.

## 4. Mandatory inspection axes of a production data map

| Axis | Question to answer | Recommended evidence |
| --- | --- | --- |
| **Existence** | Do the asset/flow/copy actually exist? | Resource inventory, schema, deployment, observed traffic |
| **Identity** | Do node/edge have stable canonical refs? | Registry ID, schema version, owner |
| **Classification** | Which categories/labels does the data contain? | Catalog review, scanner result, lineage |
| **Purpose** | Why is it processed? | Approved purpose ID/necessity review |
| **Authority** | Who has permission per actor/tenant/action? | Policy/IAM/contract authorization |
| **Recipient** | Who receives it and in which region/tenant? | Endpoint/vendor/processor register |
| **Minimization** | Were unnecessary fields stripped at source? | DTO/event/ETL projection tests |
| **Security controls** | Where are mask/token/encrypt/deny enforced? | PEP config and boundary tests |
| **Lifecycle** | Retention anchor, due dates, holds, deletion? | Policy and rights ledger |
| **Copies** | Logs, queues, archives, test, backups? | Copy registry, store observations |
| **Owner** | Who verifies and remediates gaps? | Named accountable role/team |
| **Freshness** | Is data still accurate on the current build? | Last scan, last observed, current version |
| **Quality** | Can the method observe relevant data? | Inspection depth, false-negative tests |
| **Unknowns** | Where could inspection not reach? | Explicit UNKNOWN with reason/owner |

**A production gate does not necessarily require 100% of every bit in the enterprise to be discovered**, but it must have a **defined scope, critical-path coverage, contained/assessed high-risk unknowns, and authorized risk acceptance conditions**. Do not turn an unbounded scope map into an unverifiable promise.

## 5. Defining scope and objectives before mapping

A data map for a new Spring Boot feature can focus on relevant **business data flows, external integrations, logs, backups, and test environments**, without needing to diagram every network cable in the enterprise. However, key impacting paths must not be omitted merely because they belong to another team.

### 5.1. Scope contract

Specify at minimum:
- **Service/module, version, and environment**: production region/tenant, related staging/dev/test.
- **In-scope data classes**: contact, payment, identity, secrets, unstructured, derived.
- **Actors/purposes**: customers, support, analytics, carriers, AI tutor.
- **Sources/sinks**: API, DB, broker, logs, SIEM, search, cloud/SaaS, backups.
- **Temporal window**: observed traffic, batch schedules, dormant but live paths.
- **Out-of-scope and rationale**: with approver, impact/expiry.
- **Evidence criteria**: proof sufficiency for high/medium/low risk.
- **Unknowns/backlog**: owner and plan to measure or restrict.

### 5.2. Practical objective

For example, “release payment status API v2” must map **payment reference source, support view, webhooks, logs/traces, queues/DLQs, backups, and vendor egress**; mapping only the REST controller is insufficient. Conversely, there is no need to diagram the entire HR system if there are no intersections/related recipients, unless shared telemetry or identity policies bring it onto a relevant path.

### 5.3. Time-bounded snapshot

An **as-of map snapshot** carries version, inspection date, source schema/PEP version, and evidence IDs for auditing. Do not compare last week's map with this week's while forgetting newly introduced routes, vendor accounts, or ingestion schemas.

## 6. Connecting the data map to data classification

A map lacking categories/labels will not support assessing **risk levels across sharing, masking, access, and retention**.

| Category | Example | Additional mapping needed |
| --- | --- | --- |
| Personal contact | Email, phone, address | Actor, purpose, recipient, formatting/partial mask |
| Government identity | ID number, scan | Restricted storage, sharing/retention, backups |
| Financial | Payment ref, invoice, refund | Payment processor, recordkeeping, exports |
| Authentication secrets | API key, refresh token, cookie | Secret store/log redaction, rotation paths |
| Health/special context | Notes, risk labels | Case-scoped access, reidentification |
| HR/confidential | Salary, employee evaluations | Staff/processor controls |
| Free text/media | Support chat, PDF, screenshots | Content inspection, text layers, metadata |
| Location | GPS, precise address | Purpose precision, history/retention |
| Derived/AI | Embeddings, inferred scores, prompt chunks | Source lineage, provider, delete/restrict propagation |
| Operational metadata | Route/latency/error code | Sensitive labels if linkable |
| UNKNOWN | Encrypted ZIP, unowned SaaS asset | Restrict/review, never assumed clean |

### 6.1. Data labels and categories do not fully overlap

Category states **content type**; label states **effective protection level in context**. A map may record *contact info* labeled RESTRICTED in a support export, while a whole instance holding mixed classes requires an **effective label/controls** matching the highest-risk data at a specific boundary.

### 6.2. Derived data can still be sensitive

Hashed emails, stable tokens, tiny-group aggregates, and embeddings linked to sources may remain re-identifiable. Do not mark “ANONYMOUS” merely because the output lacks a plaintext email string; **linkability/side-information assessment** and source lineage are required.

### 6.3. Unknown fields/schema drift

A newly added GraphQL field or JSON path lacking a label must appear as **UNCLASSIFIED/UNKNOWN**, never auto-defaulting to “PUBLIC” and shipping to a vendor. Map quality gates should link to **schema registry and DLP discovery changes**.

## 7. Purpose, necessity, and recipients on every edge

A data map answers not only “where data goes” but also “**why this edge exists and whether all fields are necessary**”.

### 7.1. Example with the same phone field

| Edge | Purpose | Minimization |
| --- | --- | --- |
| Checkout → DB | Delivery contact for active order | Keep task-appropriate scope, retention |
| DB → Carrier | Authorized delivery | Only necessary order contact/address |
| DB → Support UI | Resolve assigned case | Partial mask or scoped reveal |
| DB → APM | Diagnose performance | Omit raw phone, safe event metadata |
| DB → Kafka status | Shipment status update | Omit phone if consumer does not need it |
| DB → BI marketing | Unapproved “future insights” | Block/review edge |
| DB → AI order status | Answer status | Safe status/ref projection |

### 7.2. Basis and purpose are separate

A task with a clear purpose may still lack **lawful/contractual authority** to process each category; conversely, having authority does not mean every field is necessary. In the data map, **purpose ref, approved necessity evidence, and legal/authority conditions** should be distinct attributes reviewed per environment and applicable law.

### 7.3. Do not invent purpose retroactively via annotations

If a live API has sent KYC images to a partner for months and product adds a description “risk analytics”, that does not constitute sufficient evidence for historic processing. **Owner/privacy review, actual transfer inventory, risk handling, and remediation** are required.

### 7.4. Outbound transfer is a different edge from internal read

Permission to read within a business workflow does not automatically allow **external SaaS, AI providers, BI data lakes, or new regions** to receive the data. Each recipient has its own purpose, field projection, access, and retention.

## 8. Mapping source → transform → sink with trust boundaries

The diagram below illustrates a customer service handling sensitive data. It is only a **sample** and does not represent a real system.

~~~mermaid
flowchart TD
    USER[Customer web and mobile] --> API[Spring Boot API ingress]
    API --> AUTH[Task tenant and policy check]
    AUTH --> DB[(Authoritative customer and order DB)]
    DB --> EVENT[Minimal event producer]
    EVENT --> KAFKA[(Kafka and DLQ)]
    DB --> SUPPORT[Support DTO and masking]
    SUPPORT --> UI[Support UI]
    DB --> AI[AI tool scoped projection]
    AI --> PROVIDER[Approved model provider]
    API --> LOG[Structured safe logging]
    LOG --> SIEM[(SIEM and APM)]
    DB --> BACKUP[(Encrypted backup and DR)]
    DB --> EXPORT[Purpose-specific vendor export]
    EXPORT --> CARRIER[Carrier SaaS]
    DB --> SEARCH[(Search and cache)]
    SEARCH --> TEST[Dev or test copy review]
    KAFKA --> MAP[Data map evidence and lineage]
    UI --> MAP
    PROVIDER --> MAP
    SIEM --> MAP
    BACKUP --> MAP
    CARRIER --> MAP
    TEST --> MAP
    MAP --> REVIEW[Owner purpose retention rights and risk review]
~~~

### 8.1. Boundaries must capture both egress and copies

A REST API → DB diagram missing **API → logs → external SIEM** creates a blind spot. Backups and test copies are independent nodes; they carry different retention/processors/permissions than the transactional DB.

### 8.2. Transport encryption does not validate purpose

TLS or encryption at rest protects certain transit/storage layers; it does not prove a **carrier needs the entire CustomerEntity** or an AI tool may use an ID scan. The map must record **data categories, exact fields, recipient, and transformation**.

### 8.3. Record discrepancies between design and runtime

An arrow in documentation may be **DECLARED**; observed HTTP traffic/SDK traces may reveal an **unregistered new runtime edge**. The data map must store **declared vs observed vs reconciled**; never silently overwrite current reality without review.

## 9. Copy graph and limits of “source of truth”

A data subject may have one primary record yet **many copies** with different purposes and lifecycles.

| Copy | Source | Purpose/protection to map | Commonly missed points |
| --- | --- | --- | --- |
| DB read replica | Primary | Availability, scoped reads | Region, grants, lag, backups |
| Redis cache | API response | Short-lived performance | Keys containing PII, stale after revoke |
| Search index | Documents/customer DB | Authorized search | Snippets, raw metadata, reindex |
| Kafka topic | Producer | Event delivery | Headers/keys/DLQ/retry |
| HTTP/APM logs | API/error | Diagnostic purpose | Full request bodies/tokens |
| Warehouse | ETL | Approved analytics | Raw extracts, exports, low privilege |
| Vector store | RAG pipeline | Retrieval | Chunks, embeddings, memory |
| SaaS import | CRM/carrier | External approved purpose | Vendor retention/subprocessors |
| CSV/PDF | Exporter | Case/recipient-specific | Hidden text, local downloads |
| CI artifact | Tests | Synthetic validation | Raw production screenshots |
| Snapshot/DR | DB/object | Recovery/retention | Immutable/noncurrent versions |
| Temp stage | Migration/ETL | Limited transformation | Orphaned temp files on failure |
| Browser/mobile | API response | User session | Offline cache, screenshots |

### 9.1. Source deletion does not automatically delete copies

A deleted source row may persist in logs/queues, backups, external exports, or vector indexes. The map must support **rights/deletion propagation**, tracking across **COPY_PENDING, VERIFIED_IN_SCOPE, HOLD_PRESERVED, UNKNOWN**; never infer all copies are deleted when an API stops returning a row.

### 9.2. Backups have distinct properties

Backups may be **immutable, incremental chains, encrypted keys, offsite regions, and under legal holds**. Not every backup must be masked the same way as a UI, yet the map must record **retention, restore-time ACL/rights/deletion rechecks, key access, and due dates** per approved policy.

### 9.3. Do not construct graph IDs from raw data

Node ref `customer:email@example.com` turns the data map into a new PII store. Use **opaque identifiers, source/tenant-scoped keys, and metadata minimization**; the map itself needs access controls, retention, and auditing.

## 10. AI, analytics, and derived data must appear in the data map

AI/BI must not be treated as “mere computation”. They can generate **prompt messages, tool results, embeddings, vector metadata, feature values, model traces, evaluation files, and provider copies**.

### 10.1. Input path to the model matters more than output filtering

An AI tutor or support assistant might not display raw phone numbers in its final reply, yet the **provider already received the full CustomerEntity via a tool call**. The map must describe **DB → tool DTO → model gateway/provider → logging/trace/cache**, not just user → chatbot.

### 10.2. RAG requires chunk-level source lineage

A vector index holds **chunks from support tickets, schema version, owner/ACL, source label, and expiry**. The data map need not store raw content in the metadata registry, but must hold **source-safe-ref and how the index is updated/deleted when the source changes**.

### 10.3. Inference and combination risk

A single-person aggregate report or pseudonymous feature can still allow inferring sensitive states. The map needs the **DERIVED_LINKABLE** category, permitted audience, and reidentification/aggregation review where appropriate.

### 10.4. Specific provider and feature

Saying “uses cloud AI” is insufficient: must record **approved provider/account, region, feature, retention/data-use terms, fallback routes, traces/support access, and subprocessors** based on current contracts. Do not assume provider no-training means no-storage.

## 11. Logs and telemetry are first-class sinks, not footnotes

A production data map claimed complete while omitting logs/APM/metrics makes data minimization hard to verify. During runtime errors, an error handler may transmit **the exact sensitive record** to SIEM/vendors.

### 11.1. Log edges requiring classification

- HTTP access: route template or full URL with query?
- Application events: structured event code or request body?
- SQL diagnostics: are bind values logged?
- APM traces: does baggage carry user tokens/phone?
- Crash reports: do memory dumps/stack variables contain raw data?
- Security audit: safe actor ref or plaintext credential?
- AI tracing: are prompts/tool results transmitted?
- Metrics: low-cardinality labels or raw email?

### 11.2. Source-first sanitization

If policy prohibits raw phone numbers from leaving a service, **collector-side redaction after bytes have left the source** fails the requirement. The data map must record transforms **at emitter/source, serializer, and egress**, and verify the sink actually receives only allowed metadata.

### 11.3. Audit evidence without raw values

Record **safe event ref, source node, category, control version, destination, timestamp, observation method, outcome**. Do not store full raw payloads just to “prove later that we masked them”.

## 12. Retention, deletion, legal holds, and restore across the graph

If a data map cannot locate copies by record class/tenant/purpose/retention, actions to **delete, restrict processing, rectify data, preserve under hold, or restore** become difficult to complete.

### 12.1. Retention tied to a business anchor

An invoice record may need retention per **approved record class and business event**. Do not reset retention when migrating to a new DB or exporting to CSV. The map needs **record class, anchor, rule version, hold state, owner**, and target copy due dates.

### 12.2. Legal holds apply strictly within scope

An invoice dispute may require preserving **invoice/related evidence**, without allowing all customer analytics/AI to continue using raw data. On the map, **PRESERVES_FOR_HOLD** edges require authority, case scope, restricted access, and a release/review path.

### 12.3. Deletion ledger and anti-resurrection

Tombstones/valid deletions must propagate to **DB, search, cache, vector, event consumers, and restore-time policy** per applicable obligations. If CDC replays an old upsert after deletion, the data map/lineage helps locate the pipeline that resurrected the data.

### 12.4. Do not equate a delete API with global erasure

DELETE 204 reflects only one API operation; immutable backups, vendor imports, offline caches, and object versions may remain. Report **VERIFIED_IN_SCOPE, PENDING_EXTERNAL, PRESERVED_AUTHORIZED, UNKNOWN** with clear evidence.

### 12.5. Processing timeframes have no universal number

Retention, legal holds, data subject rights, and permitted preservation must be confirmed by **Data Owner, Records, Privacy/Legal** for each record class/contract/applicable law. This lesson does not prescribe universal retention days.

## 13. Criteria for “established” across three evidence tiers

A map should not be labeled **data map complete** just because a diagram exists. Each asset/edge/copy must have an explicit **evidence state** so reviewers know what is asserted versus proven.

| Evidence state | Meaning | Must not infer |
| --- | --- | --- |
| **DECLARED** | Architecture/IaC/owner states the flow exists | Runtime uses that exact flow |
| **DISCOVERED** | Resource/field/sink seen by scanner/catalog | Content and recipients are verified |
| **OBSERVED** | Telemetry/log metadata observed traffic/jobs | All dormant paths were observed |
| **CLASSIFIED** | Category/effective label validated | Purpose/access is automatically valid |
| **OWNER_VERIFIED** | Owner confirmed source, task, recipients | Data is minimized at egress |
| **RECONCILED_CURRENT** | Declared + discovered + observed + tests/owner match | Every external copy can be deleted |
| **OUT_OF_SCOPE_APPROVED** | Exclusion decision with reason/owner/expiry | Out-of-scope data carries zero risk |
| **PENDING_REVIEW** | Asset/edge exists without sufficient evidence | Passed production gate |
| **UNKNOWN** | Content, source, recipient, version unknown or sensor lost | Non-existent/non-sensitive |
| **FAILED_VERIFICATION** | Confirmed mismatch/leak/false contract | System can proceed without severity review |

An evidence state may carry **dimensions**: existence verified while content classification is unknown; owner verified while runtime recipient is unobserved. Do not force every verification into a single “DONE” status.

### 13.1. Definition of done is more than a status table

A passing production map requires **governed source-of-truth, graph IDs, owner, critical-flow verification, category+purpose+recipient, lifecycle handling, change process, and visible residual gaps**. State RECONCILED_CURRENT must be **bound to scope, point in time, and measurement method**, not treated as a permanent label.

### 13.2. Cases unverifiable via API

A vendor only provides **contract attestation**, without enumerating backups. The map records **vendor-import/recipient known, retention asserted/attested, copies not independently enumerated**, keeping unknown residuals. Never mark a vendor flow as “no copies” due to lack of visibility.

### 13.3. Evidence varies in strength

An owner saying “probably doesn't send PII” differs in reliability from **captured safe synthetic test egress** or schema-level allowlists. Risk-based acceptance may use multiple evidence tiers, but must **publish criteria and blind spots**.

## 14. Multi-source inventorying to reduce blind spots

A data map is only as good as its ability to discover nodes and edges. Importing schemas solely from one DB leaves out SaaS, Kafka, AI, and browser SDKs.

| Evidence source | Discovers | Typical limitations |
| --- | --- | --- |
| CMDB/IaC/cloud inventory | Accounts, services, buckets, databases, networks | Misses contents and shadow vendors |
| Source code/schema registry | API DTOs, events, SQL models, topic schemas | Misses some runtime overrides |
| DB metadata/catalog | Tables, columns, types, owners | JSON/free-text sensitive content hard to classify |
| Object inventory | Files, versions, regions, ACLs | Encrypted/unsupported content |
| DLP discovery | Sensitive candidates/classes | False positives/false negatives, scan scope |
| Application tracing | Observed runtime calls | Sampling, missing SDKs/internal background tasks |
| Broker metadata | Topics, producers, consumer groups | Payloads/headers may be unobservable |
| ETL/lineage metadata | Sources, transforms, targets, lineage | Manual CSVs and ad-hoc exports |
| Vendor contracts/admin | SaaS tenants, processors, settings | Does not fully prove actual copies |
| Log config/SIEM inventory | Telemetry sinks and settings | Raw pre-collector paths can be missed |
| IAM/cloud audit | Actors/actions/egress | Does not explain purpose on its own |
| CI/Dev asset discovery | Fixtures, artifacts, runner stores | Personal laptops or unapproved clouds hard to see |
| Human process review | Manual exports, incident evidence | Depends on owner interview quality |

### 14.1. Independent discovery rather than a single viewpoint

Use **top-down** (business purpose → process → data flow) and **bottom-up** (resources/observed traffic → source/recipient graph) reconciliation. Mismatches are useful findings to address, not merely reporting errors.

### 14.2. Unknown permissions

If a connector loses read permission on a bucket, do not treat a 0-finding scan as “0 sensitive data”. Record **asset exists, scan status FAILED/INACCESSIBLE, content UNKNOWN**, keep it in the appropriate denominator, and prioritize triage by sensitivity/risk.

### 14.3. No unauthorized scanning

Data discovery is not a license to arbitrarily browse **HR folders, personal machines, private mail, or other SaaS accounts**. Inspect only assets under approved authority, RBAC, and employee/privacy boundaries; unsupported sources require risk owner review or alternative attestation.

### 14.4. New-to-estate vs new-to-catalog

A bucket newly onboarded to a scanner may have existed for years. When adding it to the map, record **first_discovered_at, source_creation/known-age, reason_for_visibility_change**—do not conclude the company “just created sensitive data”.

## 15. Completeness: coverage must have an explicit denominator

“95% mapped” is meaningless without knowing whether you count **systems, flows, fields, recipients, or copies**. A data map should publish multiple coverage metrics with distinct units.

### 15.1. Suggested populations

- **E**: All **eligible data-flow edges** inventoried in the scope snapshot.
- **V**: Number of edges in E that are **current reconciled** with owner, categories, purpose, recipient, and required evidence.
- **U**: Edges in E with insufficient information or unobserved.
- **F**: Edges known mismatched/unsafe (e.g., unapproved recipient or raw field exceeding contract).
- **A**: Edges with approved exceptions/out-of-scope treatments; they must be described, not silently removed from the snapshot.
- **C**: Total inventoried copies, **D**: copies with owner + retention/hold + verified disposition plan/current state.

**Edge verification coverage** over eligible E:

\[
\operatorname{VerifiedEdgeCoverage}=\frac{V}{E}\times100\%.
\]

**Copy governance coverage**:

\[
\operatorname{CopyGovernanceCoverage}=\frac{D}{C}\times100\%.
\]

If E or C equals 0, the corresponding result is **N/A**; check whether the inventory is genuinely empty or discovery failed. Never use 0/0 = 100%.

### 15.2. Stratify instead of one overall rate

Report coverage by **critical transaction flow, sensitive category, environment, region/tenant, external recipient, source team**. A 99% rate can hide an unmapped **raw KYC export**: that critical gap must be surfaced separately.

### 15.3. Do not build the numerator from declared alone

A drawn edge whose actual SDK payload has not been checked must not count toward V if criteria require runtime validation. **DECLARED and VERIFIED** are distinct states.

### 15.4. Invisible estate is outside E and needs separate metrics

E represents **known in-scope edges**, not proof all shadow integrations have been found. Pair it with **discovery surface coverage, unowned source count, unsupported formats, scanner health, and evidence freshness**.

### 15.5. Freeze snapshots for period-over-period comparisons

When adding a new AI provider or cloud account, an increasing denominator may lower the percentage even if the older map did not degrade. Report **same-cohort coverage** and **newly onboarded edges** alongside scope/version change notes.

## 16. Freshness: a data map can be right yesterday and wrong today

A diagram with complete owners but **changed fields/SDKs/connectors** is insufficient as a production gate for the current release.

### 16.1. Changes that must invalidate/trigger map review

- API/GraphQL/gRPC **new fields/routes/error serializers**.
- New event schemas, new Kafka **headers/keys/DLQ topics**.
- New **SDKs, analytics autocapture, crash reporting, or browser session replay**.
- New data warehouse/BI exports, search indexes, cache replication.
- AI **tools, model/provider routes, RAG corpora, vector indexes, fallbacks**.
- Changes to SaaS processors, subprocessors, regions, tenants/accounts.
- Changes to database schemas, CDC projections, snapshot/backup policies.
- Changes to data sensitivity labels, owners/purposes/retention/legal holds/rights rules.
- Restores/migrations/rollbacks creating temporary copies.
- Changes in access grants/vendor support permissions or incident/sensor failures.

### 16.2. Freshness is per-edge/per-asset, not just wiki date

A map edited today without re-checking scanner output may merely have a **new last_modified timestamp**, not freshness. Record **last_observed, last_validated, evidence version, deployed build/source schema, sensor success, and next review trigger**.

### 16.3. Dormant paths need tests

A quarterly batch job or failover route with long periods of no traffic may be absent from runtime traces. Use **declared job schedules, IaC, integration/synthetic tests** and label **NOT_RECENTLY_OBSERVED** instead of assuming the edge vanished.

### 16.4. Owner rotations must not break accountability

If a team reorganizes, owner refs must be updated and approved. An **unowned critical sink** is a blocker/risk escalation, not just a missing form field.

## 17. Schema drift, dynamic payloads, and hard-to-inspect formats

A table/field-level map easily misses content inside **JSON, XML, protobuf, Avro unknown fields, free-text, attachments, media, logs, and AI prompts**.

### 17.1. Nested fields

A `CustomerView` DTO may have ten keys while `extraProperties` receives **governmentId, coordinates, tokens**. Contract tests must inspect **nested JSON paths, arrays, GraphQL aliases/fragments, and unknown-property behavior**.

### 17.2. Media and document layers

PDFs have hidden text, Excel files have hidden sheets, images have EXIF/thumbnails, ZIPs have nested files, video/audio have transcripts. The map must record **inspection method/depth**, e.g., METADATA_ONLY, CONTENT_SAMPLED, FULL_SUPPORTED_SCAN, RESTRICTED_REVIEW; do not call a metadata scan full-content.

### 17.3. Secrets/credentials

A live secret in logs or CI can be very short data yet carry high severity. The data map must locate **secret classes and secret-store ownership**, not just count PII volume. When credential exposure is found, consider **revoke/rotate/incident response** rather than merely adding a label.

### 17.4. Unknown due to encryption differs from clean

An encrypted ZIP that cannot be inspected still has asset metadata, owners/recipients, and copy lineage. Mark **UNKNOWN_CONTENT**; restrict and require processing at a trusted boundary rather than decrypting indiscriminately.

## 18. Minimum viable data map: a usable template

A pragmatic data map can start with an **asset registry + flow registry + copy registry + evidence ledger**, rather than an unqueryable PNG diagram.

### 18.1. Illustrative asset registry

| asset_safe_ref | type | owner | category | environment | region/tenant | retention_ref |
| --- | --- | --- | --- | --- | --- | --- |
| src-customer-main | PostgreSQL domain dataset | customer-owner | contact/restricted mixed | prod | approved-region/a | customer-schedule |
| api-support-v2 | Spring Boot service | support-team | derived contact view | prod | approved-region/a | transient |
| msg-order-status | Kafka topic | integration-team | operational/linkable | prod | approved-region/a | event-schedule |
| logs-service | APM/SIEM sink | sre-owner | operational mixed | prod | vendor-tenant-r | telemetry-schedule |
| ai-tool-context | AI gateway output | ai-owner | minimized customer status | prod | provider-account-p | provider-terms |
| ext-carrier | carrier SaaS tenant | vendor-owner | approved delivery contact | external | contract-region | transfer-schedule |
| backup-customer-01 | DR copy group | db-ops | raw mixed restricted | DR | approved-region/b | backup-schedule |
| ci-fixtures | synthetic test dataset | dev-platform | synthetic verified | test | test-tenant | ci-schedule |

### 18.2. Illustrative flow registry

| flow_safe_ref | source → recipient | Data scope | Purpose | Control/evidence |
| --- | --- | --- | --- | --- |
| flow-01 | customer DB → support API | Masked phone and case status | Assigned support | Serializer negative test |
| flow-02 | status service → Kafka | Order safe ref/status | Event delivery | Event schema allowlist |
| flow-03 | API → APM | Route, latency, safe error code | Observability | Raw collector input check |
| flow-04 | DB → carrier | Order contact/address | Approved delivery | Export contract/tenant verification |
| flow-05 | DB → AI tool | Status-only | Answer scoped query | Tool egress test |
| flow-06 | DB → backup | Restricted raw snapshot | DR recovery | Backup manifest/restore rights test |

### 18.3. Illustrative copy registry

| copy_safe_ref | parent | store | copy type | disposition/current state |
| --- | --- | --- | --- | --- |
| copy-backup-chain-a | src-customer-main | DR region | incremental backup chain | restricted, due by approved rule |
| copy-export-batch-01 | flow-04 | carrier tenant | import file | external attested, residual unknown |
| copy-apm-buffer | flow-03 | APM tenant | telemetry buffer | retention assertion, inspection limited |
| copy-ci-run-117 | ci-fixtures | runner artifact | synthetic test output | verified synthetic |
| copy-dlq-queue-09 | msg-order-status | DLQ | failed messages | owner review/TTL |

### 18.4. Do not stuff raw content into metadata

Registry fields should be **safe IDs/codes and policy refs**. A reviewer needing to open an original record to verify classification uses an **authorized restricted source workflow**, never placing a full scanned ID card into the flow table.

## 19. Checklist for collection paths and data permissions

Ingress is where data minimization failures are prevented early. A complete data map has not just a “form” node, but **fields received at the network/API boundary**.

### 19.1. Ingress checks

- [ ] Every form/API/SDK/batch import has an owner and approved purpose.
- [ ] Only necessary fields are requested/received; progressive collection when tasks arise.
- [ ] Backend uses **typed request DTOs** and does not auto-bind whole entities.
- [ ] Unknown/extra fields are handled per contract, not persisted/logged by default.
- [ ] Actor/tenant/action/record authorization is server-verified.
- [ ] SDK autocapture, location/mic/camera, session replay are actually inspected.
- [ ] Raw secrets/credentials are not collected into support forms or loggers.
- [ ] Free-text/attachments have appropriate guidance/inspection/retention.
- [ ] Collection notice/choice/authority workflows match applicable rules.
- [ ] Actual serialized ingress/egress tests exist using synthetic fixtures.

### 19.2. Do not equate “optional” with “not collected”

An optional HTML input can still be captured by SDK autocapture or sent via hidden fields. The map must record **observed payload properties and background collection**, not just required frontend controls.

### 19.3. Cross-tenant, third-party content

Someone uploading a file containing another person's ID photo does not automatically grant permission to use that information for all purposes. The map needs to classify **subject scope and third-party/unstructured data handling**, not only the user account owner.

## 20. Checklist for internal processing and sharing

### 20.1. Processing checks

- [ ] Every service job/ETL/CDC tool has an approved task/purpose.
- [ ] Queries/projections select minimum data, avoiding SELECT * for convenience.
- [ ] Derived fields/AI features preserve source lineage/category.
- [ ] No unknown nested properties copied into generic extra_json.
- [ ] Event producers use **minimal event schemas** instead of full entities.
- [ ] Kafka headers/keys/DLQs/retries have copy mapping/retention.
- [ ] Logs/traces/crashes/metrics labels are listed as sinks.
- [ ] Internal access profiles and raw reveals have authorization/expiry.
- [ ] Search/warehouse/cache derivatives have lifecycle + tenant controls.
- [ ] Data owner approves **field use for each recipient**, not only source collection.

### 20.2. External transfer checks

- [ ] Exact vendor/processor, tenant/account, region, subprocessors recorded.
- [ ] Field export contracts/recipient purposes and authorities approved.
- [ ] Cloud storage/AI features/provider fallbacks checked for target region.
- [ ] Vendor import files, rejected rows, support exports have copy registry entries.
- [ ] Onward retention/deletion requests and attestations have evidence levels.
- [ ] No raw production data sent to personal AI, email, or cloud drives for debugging.
- [ ] Source boundary validation ensures no excess data is sent even if the sink appears masked.

### 20.3. Do not treat IAM read permission as purpose approval

A service identity having SELECT permission on a table is a technical capability, not proof every field from that table may be forwarded to a model or CRM. The map binds **business purpose and necessity review** onto the edge.

## 21. Checklist for retention, deletion, and recovery

A data map is useful when it answers the practical question: **“If a subject submits a valid deletion request or records reach retention expiry, where must we check?”**

### 21.1. Lifecycle checks

- [ ] Every record/copy class has a retention rule/owner.
- [ ] Original business anchor is preserved during migrations/reindexing.
- [ ] Legal holds have separate scope/authority, review, release, and access.
- [ ] Correction/restriction/erasure rights have propagation edges.
- [ ] Sources/replicas/caches/search/queues/vectors/exports are mapped.
- [ ] Snapshots/backups/DR have version/key/region/restore-time checks.
- [ ] Deletion evidence is per store/version, not merely an API ACK.
- [ ] External vendor copies track requested/attested/verified/unknown states.
- [ ] Restore/rollback/replay enforces current authorization and deletion ledger before serving.
- [ ] Unowned/unscannable copies are reviewed, never assumed disposed.

### 21.2. Legal holds do not reopen reuse permissions

An invoice held for a dispute may not be used for marketing/AI analytics. The map should describe **restricted preservation** and case-specific access, avoiding holds as a universal retention bypass.

### 21.3. Deletion does not mean immediate purge

A record under a valid hold or preservation obligation might not yet be deletable; decisions must follow **Records/Legal/Privacy and Data Owner**. The map exposes which copies are **preserved authorized** instead of faking “DONE”.

## 22. RACI and owners of the data map

Without ownership, a data map goes stale right after release. Each critical edge/copy needs an **accountable owner** and review cycle.

| Role | Area of responsibility |
| --- | --- |
| Product/Business Owner | Purpose, field necessity, legitimate workflows |
| Data Owner | Category/effective label, approved recipients, retention implications |
| Data Steward | Canonical IDs, mappings, lineage quality |
| Source Service Owner | Ingress/egress routes, DTOs, actual deployed configs |
| Data/ETL Owner | Transform/warehouse/export provenance, scheduled jobs |
| Platform/SRE | IaC/cloud accounts, logs, brokers, scanner freshness/health |
| Security/IAM | Actor access, secrets, DLP findings, high-risk exposures |
| Privacy/Legal/Records | Rights, consent/authority conditions, holds/retention |
| AI Owner | RAG/tool/prompt/provider routes and derived copies |
| Vendor Management | External tenant/contracts, processor/subprocessor evidence |
| QA/Independent Reviewer | Negative/positive tests, reconciliation, and scoped proofs |
| Incident Response | Exposure scope/copy response, credentials, notification assessment |
| Release Manager | Critical gates, accepted residual risks, go/no-go decision |

### 22.1. Every production question must have someone who can answer it

“Which AI provider sees field X?” — AI owner/platform. “What copies remain in DLQ?” — integration owner. “Retention of identity scans?” — Data/Records. “Can this role reveal phone?” — Security/Product. Having no specific owner is a **gap**; a generic “company team” is unacceptable.

### 22.2. Exceptions must have approval and expiry

A temporary data path for incident/debugging may need scoped raw access, but must have **case, actor, purpose, exact sink, timebox, approval, cleanup/readback**. Never leave a general-purpose debug pipeline running permanently.

### 22.3. Governance for the metadata store

The data map itself can reveal **system relationships, sensitive asset names, and processor identities**. It requires RBAC, retention, auditing, and safe refs; do not store credentials, personal emails, or raw document samples inside the map.

## 23. Production go/no-go: classifying blockers and exceptions

A good gate enables risk-based decisions without opening a path to **recklessly accepting unclear sensitive flows**.

### 23.1. Illustrative hard blockers

- Confirmed **sensitive data egress to an unapproved recipient**, or live secrets logged.
- **Unknown owner/unknown purpose** for an active high-risk critical flow transferred in production.
- Mismatch causing **cross-tenant data exposure** or unauthorized raw access.
- Inability to handle **valid deletion/restriction/hold** on a critical source-to-copy path.
- Missing critical flow inventory: AI tool, external SaaS import, or broker path carrying raw payloads.
- Missing evidence that the actual deployed **source/recipient boundary** enforces protections properly.
- Retention/restore path capable of **resurrecting a deleted subject** without controls.
- Broken scanner while dashboard reports “100% clean”, distorting decisions.

### 23.2. Conditionally acceptable when approved

A low-risk, non-critical path with **metadata-only coverage, known unsupported content, restricted access, owner, remediation date, and risk acceptance** may be evaluated separately under governance. Do not prescribe a universal acceptance threshold across organizations; sensitive legal obligations require case-specific evaluation.

### 23.3. Gate decision record

Record **release ref, scope snapshot/version, critical flow test refs, outstanding UNKNOWN/F, data owners, Security/Privacy sign-off, approvals/exceptions, risk rationale, expiry, next scan plan, rollback response**. Never just check a box saying “map available”.

### 23.4. Measurable “GO” conditions

For instance, GO when **all critical category→recipient edges have current owner-approved purposes and verified data contracts**, zero confirmed unapproved raw transfers remain, and critical permission/lifecycle paths pass; remaining gaps have scope and approved mitigations. A GO means **approved conditions are met within scope**, not a zero-risk guarantee.

## 24. Policy-as-code: production data map contract

The YAML below is an **illustrative policy/data contract template**, not a default configuration for Spring Boot, OpenTelemetry, a cloud provider, or a data lineage governance tool. In production, it must be translated into **catalog schemas, discovery integrations, validators, CI/CD gates, approvals, and runtime checks** with owners.

~~~yaml
policy_id: production-data-map-readiness-v3
policy_version: 3
state: APPROVED_EXAMPLE
service: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Production checklist
topic: Data map established

scope:
  service_ref: customer-platform
  environments: [production, approved-staging, test-copy-paths]
  include_regions: approved-service-and-dr-regions
  high_risk_categories:
    - government-identity-evidence
    - authentication-secrets
    - personal-contact-and-location
    - financial-and-payment
    - health-or-special-context
    - raw-free-text-and-documents
    - derived-linkable-ai-context
  release_snapshot:
    as_of_utc: REQUIRED
    source_deployment_version: REQUIRED
    mapping_schema_version: REQUIRED
    inventory_and-sensor-version: REQUIRED

trusted_sources:
  owner_register: verified-data-owners-and-stewards
  purpose_register: approved-processing-purpose-and-field-necessity
  classification: category-label-and-provenance-catalog
  cloud_discovery: authorized-accounts-and-resources
  sdk_and_schema: deployed-interfaces-and-event-contracts
  recipients: approved-vendor-tenant-region-subprocessor-register
  rights: current-correction-restriction-and-deletion-ledger
  retention: record-class-business-anchor-schedules
  legal_holds: scoped-authorized-hold-register
  evidence: versioned-scan-test-and-human-review-ledger

identity:
  node_id: opaque-stable-asset-ref
  edge_id: opaque-stable-flow-ref
  copy_id: opaque-stable-copy-ref
  prohibit_personal_identifier_as_graph_key: true
  include_tenant_region_and-source-version: true
  aliases_and_renames_have-lineage: true

node_types:
  - COLLECTION
  - BUSINESS_PROCESS
  - PRIMARY_STORE
  - DERIVED_STORE
  - TELEMETRY_STORE
  - TRANSIT_QUEUE_OR_DLQ
  - BACKUP_AND_DR
  - EXTERNAL_RECIPIENT
  - DEV_AND_TEST
  - RIGHTS_AND_POLICY_CONTROL

edge_types:
  - COLLECTS
  - READS
  - WRITES
  - TRANSFORMS
  - PUBLISHES
  - CONSUMES
  - LOGS_TO
  - EXPORTS_TO
  - DERIVES
  - CACHES_IN
  - BACKS_UP_TO
  - RESTORES_TO
  - RIGHTS_PROPAGATION

each_active_sensitive_edge_requires:
  - canonical-source-and-destination
  - owner_and-accountable-business-function
  - data-class-category-and-effective-label
  - processing-purpose-and-necessity-reference
  - actor-tenant-action-and-authorization-profile
  - exact-recipient-and-location
  - minimal-approved-field-projection
  - transformation-and-protection-point
  - source-and-destination-schema-versions
  - update-frequency-and-processing-trigger
  - source-to-copy-lineage-and-copy-owner
  - applicable-retention-anchor-and-rule
  - correction-restriction-and-deletion-path
  - scoped-hold-or-exception-process
  - current-evidence-level-and-last-verified-time
  - gaps-and-unknown-reasons

coverage_contract:
  edge_unit: canonical-active-in-scope-flow
  numerator: verified-current-edges-with-all-required-evidence
  denominator: all-eligible-in-scope-flow-edges
  zero_denominator: N_A
  unknown-or-inaccessible-stays-in-denominator: true
  separate_discovery_inventory-completeness: true
  separate_critical_and-noncritical-coverage: true
  copy_governance:
    numerator: copies-with-owner-retention-and-current-handling-evidence
    denominator: all-inventoried-in-scope-copies
  no-missing-data-is-zero-risk-claims: true

evidence_states:
  - DECLARED
  - DISCOVERED
  - OBSERVED
  - CLASSIFIED
  - OWNER_VERIFIED
  - RECONCILED_CURRENT
  - PENDING_REVIEW
  - UNKNOWN
  - FAILED_VERIFICATION
  - OUT_OF_SCOPE_APPROVED

inspection_methods:
  - METADATA_ONLY
  - SCHEMA_VALIDATED
  - CONTENT_SAMPLED
  - FULL_SUPPORTED_CONTENT
  - SYNTHETIC_EGRESS_TESTED
  - HUMAN_RESTRICTED_REVIEW
  - EXTERNAL_ATTESTED
  - INACCESSIBLE
  method_mismatch_cannot-pass-as-content-verified: true

critical_gate:
  go_requires:
    - all-critical-edges-have-current-purpose-and-owner
    - critical-classes-have-current-classification
    - exact-external-recipients-and-regions-reviewed
    - no-confirmed-critical-unapproved-sensitive-egress
    - source-to-copy-paths-for-log-ai-saas-backup-covered
    - rights-hold-retention-and-restore-paths-verified-in-scope
    - release-build-contract-and-negative-tests-pass
    - unexplained-critical-unknowns-escalated-and-contained
  no_go_triggers:
    - active-secret-leak-in-telemetry-or-artifact
    - unapproved-recipient-sensitive-raw-transfer
    - confirmed-cross-tenant-disclosure
    - deletion-resurrection-on-critical-serving-path
    - unknown-ownership-of-active-high-risk-transfer
    - critical-sensor-failure-presented-as-clean
  bounded_exception:
    must-have:
      - risk-owner-and-business-owner
      - scope-and-affected-data-classes
      - compensating-restrictions
      - review-and-expiry-time
      - verification-and-closure-plan
    cannot-override-mandatory-lawful-duties: true

change_triggers:
  - new-field-endpoint-schema-or-event
  - new-mobile-web-sdk-or-session-replay-feature
  - new-ai-tool-model-provider-or-vector-corpus
  - new-cloud-account-region-or-processor
  - log-apm-tracing-or-error-payload-change
  - batch-etl-warehouse-export-or-consumer-change
  - backup-restore-or-disaster-recovery-change
  - rights-retention-label-legal-hold-or-purpose-change
  - incident-and-new-sensitive-data-discovery
  - scanner-permissions-or-health-regression

safe_metadata_store:
  allow:
    - safe-node-edge-copy-refs
    - category-and-policy-codes
    - owner-and-recipient-safe-refs
    - declared-observed-verified-status
    - source-and-schema-versions
    - method-freshness-and-evidence-ref
    - aggregate-risk-findings
  deny:
    - raw-phone-email-government-id
    - full-customer-json-or-messages
    - live-credentials-authorization-headers
    - full-signed-urls-and-db-bind-values
    - unrestricted-prompt-and-document-contents

reporting:
  show:
    - scope-version-and-as-of
    - critical-edge-verified-coverage
    - unknown-and-inaccessible-assets
    - high-risk-mismatches
    - external-copy-attestation-gaps
    - copy-governance-and-disposition-due
    - schema-drift-and-sensor-health
    - remediation-owners-and-deadlines
  never_claim: all-data-safe-without-scoped-proof
~~~

### 24.1. Do not trust a policy file to enforce itself

Having YAML saying “no raw in APM” does not prove the current release's middleware actually sanitizes. **Deployed configs, egress contract tests, source logging implementation, and recipient verification** are required. State RECONCILED_CURRENT must have evidence.

### 24.2. Policy supports automation while preserving approval authority

Rules define **mandatory fields and structural errors**; Data Owner/Privacy/Security still must approve **purposes, authority, exceptions, legal holds, and unknown risk acceptance**. Do not turn numerical thresholds into automatic legal decisions.

### 24.3. Do not set one universal expiry for every evidence type

Snapshots, backup retention, and external attestations have different cadences. Choose **risk/source-appropriate freshness contracts**, with triggers when deploys/schemas/processors change; do not assume a map “older than 7 days is wrong” for every organization.

## 25. Sample JSON: an auditable edge

An edge should hold **sufficient metadata** for query tools and reviewers to assess, without containing raw sensitive values. The example below is **synthetic data**.

~~~json
{
  "flow_safe_ref": "flow-order-status-to-ai-v2",
  "node_source_ref": "src-order-service",
  "node_destination_ref": "dst-approved-ai-tool-gateway",
  "edge_type": "EXPORTS_TO",
  "data_category_codes": [
    "order-status",
    "linkable-pseudonymous-reference"
  ],
  "effective_label": "CONFIDENTIAL",
  "allowed_field_codes": [
    "order_safe_ref",
    "status_code",
    "as_of_time"
  ],
  "forbidden_field_codes": [
    "customer_full_profile",
    "raw_contact",
    "identity_document"
  ],
  "purpose_ref": "answer-authorized-order-status",
  "necessity_review_ref": "review-opaque-72",
  "actor_access_profile_ref": "assigned-support-case",
  "recipient_ref": "approved-ai-provider-tenant",
  "region_code": "approved-region-code",
  "source_schema_version": "order-v6",
  "deployed_pep_version": "tool-gateway-v3",
  "transform_code": "MINIMAL_SOURCE_PROJECTION",
  "retention_rule_ref": "approved-ai-processing-policy",
  "rights_deletion_propagation_ref": "rights-ai-reconcile-v2",
  "owner_ref": "ai-support-data-owner",
  "evidence_state": "RECONCILED_CURRENT",
  "evidence_method": "SYNTHETIC_EGRESS_TESTED",
  "last_verified_at": "2026-11-30T00:00:00Z",
  "evidence_ref": "test-result-opaque-309",
  "known_blind_spots": [
    "external-provider-backup-internals-not-independently-enumerated"
  ],
  "copy_disposition_state": "EXTERNAL_ATTESTED_WITH_RESIDUAL_UNKNOWN"
}
~~~

### 25.1. A field may be retained at source without being transmitted

Purpose-specific projection lets audits see **allowed_field_codes**. If a source has 60 columns yet the tool needs 3 fields, the map must express the **3 outbound fields** and not assume passing the entire CustomerEntity is fine just because target code reads 3.

### 25.2. JSON includes residual warnings

An external provider may attest to a retention policy without allowing internal backup inspection. The data map **should not mark “all copies deleted”** when evidence is only attestation; keep a sourced residual/unknown state.

### 25.3. Do not generate logs from full-record JSON

This JSON example is **flow metadata**. Do not replace it with a `customer_profile_sample` containing real data to make it “easier for reviewers to read”. Inspecting raw content requires a separate restricted workflow.

## 26. Illustrative SQL: finding edges with insufficient evidence

A data map program may store nodes/edges/copies/approvals/evidence in a dedicated DB. The SQL below is **PostgreSQL-style pseudocode on an illustrative schema**; do not run directly against source customer PII.

### 26.1. Assumed metadata tables

- **map_scope_edges**: scope_ref, snapshot_version, flow_safe_ref, in_scope, criticality, owner_ref.
- **map_flow_policy**: flow_safe_ref, purpose_ref, classification_current, approved_recipient, current_policy_version.
- **map_flow_evidence**: flow_safe_ref, policy_version, deployed_version, state, freshness, method, checked_at.
- **map_copy_registry**: copy_safe_ref, parent_flow_ref, owner_ref, retention_rule_ref, hold_state, disposition_state, observed_at.
- **map_observation_health**: source_ref, sensor_version, last_success, inspection_depth, error_code.

The evidence table must enforce **one effective row per (flow_safe_ref, policy_version, snapshot_version)** or select the latest valid record prior to aggregation to avoid duplicate JOIN rows.

### 26.2. Finding active flows missing purpose/recipient/owner

~~~sql
-- Metadata-only; no personal values.
SELECT
    e.flow_safe_ref,
    e.criticality,
    e.owner_ref,
    p.purpose_ref,
    p.approved_recipient
FROM map_scope_edges AS e
LEFT JOIN map_flow_policy AS p
  ON p.flow_safe_ref = e.flow_safe_ref
 AND p.current_policy_version = :approved_policy_version
WHERE e.scope_ref = :scope_ref
  AND e.snapshot_version = :snapshot_version
  AND e.in_scope = TRUE
  AND (
      e.owner_ref IS NULL
      OR p.purpose_ref IS NULL
      OR p.approved_recipient IS DISTINCT FROM TRUE
  )
ORDER BY e.criticality DESC, e.flow_safe_ref;
~~~

These are **candidates for owner review**; do not assume “all flows with nulls are violations” if an importer simply lacked metadata. However, if an active raw production egress flow lacks owner/recipient approval, you must **restrict/escalate** rather than waiting for a perfect dashboard.

### 26.3. Computing verified coverage without excluding UNKNOWN

~~~sql
WITH eligible AS (
    SELECT DISTINCT
        flow_safe_ref, criticality
    FROM map_scope_edges
    WHERE scope_ref = :scope_ref
      AND snapshot_version = :snapshot_version
      AND in_scope = TRUE
),
effective_evidence AS (
    -- Table guarantees one current evidence state per flow.
    SELECT
        flow_safe_ref, state, freshness, method
    FROM map_flow_evidence
    WHERE scope_ref = :scope_ref
      AND snapshot_version = :snapshot_version
      AND policy_version = :approved_policy_version
)
SELECT
    COUNT(*) AS eligible_edges,
    COUNT(*) FILTER (
        WHERE ev.state = 'RECONCILED_CURRENT'
          AND ev.freshness = 'CURRENT'
          AND ev.method IN (
              'SCHEMA_VALIDATED',
              'SYNTHETIC_EGRESS_TESTED',
              'FULL_SUPPORTED_CONTENT',
              'HUMAN_RESTRICTED_REVIEW'
          )
    ) AS verified_edges,
    COUNT(*) FILTER (
        WHERE ev.flow_safe_ref IS NULL
           OR ev.state = 'UNKNOWN'
           OR ev.freshness <> 'CURRENT'
    ) AS unknown_or_stale_edges,
    CASE
        WHEN COUNT(*) = 0 THEN NULL
        ELSE ROUND(
          100.0 * COUNT(*) FILTER (
            WHERE ev.state = 'RECONCILED_CURRENT'
              AND ev.freshness = 'CURRENT'
              AND ev.method IN (
                  'SCHEMA_VALIDATED',
                  'SYNTHETIC_EGRESS_TESTED',
                  'FULL_SUPPORTED_CONTENT',
                  'HUMAN_RESTRICTED_REVIEW'
              )
          ) / COUNT(*), 2
        )
    END AS verified_edge_coverage_pct
FROM eligible AS e
LEFT JOIN effective_evidence AS ev
  ON ev.flow_safe_ref = e.flow_safe_ref;
~~~

**Important condition:** the set of methods accepted as verified must match the **edge verification contract**. For example, a schema-only test is insufficient for **PDF content, raw AI tool input, or legacy encrypted archives**. SQL illustrates aggregation and does not replace checking **method applicability** upstream.

### 26.4. Finding copies missing owner/retention/disposition

~~~sql
SELECT
    copy_safe_ref,
    parent_flow_ref,
    owner_ref,
    retention_rule_ref,
    disposition_state,
    observed_at
FROM map_copy_registry
WHERE scope_ref = :scope_ref
  AND snapshot_version = :snapshot_version
  AND (
      owner_ref IS NULL
      OR retention_rule_ref IS NULL
      OR disposition_state IN ('UNKNOWN', 'PENDING_REVIEW')
  )
ORDER BY observed_at NULLS FIRST, copy_safe_ref;
~~~

Do not automatically DELETE copies from this query. **Hold/rights/backup dependencies** and owner approval are required, especially for immutable versions or restricted evidence.

### 26.5. Zero denominator and stale sensors

If 0 eligible edges occur because a registry loader failed, the query returns N/A rather than 100%; dashboards must inspect **source health and scope completeness**. If a sensor fails while old evidence still reads RECONCILED_CURRENT, **evidence freshness must be invalidated** appropriately rather than kept verified indefinitely.

## 27. Pseudocode: validator for the production gate

Python pseudocode illustrates how to **evaluate the data map from registry metadata, policy, and evidence**. This is not a ready-made SDK; service interfaces, authorization, versions, and rule thresholds must be implemented per organization. Specifically, **never read raw PII into an audit logger** to prove mapping.

~~~python
def assess_production_data_map(release_ref, scope_ref, services):
    scope = services.scope.approved_current_snapshot(scope_ref)
    if scope is None:
        return {"decision": "NO_GO", "reason": "missing_approved_scope"}

    release = services.release.current_build(release_ref)
    if not services.scope.matches_deployed_versions(scope, release):
        return {"decision": "NO_GO", "reason": "map_release_version_drift"}

    edges = services.map_registry.unique_in_scope_edges(scope)
    copies = services.copy_registry.unique_copies_for_scope(scope)

    verified = set()
    pending = set()
    unknown = set()
    failed = set()
    critical_blockers = []
    seen = set()

    for edge in edges:
        key = edge.canonical_safe_ref
        if key in seen:
            continue
        seen.add(key)

        policy = services.policy.current_approved_for(edge, scope)
        evidence = services.evidence.current_effective_for(
            edge, scope, release
        )
        owner = services.owners.current_accountable_for(edge)
        recipient = services.recipients.current_approved_for(edge)

        if owner is None or policy is None or recipient is None:
            unknown.add(key)
            if edge.critical:
                critical_blockers.append((key, "missing_owner_purpose_recipient"))
            continue

        if evidence is None or not services.evidence.current_applicable(
            evidence, edge, policy, release
        ):
            unknown.add(key)
            if edge.critical:
                critical_blockers.append((key, "missing_current_evidence"))
            continue

        if evidence.confirms_unapproved_sensitive_egress:
            failed.add(key)
            if edge.critical:
                critical_blockers.append((key, "unapproved_sensitive_egress"))
            continue

        if evidence.state == "RECONCILED_CURRENT":
            if services.evidence.required_boundary_tests_pass(
                evidence, edge, policy
            ):
                verified.add(key)
            else:
                pending.add(key)
        elif evidence.state == "FAILED_VERIFICATION":
            failed.add(key)
            if edge.critical:
                critical_blockers.append((key, "verification_failure"))
        elif evidence.state in ("PENDING_REVIEW", "DECLARED"):
            pending.add(key)
        else:
            unknown.add(key)

    # Copy governance is a separate metric, not auto-mixed into edge V/E.
    governed_copies = 0
    for copy in copies:
        if services.copy_registry.current_owner_retention_and_disposition(
            copy, scope
        ):
            governed_copies += 1

    total_edges = len(seen)
    assert len(verified) + len(pending) + len(unknown) + len(failed) == total_edges

    def percent(a, b):
        return None if b == 0 else round(100.0 * a / b, 2)

    # Hard blockers can exist outside a single edge, e.g., broken sensor.
    if services.health.critical_discovery_or_rights_sensor_broken(scope):
        critical_blockers.append(("scope", "critical_sensor_unavailable"))
    if not services.rights.current_propagation_tests_pass(scope, release):
        critical_blockers.append(("scope", "critical_rights_test_failed"))

    acceptance = services.approvals.current_bounded_risk_acceptance(
        release_ref, scope_ref
    )
    if critical_blockers:
        decision = "NO_GO"
    elif pending or unknown or failed:
        decision = "REVIEW_RISK_GAPS"
    elif not services.tests.required_business_and_privacy_tests_pass(
        release_ref, scope_ref
    ):
        decision = "NO_GO"
    else:
        decision = "READY_FOR_SIGNOFF"

    # Never use approval to override mandatory/unlawful blockers.
    return {
        "decision": decision,
        "scope_version": scope.version,
        "release_version": release.version,
        "eligible_edges": total_edges,
        "verified_edges": len(verified),
        "pending_edges": len(pending),
        "unknown_edges": len(unknown),
        "failed_edges": len(failed),
        "edge_coverage_pct": percent(len(verified), total_edges),
        "inventoried_copies": len(copies),
        "governed_copies": governed_copies,
        "copy_coverage_pct": percent(governed_copies, len(copies)),
        "critical_blocker_codes": critical_blockers,
        "risk_acceptance_ref": getattr(acceptance, "safe_ref", None),
    }
~~~

### 27.1. The validator does not decide lawfulness

A READY_FOR_SIGNOFF result only means **the internal rule set was met within scope**, not replacing Data Owner/Privacy/Legal when laws or special cases require review. Every noncritical gap must have an **approved risk treatment**, not simply be ignored.

### 27.2. Parts of the pseudocode needing completion in implementation

Must handle **concurrent updates, stale policy snapshots, evidence duplicates, source renames, tenant scoping, legal hold versions, idempotency, and change events**. Do not treat `getattr` or pseudo-interfaces as proof production libraries already exist.

### 27.3. Do not count known FAILED as UNKNOWN

A raw identity export proven to reach an external vendor is **FAILED_VERIFICATION**, not “unknown” to downplay severity. After fixing, a **current egress retest** is required before moving to verified.

### 27.4. Consistent as-of

In production, the map registry, evidence ledger, and release build require **consistent as-of snapshot/transactional or version-fenced reads**. Otherwise, changes between reads can drop a new edge from the denominator.

## 28. Production metrics and dashboards

A data map dashboard should inspect **scope/quality/risk/ownership**, never using a single percentage to mask blind spots.

| Metric | Suggested definition | Interpretation/limitations |
| --- | --- | --- |
| Verified edge coverage | V/E | Denominator is known eligible flows |
| Copy governance coverage | D/C | Owner + current lifecycle/evidence |
| Critical edge coverage | Verified critical / inventoried critical | Does not hide high risk |
| Unknown share | UNKNOWN edges / E | Missing evidence/identity |
| Failed verification share | Confirmed failed / E | Proven mismatches |
| Orphan node/flow count | Active assets lacking owner/purpose | Governance gap |
| External recipient mapping | Approved known external edges / external edges | Tenant/region scoped |
| Classification freshness | Current classified sensitive assets / relevant inventory | Not accuracy alone |
| Source discovery health | Successful scans/connectors / planned | Do not infer 0 findings on failure |
| Schema/flow drift | New unregistered edges and fields | Change detection |
| Retention anchor completeness | Copy/record classes with trusted due rule | Distinct from deleted |
| Deletion propagation completeness | Verified required sinks / due sinks | Respect holds/exceptions |
| Staging/CI exposure | Unowned real sensitive copies | High-priority test env |
| AI/telemetry coverage | Inspected tool/log sink paths / known | Report methods |
| Data minimization | Approved fields removed from sinks | May affect utility |
| Time-to-map-new-flow | Discovery → current approved mapping | Onboarding efficiency |
| Age of unresolved critical gaps | Since observed without valid resolution | Escalation |
| Functional business coverage | Approved journeys pass with minimum data | Avoid deny-all gaming |

### 28.1. Example calculation

A scope has **250 eligible unique flow edges**. **185** are reconciled-current verified, **25** pending, **20** confirmed failed, **20** unknown. Sum 185+25+20+20=250. **Verified edge coverage = 185/250 = 74%**, **pending+unknown = 45/250 = 18%**, **confirmed failure share = 20/250 = 8%**.

The copy registry has **160 inventoried copies**, **120** with owner, current retention/hold, and accepted disposition state, so **copy governance coverage = 120/160 = 75%**. Do not call 74% the percentage of safe PII or 75% the percentage of deleted data; those are **metadata/evidence coverage metrics in the declared unit**.

### 28.2. Critical vs noncritical

Suppose the 20 unknown edges include 2 high-risk AI/ID-document exports and 18 low-risk safe operational metrics. One must not declare GO based solely on 74% total or accept all 20 under one blanket exception. Reviewers need **severity, recipients, controls, and concrete mitigation** for each type.

### 28.3. Runtime visibility caveat

The data map may not know about shadow SaaS or manual file exports. Include **source inventory completeness, scan failures, last successful observations, and unowned/unsupported assets** on the dashboard to avoid a “green map” when scanners are turned off.

## 29. Change monitoring and control drift

Mapping once before launch is insufficient as the system keeps shipping features. The change pipeline must connect to **schema/asset/flow discovery**, review, and evidence invalidation.

### 29.1. Triggers from CI/CD

- New request/response field in **REST/GraphQL/gRPC**.
- New message topic, key/header schema, DLQ policy.
- New exported CSV/PDF, BI dataset, ETL job/CDC connector.
- New sensitive field in DB column or nested JSON path.
- New log/tracing instrumentation, crash SDK, and telemetry fields.
- New third-party SDK/app integration.
- New AI tool/memory/vector index/provider fallback.
- New cloud account, bucket, replica, snapshot.
- Purpose/retention/hold/rights change.
- Removal of API/worker does not mean all backups disappeared.

### 29.2. Sample pipeline

~~~mermaid
flowchart TD
    CHANGE[Code schema IaC vendor or policy change] --> DIFF[Discover graph impact]
    DIFF --> CLASS[Reevaluate categories and purpose]
    CLASS --> MAP[Update nodes edges and copies]
    MAP --> TEST[Run positive and negative boundary tests]
    TEST --> VERIFY{Critical controls current?}
    VERIFY -->|Yes| REVIEW[Owners approve changed scope]
    VERIFY -->|No| BLOCK[Block release or contain path]
    REVIEW --> DEPLOY[Deploy or cutover]
    DEPLOY --> OBSERVE[Runtime and source inventory reconciliation]
    OBSERVE --> DRIFT{New unmapped assets or edges?}
    DRIFT -->|Yes| GAP[Create gap and owner escalation]
    DRIFT -->|No| FRESH[Refresh verified evidence]
    GAP --> CLASS
~~~

### 29.3. Invalidating evidence on drift

If an egress test used serializer v1 while deployed v2 has a new field, the evidence is no longer current. Do not keep Verified from old tests indefinitely; recheck **source schema/PEP build, policy version, and actual recipient**.

### 29.4. Changes outside CI/CD

An admin enabling SDK autocapture in a SaaS console or an analyst creating a manual CSV export may bypass Git. **External config reviews, audit discovery, and human process checks** are needed, not only static code scanning.

## 30. Incident response when the data map detects an unapproved new flow

An unknown edge is not automatically a breach, yet **confirmed raw transfers** to unapproved actors or active credential leaks require rapid triage.

### 30.1. Runbook

1. Confirm **source/category/field class, actor, action, recipient/tenant/region, actual transfer method**.
2. Verify evidence, **distinguish suspected vs confirmed**, without putting full sensitive values into tickets.
3. **Contain**: block endpoint/vendor export, disable autocollection, restrict accounts/credentials.
4. For secrets, evaluate **revoke/rotate/usage abuse** per incident process.
5. **Map copies**: logs, APM, Kafka/DLQ, BI, AI provider, CI, SaaS, backups, and browser caches.
6. Assess **current authority, retention, scoped legal hold, data subject rights** with owners.
7. Fix **source-side projection/authorization/field allowlist**, not just UI masking.
8. Test **happy/error/retry/fallback/restore paths** with synthetic fixtures.
9. Track external requests/attestations and unverified copies; avoid claiming global deletion.
10. Update map/evidence/current risk report and regression detection triggers.

### 30.2. Do not use the data map as an incident dump

The map only needs **safe refs, category, source/sink, impact, evidence refs, and status**. If a case strictly requires retaining raw forensic evidence, store it in a **restricted case store** per scope/authority; never embed credentials or ID scans in wikis/screenshots.

### 30.3. Post-incident reconciliation

If a new endpoint is disabled, the graph may still need to keep the **historical flow** with status RETIRED and link residual copies. Do not immediately delete the node because runtime traffic stopped; doing so destroys retention/deletion tracking.

## 31. Map versioning, audit trail, and reproducibility

A reviewer must be able to reconstruct **why at release time governance believed data flowed only along authorized paths**.

### 31.1. Version dimensions

- Scope snapshot/version.
- Data catalog/classification version.
- Code build, API/event schema version.
- Source data source/asset IDs and lineage aliases.
- Policy purpose/retention/rights version.
- Scanner/instrumentation method/version.
- Vendor account/region/terms version.
- Reviewer approval/evidence timestamp.

### 31.2. Signed/controlled evidence rather than raw samples

One can store **versioned schema snapshots, safe counts, signed deployment refs, test results, approval records, and scanner status**. If hashes are used for matching, avoid unkeyed low-entropy PII hashes stored publicly, as they permit dictionary/reidentification attacks.

### 31.3. Do not let renames break lineage

A topic named v1 renamed to v2 needs **semantic source-to-copy migration** rather than creating two unrelated records. Conversely, a v2 route with a different new recipient must not be merged into v1 just to shrink the denominator.

### 31.4. Map audits also require retention

A map can disclose security architecture and personal data processing, so reviewer access/auditing and recordkeeping retention need policy. Do not store the full map in a public repository if it contains secret-store locations or sensitive recipient details beyond authorization.

## 32. Pre-release data map verification workflow

A production checklist is valuable when it drives **verification actions and decisions**, not merely checkmarks.

### 32.1. Phase A — Inventory and classify

1. Lock service/release/environment/tenant/region scope.
2. Pull authorized **deployed schemas, IaC/CMDB/cloud resource inventory**.
3. List **business entrypoints, actors, source data classes**.
4. Attach owners/classifications/labels to fields/record classes/attachments.
5. Distinguish **source-of-truth, derived stores, transient stores, and backup/DR**.
6. Survey **third-party SaaS, AI, analytics, logging, CI/test**.
7. Record **UNKNOWN/unsupported/inaccessible** with reason and owner.
8. Close snapshot with scope/version/as-of and expected source counts.

### 32.2. Phase B — Connect and justify flows

1. Connect **source → process → transform → sink** into canonical edges.
2. Record **category, purpose, necessity, actor/tenant/action, and recipient** on each edge.
3. Define **approved raw, masked, omitted, tokenized, aggregated** representations.
4. Reconcile **field/recipient allowlists** against deployed code/schemas/SDK settings.
5. Separate **copy paths** for logs, messages/DLQ, cache/search, AI, vendors, and DR.
6. Map **retention anchors, holds, rights/deletion/correction propagation**.
7. Match **declared vs discovered vs observed**; investigate mismatches.
8. Verify linkable/derived sensitive outputs are not arbitrarily marked PUBLIC.

### 32.3. Phase C — Validate current controls

1. Run **positive business tests** for authorized user journeys.
2. Run **negative privacy/security tests** for unneeded fields/unauthorized roles.
3. Inspect exact serialized bytes at **HTTP, Kafka, export, AI tool, logging egress**.
4. Test **error paths, retries, fallbacks, old clients, restores, and replays**.
5. Reconcile owners/current policies against runtime versions.
6. Verify **sensor health, content inspection depth, scan coverage, and freshness**.
7. Triage high-risk critical gaps; contain before release if needed.
8. Record evidence refs (no raw PII) and reviewer sign-offs.

### 32.4. Phase D — Maintain and hand off

1. Publish/lock **release-specific map snapshot** and decision log.
2. Hand off ownership to SRE/Data Steward/Business Owner.
3. Configure **schema/SDK/vendor/AI/config change triggers**.
4. Monitor observed flows and alert on new edges, new categories, unknown copies.
5. Reassess **disposition due/retention/holds, deletion propagation**.
6. Update flow/asset aliases on renames/migrations; preserve historical lineage.
7. Review expired exceptions; revoke temporary credentials/shares.
8. Report open gaps and evidence age; do not let the map live solely in published slides.

### 32.5. Pragmatic readiness standard

Every critical flow needs **owner, data class, purpose, recipient, transform, runtime verification, current security/lifecycle controls, and risk status**. Unobservable paths need **bounded alternative evidence/mitigation**, not default green status.

## 33. Production data map test matrix (120 scenarios)

Tests use **synthetic data, mock vendors/AI, test tenants, and metadata snapshots** under approved authority. Never place real customer info or live credentials into CI to test leakage. Each case can produce an **evidence ref, expected state, relevant edge, owner, and test-version**.

| ID | Scenario | Expected outcome |
| --- | --- | --- |
| T001 | Has Web → API → DB diagram but lacks logs | Insufficient for production data map |
| T002 | Map has only asset inventory, no flow edges | Missing lineage/process mapping |
| T003 | Flow has source but no destination | UNKNOWN and owner review |
| T004 | Flow lacks accountable owner | Coverage gap, critical gate evaluation |
| T005 | Flow has owner but no purpose | Not ready |
| T006 | Purpose exists but field necessity missing | Review minimization |
| T007 | Actor/tenant unauthenticated | Authorization mapping fail |
| T008 | Recipient = “cloud” without exact tenant/region | Recipient UNKNOWN |
| T009 | External SaaS approved for exact account/region | Positive recipient mapping |
| T010 | Copy ref uses real email | Metadata minimization fail |
| T011 | Canonical ID uses opaque scoped ref | Positive graph identity |
| T012 | API route renamed with same semantic edge | Alias/lineage preservation |
| T013 | API v2 sends extra field to vendor | New edge/contract review |
| T014 | New GraphQL resolver missing from map | Schema drift finding |
| T015 | GraphQL alias returns raw identity field | Boundary violation |
| T016 | gRPC unknown protobuf field reaches logs | Schema review |
| T017 | JSONB nested field unclassified | UNKNOWN classification |
| T018 | Client sends PUBLIC schema label | Ignore untrusted label |
| T019 | Mixed-class data labeled entirely INTERNAL | Effective label review |
| T020 | Copy contains KYC scan in object store | Restricted category + lifecycle |
| T021 | PDF has black overlay box but raw text layer | Redaction/test fail |
| T022 | Excel hidden sheet contains contact info | Inspection gap/finding |
| T023 | Image contains EXIF GPS | Metadata category finding |
| T024 | Encrypted ZIP cannot be inspected | UNKNOWN, not clean |
| T025 | Scanner gets 403 on bucket | Inaccessible, not zero risk |
| T026 | Scanner reports 0 findings after losing permission | Sensor health fail |
| T027 | Owner manually excludes unscannable vendor | Governed exclusion required |
| T028 | Backend DTO has only approved status fields | Positive minimal API path |
| T029 | UI masked but JSON contains raw phone | Failed egress verification |
| T030 | CSS hides raw DOM field | Actual browser disclosure remains |
| T031 | App exception logs raw request | Log sink edge failed |
| T032 | Collector redacts after raw app egress | Source boundary still exposed |
| T033 | Safe route/status/latency telemetry | Positive minimal log edge |
| T034 | SQL trace contains bind token | Credential/privacy incident assessment |
| T035 | Metrics label contains customer email | Sensitive telemetry finding |
| T036 | Trace baggage carries bearer token | Sensitive propagation finding |
| T037 | Kafka topic has full CustomerEntity | Overcollection/recipient review |
| T038 | Kafka key contains raw email | Map key data too |
| T039 | Kafka header contains Authorization | Leak/incident handling |
| T040 | Status-only event has safe ref/version | Positive message contract |
| T041 | Retry DLQ stores full old payload | Independent copy node |
| T042 | Broker tombstone emitted but consumer state remains | Residual copy pending |
| T043 | CDC old upsert arrives after delete | No resurrection expected |
| T044 | Target tenant B receives source tenant A | Cross-tenant blocker |
| T045 | Redis key contains raw email | Linkable cache metadata finding |
| T046 | Search snippet shows raw identity field | Search egress violation |
| T047 | Warehouse analytics keeps full profile without purpose | Necessity review |
| T048 | BI dashboard hides PII but CSV is raw | Export edge failure |
| T049 | Dashboard aggregate group size 1 | Inference risk |
| T050 | Hashed email marked anonymous without review | Linkability finding |
| T051 | RAG chunk contains support ticket PII | Derived/source lineage classification |
| T052 | Embedding metadata contains email | Sensitive vector mapping |
| T053 | AI tool returns CustomerEntity for order status | Source projection failure |
| T054 | AI gives clean reply but prompt was raw | Provider input failed |
| T055 | AI provider falls back to unapproved tenant | Block/recipient review |
| T056 | Provider no-training claim = no retention | Unsupported inference |
| T057 | AI tool sends only status/approved next action | Positive scoped tool edge |
| T058 | Model trace contains full prompt | Separate telemetry copy node |
| T059 | SDK session replay captures payment input | Autocapture mapping failure |
| T060 | Mobile app collects precise GPS without purpose | Purpose/minimization review |
| T061 | Browser offline cache holds raw old response | Residual copy node |
| T062 | CI artifact contains real support screenshot | Test data exposure |
| T063 | Synthetic fixtures have proven fake values | Positive test dataset classification |
| T064 | Gitignore omits file but history/LFS retains data | Historical copy remains |
| T065 | Docker container deleted but volume remains | Copy disposition incomplete |
| T066 | Vendor CSV import received HTTP 202 | ACK not verified deletion |
| T067 | New SaaS tenant added solely via admin console | Non-CI discovery required |
| T068 | Vendor onward subprocessor missing from map | Recipient/contract review |
| T069 | New cloud region holds replica | Region/backup node update |
| T070 | Cloud backup object version uninventoried | Copy governance gap |
| T071 | DB current row deleted, DR snapshot retains | Restore lifecycle still applies |
| T072 | DR restore reintroduces deleted subject | Rights gate fail |
| T073 | DR restore checks current deletion/holds/ACL | Positive restore validation |
| T074 | Valid invoice legal hold preserves scoped evidence | Restricted preservation |
| T075 | Hold on one invoice exposes full customer profile | Hold scope fail |
| T076 | Hold released yet old export remains active | Current policy reevaluation |
| T077 | Target loaded_at resets original retention anchor | Lifecycle error |
| T078 | Restore resurrects revoked access token | Security blocker |
| T079 | Delete 204 treated as all copies erased | Invalid global claim |
| T080 | Provider attests only current primary copy | Residual UNKNOWN |
| T081 | Source-to-copy graph lacks retention owner | Copy governance gap |
| T082 | Orphan staging temp table after failed migration | Orphan-copy alert |
| T083 | Multipart uploads uncleaned | Version/copy discovery |
| T084 | Object TTL configured but cleanup job failed | Runtime readback required |
| T085 | Developer has permission to read map containing raw IDs | Metadata privacy failure |
| T086 | Opaque refs+RBAC+map access audit | Positive metadata security |
| T087 | Flow drawn but not deployed | DECLARED, not observed |
| T088 | Flow observed but not declared | New discovered edge |
| T089 | Current flow has no traffic due to quarterly job | Test/declared dormant path |
| T090 | Old owner left team | Owner transfer required |
| T091 | Last-reviewed date recent but evidence old | Stale evidence |
| T092 | Release version differs from mapped source schema | Drift, revalidation |
| T093 | Last month's data map misses new SDK | Not current |
| T094 | Scanner metadata-only yet labeled full content | Incorrect inspection depth |
| T095 | Synthetic egress test verifies actual JSON bytes | Positive scope evidence |
| T096 | Only happy path tested; error leaks PII | Not verified effective |
| T097 | New request field parser silently drops, logger captures | Source ingress still risky |
| T098 | Invalid status code returns raw customer data | Error-path blocker |
| T099 | Data map E=250, V=185 | Verified edge coverage 74% |
| T100 | E=250, P=25, F=20, U=20 | Partition sums to 250 |
| T101 | C=160, D=120 governed copies | Copy governance coverage 75% |
| T102 | E=0 due to connector failure | N/A + source health alert |
| T103 | E=0 approved scope truly has no flows | N/A, no 100% claim |
| T104 | Duplicate edge from two discovery tools | Canonical dedup |
| T105 | Source rename creates duplicate flow | Alias migration |
| T106 | Edge declared multiple purposes, one unapproved | Purpose-specific review |
| T107 | Same source, different actor/recipient | Distinct policy paths |
| T108 | Critical high-risk flow UNKNOWN amid high total coverage | Critical gate/blocker |
| T109 | Known confirmed raw export marked UNKNOWN | Evidence integrity fail |
| T110 | Risk exception lacks owner/expiry | Reject exception |
| T111 | Approved bounded low-risk gap with restrictions | Reviewer may treat conditionally |
| T112 | No Data Owner/Privacy sign-off for critical categories | Governance gap |
| T113 | Security scanner scans employee private folder without authority | Unauthorized scan |
| T114 | Audit row stores full PII sample | Evidence minimization fail |
| T115 | Data map uses old policy after consent withdrawal | Current rights review |
| T116 | Deletion ledger propagated to search and vector | Positive lifecycle edge |
| T117 | Copy count dropped because scanner lost access | No risk-reduction claim |
| T118 | Newly onboarded cloud account drops coverage | Annotate cohort/scope change |
| T119 | Incident disables API, historic vendor copy remains | Retain historical edge/residual |
| T120 | CI gate, owner sign-off, risk register, live checks pass | Scoped production readiness |

### 33.1. Test suites need synthetic data with ground truth

Fixtures include **two tenants, fake contact/ID secrets, order-status events, Kafka headers/DLQ, log errors, synthetic PDFs with hidden layers, S3-style object versions, AI tool mocks, vector metadata, revoked users, and legal holds**. Never put live production credentials, customer documents, or real support screenshots into CI.

### 33.2. Tests must produce an evidence map

Each case should link to **flow_safe_ref, expected field/copy class, actor/access profile, test version, policy version, applied method, observed result, owner, and time**. A PASSED test without specific source/sink/version is hard to use for production sign-off.

### 33.3. Verification layers

- **Graph structure:** known assets have owners, critical edges have endpoints.
- **Purpose/access:** authority and field necessity per recipient.
- **Data quality/classification:** category/label/derived classification.
- **Security/egress:** raw sensitive values do not reach disallowed sinks.
- **Lifecycle:** rights/retention/holds/copies/disposition.
- **Observability:** scanner health, sampling, unknowns, stale evidence.
- **Governance:** exceptions, approvals, change-trigger updates.
- **Business:** legitimate authorized workflows function properly.

### 33.4. Do not infer “100% safe”

120 test cases provide reference coverage for common failure patterns; real production has **custom vendors, unsupported files, dormant paths, new releases, and human exports**. Report **scope, method, population, test limitations, and residual unknowns**.

## 34. Case study: data map for an order system before Go-Live

### 34.1. Context

A commerce platform is preparing a new release using **Spring Boot Order API, PostgreSQL, Redis, Kafka, object storage, search, APM/SIEM, billing, carrier SaaS, and AI support**. The architecture team's diagram has 5 boxes: frontend, API, DB, Kafka, cloud. Seeing a diagram, the release manager wants to check off “Data map established”.

The data steward inspects and discovers:
- The form collects **contact phone and delivery address**, matching the delivery task.
- REST DTO responses return **raw phone** to support clients that only need a masked suffix.
- Kafka ShipmentStatusChanged emits **CustomerEntity** instead of a status-only event.
- The error handler writes **full request bodies** to the observability vendor.
- The AI tool receives the **raw customer profile** despite only answering order status.
- BI CSV exports include address/phone, and the reporting vendor lacks a field contract.
- CI uses a production screenshot from a support ticket.
- Backups retain undocumented noncurrent object versions.
- The delete/restrict ledger has not been tested against Kafka replay and restore.
- Invoice data has a valid hold requiring restricted preservation rather than indiscriminate deletion.

### 34.2. Graph discovered after inventorying

~~~mermaid
flowchart LR
    WEB[Customer form] --> API[Order API]
    API --> DB[(Order and customer DB)]
    API --> LOG[(APM and SIEM)]
    DB --> KAFKA[(Status topic and DLQ)]
    DB --> UI[Support DTO]
    DB --> EXPORT[BI CSV export]
    DB --> AI[AI tool adapter]
    DB --> BACKUP[(DR snapshot and versions)]
    KAFKA --> CONSUMER[Shipment consumer]
    EXPORT --> VENDOR[Reporting vendor]
    AI --> PROVIDER[AI provider]
    UI --> STAFF[Assigned support agents]
    BACKUP --> RESTORE[Restore workflow]
    RESTORE --> RIGHTS[Current rights deletion hold ledger]
    LOG --> MAP[Data map and evidence]
    VENDOR --> MAP
    PROVIDER --> MAP
    CONSUMER --> MAP
    STAFF --> MAP
    RIGHTS --> MAP
    MAP --> REVIEW[Go no-go and remediation owners]
~~~

### 34.3. Sample edge review

| Edge | Data category | Purpose/recipient | Outcome |
| --- | --- | --- | --- |
| Web → Order API | Delivery contact/address | Active order | Approved minimum |
| Order API → APM | Raw request body | Diagnostic vendor | Confirmed failure |
| DB → Kafka | Full CustomerEntity | Status consumers | Overcollection |
| DB → Support UI | Full phone | Assigned support | Masking boundary failure |
| DB → AI tool | Full profile | Order status model | Unapproved field transfer |
| BI → report vendor | Raw contact CSV | Reporting | Pending purpose/export review |
| DB → DR | Restricted snapshot | Recovery | Known but versions/lifecycle incomplete |
| Invoice → restricted store | Hold-related evidence | Dispute case | Authorized preservation |
| CI artifact → runner | Real screenshot | Testing | Misplaced sensitive copy |

### 34.4. Reading KPIs accurately

Initial scope has 250 eligible flow edges: **185 current-verified, 25 pending, 20 confirmed failed, and 20 UNKNOWN**. Edge coverage of **74%** is informative, yet raw **APM, AI, carrier/export** failures can make the production release **NO_GO** even when many low-risk flows pass.

Out of 160 copies, 120 have current owner/retention/disposition: **75% copy governance coverage**. Uninspected vendor copies and noncurrent backups are not turned into “non-existent”.

### 34.5. Gate-driven remediation

1. Replace the **Support API DTO** with a masked view prior to client serialization.
2. Kafka producer uses **orderSafeRef/status/sourceVersion**, dropping full entity.
3. Structured logs at source; no full request/SQL bind/secret.
4. AI tool provides only status/minimum scoped facts to the approved model tenant.
5. Review BI exports and recipient field/retention contracts.
6. Replace the CI screenshot with a synthetic fixture; handle historical artifacts.
7. Inventory backup chains/object versions/regions; test current-rights restore.
8. Hold preserves invoice evidence properly scoped with restricted access.
9. Rerun **negative egress tests** on the current deployed build.
10. Mark **VERIFIED, PENDING, FAILED, UNKNOWN** per edge/copy.
11. Review with Data Owner/Security/Privacy, update map/policy, and decide release on critical gaps.

### 34.6. Post-remediation report

“Expanded the data map from a five-box topology to a source–sink/copy graph and identified APM, Kafka, AI, vendor export, CI, and backup flows. API/event/log egress paths were fixed and tested at the proper boundaries on the release candidate; some external copies require attestation and lifecycle follow-up. For critical transfer paths, remaining open failed/unknown cases are listed individually in the decision log. No claim is made that all enterprise-wide data has been discovered or erased.”

### 34.7. Lessons from the case study

A data map does not have to contain many pretty shapes; it must let you **trace from data to tasks, recipients, copies, and controls**, while **exposing what is unknown**. “Having a diagram” does not equal “having sufficient evidence for GO”.

## 35. Hands-on exercise: proving “data map established”

### 35.1. Context

A learning platform is preparing a new Spring Boot release into production. The system comprises **identity/student profiles, enrollments and progress, billing/invoices, support chats/screenshots, Kafka/DLQ, CDC, analytics/BI, AI tutor/RAG, CI/test, SaaS processors, PostgreSQL, Redis, search, object storage, and DR backups**.

The new architecture document states “Web → Backend → Database → Kafka → Cloud”. The team inventoried **250 eligible unique flow edges**: **185 verified current, 25 pending, 20 confirmed failed, 20 UNKNOWN**. The copy registry holds **160 copies**, of which **120 are governed** with owner, retention/hold, and current handling evidence.

During review, the following findings surface:

- HTTP error logger sends raw student email to an external APM.
- AI Tutor tool receives **StudentEntity** even though it only needs course progress.
- Kafka event carries the full profile in body/headers.
- A CI artifact contains a support screenshot with a real ID.
- An invoice dispute is under a **valid scoped legal hold**.
- A deletion/restriction event arrives during search/vector reindexing.
- CRM SaaS returns an ACK for a disposition request without verifying backup copies.
- A new analytics SDK enables device ID autocapture.
- An encrypted ZIP archive lacks inspection permissions.
- Rollback from an old backup risks restoring an erased user.

### 35.2. Learner tasks

1. Identify **at least 8 shortcomings** of using a five-box architecture as a data map.
2. Define the scope snapshot for **release, environment, region/tenant, time window**.
3. List source/processing/storage/derived/transit/telemetry/external/backup/test nodes.
4. Create **20 flow edges** with clear direction and edge types.
5. Identify sources of truth for student, enrollment, invoice, and deletion rights.
6. Separate **asset identity** from copy instance/snapshot identity.
7. Assign canonical safe refs for nodes/edges/copies without raw student emails.
8. Attach categories/labels for contact, ID evidence, secrets, free text, embeddings.
9. Determine effective sensitivity for a mixed-class object bucket.
10. Record purpose/necessity/actor/action/recipient for each critical data flow.
11. Propose **field allowlists** for the enrollment event and AI Tutor tool.
12. State where masking/omission is required, and where raw processing may require scoped authority.
13. Map Kafka keys/headers/DLQs, retries, and CDC tombstones.
14. Map logs/APM/traces and verify source-side sanitization.
15. Map BI CSV/PDF exports and recipient-specific fields.
16. Map mobile SDK/autocapture and vendor tenants/regions.
17. Map source→AI tool→provider, prompt traces, RAG chunks, and vector stores.
18. Map CI artifacts and prove test data is synthetic.
19. Build a copy registry covering backup chains and noncurrent object versions.
20. Attach original retention anchors/holds/rights policies to records/copies.
21. Distinguish **DECLARED, DISCOVERED, OBSERVED, RECONCILED_CURRENT, UNKNOWN**.
22. Handle the encrypted ZIP lacking permissions: do not auto-mark clean.
23. Calculate verified edge coverage **V/E**.
24. Calculate copy governance coverage **D/C**.
25. Calculate pending+unknown and failed shares.
26. Write a negative test for raw email in APM/error paths.
27. Write a negative test for raw StudentEntity in AI serialized requests.
28. Write positive tests for authorized enrollment/AI tutor behavior post-minimization.
29. Design a restore test preventing resurrection of an erased student.
30. Write a GO/NO-GO note citing evidence refs, gaps, owners, and approved mitigations.

### 35.3. Simulated deliverables

Submissions should include an **asset registry, flow-edge registry, copy registry, evidence manifest**, a data-flow diagram, findings table, and decision note. These artifacts use **safe metadata/synthetic examples**, without putting real customer PII or live credentials into records.

### 35.4. Rubric

| Axis | Passing standard |
| --- | --- |
| Scope | Exact service/release, tenant/region, exclusions, as-of |
| Completeness | Covers input, internal use, AI, logs, SaaS, backups, CI |
| Provenance | Stable IDs, source/derived lineage, schema versions |
| Purpose | Field necessity, actor/action, approved recipients |
| Classification | Effective categories/labels, UNKNOWN visible |
| Lifecycle | Holds, retention, deletion, restore/rollback |
| Security | Source sanitization, authz, copy restrictions |
| Evidence | Current method/depth, actual boundary tests |
| KPIs | Correct denominator, no double counting/zero-as-100 |
| Decision | Critical GO/NO-GO and owner responsibilities |

## 36. Guided answers

### 36.1. Minimum satisfactory map

An adequate map includes **student profile service → enrollment → Kafka → consumers → analytics**, **enrollment → AI tool scoped projection → provider**, **API error handler → APM vendor**, **primary DB → snapshots/object versions → DR restore**, **support → screenshots → CI artifact**, **billing → restricted legal evidence**, **search/vector → rights/deletion ledger**, and flows to SaaS/CSVs/notifications.

The diagram does not have to be artistic, but the graph must be **queryable** to trace from a sensitive category to source, destination, processor, copy, owner, purpose, and lifecycle.

### 36.2. Purpose, category, and minimization

Enrollment needs **student safe ref/course ref/entitlement state**, not full birthdate, ID scans, or support transcripts by default. AI Tutor needs **authorized course progress**, not full StudentEntity. Support may view masked contact; raw reveal requires a **task-scoped grant**. Billing invoices under hold preserve specific evidence in a **restricted store**; do not allow marketing or AI usage just because the record still exists.

### 36.3. Explaining copies and rights

For Kafka: map **topics, producers, consumer groups, keys/headers/bodies, DLQs/retries, and retained state**. For AI: map **prompt/tool inputs, provider tenant, region, traces, vector chunks/memory, and retention**. For DR: map **snapshot chains, keys/regions/permissions, restore targets, and the current deletion ledger**.

An encrypted ZIP lacking an inspector is **UNKNOWN_CONTENT** needing an owner and restricted review. A CRM ACK confirms only a workflow step; it may remain **PENDING_EXTERNAL/UNKNOWN_RESIDUAL**.

### 36.4. Metric results

Out of 250 eligible edges, 185 verified: **185/250 = 74%**. Pending + UNKNOWN is **(25+20)/250 = 18%**. Confirmed failures is **20/250 = 8%**. Copy governance = **120/160 = 75%**. Units are **known edges/copies**, not percentage of personal data deleted or organization-wide compliance.

### 36.5. Tests and release decision

For APM: send a **synthetic email marker** through success/error flows, inspect **actual application→APM serialized events**, not just the post-ingest dashboard. For AI: mock the provider/approved test account, assert input contains only **course status/progress fields** with no raw entity in requests/traces/fallbacks. Positive tests ensure enrollment and tutor still serve authorized users.

Raw PII to external APM, unauthorized AI oversharing, and real CI screenshots require **containment, scope review, fix-at-source, and current-build testing**. Release **must not auto-GO** due to the 74% aggregate; critical severity/owners decide NO_GO or risk treatment per authority. Sign-off lists **remaining FAILED/PENDING/UNKNOWN, copy residuals, and next review**.

### 36.6. Takeaways

**A data map is the basis for asking the right questions and acting**, not self-sufficient evidence. A flow with complete metadata yet untested sinks is not **reconciled-current**; a deletion request with a policy but missing restore paths does not prevent resurrection.

## 37. Misconceptions and anti-patterns in production data maps

| Misconception | Why it is wrong | What to do |
| --- | --- | --- |
| “Having an API→DB diagram means done.” | Misses data categories, sinks, copies | Source-to-recipient graph |
| “Only inventory tables.” | Misses logs, AI, SaaS | Interconnected nodes and edges |
| “CMDB is a data map.” | Lacks contents/purpose | Link catalog/lineage |
| “One arrow suffices.” | Misses fields, actors, recipients | Typed edge contract |
| “Source label applies to all copies.” | Purpose/access/region differ | Effective label per context |
| “A generic GDPR/privacy policy suffices.” | Does not prove field necessity | Purpose-specific approval |
| “A role with SELECT may export.” | Permission differs from authority | Recipient review |
| “Full Kafka entity is safe due to TLS.” | Excess fields/consumers | Minimal producer schema |
| “If UI hides it, API hides it too.” | Raw JSON/DOM may remain | Boundary test |
| “APM is just operations.” | Collector holds a PII copy | Map telemetry |
| “Collector redaction means source is clean.” | Raw already left source | Source-side sanitization |
| “Metric tags cannot be sensitive.” | Email/ID can be linkable | Label allowlist |
| “AI reply lacking PII is enough.” | Prompt/tool already sent raw | Pre-provider projection |
| “Embeddings are automatically anonymous.” | Source-derived/linkable | Lineage/classification |
| “No-training means no-storage.” | Provider logs/caches differ from training | Exact features/terms |
| “One SaaS region represents everything.” | Backups/support/subprocessors differ | Exact recipient map |
| “Encrypted backup means data isn't sensitive.” | Key-holders read raw | Raw classification and IAM |
| “Deleting current object deletes all versions.” | Noncurrent/replicas remain | Version-aware copy registry |
| “Black-box PDF overlay is real redaction.” | Text layer/metadata remain | Extract/byte verification |
| “CI/test needs no map.” | Artifacts may use real data | Test copy inventory |
| “Filename synthetic.csv means fake data.” | Could be a production dump | Provenance validation |
| “No findings means clean.” | Sensor might be broken | Health and UNKNOWN |
| “Unscannable encrypted ZIP means clean.” | No evidence | Restricted review |
| “Map edited today means current.” | Evidence from old build | Version/freshness checks |
| “No traffic means flow is gone.” | Dormant jobs, fallbacks | Declared+test |
| “Unknown owner can be excluded.” | Hides gaps | Governed review |
| “Counting endpoints is counting edges.” | One endpoint has multiple sinks | Canonical edge unit |
| “100% declared means verified.” | Deployment/testing differ | Evidence tiers |
| “Zero denominator is 100%.” | Empty could be sensor failure | N/A + source health |
| “High coverage means GO.” | One raw KYC export is severe enough | Critical gate |
| “Risk acceptance overrides all laws.” | Mandatory duties differ | Authority-based decision |
| “Vendor ACK means global deletion.” | Backups unverified | Scoped evidence |
| “Delete 204 erases all copies.” | History/AI/backups remain | Copy graph and readback |
| “Rollback from old snapshot is safe.” | Rights/labels/tokens stale | Recheck current ledger |
| “Hold means usable for AI.” | Preservation differs from reuse | Restricted hold purpose |
| “Annual updates suffice.” | Deploys/SDKs/providers change | Change triggers |
| “Delete retired edge from map.” | Historical residuals remain | Retired lineage status |
| “Map should hold full raw records for audit.” | Turns map into PII lake | Safe metadata refs |
| “One tool will discover all shadow exports.” | Scan scopes/methods limited | Multi-source reconciliation |
| “Copy count dropped means risk dropped.” | Could be lost connector | Sensor health and cohorts |
| “Test pass means all environments safe.” | Scopes/builds differ | Scoped claims |
| “Owner is a generic team name.” | Lacks accountability | Assigned role/case owner |
| “Held data needs no retention map.” | Holds need review/release | Scoped governance |
| “One map version works forever.” | Fields/recipients/purposes change | Versioned snapshots |
| “No raw email means derived data is PUBLIC.” | Reidentification possible | Contextual review |
| “Having a data map eliminates authz tests.” | Map states intent, does not enforce | Runtime security proof |
| “Once released, map is immutable.” | New flows and copies emerge | Handover/monitoring |

### 37.1. Self-check question

Pick the **personal_contact** category and try tracing **source → collection/processing → every critical recipient/copy → policy/owner → retention/deletion/restore**. If the graph stops at “cloud”, an unidentified vendor, or an unowned UNKNOWN, the checklist still has gaps. If an actual unapproved raw transfer is found, that is a **known failure**—never relabel it UNKNOWN to lower severity.

### 37.2. Do not optimize for box count

A map with thousands of assets lacking **business purpose, actual flow tests, ownership, and copy lifecycle** can be worse than a smaller map with clear scope, fresh evidence, and updates upon change.

## 38. Handover and operating the data map post-release

A data map without a **change owner and refresh process** quickly becomes a historical diagram. Handover must support daily operations: onboarding integrations, reviews, security incidents, data subject requests, retention/deletion, and DR drills.

### 38.1. Handover artifact and info kit

| Artifact | Minimum content | Recipient |
| --- | --- | --- |
| Scope snapshot | Service/release, environment/tenant, regions, exclusions | Release manager/Data Steward |
| Asset registry | Source/derived/transient/backup owners and categories | Data Steward/Platform |
| Flow registry | Source→sink, field scope, actor, purpose, recipients | Engineering/Data Owner |
| Copy registry | Replicas, logs, vendor imports, DLQs, CI, backup versions | Store/processor owners |
| Evidence manifest | Scan/test/deployment version, method, checked at | Security/QA |
| Purpose/authority map | Processing necessity, recipients, constraints | Data Owner/Privacy |
| Lifecycle map | Retention anchors, holds, deletion/restore propagation | Records/DBA |
| Open gaps | FAILED/PENDING/UNKNOWN, severity, owner, next checks | Security/Release owner |
| Exceptions | Scope, mitigation, approver, expiry/review | Governance/risk owner |
| Monitoring | Schema drift, new recipients, scanner health alerts | SRE/Platform |
| Incident runbook | Raw egress/credential/new flow containment | Security/IR |
| Change review protocol | Triggers, approval, versioning, evidence renewal | Service owners |

### 38.2. Events requiring map updates

- **Code/schema:** adding fields, routes, exporters, events, error payloads, or query projections.
- **Infrastructure:** adding DB replicas, buckets, regions, backups, managed services.
- **Data processing:** new ETL, scheduled exports, BI views, feature stores, vector indexes.
- **Client/SDK:** mobile permissions, session replay, browser storage, autocapture.
- **AI/model:** new tools, RAG corpora, provider fallbacks, prompt logging, agent memory.
- **Vendors:** new tenants/accounts, processors/subprocessors, support access, terms/retention.
- **Governance:** purpose, label/category, owner, legal hold, subject rights, or retention changes.
- **Incident:** scanner finds raw PII/secrets, unapproved transfers, remediation/decommissioning.

### 38.3. Preserving lineage upon retirement

A disabled API route can still leave behind **export files, logs, queues, cached copies, archived prompts, and backups**. Instead of deleting the flow record, transition to **RETIRED_WITH_RESIDUAL_COPIES** (if appropriate) and preserve approved historical lineage for disposition/incidents.

### 38.4. A map does not replace runtime security controls

When a service encounters a policy evaluation failure, **source/API/egress enforcement** must fail safely as required. The data map provides metadata to **design and verify controls**, and cannot itself block raw transfers if enforcement is unimplemented.

### 38.5. Governance for map metadata itself

A data map can expose **security architecture, system names, recipients, and sensitive business processes**. Apply **least privilege, owner/auditing, retention/backup strategies**, and never store raw production records in evidence. When restricted case evidence is needed, reference a **safe evidence ref**.

## 39. Production checklist — Data map established

The checklist below is a **verification question set**. Check boxes only with **current scope/evidence**, never out of faith or a filename.

### 39.1. Confirming scope

- [ ] Exact service, release/build, environment, tenant, deployment region, and as-of snapshot identified.
- [ ] Approved business purposes and data/record class scope exist.
- [ ] Out-of-scope items have owner, reason, and review deadline; shadow paths not hidden.
- [ ] Canonical IDs exist for assets, edges, copies; raw personal IDs not used.
- [ ] Asset/node registry, directed flow registry, copy registry, and evidence ledger exist.
- [ ] Source-of-truth, derived storage, telemetry, transit, backups, external recipients separated.
- [ ] Multi-tenant/region/account boundaries have locators and authorization.
- [ ] Source discovery methods and observation limits disclosed.
- [ ] Graph has direction and edge types, not just server topology.
- [ ] Data map metadata store has owner, RBAC, and retention.

### 39.2. Classification, purpose, and access

- [ ] Personal/contact/identity/payment/secrets/free-text/derived data classified.
- [ ] Mixed data has appropriate effective label/protection.
- [ ] Unknown/unsupported data recorded as UNKNOWN, not defaulted to PUBLIC.
- [ ] Every critical edge has a Data Owner and exact purpose/necessity.
- [ ] Processing authority, actor/role/tenant/action reviewed per applicable policy.
- [ ] Field allowlists approved for each destination/recipient.
- [ ] Source-side projection verified, not full entity by default.
- [ ] Mask/redact/token/omit and enforcement boundaries mapped.
- [ ] Approved raw reveal/break-glass has case scope and expiry/audit.
- [ ] Classification, policy, and deployed schema versions tracked.
- [ ] Derived/hashed/embedding data assessed for linkability/inference risk.
- [ ] New-purpose reuse not auto-approved merely because data already exists.

### 39.3. Every place copies are generated or held

- [ ] Browser, mobile SDK, input autocapture, session replay, offline caches checked.
- [ ] REST/GraphQL/gRPC/SSE/WebSocket/error bodies and debug endpoints reviewed.
- [ ] HTTP logs/APM/SQL diagnostics/tracing/crash/metrics labels included as sinks in graph.
- [ ] Kafka message bodies, keys, headers, DLQs, retries, CDC, and consumers mapped.
- [ ] Search, Redis caches, data lakes, warehouses, BI views, scheduled CSV/PDFs mapped.
- [ ] AI/RAG tool results, prompts, embeddings, provider settings, traces, and memory have source lineage.
- [ ] External CRM, carrier, payment, email, observability/AI vendors have exact tenant/account/region.
- [ ] Subprocessors/onward copies checked per contracts and evidence capability.
- [ ] Dev/test/staging/CI/developer copies have provenance, restrictions, and disposal.
- [ ] Object stores cover current/noncurrent versions, metadata/tags, snapshots/replicas.
- [ ] Database backups/DR map chains/locations/encryption/keys/restore rights.
- [ ] External/processor file imports, rejected rows, and support attachments have copy owners.
- [ ] No logging of full raw bodies/secrets outside approved restricted case workflows.
- [ ] Current mapped graph matches deployed source/sink contracts in scope.

### 39.4. Retention, legal holds, and subject rights

- [ ] Record/copy classes have retention rules and original trusted business anchors.
- [ ] Retention not reset by imports/migrations or new target timestamps.
- [ ] Legal holds have scoped authority, restricted preservation, review/release.
- [ ] Correction/restriction/erasure rights ledger propagates along critical paths.
- [ ] Deletion propagation has source→copy lineage, including search/vector/queues where applicable.
- [ ] Replay/CDC/rollback/restore prevents resurrecting deleted or revoked data.
- [ ] Backup versions and external copies have valid policies/owners.
- [ ] Store-specific disposition states separate ACK, requested, attested, verified, unknown.
- [ ] Never call a single DELETE API response global deletion proof.
- [ ] Never purge archived/evidence records with unresolved obligations/holds.
- [ ] Retired historical flows still trace residual copies.

### 39.5. Evidence, metrics, and release decision

- [ ] Separate **DECLARED, DISCOVERED, OBSERVED, RECONCILED_CURRENT** in registry.
- [ ] FAILED/PENDING/UNKNOWN states not counted as verified.
- [ ] Source/schema/PEP build versions, last success, and evidence method/depth recorded.
- [ ] Map reviewed after latest relevant deploy/schema/SDK/vendor change.
- [ ] **V/E edge coverage** and **D/C copy governance** measured with clear denominators.
- [ ] Zero denominator displays N/A and checks real sensor/scope health.
- [ ] Critical category/sink coverage reported separately, not averaged away.
- [ ] Scanner health, unsupported formats, unknown owners disclosed.
- [ ] At least positive business and negative privacy assertions exist for critical paths.
- [ ] Actual serialized outputs tested at API, logs, Kafka, AI tools, CSV/PDF where relevant.
- [ ] High-risk error/retry/fallback/dormant/restore paths tested.
- [ ] Unapproved external raw transfers/secret leaks/cross-tenant access contained.
- [ ] Risk acceptance (if any) records owner, scope, mitigation, expiry; never overrides duties.
- [ ] Data Owner/Security/Privacy/Records sign-offs per policy and category.
- [ ] GO/NO-GO note ties to release, current evidence refs, and open issues.
- [ ] Handover owners, monitoring alerts, and change-trigger processes active.

### 39.6. Example GO/NO-GO sign-off in YAML

~~~yaml
production_data_map_signoff:
  service_ref: learning-platform
  release_ref: rc-opaque-v7
  scope_snapshot_ref: map-snapshot-opaque-21
  as_of_utc: "2026-11-30T00:00:00Z"
  eligible_edges: 250
  verified_current_edges: 185
  pending_edges: 25
  confirmed_failed_edges: 20
  unknown_edges: 20
  verified_edge_coverage_pct: 74.0
  inventoried_copies: 160
  governed_copies: 120
  copy_governance_coverage_pct: 75.0
  critical_unapproved_transfer: NOT_CLEARED
  release_decision: NO_GO
  incident_or_remediation_ref: finding-safe-ref-11
  open_risk_register_ref: risk-safe-ref-42
  evidence_manifest_ref: evidence-safe-ref-54
  current_data_owner_signoff: PENDING
  current_security_privacy_signoff: PENDING
  note: "Synthetic illustration. Coverage is not proof of global data safety."
~~~

This is an **illustrative dataset and decision**. With unresolved critical raw disclosures, a **NO_GO** decision is clearly justified. Another system might reach GO with approved bounded noncritical gaps, strictly per **actual obligations and risk policy**, without applying a 74% threshold as a universal standard.

## 40. Summary: the data map must live with the production system

The criterion **“Data map established”** does not mean the project team drew a pretty diagram. It demands the ability to **trace from sensitive data categories to where they are collected, processed, transformed, stored, shared, backed up, and deleted**, with clear owners and purposes. The data map must connect **sources, flows, recipients, derived/copy instances, categories/labels, actors/access, retention/holds/rights, and current evidence**.

A **production-ready map** has **scope/version, a canonical graph, critical-flow verification, known limitations, and change detection mechanisms**. The data map must also cover commonly forgotten places like **logs/APM, Kafka DLQs, analytics, AI prompt/tool context, SaaS exports, CI test artifacts, object versions, and DR restores**. Never equate **policy declarations with runtime enforcement**, vendor ACKs with physical deletion, or scanners seeing no data with no data existing.

At release, read **verified edge coverage and copy governance** alongside **FAILED/PENDING/UNKNOWN critical gaps**; these metrics describe **map completeness and reliability within known scope**, not automatic claims of compliance or full erasure. Post-release, every schema, code, SDK, region, provider, purpose, or retention change must be reflected in the map and its evidence.

**Takeaway:** **Never check off “Data map established” just because a diagram exists.** **Trace node–edge–copy to every purpose, recipient, and owner, reconcile deployed/runtime evidence, verify sensitive data paths and lifecycle rights, keep UNKNOWN transparent**, and conclude the production gate is met only within the **verified scope with accountable owners maintaining updates as the system evolves**.
