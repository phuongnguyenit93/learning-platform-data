# Unlabeled data: monitoring and handling data without labels

## Learning objectives

After this lesson, learners can:

1. Explain **unlabeled data** and distinguish unlabeled data from UNKNOWN, UNCLASSIFIED, lost labels, approved label exemptions, and data classified as PUBLIC.
2. Build a continuous monitoring workflow to detect **data assets, database columns, object files, API fields, message payloads, logs, backups, exports, and derived datasets** missing classification/purpose/owner metadata.
3. Define the **in-scope set of assets requiring labels** as the coverage denominator, avoiding 100% reports when uninventoried sources are missed.
4. Apply checks at **ingestion, schema registries, CI/CD, runtime, catalog reconciliation, and scheduled scans** to catch new fields, new assets, stale labels, and labels dropped across pipelines.
5. Design a combination of **metadata-based checks, schema/lineage analysis, bounded content detection, protected sampling, and human review**; understand false positives/false negatives.
6. Triage by **risk, exposure, ownership, data category, destination, and business criticality**, selecting deny, quarantine, restricted handling, or time-bound exceptions per policy.
7. Establish a **triage → assign owner → classify → approve → propagate → validate → close** workflow with minimum audit evidence and risk-based SLAs.
8. Design **data minimization, masking, retention, deletion, and access restriction** controls for UNKNOWN data to prevent spread before labels are confirmed.
9. Use SQL, YAML, Spring Boot-style pseudocode, Mermaid, and Gherkin to describe a testable unlabeled-data monitoring system.
10. Evaluate alerts/metrics by denominator, detection lag, recurrence rate, and remediation effectiveness; clearly report what remains unobservable.

> **Core principle:** **A missing label does not mean public or harmless data.** Monitoring must identify data lacking a trustworthy classification decision, prevent it from being treated as PUBLIC merely because metadata is empty, and drive owners to label it accurately for its intended use and data lifecycle.

This lesson belongs to the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module focuses on designing data classification and minimization policies from inventory and sensitivity labeling through defining purpose and sharing scope, combined with masking, collection limitation, retention, deletion, and protecting logs, copies, and test data throughout the lifecycle.

**Scope note:** Labels, SLAs, prioritization criteria, SQL/YAML/Java snippets, and workflows below are training examples. Do not assume a sample risk threshold, label, or timeframe is a universal legal standard. Content scanning, auto-labeling, and metadata reading capabilities vary by system, provider, access permissions, and organizational policy.

## 1. What is unlabeled data?

**Unlabeled data** is data or a data asset that policy requires to have a **classification label** but currently lacks a valid label, holds an unconfirmed label, or cannot prove the label still applies to actual data.

Examples:
- Table **orders_v2** has a new **customer_tax_id** column missing classification in the catalog.
- Object storage contains a CSV file produced by an export job without a sensitivity label.
- Message **ORDER_UPDATED** is extended with arbitrary JSON metadata outside any registered fieldset.
- Logs contain raw request bodies with no classification/retention owner.
- A test dataset is tagged TEST yet was cloned unsanitized from production.
- A search index, embedding, or warehouse table derived from a restricted source has lost provenance.

### 1.1. A missing label differs from a non-sensitive label

An email field missing a label is not PUBLIC; it is **without an approved determination**. Conversely, an aggregate dataset may be labeled PUBLIC after valid disclosure/field/recipient review, yet still require evidence of that decision.

### 1.2. Labels are not just UI colors

Labels can govern access, masking, DLP, export restrictions, retention, monitoring, consent/purpose, backup handling, and incident severity. A wrong or blank label can cause the entire control chain to pick an overly permissive mode.

### 1.3. "Unlabeled" spans several causes

An asset may lack a label because nobody discovered it, the service catalog fell out of sync, a pipeline dropped metadata, or policy has not defined a new data type. Triage differs, even though the "never default to PUBLIC" principle stays the same.

### 1.4. The goal is not arbitrary labeling to hit KPIs

If a team applies INTERNAL to every new column just to clear alerts, coverage rises while protection may worsen. Require **accurate classification by content/purpose/risk confirmed by an authorized person**.

## 2. Distinguishing unlabeled, unknown, unclassified, and mislabeled

| Status | Meaning | Default action |
|---|---|---|
| UNLABELED | Label metadata missing on an asset requiring a label | Create finding, check scope |
| UNKNOWN | Insufficient evidence to determine data class | Restrict/review per risk |
| UNCLASSIFIED | Classification process incomplete | Assign owner and deadline |
| PENDING_REVIEW | Detector/candidate exists but unapproved | Do not treat candidate as authoritative |
| LABEL_STALE | Label exists, yet schema/purpose changed | Re-evaluate and check data lineage |
| LABEL_LOST | Source has a label; derived copy did not preserve it | Fix propagation, backfill metadata |
| MISLABELED | Label conflicts with evidence/policy | Correct + impact assessment |
| EXEMPT_APPROVED | Temporary/special exemption within approved scope | Track exception and review date |
| PUBLIC_APPROVED | Confirmed eligible for public access in scope | Allow per policy, not unbounded |
| RESTRICTED_CONFIRMED | Confirmed sensitive class | Apply corresponding controls |

### 2.1. A nullable label column lacks sufficient semantics

In a database, `label=NULL` might mean "unclassified," "sync pipeline failed," "not applicable," or "legacy catalog record." Model **status + reason + source + policy version** to avoid wrong inferences.

### 2.2. EXEMPT is not automatically PUBLIC

A health-check metric carrying no data subjects may be exempted from certain field-level requirements by policy, yet still have an owner, scope, and ban on adding out-of-purpose PII. Exemptions are bounded and conditional, not a bypass around classification.

### 2.3. Detector candidate labels differ from approved labels

A regex seeing an email can suggest RESTRICTED_PERSONAL, yet detection has false positives/negatives; require authoritative rule/high-confidence auto-labeling or policy review. Never replace official labels with unverified classifier results.

### 2.4. Suspected mislabeled data

If a column labeled PUBLIC has samples/schemas showing secrets, the issue can be worse than UNLABELED: investigate past data exported or accessed under the PUBLIC label, not just updating the current tag.

## 3. Why does unlabeled data matter in data protection?

### 3.1. No label → inaccurate policy enforcement

A DLP engine or exporter that only blocks `label=RESTRICTED` can accidentally pass unlabeled data if logic treats "not restricted" as "public." This is **fail-open due to missing metadata**.

### 3.2. Labels feed multiple decisions

~~~mermaid
flowchart TD
    A["Data asset and classification metadata"] --> B["Access and field masking"]
    A --> C["Purpose and external sharing"]
    A --> D["Retention and deletion lifecycle"]
    A --> E["Test-data sanitization"]
    A --> F["Logging, backup and analytics controls"]
    A --> G["Incident severity and monitoring"]
    U["Missing or stale label"] --> R["Unknown-risk handling and owner review"]
    R --> A
~~~

### 3.3. One blank label can spawn many copies

ETL relying on labels to select shared fields may copy raw contact data into the warehouse. From there, data flows into BI reports, CSV exports, search indexes, embeddings, or partner API calls. Monitoring must catch **sources and derived copies**, not just patch one catalog cell.

### 3.4. Availability does not replace privacy

If the label service fails, an app may need to continue approved essential operations, yet should not auto-open broad exports or raw logging just to preserve uptime. Design safe fallbacks by data category/action while accounting for business continuity.

### 3.5. Not only security

Unlabeled data also hinders data ownership, retention, deletion, audits, incident response, analytics semantics, and data quality. Monitoring should involve data governance, engineering, and business owners together.

## 4. Defining scope and measurement units

### 4.1. Asset, field, and copy are distinct units

~~~text
Asset: customers database table
Field: customers.email
Copy: analytics.raw_customers_extract
Record subset: tenant A records from recent window
Artifact: exports/orders_2026_01.csv
Event: ORDER_UPDATED schema v3
Derived dataset: vector index of support notes
~~~

A table may hold an asset-level label while a new field has none. Hence reporting "100% table coverage" does not prove **field coverage**.

### 4.2. Applicability rules

A policy may require:
- Every physical/logical data asset has an owner and asset classification.
- Every field carrying real payload has a classification or explicit exemption.
- Every new dataset has lineage to source classes.
- Every external export has an effective label and recipient policy.
- Every AI/analytics derived copy has its own classification or propagation rule.
- Every retention-controlled copy has a lifecycle owner/label.

### 4.3. Denominators must come from independent inventory

Scanning only 1,000 cataloged columns and finding all 1,000 labeled yields a false 100% if production holds 200 uninventoried columns. **Discover actual sources**, reconcile against the catalog, and only then calculate coverage.

### 4.4. Multi-dimensional coverage

| Metric | Denominator | Rationale |
|---|---|---|
| Asset coverage | All discovered in-scope assets | Catches missing databases/files/topics |
| Field coverage | All in-scope schema fields | Catches new columns |
| Copy coverage | All known copies/derived datasets | Catches exports/backups/indexes |
| Ownership coverage | Assets requiring an owner | Ensures accountability |
| Current-label coverage | Assets with still-valid labels | Detects stale labels |
| Verified-label coverage | Assets with reviewed or authoritative auto-approved labels | Excludes unverified machine guesses |
| Purpose mapping coverage | Third-party datasets/flows requiring purpose | Prevents unjustified sharing |
| Critical-source discovery coverage | Expected sources checked | Measures blind spots |

### 4.5. Never collapse one number into absolute proof

High coverage in observable sources **does not mean no shadow datasets exist**. Always report scope, inventory timestamp, connectors/regions, and known inaccessible sources.

## 5. Taxonomy of unlabeled data to monitor

| Source | Unlabeled manifestation | Common risk |
|---|---|---|
| Relational DB | New column, JSONB field, temp table | PII/secret auto-export |
| NoSQL/document | Nested key, dynamic schema | Scanner misses fields |
| Object storage | CSV/JSON/parquet/PDF missing metadata | Share/download bypasses DLP |
| Data lake/warehouse | Raw landing table, derived view | Broad query/export |
| API | New response/request DTO field | Field creep |
| Message broker | Event schema/headers outside catalog | Consumers receive raw |
| CDC/ETL | Before-image, staging/extract | Unnecessary data copying |
| Logs/APM | Trace baggage, request payload | Centralized raw PII |
| Backups/snapshots | Data copies missing source labels | Restore/test disclosure |
| CI/test fixtures | Sample data of unclear provenance | Raw production in test |
| Support tools | Ticket attachment, debug bundle | New recipient |
| Analytics/AI | Feature store, embeddings, summaries | Linkage/membership risk |
| Third-party SaaS | Uploaded dataset lacking labels/purpose | Secondary use |
| User devices | Offline export/report | Hard to track retention |
| Monitoring itself | Scanner samples/evidence | Creates extra sensitive copies |

### 5.1. Dynamic schemas are blind spots

A JSONB column named `metadata` can hold emails, locations, or credentials inside nested keys. Monitoring cannot rely solely on schema names; use approved schema registries or secure format-aware detection.

### 5.2. Unstructured data

Text notes, PDFs, scans, attachments, and images can hold sensitive information unmentioned in filenames. Scanning has detection limits; unknown content requires review/segmentation rather than auto PUBLIC.

### 5.3. Derived data

An embedding contains no plaintext email yet can still carry semantic signals. Being called "derived" is not an exemption from classification. Attach lineage and post-transform risk levels.

### 5.4. Hard-to-observe copies

Provider-managed backups, customer downloads, or external partner copies may not expose content/metadata. Record monitored boundaries, contracts/attestations, and unknowns; never record "no unlabeled data" simply because something cannot be scanned.

## 6. Data inventory and coverage baseline

### 6.1. Start from the approved system list

~~~text
Systems:
  production databases
  analytics warehouse
  object buckets
  broker topics and schemas
  API repositories and route contracts
  log/telemetry destinations
  test and staging data stores
  managed backup/DR services
  third-party uploads and exports
~~~

This list enters the monitoring plan via data owners, which does not itself mean all objects have been discovered.

### 6.2. Discovery and catalog reconciliation

~~~mermaid
flowchart LR
    A["Independent data-source discovery"] --> R["Reconcile actual assets with catalog"]
    C["Catalog labels, owners, purpose, policies"] --> R
    R --> U["Uncataloged or unlabeled findings"]
    R --> S["Stale/mismatched label findings"]
    U --> T["Risk triage and owner"]
    S --> T
    T --> V["Classification and enforcement"]
    V --> M["Verified closure and continuous recheck"]
~~~

### 6.3. Source connectors have limits

A database scanner using a service account sees only schemas in its permitted namespace. Record scopes/permissions, auth failures, and `last_success`. A "zero unlabeled" report when a scanner hits 403 must be a **monitoring failure**, not PASS.

### 6.4. Initial bootstrap

The first scan may surface many legacy findings. Prioritize by exposure and business impact while tracking the creation rate of new unlabeled assets.

### 6.5. Do not turn inventory into a raw warehouse

Discovery should collect only needed metadata (`assetRef`, field names, types, labels, owner) rather than copying payloads into the registry. Content sampling runs only when truly necessary inside a protected boundary.

## 7. Trusted label sources and precedence

### 7.1. Where do labels come from?

- Owner-reviewed classification catalog.
- Approved schema contracts or field annotations.
- Governance/retention policy registry.
- Data lineage transformation policy.
- Provider object labels/tags if properly governed.
- Auto-classification engines with validation and approval policy.
- Temporary risk classification applied by an incident/triage owner.

### 7.2. Never blindly trust user-supplied labels

A client can send `x-data-classification=PUBLIC` or JSON metadata `label=INTERNAL`. Unless sourced from a trusted authority, it must never lower sensitivity or egress controls.

### 7.3. Authoritative vs candidate labels

~~~text
Authoritative label:
  source = approved catalog or reviewed policy
  owner/reviewer = verified identity
  effectiveVersion = versioned and current

Candidate label:
  source = detector/heuristic/schema inference
  confidence = estimate, not proof
  status = PENDING_REVIEW or rule-approved auto-labeling
~~~

### 7.4. Precedence when sources conflict

For example, a metadata tag PUBLIC conflicts with catalog classification RESTRICTED. Do not auto-pick PUBLIC merely because the tag is newer. Define precedence, raise a conflict finding, and apply **safe handling** until resolved.

### 7.5. Do not "sanitize" label history

When a label is corrected after being wrong, retain provenance and timestamps to investigate exports made under the old label. Audit history requires narrow access and policy-driven retention rather than keeping raw data forever.

## 8. Ingestion-time gates: blocking before copies proliferate

### 8.1. When a new source appears

Creating a new dataset, topic, API response, or file must include:
- Data owner.
- Business purpose.
- Data categories/fieldset if known.
- Classification policy reference.
- Retention/lifecycle owner.
- Allowed recipients/environments.
- Unknown-field behavior.

### 8.2. Enforcement options

| Data type | Valid label present | Missing/stale label |
|---|---|---|
| Public static asset | Allow per policy | Review/exemption before public |
| Sensitive database field | Apply controls per label | Restrict access/export, owner review |
| External API payload | Publish minimal approved fields | Block/review unknown fields |
| Analytics raw feed | Approved transform | Quarantine/limit downstream |
| Recovery backup | Back up per DR policy | Protect like source, log finding |
| Runtime operational event | Approved safe event | Controlled minimal fallback/defer |
| Test data | Synthetic/approved sanitized | Do not copy production raw |

### 8.3. Missing labels should not automatically drop all production traffic

A system may have availability obligations. Design **risk-based safe modes**: for instance, allowing approved non-sensitive delivery status while blocking external raw dumps or deferring jobs with unknown contents. Decisions must be approved by owner/policy, not chosen arbitrarily by services.

### 8.4. Separate ingest and release

Data can be received into **restricted quarantine** to determine classification in a protected zone, without publishing or exporting downstream until reviewed. Quarantine also requires retention, access, logging, and deletion controls.

### 8.5. Attach provenance at the source

If label/purpose/owner are attached only after exporting data to a partner, monitoring detects the gap too late. Prefer checks prior to source ingestion, schema publishing, and egress wherever possible.

## 9. Schema drift and new fields

### 9.1. Common scenario

~~~text
V1 order event:
  orderRef, status

V2 order event:
  orderRef, status, customerTaxId
~~~

Analytics consumers were approved for V1. If a generic serializer forwards V2 in full, `customerTaxId` can arrive out of scope without anyone changing analytics code.

### 9.2. Detection flow

~~~mermaid
flowchart TD
    N["New DB/API/event schema"] --> D["Diff against approved catalog"]
    D --> Q{"Every field classified and purpose-mapped?"}
    Q -- "Yes" --> V["Run contract and egress tests"]
    Q -- "No" --> F["Create UNLABELED_FIELD finding"]
    F --> O["Owner/classification review"]
    O --> P["Update allowed fields and labels"]
    P --> V
    V --> G{"Tests and approval pass?"}
    G -- "No" --> X["Block unsafe release"]
    G -- "Yes" --> A["Controlled deployment and monitoring"]
~~~

### 9.3. CI vs runtime

CI schema diffs catch new fields in code, yet dynamic SQL/JSON payloads, manual SaaS uploads, or runtime feature flags can introduce fields bypassing CI. Combine periodic/runtime discovery with effective checks.

### 9.4. Schema backward compatibility is not enough

An optional field may not break consumers yet still send sensitive data outside contracts. Check **privacy disclosure compatibility**, not just parse/serialization compatibility.

### 9.5. Nested fields and wildcard paths

A rule checking only top-level `customer` will miss `customer.metadata.taxId`. Use path canonicalization and pattern reviews; avoid wildcard auto-labeling like `"metadata.* PUBLIC"`.

### 9.6. Historical copies

After labeling a new column RESTRICTED, assess copies **already exported** during the window when the label was missing, not just future schemas.

## 10. Detecting unlabeled data with metadata before content

### 10.1. Metadata sources

- Database information schema/data dictionary.
- Data catalog asset/field registry.
- Object storage tags/content types and paths.
- API/OpenAPI contract definitions when present.
- Message schema registries.
- ETL job lineage and transformation manifests.
- Warehouse table/view metadata.
- Logging pipeline field schemas.
- Data classification annotations.
- IAM/owner/reference metadata.

### 10.2. Spotting missing labels

A detector can look for:
- Assets with NULL/empty labels.
- Assets with label values outside the taxonomy.
- Fields missing mappings after schema diff.
- Copies missing parent classification lineage.
- Labels expired under policyVersion.
- New fields lacking reviewed purpose.
- Sources labeled RESTRICTED whose target copies lack labels.
- Invalid exemptions or expired reviews.

### 10.3. Metadata detection does not prove content

A column named `email_address` suggests personal data; a `payload` field may hold many types. Use metadata for fast, low-exposure missing-label detection, followed by owner/secure scanner evaluation as needed.

### 10.4. Too many false positives

An `example_email` column in a synthetic test fixture may have type string without real users. Do not assign production PII solely from column names; check provenance, asset environment, and policy.

### 10.5. Too many false negatives

A `blob` or `commentText` field has no sensitive-looking name yet can contain bank numbers, passport scans, or secrets. Combine classification rules, risk-based content detection, and lineage.

### 10.6. Enforcing least privilege

Metadata scanners rarely need `SELECT` on every raw row. Separate the metadata-only discovery principal from protected content-inspection workers, with approvals and safe sampling.

## 11. Content-aware detection: when is reading data needed?

### 11.1. Why metadata-only is insufficient

A `TEXT` content field can hold support notes, identifiers, or credentials. A CSV named `monthly-report` may include employee salaries while its object tag remains INTERNAL. When metadata cannot decide, content inspection can assist triage.

### 11.2. Content scanning requires authority and purpose

Before scanning raw data:
1. Verify the asset and current classification.
2. Confirm scan purpose, approved service identity, and environment.
3. Check whether schema/lineage/format metadata suffices first.
4. If sampling is unavoidable, bound fields/rows/bytes.
5. Run inside a protected zone with minimal logs/exports.
6. Return only **finding metadata/candidate class**, keeping raw values out of tickets.

### 11.3. Common detectors

| Detector | Strengths | Limitations |
|---|---|---|
| Column-name heuristics | Cheap, minimal raw access | Ambiguous names, renames |
| Type/format patterns | Recognizes formats | False positives, obfuscation |
| Dictionary/NER | Finds names, places, entities | Context errors, languages |
| Secret scanners | Finds token/key patterns | Misses custom secrets, false alerts |
| Schema contracts | Enforces exact fieldsets | Misses runtime dynamic payloads |
| Lineage propagation | Minimal content reading | Wrong source labels, missing transforms |
| ML classifier | Handles complex text | Non-deterministic, privacy/cost/risk |
| Human review | Assesses context/purpose | Slow, human exposure |
| Vendor DLP | Broad format support | Scope/detection/terms must be verified |

### 11.4. Do not send raw samples to unapproved models

Using an external LLM/API classifier creates a new data transfer. If AI is used for classification, require approved provider/purpose/retention, minimize inputs, and protect outputs. Never send production PII just to "test labels."

### 11.5. Confidence is only a signal

A classifier returning confidence=0.98 does not automatically mean 98% probability of policy correctness; calibration against verified benchmarks and new data distributions is required. High-impact labels may require independent review.

### 11.6. Report risk without leaking examples

Findings should include assetRef, fieldPath, detector rule, confidence band, ownerRef, observed time, and a narrowly permissioned evidenceRef. If snippets must be retained for incident resolution, use a protected evidence store with bounded retention and access logs.

## 12. Privacy-preserving sampling

### 12.1. Sampling is not free-for-all copying

A scanner pulling 100 raw records to classify can deposit sensitive data in queues, memory dumps, local caches, or annotation platforms. Treat the scanner as a **data processor** with its own purpose and retention.

### 12.2. Sampling strategies

- Metadata and schemas first.
- Random/bounded sampling when distribution understanding is needed.
- Targeted fields flagged by rules.
- Edge-case sampling for JSON/text/blobs, if approved.
- Incremental scans on large sources instead of full dumps.
- In-place sampling inside the trusted source environment when feasible.

### 12.3. Never use sampling to certify absolute cleanliness

A sample showing no PII does not prove all rows lack PII, especially with rare entries. Document scope and detection uncertainty, combining schemas/policies with risk-based reviews.

### 12.4. Masked evidence

For email-like findings, report `"rule matched in source field, sampleCount=..."` rather than the raw email. Masking snippets does not eliminate risk if full name/time/location combinations remain.

### 12.5. Quantify content coverage

Track assets/fields/records/bytes inspected, sampling methods, and intervals. Do not report classifier coverage=100% merely because a partial scan job started.

### 12.6. Scan schedules and cost

Scans affect DB load, data lake costs, and API rate limits. Use approved read replicas, bounded queries, scheduling, backpressure, and retries to avoid outages—without pulling raw data out to an unauthorized third party.

## 13. Label propagation across ETL, CDC, and derived data

### 13.1. Pipelines can drop labels

~~~mermaid
flowchart LR
    S["Source: customer.email = RESTRICTED"] --> E["ETL job"]
    E --> W["Warehouse column emailAddress"]
    E --> L["Landing file"]
    W --> R["BI report/export"]
    L --> R
    S --> P["Lineage/transform policy"]
    P --> C["Derived label decision and checks"]
    C --> W
    C --> L
~~~

Renaming a column does not erase sensitivity. If raw email is copied into `emailAddress`, the label must propagate per policy.

### 13.2. Transforms can alter sensitivity, but require proof

- Omit field: output lacks that field, yet remaining fields may still be linkable.
- Mask: may still allow re-identification from context.
- Tokenization: mapping/vault remains sensitive.
- Aggregate: small group sizes risk disclosure.
- Hash: stable unkeyed hashes allow linkage/dictionary attacks.
- Embedding: semantic/membership signals can persist.

Never auto-assign PUBLIC to all derived datasets.

### 13.3. Lineage levels

Record `sourceAssetRef`, `sourceFieldPath`, `transformVersion`, `outputAssetRef`, `outputFieldPath`, and `classificationDecisionRef`. If lineage breaks, raise finding `LABEL_LINEAGE_MISSING` so "unknown" never turns into "public."

### 13.4. Multi-source data flows

A warehouse table joining INTERNAL orders and RESTRICTED contacts must be assessed on combined exposure. Do not auto-pick the lowest label or whatever most columns carry.

### 13.5. CDC and hidden copies

Before/after images, broker DLQs, replay logs, and analytics landing tables can hold RESTRICTED sources even when curated views are aggregated. Monitor every copy type, not only final tables.

### 13.6. Post-output labeling is insufficient

If a pipeline writes readable raw output before applying labels afterward, an exposure window has already opened. Mitigate with pre-publish gates or restricted staging, applying labels and controls before serving/egress.

## 14. APIs and messages: unlabeled fields on egress paths

### 14.1. New fields in APIs

A customer summary endpoint adds `phoneNumber` before OpenAPI/schema governance updates classification. Clients authorized for customer summary are not automatically authorized for `phoneNumber`.

### 14.2. Producer-first checks

APIs/services should emit typed minimal DTOs matching an approved fieldset; gateways verify tenant/resource/purpose/recipient and unknown fields before returning responses or publishing events.

### 14.3. Broker ACLs do not protect against field-level exposure

A Kafka-style consumer with topic READ access receives the entire payload—even if its handler later drops an unclassified field, it already saw the bytes. Use channel segmentation or trusted projections before broker delivery when audiences differ.

### 14.4. Topic keys and headers

Unlabeled fields can hide in topic keys, HTTP query parameters, tracing baggage, or error headers rather than the JSON body. Review serializer outputs and metadata, not just domain DTOs.

### 14.5. Stream replay and schema drift

Historical messages from multiple schema versions can contain fields absent from the current catalog. Replays/backfills need approved scope, current restrictions, and label coverage by **event version/time**.

### 14.6. External webhooks

A webhook receiver may be a third-party recipient storing logs/backups. If events contain unclassified fields, review/minimize before egress; signed webhooks do not grant data usage rights.

## 15. Databases, data lakes, and warehouses

### 15.1. Database fields

Information schemas detect new columns yet do not explain sensitivity. Pair them with data owners, schema evolution, SQL view/export permissions, and transform tests.

### 15.2. Dynamic NoSQL

A document gains an arbitrary key unknown to the schema registry. Monitor nested paths, variants, and record counts rather than scanning collection names alone. Excessive variants may need ingestion limits/validation.

### 15.3. Data lake file schemas

Parquet/Avro/CSV/JSON files can be emitted by ETL, notebooks, or manual uploads. Maintain object inventories, authorized schema extraction, classification tags, and lineage; object prefixes do not determine content.

### 15.4. Warehouse staging

Raw landing tables are often uncurated and easily accumulate unlabeled personal data. Apply appropriate restrictions and retention right at the landing zone rather than waiting for BI models to finish.

### 15.5. Views and materialized results

A labeled view backed by unmanaged base tables or caches leaves alternate paths open. Verify effective permissions and data lineage; UI labels never replace backend IAM.

### 15.6. Database backups

Snapshots copy source data, including unlabeled fields. Monitor backup/restore catalogs and source classifications; avoid opening raw recovery snapshots just to hunt for labels when source lineage suffices, yet document residual risks.

## 16. Logs, telemetry, and monitoring self-leaks

### 16.1. Monitoring creating extra disclosure

To detect unlabeled data, a detector might log raw offending values into logs, Slack channels, incident tickets, or metric labels—turning monitoring into a new sensitive data recipient.

### 16.2. Safe findings

~~~json
{
  "findingRef": "DEMO_FINDING_A",
  "assetRef": "DEMO_ORDERS_V2",
  "fieldPath": "customer.extraInfo",
  "findingType": "MISSING_CLASSIFICATION",
  "candidateSensitivity": "REVIEW_REQUIRED",
  "detectorRuleRef": "SCHEMA_DRIFT_V3",
  "checkedBoundary": "database_metadata",
  "rawValueIncluded": false
}
~~~

### 16.3. Dedicated telemetry fieldset

Monitoring needs only counts, classes, ownerRef, failureReasonCode, policyVersion, timestamps, and assetRefs—not full payloads to plot dashboard trends.

### 16.4. Log exporters and APM

External observability vendors receiving logs are also recipients with their own purpose and retention. Redact headers, SQL bind parameters, request bodies, and trace baggage before the exporter instead of shipping raw data and filtering only on dashboards.

### 16.5. Metrics cardinality

Never use email/userId/orderId as metric labels—doing so leaks data and explodes cardinality. Use valid service, detectorId, category, severity, state, and environment tags.

### 16.6. Access to finding records

Asset paths or field names can themselves be sensitive (e.g., secret project names). Apply role-based IAM rather than publishing full inventories onto general dashboards.

## 17. Object storage, exports, and unlabeled files

### 17.1. File tags are not everything

An object tagged `classification=PUBLIC` containing a raw contact CSV is MISLABELED. An untagged object in a private bucket needs an UNLABELED finding rather than guessing public/private from bucket names.

### 17.2. Event-driven detection

On file upload:
1. Resolve uploader/workload identity and intended purpose.
2. Read metadata and source lineage if present.
3. Check label/owner/retention.
4. If missing, enforce a restricted default state before any public/share action.
5. Queue authorized metadata review or content scan.
6. Permit external download only when label/recipient policies pass.

### 17.3. Object versions and replication

Applying a label to the current object version does not guarantee coverage for previous versions, replicas, or exports. Check backend semantics and copy inventories.

### 17.4. Signed URLs

A pre-signed URL may expire while the file remains in storage. Label/retention cleanup is a separate workflow; past unauthorized downloads cannot be undone by changing a tag.

### 17.5. User-uploaded unstructured data

Resumes, invoices, IDs, and support attachments can carry personal data. Format-aware scanning has limits and may require quarantine/owner review instead of auto PUBLIC.

### 17.6. Offline copies

A CSV downloaded to a laptop or attached to an email leaves the source object's boundary. Monitor export events/recipients when available and govern retention/offboarding; do not claim full cleanup simply because the bucket is empty.

## 18. Test/dev/staging and synthetic data

### 18.1. Environment name is not a classification

A dataset in staging cloned from production can hold emails, token hashes, notes, identifiers, and business secrets. A TEST tag does not imply low sensitivity.

### 18.2. Synthetic-first

Generate fake identifiers, relational records, edge cases, and needed distributions; you do not need raw customer tables to test API contracts. Synthetic data still requires provenance to avoid colliding with active credentials or linking to real accounts.

### 18.3. Derived test datasets

If a production subset is truly required for a rare bug, require data owner, purpose, row/field scope, source-side sanitization, transform version, privacy/fidelity tests, deadline, and an isolated environment.

### 18.4. Unlabeled test artifacts

An unlabeled CI attachment (CSV/JSON log/screenshot) can be broadly shared. Monitor build artifacts and failure logs, not only databases.

### 18.5. Re-labeling does not erase leaks

If production raw data was copied to staging, simply adding a RESTRICTED tag does not recall external copies or laptops. Run impact/copy reviews and scoped cleanup/incident workflows.

### 18.6. Hidden side effects

Restored test environments can carry active SMTP/payment/webhook credentials. Unlabeled-data monitoring must coordinate with secret classification checks, egress restrictions, and test-only identities.

## 19. Third-party and provider-managed copies

### 19.1. External parties may not expose granular labels

SaaS tools may provide only tenant-level classification or hide internal logs/backups. Track **source data class, agreed purpose, feature recipient, provider copies, and assurance limits**.

### 19.2. Purpose contracts tie into label coverage

If RESTRICTED data lacks a label during third-party integration, `vendorApproved=true` is insufficient. Require purpose/fieldset/recipient gates and regulatory/contractual assessments before transfer.

### 19.3. Provider assurance is scoped

A vendor report attesting general security controls does not confirm all customer contents are labeled or backups granularly deleted. Record ATTESTED/UNVERIFIED when unobservable.

### 19.4. AI providers and external classifiers

Using external models to classify sensitive data creates new prompt/context copies. Evaluate data minimization, retention, training/eval terms, processor roles, and regional transfers beforehand.

### 19.5. When vendor features change

An optional AI summary or analytics export can produce derived datasets missing from your catalog. Change-driven monitoring must update inventories and re-evaluate.

### 19.6. External exports lose labels

Database labels do not travel automatically inside CSVs sent via email or to partners. When formats lack metadata support, use external manifests/policy gates and recipient controls rather than filenames.

## 20. Risk triage: not every unlabeled case is equally urgent

### 20.1. Evaluation dimensions

- Likelihood of containing sensitive data from provenance/field/content.
- Exposure: public, external, internal scoped, enclave.
- Volume and concentration of data about a subject.
- Active purpose and business criticality.
- Data flow: API, broker, exports, backup/DR.
- Ease of re-identification/linkage.
- Overdue reviews and unknown owners.
- Signals of secrets/tokens or prior incidents.
- Ability to prevent future copies and recover.
- Unknown downstream recipients/copies.

### 20.2. Illustrative priority tiers

| Tier | Example | Appropriate response |
|---|---|---|
| Critical | Unlabeled public export likely holding credentials | Immediate containment, rotate if exposed |
| High | New unlabeled personal field flowing to vendor | Stop/limit egress and expedite review |
| Medium | Unclassified internal staging JSON key, narrow access | Owner triage + bounded review |
| Low | Synthetic fixture missing catalog annotation | Backfill label with provenance |
| Unknown-critical | Unclear where raw data was sent externally | Preserve visibility, restrict, and investigate |

### 20.3. Do not use severity to determine data class

Finding criticality and data classification are two separate axes. A RESTRICTED field in a well-protected environment may have lower exposure yet still requires the proper label.

### 20.4. Never put raw samples in alerts to "prioritize"

Triage can rely on detector type, external destination, owner, suspected data class, and counts. Raw evidence belongs only in a restricted case store if truly needed.

### 20.5. Policy-driven SLAs

Policy might require immediate Critical triage under incident processes, High within a short window, and Low on a review cycle. This lesson avoids universal hour counts; organizations set SLAs matching risk, legal, and business needs.

### 20.6. Escalation without an owner

An unowned/unknown shadow asset does not mean ignoring the alert. Assign fallback platform/security owners, controlled quarantine, and deadlines.

## 21. Lifecycle of an unlabeled-data finding

### 21.1. States

| Finding state | Meaning |
|---|---|
| DETECTED | Detector found missing/invalid/stale label |
| VALIDATION_PENDING | Needs verification that finding is not catalog lag |
| CONFIRMED_UNLABELED | Confirmed in-scope asset lacks a label |
| OWNER_ASSIGNMENT_PENDING | Owner not yet identified |
| TRIAGED | Risk, scope, deadline, and safe handling assigned |
| QUARANTINED_OR_RESTRICTED | Usage/egress appropriately restricted |
| CLASSIFICATION_PENDING | Evaluating content/purpose |
| LABEL_APPROVED | Label accepted by authority |
| PROPAGATION_PENDING | Updating downstream views/copies |
| VERIFICATION_PENDING | Controls and impacts not yet verified |
| CLOSED_VERIFIED | Label and required controls verified in scope |
| FALSE_POSITIVE_REVIEWED | Finding inapplicable, with reason/evidence |
| EXCEPTION_ACTIVE | Exception with approval/scope/expiry |
| REOPENED | Schema/asset changed or gap recurred |

### 21.2. Do not close a finding merely by typing a text label

If `customerTaxId` is tagged RESTRICTED while ETL and APIs still publish it as PUBLIC, remediation is unfinished. Closure requires checking **enforcement, lineage/copies, and tests** per risk.

### 21.3. Authorized state transitions

Detectors CREATE findings, data owners propose classifications, reviewers/approved auto-rules approve labels, platform deploys enforcement, and verifiers confirm evidence. Do not allow arbitrary users to mark CLOSED_VERIFIED without tests.

### 21.4. Idempotency and duplicate findings

Two scanners may flag the same field on the same schema revision. Use a stable finding key `(assetRef, fieldPath, issueType, policyVersion)` to retain observations/timestamps without opening thousands of tickets.

### 21.5. Reopen when labels turn stale

New source schemas, catalog updates, or transform copy changes invalidate old approvals. Reopen/review affected assets without hiding prior finding history.

## 22. Ownership, RACI, and handling authority

### 22.1. Roles

| Role | Responsibility for unlabeled data |
|---|---|
| Data owner | Determines business context, class, and allowed purposes |
| Technical asset owner | Verifies asset/schema/lineage, fixes pipelines |
| Data governance steward | Responsible for policy/taxonomy/catalog quality |
| Security/privacy reviewer | Assesses severity, disclosure, exceptions |
| Detection engineer | Rules/scanners, quality, false negatives |
| Platform/SRE | Runtime alerts, containment, reliability |
| Application/API owner | DTOs, schemas, egress enforcement |
| ETL/analytics owner | Propagation, source-to-target classification |
| Retention/deletion owner | Lifecycle remediation for copies |
| Vendor management | External provider scope/contract/copy evidence |
| Auditor/reviewer | Inspects scoped evidence |
| Incident commander | Coordinates when unauthorized disclosure occurred |

### 22.2. Illustrative RACI

~~~text
Detect asset missing label   -> Detector: Responsible
Determine expected owner     -> Platform/catalog: Responsible
Approve classification       -> Data owner: Accountable
Approve exception            -> Authorized policy owner: Accountable
Fix ETL label propagation    -> ETL team: Responsible
Validate external egress     -> Security/API team: Responsible
Close finding                -> Reviewer/workflow: Accountable
Monitor overdue findings     -> Governance/SRE: Responsible
~~~

This role layout is illustrative; internal policy defines true accountability.

### 22.3. Do not let one role self-approve everything

A developer adding a field should not self-assign PUBLIC, disable the detector, and close the finding along the same unreviewed path. Enforce separation of duties for high-risk cases.

### 22.4. Unresponsive owners

Fallback owners or security triage can temporarily restrict external egress and set escalations and deadlines. Never default findings to EXEMPT just because they waited too long.

### 22.5. Do not guess business context from column names

A column named `region` could be a delivery province or a cloud deployment region. Data owners confirm source/purpose and classification rather than relying on detector keywords as final authority.

## 23. Grouping, deduplication, and root-cause analysis

### 23.1. One upstream gap triggers many downstream alerts

For example, an unlabeled new field `customerTaxId` in Orders DB propagates into 4 API schemas, 2 Kafka topics, the warehouse, and an object export. Closing 8 findings via manual tags does not fix the source.

### 23.2. Grouping key

~~~text
rootSourceAssetRef
sourceFieldPath
schemaOrLineageVersion
classificationPolicyRef
missingLabelCause
impactedCopiesAndRecipients
~~~

### 23.3. Root cause categories

- Asset discovery lag.
- Missing owner.
- Schema change bypassed review.
- Label propagation bug.
- Manual export outside managed pipelines.
- Catalog connector lost permissions.
- Incomplete classification rule.
- Label overridden/dropped during migration.
- Dynamic JSON/unstructured field unmodeled.
- Approved exception expired.

### 23.4. Alert grouping must not hide affected asset counts

One root-cause incident ticket may link hundreds of affected copies. Metrics need both unique root causes and counts of affected assets/fields/recipients; do not underreport merely because alerts deduplicated into one ticket.

### 23.5. False-positive suppression

Valid suppressions must bind to specific asset/scope/rule, reason, owner, and expiration/review date. Do not use wildcard rules like "ignore all new columns" just to lower alert counts.

## 24. Safe alerting and escalation

### 24.1. An actionable alert

~~~text
findingRef: DEMO_FINDING_A
issueType: UNLABELED_NEW_FIELD
sourceAssetRef: ORDERS_DB
fieldPath: customer.extraInfo
environment: PRODUCTION
suspectedCategory: PERSONAL_DATA_REVIEW
observedExternalFlow: YES_TO_APPROVED_GATEWAY
riskPriority: HIGH
assignedOwner: ORDERS_TEAM
firstSeenAt: [trusted timestamp]
reviewDueAt: [policy-derived timestamp]
safeEvidenceRef: DEMO_EVIDENCE_A
~~~

Never place raw emails or secrets inside notifications.

### 24.2. Notification routes

- Narrowly scoped ticket/issue tracker for the owner.
- Security incident pager when credible active exposure exists.
- Data governance queue for classification review.
- Platform/SRE alert when scanner connectors fail.
- Vendor/privacy team when external flows are affected.

### 24.3. Alert severity differs from data classification

A RESTRICTED field in a locked-down backup may not warrant a paged incident if unexposed and policy-compliant, yet needs label review. An unclassified secret in a public export requires immediate containment.

### 24.4. Prevent alert storms

Use rate limits, dedup/grouping, backoff, and escalation—while avoiding suppressing critical new exposures alongside thousands of low-risk fields.

### 24.5. Do not send sensitive details to broad Slack/email channels

Notifications should contain only safe references and links to a restricted review portal. Incident tickets holding evidence snippets require appropriate access and retention controls.

### 24.6. Monitoring outages need separate alerts

If a scanner stops running or hits 403, emit a detector-health finding rather than letting unlabeled findings drop to 0 from missing observations.

## 25. Metrics, SLIs/SLOs, and meaningful coverage

### 25.1. Basic formulas

**Asset label coverage**:

\[
C_{\text{asset}} = \frac{\text{count of in-scope assets with current approved label}}{\text{total discovered in-scope assets}} \times 100\%
\]

**Field label coverage**:

\[
C_{\text{field}} = \frac{\text{count of fields with approved label or valid exemption}}{\text{total fields subject to classification}} \times 100\%
\]

Both are meaningful only when denominators reconcile against independent discovery and unscannable sources are disclosed.

### 25.2. Illustrative example

~~~text
Known databases: 4
Discoverable fields in approved scope: 500
Reviewed/approved field labels: 450
Valid field-level exemptions: 10
Unclassified fields: 40
Visible coverage: (450 + 10) / 500 = 92%
Unreachable external provider fields: 30 (reported separately)
~~~

**Never** report 92% as enterprise-wide coverage when 30 fields lie outside observability. Report "92% of 500 discoverable fields; 30 additional fields unverified," with timestamps, connectors, and owners.

### 25.3. Measure across multiple dimensions

| Metric | Interpretation |
|---|---|
| Asset/field/copy coverage | Valid labels by unit |
| Discovery gap count | Actual sources absent from catalog |
| Unreachable-source count | Connectors lacking observability |
| Label stale rate | Labels needing re-review after schema drift |
| Mean/percentile time to detect | Latency from asset creation to finding |
| Time to assign owner | Triage ownership latency |
| Time to approved classification | Review latency |
| Time to remediation/verify | Not merely metadata edit time |
| High-risk open findings | Backlog by exposure |
| Reopened/recurrence rate | Whether root causes were fixed |
| Label propagation failure | Downstream copies dropping labels |
| False-positive rate | Alert noise (requires ground truth) |
| Estimated false-negative rate | Blind spots via seeded tests |
| Exemptions overdue | Expired exemptions |
| External egress with unknown label | Active disclosure risk |
| Positive workflow pass | Legitimate data flows keep working |

### 25.4. Illustrative SLOs require context

For example, an organization might target "new schema fields classified before production release," "high-risk external findings triaged per incident procedures," and "critical data-source connectors never lose telemetry silently." Specific hours/days are set by the organization; no single SLA fits every risk.

### 25.5. Do not optimize metrics by auto-labeling INTERNAL

KPIs should track verified labels, rule quality, unknown exposure, and recurrence. 100% coverage from careless labeling is worse than lower coverage with transparent gaps.

### 25.6. Dashboards must explain scope

Always show denominators, environments, time windows, connector health, data classes, asset types, known unknowns, and confidence bands; avoid a single green indicator hiding risk.

## 26. Monitoring pipeline: combining multiple observation points

### 26.1. Reference architecture

~~~mermaid
flowchart TD
    A["DB/schema, object, API, broker discovery"] --> N["Normalized metadata inventory"]
    B["Classification and lineage catalog"] --> J["Reconciliation and drift rules"]
    N --> J
    C["Authorized content inspection when necessary"] --> J
    J --> F["Deduped findings and risk triage"]
    F --> O["Owner and reviewer workflow"]
    O --> P["Approve classification or exception"]
    P --> G["Enforcement and label propagation"]
    G --> V["Positive/negative verification"]
    V --> H["Closure, trend metrics and recheck"]
    I["Connector health/coverage monitoring"] --> J
    J --> Q["Restricted alerting"]
~~~

### 26.2. Planes to separate

- **Discovery plane:** Enumerates assets/fields/copies.
- **Classification plane:** Resolves suggested/approved labels and owners.
- **Enforcement plane:** Protects access, masking, egress, retention.
- **Evidence plane:** Records checked boundaries, outputs, and unknowns.
- **Monitoring health plane:** Checks whether detectors/connectors are actually working.

### 26.3. Avoid permanent READ_ALL scanners

Use metadata-only service principals first; content inspection uses separate scoped identities and approvals, minimal sampling/retention, and no export to unapproved analytics or AI.

### 26.4. Event-driven and periodic scans complement each other

Event-driven catches new fields early yet can miss manual edits or lost events. Periodic full metadata reconciliation catches drift and false negatives. Both require health indicators.

### 26.5. Schema/copy inventories can be eventually consistent

Catalog updates after actual database changes can lag. Track detection latency, handle pending propagation, and avoid false positives from brief expected delays without letting long lags open unprotected egress.

### 26.6. Protected evidence boundary

Keep content samples out of metrics/alert buses. Findings stores hold metadata and links to secure evidence stores where needed, governed by separate IAM and retention.

## 27. SQL: inventory and classification metadata model

This is an illustrative PostgreSQL-like schema for data governance **without storing raw row values**.

### 27.1. Asset registry

~~~sql
CREATE TABLE data_asset_inventory (
    asset_reference VARCHAR(180) PRIMARY KEY,
    source_system_reference VARCHAR(180) NOT NULL,
    environment_reference VARCHAR(80) NOT NULL,
    asset_type VARCHAR(80) NOT NULL,
    owner_reference VARCHAR(180),
    purpose_policy_reference VARCHAR(180),
    last_discovered_at TIMESTAMPTZ NOT NULL,
    discovery_connector_reference VARCHAR(180) NOT NULL,
    source_schema_version VARCHAR(120)
);
~~~

### 27.2. Field inventory

~~~sql
CREATE TABLE data_field_inventory (
    asset_reference VARCHAR(180) NOT NULL
        REFERENCES data_asset_inventory(asset_reference),
    field_path VARCHAR(500) NOT NULL,
    data_type_name VARCHAR(120),
    discovered_schema_version VARCHAR(120),
    first_seen_at TIMESTAMPTZ NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (asset_reference, field_path)
);
~~~

### 27.3. Approved label versions

~~~sql
CREATE TABLE approved_field_label (
    asset_reference VARCHAR(180) NOT NULL,
    field_path VARCHAR(500) NOT NULL,
    label_policy_version VARCHAR(120) NOT NULL,
    approved_label VARCHAR(80) NOT NULL,
    approval_reference VARCHAR(180) NOT NULL,
    effective_from TIMESTAMPTZ NOT NULL,
    effective_until TIMESTAMPTZ,
    PRIMARY KEY (asset_reference, field_path, label_policy_version),
    FOREIGN KEY (asset_reference, field_path)
        REFERENCES data_field_inventory(asset_reference, field_path)
);
~~~

Production requires integrity guards preventing conflicting simultaneous active approvals; the illustrative schema omits temporal exclusion constraints and transaction handling.

### 27.4. Finding metadata

~~~sql
CREATE TABLE unlabeled_data_finding (
    finding_reference UUID PRIMARY KEY,
    asset_reference VARCHAR(180) NOT NULL,
    field_path VARCHAR(500),
    issue_type VARCHAR(80) NOT NULL,
    detector_reference VARCHAR(160) NOT NULL,
    policy_version VARCHAR(120) NOT NULL,
    risk_priority VARCHAR(60) NOT NULL,
    owner_reference VARCHAR(180),
    state VARCHAR(80) NOT NULL,
    first_detected_at TIMESTAMPTZ NOT NULL,
    last_observed_at TIMESTAMPTZ NOT NULL,
    evidence_reference VARCHAR(180),
    remediation_reference VARCHAR(180)
);
~~~

### 27.5. Do not put full raw data into these tables

Asset paths, schema names, and owner IDs can still be sensitive. Constrain read permissions and retention per policy rather than turning the catalog into a centralized data dump.

### 27.6. Add independent observation sources

An inventory table contains only assets seen by scanners. To spot missing sources, reconcile against authorized cloud account/service inventories, deployment manifests, or approved source lists without reading out-of-scope raw content.

## 28. SQL: finding fields missing current labels

### 28.1. Querying from discovered fields

~~~sql
-- Illustrative PostgreSQL-style query.
-- :as_of is a trusted evaluation timestamp.
SELECT
    f.asset_reference,
    f.field_path,
    f.discovered_schema_version
FROM data_field_inventory f
LEFT JOIN approved_field_label l
  ON l.asset_reference = f.asset_reference
 AND l.field_path = f.field_path
 AND l.effective_from <= :as_of
 AND (l.effective_until IS NULL OR l.effective_until > :as_of)
WHERE l.asset_reference IS NULL;
~~~

This snippet finds fields lacking an active label in the sample schema. Production must also check taxonomy values, mismatched policy versions, exceptions, source schema changes, and duplicate approvals.

### 28.2. Finding blank owners

~~~sql
SELECT asset_reference, source_system_reference, asset_type
FROM data_asset_inventory
WHERE owner_reference IS NULL
   OR TRIM(owner_reference) = '';
~~~

A missing owner does not prove PII, yet is a governance gap. Route to fallback triage.

### 28.3. Finding stale discovery

~~~sql
SELECT asset_reference, discovery_connector_reference, last_discovered_at
FROM data_asset_inventory
WHERE last_discovered_at < :approved_staleness_cutoff;
~~~

Do not count a stale source as "validly labeled and checked today"; track health state separately.

### 28.4. Counting coverage

~~~sql
WITH current_labels AS (
    SELECT DISTINCT f.asset_reference, f.field_path
    FROM data_field_inventory f
    JOIN approved_field_label l
      ON l.asset_reference = f.asset_reference
     AND l.field_path = f.field_path
     AND l.effective_from <= :as_of
     AND (l.effective_until IS NULL OR l.effective_until > :as_of)
)
SELECT
    (SELECT COUNT(*) FROM data_field_inventory)
        AS discovered_fields,
    (SELECT COUNT(*) FROM current_labels)
        AS fields_with_active_label;
~~~

This is **discovered-field coverage**, excluding unobserved assets, approved exemption logic, and expired policy version checks. Dashboards must state the exact denominator.

### 28.5. Detecting label conflicts

If an approved field label has multiple source decisions and policy versions, design conflict resolution explicitly. Never use alphabetical `MIN(label)` as sensitivity precedence.

## 29. YAML: unlabeled-data monitoring policy

~~~yaml
policy_id: UNLABELED_DATA_MONITORING_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Monitoring
lesson: Unlabeled data
approval_state: NEEDS_REVIEW

owners:
  policy_owner: DATA_GOVERNANCE_OWNER
  monitoring_owner: SECURITY_DATA_PLATFORM
  source_owner_required: true
  fallback_triage_owner: SECURITY_ON_CALL

inventory:
  independent_discovery_required: true
  in_scope_source_registry: APPROVED_DATA_SOURCES_V1
  include:
    - DATABASES_AND_DYNAMIC_FIELDS
    - OBJECT_STORAGE_AND_VERSIONS
    - APIS_AND_MESSAGE_SCHEMAS
    - CDC_ETL_WAREHOUSE_AND_VIEWS
    - LOGS_APM_AND_TRACES
    - TEST_CI_EXPORTS_AND_SUPPORT
    - BACKUP_REPLICA_AND_DERIVED_DATA
    - THIRD_PARTY_COPIES_WHEN_VISIBLE
  unreachable_source: REPORT_AS_UNKNOWN

classification:
  authoritative_catalog_ref: DATA_LABEL_CATALOG_V1
  missing_label: UNKNOWN_REQUIRES_REVIEW
  invalid_label: REJECT_AND_REVIEW
  stale_label: REVALIDATE
  client_provided_public_label: NOT_TRUSTED
  unknown_new_field_at_external_egress: BLOCK_OR_DEFER
  approved_exemptions_registry: DATA_LABEL_EXEMPTIONS_V1

detection:
  metadata_first: true
  content_inspection: AUTHORIZED_RISK_BASED_ONLY
  raw_sample_in_general_audit: false
  schema_drift_gate: true
  lineage_propagation_gate: true
  periodic_reconciliation: true
  detector_health_required: true

handling:
  high_risk_external_unknown: RESTRICT_AND_ESCALATE
  low_risk_internal_unknown: BOUNDED_REVIEW
  quarantine_is_restricted_and_expires: true
  preserve_approved_operational_flows: true
  forbid_auto_public_from_null: true

workflow:
  require_owner_and_due_time: true
  evidence_scoped_to_asset_and_field: true
  verify_enforcement_before_closure: true
  reopen_on_schema_or_policy_change: true
  false_positive_requires_approved_reason: true
  exceptions_require_expiry: true

evidence:
  include_discovery_denominators: true
  include_unreachable_sources: true
  no_raw_sensitive_values_in_ticket: true
  include_checked_boundaries: true
  distinguish_suggested_and_approved_labels: true

review_triggers:
  - NEW_DATA_ASSET
  - NEW_FIELD_OR_DYNAMIC_KEY
  - SOURCE_LABEL_CHANGED
  - ETL_OR_CDC_SCHEMA_CHANGED
  - NEW_EXPORT_OR_THIRD_PARTY_FLOW
  - NEW_AI_ANALYTICS_DERIVATIVE
  - RETENTION_OR_DELETION_CHANGE
  - DETECTOR_PERMISSION_OR_HEALTH_FAILURE
  - INCIDENT_OR_CLASSIFICATION_CONFLICT
~~~

### 29.1. YAML does not execute itself

Keys describe desired policy and must be mapped to actual services, data catalogs, gates, permissions, and scan jobs. `NEEDS_REVIEW` is not authorization.

### 29.2. Do not default to fail-open

If an approved label is missing at external egress, do not pass raw payloads through and merely alert afterward. Use safe minimal projections or defer per policy; critical workflows rely on approved degraded plans.

### 29.3. Do not blindly fail-closed on everything

An emergency DR backup still needs protection for unknown data sources without necessarily dropping backup jobs if policy prioritizes recoverability. Handling depends on purpose and sensitivity without relaxing read permissions beyond need.

### 29.4. Config drift

A YAML file stating `metadata_first=true` while scanner code still reads millions of raw records must be caught via effective configuration and permission tests.

## 30. Java/Spring Boot-style: label gate before outbound payloads

### 30.1. Contract DTO

~~~java
record ApprovedOrderStatus(
    String tenantReference,
    String orderReference,
    String statusCode
) {}
~~~

Even `orderReference`/`tenantReference` can be linkable, requiring authorization and recipient checks.

### 30.2. Illustrative gate

~~~java
// Conceptual pseudocode, not a runnable Spring Boot service.
public void publishStatus(
        TrustedActorContext actor, String orderReference) {

    var authorized = orderAccess.requireOrder(
        actor, orderReference, "STATUS_NOTIFICATION");

    var approvedSchema = labelCatalog.requireCurrentFieldset(
        "ORDER_STATUS_EVENT_V2");

    var event = new ApprovedOrderStatus(
        authorized.tenantReference(),
        authorized.orderReference(),
        authorized.statusCode());

    var verdict = outboundPolicy.validate(
        approvedSchema,
        authorized.approvedPurpose(),
        authorized.approvedRecipient(),
        event);

    if (verdict.hasUnknownOrForbiddenFields()) {
        safeFindingService.raise(
            authorized.assetReference(),
            verdict.safeIssueSummary());
        throw new DataClassificationReviewRequiredException();
    }

    eventGateway.publishAuthorized(
        verdict.approvedChannelReference(), event);
}
~~~

### 30.3. Scope of the example

These classes/ports are abstractions; production needs identity/tenant binding, schema versioning, output serialization, headers, outbox, retries, logging, concurrency, and actual broker/gateway tests.

### 30.4. Do not trust labels from HTTP clients

A client sending `x-classification=PUBLIC` does not create an approvedFieldset. Resolve from the authoritative registry per service/resource/field.

### 30.5. Guard actual serialized messages

A clean DTO can still leak raw email through tracing, headers, or SDK defaults. Test bytes at the boundary and scan for safe synthetic markers.

### 30.6. Do not pull production data into tests to verify gates

Use synthetic fixtures with `fake.invalid` recipients, known fields, and nonfunctional fake tokens, verifying that positive status messages still reach authorized test sinks.

## 31. Remediation: from finding to effective label

### 31.1. Standard workflow

~~~mermaid
flowchart TD
    F["Confirmed unlabeled finding"] --> O["Assign accountable owner"]
    O --> C["Determine data category, purpose and source"]
    C --> R["Approve label or valid exemption"]
    R --> U["Update catalog/schema/field policy"]
    U --> P["Propagate labels to copies and derived data"]
    P --> E["Apply masking, access, egress, retention controls"]
    E --> T["Run negative and positive tests"]
    T --> V{"Verified in defined scope?"}
    V -- "No" --> F
    V -- "Yes" --> X["Close with evidence and recheck trigger"]
~~~

### 31.2. Labeling alone is only one step

If a new column containing phone numbers is labeled RESTRICTED, yet an analytics job already exported all rows earlier, **secondary copies** remain. Review data recipients, historical transfers, possible unauthorized access, and deletion/restriction requests.

### 31.3. Update policies alongside the fieldset

Classification labels can trigger:
- Column-/row-level access restrictions.
- Masking/tokenization in UI/reports.
- DLP rules for exports.
- API/consumer allowed fieldsets.
- Retention, deletion, and legal hold scope.
- Logging/telemetry filters.
- Sanitized test dataset generation.
- Third-party contractual purpose checks.

### 31.4. Never choose labels for implementation convenience

If the backend cannot immediately enforce RESTRICTED column-level ACLs, do not label it INTERNAL just to ship on time. Add safeguards/projections/quarantine, owner approval, and risk tracking.

### 31.5. Fix upstream root causes

An ETL transform that drops labels needs its transform contract fixed, not just backfilling one output dataset. Otherwise, the next pipeline run creates unlabeled copies again.

### 31.6. Scoped closure evidence

~~~text
findingRef: DEMO_FINDING_A
owner: ORDERS_DATA_OWNER
classificationDecision: RESTRICTED_PERSONAL
catalogVersion: V3
sourceField: orders.customerExtraInfo
propagatedTargets: warehouse.orders_curated, api.orders_v2
negativeTests: WRONG_ROLE_DENIED, EXPORT_FIELD_EXCLUDED
positiveTests: ORDER_STATUS_STILL_WORKS
historicalCopies: REVIEW_PENDING
closureState: PARTIAL_UNTIL_COPY_REVIEW
~~~

This example **must not be marked fully CLOSED_VERIFIED** while historical copies remain unassessed under policy.

## 32. Historical impact: what to do when a label arrives late

### 32.1. The unlabeled window

Record:
- Field/asset `createdAt` or `firstSeenAt`.
- Time the label should have been attached.
- Time monitoring detected the gap.
- Deployments, ETL jobs, exports, and recipients active during that window.
- Data categories, row/tenant scope, and access paths.
- Any changes in purpose/retention/deletion during that interval.

### 32.2. Do not assume every missing label is a confirmed incident

Missing metadata is a control gap, **not proof that raw data leaked**. Yet if logs show external exports or public objects, run security/privacy incident triage. Distinguish confirmed, likely, possible, and unknown.

### 32.3. Inspect the copy graph

~~~text
Source field
  -> API response
  -> Message topic/retry/DLQ
  -> Data warehouse landing
  -> BI report/export
  -> Test clone
  -> Search/vector index
  -> External SaaS
  -> Logs, backups and snapshots
~~~

Evaluate actual edges supported by lineage/evidence rather than assuming every system received the data—yet do not ignore unobservable paths either.

### 32.4. Remediate within authority

If outside approved purpose, you may need to restrict future transfers, revoke access, handle pending messages, and request recipient cleanup. Define actions per business policy, legal/contractual obligations, and evidence scope.

### 32.5. Historical reclassification must not destroy evidence

When an approved incident/legal hold applies, preserve the exact required scope in a protected store while restricting ordinary access. Never wipe backup chains or forensic records just to hit a green KPI.

### 32.6. Update monitoring rules

After an incident, add regression tests/schema guards for similar field types, transforms, and egress paths rather than only updating one label manually.

## 33. False positives, false negatives, and quality validation

### 33.1. False positive

The detector reports a missing label when the asset actually holds an approved classification in another registry or a valid exemption. Trace catalog references and policy versions; do not silence the whole rule.

### 33.2. False negative

The detector misses a raw credential column because the name `"config"` is absent from heuristics. This is a major hazard when relying solely on keyword scans. Synthetic seeded cases and independent checks help measure it.

### 33.3. Illustrative confusion matrix

| | Ground truth unlabeled | Ground truth labeled/approved exemption |
|---|---:|---:|
| Detector reports finding | True positive | False positive |
| Detector silent | False negative | True negative |

Ground truth must be established by approved sources/reviewers, not by the same detector's output.

### 33.4. Precision, recall, and context

\[
\text{Precision}=\frac{TP}{TP+FP},\qquad
\text{Recall}=\frac{TP}{TP+FN}
\]

High precision avoids alert fatigue; high recall avoids blind spots. You cannot maximize both merely by "raising confidence thresholds"; combine metadata, schemas, lineage, secure content inspection, and human feedback.

### 33.5. Calibration and drift

New data, languages, file types, and schemas differing from training/test fixtures degrade detector performance. Monitor candidate label distributions, rule accuracy, and reviewer overrides without claiming 99% accuracy everywhere.

### 33.6. Synthetic ground truth

Use fake records/fields/headers intentionally missing labels to test detectors. Never use real customer IDs, passwords, or production secrets as seeds just to measure recall.

## 34. Scanner health: zero findings is not safety

### 34.1. Failure modes

- Connector token expired or permissions revoked.
- New source account/project not registered.
- Scan dead-letter queue full, workers stalled.
- Catalog API 429/500 causing partial scans.
- Stale/cached schema snapshots.
- Lost event notifications.
- Content detector failed to load models/rules.
- Timezone/clock skew/lag corrupting reporting windows.
- Scan job exceeded budget and truncated.
- Vendor API does not expose inherited or new feature copies.

### 34.2. Separate health statuses

~~~text
HEALTHY_AND_COMPLETE_WITHIN_SCOPE
HEALTHY_BUT_PARTIAL_SCOPE
SCANNING_IN_PROGRESS
DEGRADED
PERMISSION_DENIED
SOURCE_UNREACHABLE
SCHEMA_STALE
UNKNOWN
~~~

Never convert a scan error into `unlabeled_count=0`.

### 34.3. Heartbeats and known-safe canaries

Place a synthetic fake asset/field intentionally missing a label in an isolated test environment; the detector must create the finding, owner mapping, and alert properly. Keep test data isolated from production subject data.

### 34.4. Observe the pipeline end-to-end

Verify inventory connector → metadata normalization → rule engine → dedup → ticket/alert → owner review. A running process whose ticket sink is down remains a monitoring gap.

### 34.5. Source freshness

Record `lastSuccessfulScanAt`, `inspectedInventoryVersion`, `discoveredAssetCount`, `errorCount`, and partial/capped flags. Warn when freshness breaches approved limits.

### 34.6. Monitoring failures need owners too

A scanner outage is an operational finding for platform/SRE and must never cause unscanned assets to be labeled PUBLIC.

## 35. Comprehensive test suite for Unlabeled data

The table below lists **68 proposed test scenarios** using synthetic data and test accounts; it does not claim execution in a real environment.

| ID | Scenario | Expected outcome |
|---|---|---|
| U01 | New table without asset label | Inventory/finding created |
| U02 | `customerEmail` field missing label | Owner triage, not PUBLIC |
| U03 | Field with approved PUBLIC and evidence | No missing-label alert |
| U04 | Candidate label unreviewed | PENDING not treated as approved |
| U05 | UNKNOWN label at external export | Safe block/defer |
| U06 | Null label in runtime policy | Does not fail-open as public |
| U07 | Invalid label value | INVALID_LABEL finding |
| U08 | Active approved exemption | Handled per exception scope |
| U09 | Expired exemption | Reopen/review |
| U10 | Catalog label stale after schema change | LABEL_STALE finding |
| U11 | ETL drops label on field rename | LABEL_LOST finding |
| U12 | Source RESTRICTED, target auto PUBLIC | Conflict, not downgrade |
| U13 | Two catalog sources conflict | Precedence/review |
| U14 | Client sends `classification=PUBLIC` | Not authoritative |
| U15 | Schema adds `customerTaxId` | Unknown-field CI gate |
| U16 | New nested JSON contact field | Dynamic field detection |
| U17 | Uploaded CSV lacks classification tag | Restricted review |
| U18 | Older object version lacks label | Version-aware inventory |
| U19 | Public share link to unlabeled object | Exposure triage |
| U20 | SQL `SELECT *` auto-adds field | Egress contract fail |
| U21 | Kafka payload field unlabeled | Producer fieldset gate |
| U22 | Kafka header/key contains raw marker | Metadata scan |
| U23 | CDC before-image lacks label lineage | Source propagation review |
| U24 | Consumer handler drops after poll | Not counted as preventing disclosure |
| U25 | Warehouse raw landing loses label | Restricted staging |
| U26 | BI aggregate group of one person | Disclosure review |
| U27 | Unclassified vector embedding | Derived class review |
| U28 | AI summary provider outside approved scope | Recipient/purpose review |
| U29 | Log event contains unclassified raw JSON | Logging finding |
| U30 | Scanner log contains raw marker | Scanner self-leak test fail |
| U31 | General ticket attaches raw screenshot | Safe evidence gate |
| U32 | Test DB named FAKE yet cloned from prod | Provenance/classification fail |
| U33 | Approved synthetic fixture | Proper label/exemption |
| U34 | Unclassified support attachment | Restricted case review |
| U35 | External SaaS upload missing purpose | Block/review |
| U36 | Uninspectable provider internal backup | UNKNOWN/ATTESTED |
| U37 | Source label updated, cache still stale | Propagation check |
| U38 | Label fixed yet historical export remains | Copy review pending |
| U39 | Runtime policy READ_ALL when label unknown | Authorization fail |
| U40 | Runtime fail-closed breaks status notifications | Positive functional fail |
| U41 | Recovery backup contains unknown fields | Protect as source/DR policy |
| U42 | Scanner connector loses token | Health alert, not zero findings |
| U43 | Partial scan truncated | Coverage explicitly partial |
| U44 | New source account absent from inventory | Discovery gap |
| U45 | Duplicate scans of same field | Dedup, retain observations |
| U46 | Owner leaves organization | Fallback/transfer ownership |
| U47 | Owner sets INTERNAL to silence alerts | Review authority gate |
| U48 | False positive with approved exemption | Reviewed suppression |
| U49 | Broad wildcard suppression | Policy rejects |
| U50 | Synthetic unlabeled canary creates no finding | Detector health fail |
| U51 | Safe canary finding reaches ticket | End-to-end monitoring pass |
| U52 | Metrics label contains raw email | Metric minimization fail |
| U53 | Catalog stale yet dashboard says 100% | Coverage calculation fail |
| U54 | Missing 30 unreachable provider fields | Report out-of-scope/unverified |
| U55 | New schema deployed without CI review | Runtime drift catches |
| U56 | Old data already sent during unlabeled window | Historical assessment |
| U57 | Secret marker in outbound SDK error | Failure path test fail |
| U58 | Legal hold scoped record | Preservation not public access |
| U59 | Subject deletion while label pending | Restrict/coordinate lifecycle |
| U60 | Classifier high confidence yet wrong | Human/ground-truth review |
| U61 | NER misses rare free-text identifier | Recall test/report limitation |
| U62 | Scan samples too few rows | No universal clean claim |
| U63 | Approved status event, no sensitive fields | Positive delivery success |
| U64 | Approved sanitized test dataset with valid FK | Positive privacy/fidelity |
| U65 | Source restored from old snapshot | Reconcile labels/restrictions |
| U66 | Content scan triggers external SaaS call | Approved recipient/purpose required |
| U67 | Unlabeled temp export survives job failure | Cleanup/retention review |
| U68 | New topic without catalog owner | Inventory/owner assignment finding |

### 35.1. Test catalog coverage before detection

If a scanner sees only 50 fields when the source has 60, a test saying "all 50 are labeled" does not prove coverage. Assert inventory equality/known-gap flags against a synthetic source manifest.

### 35.2. Test layers individually

Metadata discovery, schema/lineage, content detectors, label approval, enforcement, alerting, and lifecycle require both isolated and integrated tests. A mock detector always returning a finding does not verify source connectors work.

### 35.3. Test positive cases

The system must allow approved workloads/fields and valid backup/recovery to function. Do not turn "deny everything" into the optimal security result if business operations cannot run.

### 35.4. Boundary-specific evidence

Each test records source/connector/policy/schema versions, target/environment, expected finding, observed behavior, fixture, and limitations. Do not infer from a synthetic DB test that provider internal backups are proven.

## 36. Gherkin: missing-label detection and data safety

~~~gherkin
Feature: Unlabeled data is discovered, controlled, and reviewed

  Scenario: New unclassified database field produces a finding
    Given an approved database asset exists with a reviewed schema
    And a new synthetic field has no authoritative classification
    When schema discovery and reconciliation run
    Then an unlabeled-field finding is created for that field
    And the field is not automatically classified as public

  Scenario: Client-supplied public label cannot override catalog
    Given an API field is classified restricted by the catalog
    When a request claims its classification is public
    Then the server uses authoritative metadata
    And the client claim does not expand disclosure permissions

  Scenario: An external event cannot silently include an unknown field
    Given an approved event contract includes orderRef and status
    When the producer introduces synthetic customerTaxId
    Then the new field requires review before external delivery
    And the authorized test consumer receives no unknown field bytes

  Scenario: A derived data copy preserves its source restrictions
    Given a synthetic source field has a restricted label
    When an ETL job copies and renames the field
    Then the destination retains appropriate classification
    Or the pipeline raises a label-propagation finding

  Scenario: Missing scanner permissions cannot produce a false green report
    Given the metadata connector lacks permission to inspect a source
    When the monitoring cycle runs
    Then the source is reported unreachable or partially observed
    And the result is not presented as zero unlabeled data

  Scenario: A safe canary proves monitoring is operational
    Given an isolated synthetic asset deliberately has no label
    When the scheduled metadata scanner runs
    Then a finding reaches the approved test alert sink
    And the detector health indicator records the observation

  Scenario: A label approval alone does not close a risky finding
    Given a new restricted field was previously exported to analytics
    When a data owner approves the restricted label
    Then downstream copies and access paths require review
    Before the finding is marked fully verified

  Scenario: A reviewed exemption is not a public-data classification
    Given a synthetic test-only field has a bounded exemption
    When label reconciliation runs
    Then the exemption is applied only in its approved scope
    And the field is not automatically treated as public for export

  Scenario: Authorized workflow remains functional
    Given a valid order status field is approved for notification
    When an order status event is published
    Then the approved minimal event reaches the test consumer
    And no unrelated raw customer field is transmitted

  Scenario: Old restore cannot reopen unsafe use
    Given a backup contains an old unlabeled sensitive field
    And the current policy classifies it as restricted
    When the backup is restored into an isolated test environment
    Then current labels, access policies, and restrictions are applied
    Before serving or external exports are enabled
~~~

### 36.1. Gherkin is not implementation

Given/When/Then steps must wire to actual source discovery, catalog APIs, rules, event gateways, ticket sinks, test DBs, and restore harnesses. Scripts asserting "Then alert raised" without checking the actual sink do not prove monitoring works.

### 36.2. Do not seed real customer leaks

Canaries must use fake data, `fake.invalid` recipients, and nonfunctional secrets. Never copy production PII to staging to test classifiers.

### 36.3. Separate visible results from provider internals

Gherkin verifies only observable test assets/sinks; provider-managed backups or offline recipients require explicit contracts/attestations/UNKNOWNs.

## 37. JUnit/Spring Boot-style test harness

### 37.1. Missing label blocks unsafe export

~~~java
// Conceptual JUnit-style pseudocode with project-specific ports.
@Test
void unknownFieldCannotReachExternalRecipient() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var payload = SyntheticOrder.withUnlabeledField(
        "FAKE_NEW_PRIVATE_MARKER_A");

    assertThatThrownBy(() ->
        externalGateway.exportOrder(actor, payload))
        .isInstanceOf(DataClassificationReviewRequiredException.class);

    assertThat(fakeProvider.receivedRequests()).isEmpty();
    assertThat(findingRecorder.hasUnlabeledFieldFinding()).isTrue();
}
~~~

### 37.2. Canary demonstrates detector health

~~~java
@Test
void unlabeledCanaryReachesApprovedAlertSink() {
    testSourceCatalog.seedUnlabeledSyntheticField(
        "DEMO_CANARY_FIELD");

    monitoringJob.runSingleTestCycle();

    assertThat(metadataConnector.probeSucceeded()).isTrue();
    assertThat(alertSink.receivedFindingFor(
        "DEMO_CANARY_FIELD")).isTrue();
}
~~~

This is pseudocode, not compile-ready. Test real connectors/jobs/sinks rather than letting mocks return true unconditionally.

### 37.3. Mislabel conflict remains restricted

~~~java
@Test
void publicTagCannotDowngradeRestrictedCatalogLabel() {
    var asset = SyntheticAsset.withTag("PUBLIC");
    approvedCatalog.setLabel(
        asset.reference(), "RESTRICTED_PERSONAL");

    var verdict = reconciliation.check(asset);

    assertThat(verdict.isConflict()).isTrue();
    assertThat(egressGateway.canPublishToPublic(asset)).isFalse();
}
~~~

### 37.4. Avoid scanner self-leaks

~~~java
@Test
void findingLogsContainNoSyntheticSecret() {
    contentScanner.scanSyntheticFixture(
        "FAKE_TEST_SECRET_NOT_VALID");

    assertThat(auditSink.safeHeartbeatObserved()).isTrue();
    assertThat(auditSink.capturedText())
        .doesNotContain("FAKE_TEST_SECRET_NOT_VALID");
    assertThat(findingsRepository.hasSafeMetadataResult()).isTrue();
}
~~~

### 37.5. Positive workflow

~~~java
@Test
void approvedStatusFieldRemainsPublishable() {
    var actor = SyntheticActor.forTenant("DEMO_TENANT_A");
    var event = SyntheticOrderStatus.approved();

    outboundService.sendStatus(actor, event);

    assertThat(fakeProvider.approvedStatusMessages()).hasSize(1);
    assertThat(fakeProvider.containsForbiddenFields()).isFalse();
}
~~~

### 37.6. Limits

Mock-based tests do not prove vendor DLP detection, read-replica security, cloud object versions, or provider backups. Add integration tests per actual source/backend version and report real test coverage.

## 38. CI/CD: checking labels before schema and feature releases

### 38.1. When should gates run?

| Change | Check |
|---|---|
| Add database column | Classification, owner, purpose |
| Rename column/JSON path | Lineage and label propagation |
| Add API DTO field | Field allowlist, recipient scope |
| Add event schema/header/key | New data type/classification |
| Add object export | File labeling and lifecycle |
| Add ETL destination | Derived class/access/copy inventory |
| Add third-party SaaS feature | Purpose/recipient terms |
| Add AI/vector index | Source sensitivity and outputs |
| Update SDK/logging | Raw capture and metadata |
| New test dataset | Synthetic/provenance |
| New cloud region/account | Independent discovery coverage |
| Retention/deletion change | Copies and restore behavior |
| Policy label reclassification | Legacy target re-review |
| Detector rule update | Precision/recall regression |

### 38.2. CI flow

~~~mermaid
flowchart LR
    P["Schema/API/dataflow change"] --> I["Data asset and field diff"]
    I --> L["Classify new fields and owner"]
    L --> C["Check purpose and lineage"]
    C --> T["Synthetic privacy + functionality tests"]
    T --> G{"All required gates passed?"}
    G -- "No / unknown high risk" --> X["Block release or approved exception"]
    G -- "Yes" --> R["Deploy controlled"]
    R --> M["Runtime discovery and drift alerts"]
~~~

### 38.3. Do not rely solely on repository annotations

Manual SQL, cloud console uploads, new SaaS feature toggles, or dynamic events can occur outside code review. Runtime discovery and periodic reconciliation remain necessary.

### 38.4. Test failure paths

An exporter may drop extra fields on the happy path yet log the full request on a provider 500. CI should test timeouts, errors, invalid schemas, retries, and DLQs—not just DTO serialization.

### 38.5. Connector failures must not turn CI green

If the catalog is unavailable, policy should fail/defer risk-sensitive changes or apply an approved cached schema under clear limits. Never auto-assume no unlabeled data.

## 39. Periodic monitoring runbook

### 39.1. Start of cycle

1. Confirm scope of accounts, regions, environments, and source types.
2. Check connector health, credentials, last success, and lag.
3. Verify end-to-end synthetic canary if available.
4. Reconcile independent discovery against catalog inventory.
5. Find unknown/unlabeled/invalid/stale/missing-owner assets.
6. Find label loss across lineage and new copies.
7. Deduplicate/aggregate findings by root cause.
8. Triage risk, exposure, recipient, and purpose.
9. Assign owner, review deadline, and safe interim controls.
10. Track remediation, propagation, and tests.
11. Publish dashboard with denominator/known unknowns.
12. Escalate scanner outages and overdue high-risk cases.

### 39.2. When a new field is detected

Do not reflexively scan the full table. Check schema, data owner, and approved purpose; when metadata is insufficient, run protected bounded content inspection. Assign candidate/review rather than defaulting to PUBLIC.

### 39.3. When the owner is unresponsive

Use fallback owner/escalation, restrict high-risk exports, and record the decision. Do not switch to EXEMPT merely to avoid an SLO breach.

### 39.4. When a source is unreachable

Retain the last known state with a timestamp and mark coverage degraded/UNKNOWN. Do not report "no findings today" as a clean pass.

### 39.5. After remediation

Verify catalog version, runtime policy, source/copy labels, approved test outcomes, historical exposure/copy assessments, and planned recheck triggers. Close the finding strictly within the verified scope.

## 40. Incident runbook: unlabeled data escapes scope

### 40.1. High-level signals

- Unclassified field containing an active credential was sent to a provider.
- Unlabeled export object was made public or downloaded.
- Unclassified new API field leaked to another tenant.
- Warehouse/AI model ingested data outside approved purpose.
- Logs/telemetry captured raw personal data due to a bypassed labeling gate.
- Label propagation failed, leaving a topic carrying restricted content tagged PUBLIC.

### 40.2. Containment

1. Identify source, data categories, asset/field version, and time range.
2. Block unsafe egress/public sharing and jobs continuing to create copies, weighing business continuity.
3. Revoke/rotate active secrets if potentially exposed.
4. Determine verified accessed tenants/records/recipients from audit evidence without guessing.
5. Inventory downstream copies: broker, DLQ, warehouse, SaaS, search, logs, snapshots, exports.
6. Preserve minimal evidence; do not paste raw samples into general incident chats.
7. Security/privacy/legal/business teams determine contextual obligations.
8. Fix authoritative labels, fieldsets, runtime policies, and pipeline root causes.
9. Apply per-target restrictions/deletions within scope while preserving valid holds.
10. Run synthetic regressions and actual boundary tests before re-enabling.
11. Report confirmed/suspected/unverified exposure, timeline, residual copies, and owners.

### 40.3. Do not merely change the label after an incident

If raw payloads reached a partner, adding a RESTRICTED tag on the primary DB does not erase past disclosures or recipient logs. Follow up via contracts/lifecycle and incident handling.

### 40.4. Authority-based incident classification

Do not automatically conclude an unlabeled finding requires regulator notification; obligations depend on the data, actual facts, applicable frameworks, and deadlines. Investigate with authorized teams.

### 40.5. Learn from root causes

Add controls before data creation/egress, improve detector health, independent inventory, rule tests, and team workflows. Do not just raise alert thresholds to quiet noise without fixing the issue.

## 41. Data labels and retention, deletion, and restore

### 41.1. Labels inform retention but do not decide everything

Classification can feed into retention, masking, and access. Yet two RESTRICTED datasets can have **different purposes and retention anchors**. Do not force the same TTL onto every RESTRICTED field when obligations or purposes differ.

### 41.2. Unlabeled data must not be kept indefinitely

Unclassified data already sitting in logs, exports, or test copies requires interim restrictions and a **review/cleanup path**. Never use UNKNOWN to postpone retention decisions indefinitely.

### 41.3. Deleting sources and copies

A valid subject deletion request may need propagation across databases, caches, search, data lakes, warehouses, CDNs, AI-derived indexes, providers/SaaS, and backups within scope. Missing labels make inventory and lineage even more critical to avoid missing sinks.

### 41.4. Restoring historical snapshots

~~~mermaid
flowchart TD
    B["Historical backup containing old label state"] --> R["Isolated restore"]
    C["Current label, restriction, IAM and retention catalog"] --> G["Reconciliation gate"]
    R --> G
    G --> L["Apply latest approved classifications"]
    L --> P["Reapply resource/field restrictions and purge rules"]
    P --> V["Synthetic negative and positive tests"]
    V --> S["Controlled serving/egress enablement"]
~~~

### 41.5. Never treat old backup labels as authoritative

Restoring an old catalog/DB can resurrect a PUBLIC label on a field currently classified RESTRICTED, and revive revoked credentials/records. Current authoritative policy must apply before serving or exports open.

### 41.6. Distinguish deletion from labeling

Deleting label metadata does not delete bytes. An SQL DELETE does not prove WAL/snapshots/remote copies were physically erased. Report evidence per target and backend capability.

### 41.7. Legal holds

When an approved preservation obligation applies, retain the exact case/data scope with restricted ordinary use. Do not delete evidence violating a hold, nor use a hold to let everyone read unclassified data.

### 41.8. Deletion evidence

~~~text
AssetRef
Source/Copy lineage
Approved request and authority
Active read restriction outcome
Primary delete/cleanup status
Downstream targets and acknowledgments
Backup/DR residual window
Legal hold status
Unknown recipients/unverified copies
EvidenceRef and policy version
~~~

Do not include raw subject data in general cleanup reports.

## 42. Case study: unlabeled new column leaks into ETL and APIs

### 42.1. Context

A multi-tenant ordering platform uses a PostgreSQL-like Orders DB, Spring Boot API, Kafka-style event bus, analytics warehouse, cloud object storage, search index, and third-party notification service.

The product team adds `customerContactPreferenceDetails` to support order fulfillment. The field is free-text/JSON holding contact details and occasionally sensitive notes.

### 42.2. Pre-incident design

~~~text
Orders DB:
  orderRef: INTERNAL_LINKABLE
  status: INTERNAL
  customerEmail: RESTRICTED_PERSONAL
  customerContactPreferenceDetails: [NO LABEL]

API:
  OrderDto generated from full entity

Kafka:
  ORDER_UPDATED includes full OrderDto

ETL:
  SELECT * from orders into raw warehouse

Analytics:
  dashboard query and CSV export

Telemetry:
  logs full request body on errors
~~~

### 42.3. Layer-by-layer emerging risks

1. Catalog lacks the new field, so DLP lacks rules.
2. Generic serializer puts the field into API responses.
3. Event producer publishes the field to every consumer on the shared topic.
4. ETL automatically copies the column to warehouse landing.
5. CSV export can send it to analysts outside approved purpose.
6. Error paths can write the field into log collectors.
7. Periodic production-derived test datasets copy the field unsanitized.
8. Cloud object versions/backups retain the data even after the UI is fixed.

### 42.4. Hypothetical timeline

~~~text
T1: Developer adds free-text field in a migration.
T2: Schema change deploys without field classification.
T3: Runtime discovery sees new field and raises finding.
T4: Data governance identifies RESTRICTED_PERSONAL content.
T5: API/ETL egress are restricted, root cause examined.
T6: Source label approved; projections and propagation fixed.
T7: Historical copies/exports reviewed.
T8: Synthetic regression and operational tests pass.
T9: Finding closed only to the verified scope.
~~~

### 42.5. Detection design

~~~mermaid
flowchart TD
    A["DB migration adds new field"] --> D["Schema diff detector"]
    A --> P["API and ETL actual outputs"]
    D --> F["UNLABELED_NEW_FIELD finding"]
    F --> O["Order data owner + security review"]
    O --> C["Approved classification and purpose"]
    C --> S["Minimal DTO and ETL projection"]
    S --> V["Source, API, warehouse, log verification"]
    P --> H["Historical copy impact analysis"]
    H --> V
    V --> X["Scoped closure or residual backlog"]
~~~

### 42.6. Immediate containment

You do not necessarily have to drop the production table. Temporarily block external exports/new fields in serializers, apply field-level permissions, lock down the landing zone, and prevent logging per runtime needs and owner authority.

### 42.7. Source-side remediation

Before:

~~~java
// Anti-pattern: sends any newly added field automatically.
return ResponseEntity.ok(orderEntity);
~~~

After, illustrative:

~~~java
record OrderStatusResponse(
    String orderReference,
    String statusCode
) {}

public OrderStatusResponse toApprovedStatus(Order order) {
    return new OrderStatusResponse(
        order.reference(), order.statusCode());
}
~~~

This illustrative snippet omits full authorization implementation. The backend still must verify current tenant/resource/purpose and outgoing headers/logs.

### 42.8. ETL remediation

Before:

~~~sql
-- Dangerous for reviewed analytics contract:
SELECT * FROM orders;
~~~

After:

~~~sql
-- Approved projection for status KPI preparation.
SELECT
    order_status,
    product_group,
    DATE_TRUNC('day', placed_at) AS day_bucket
FROM orders
WHERE placed_at >= :approved_start
  AND placed_at < :approved_end;
~~~

Output may still be linkable via small groups; aggregation/disclosure review is separate. Do not send raw rows to public analytics merely because email was omitted.

### 42.9. Tests

- Source catalog holds approved label matching schema version.
- DTO actual bytes exclude the synthetic free-text marker.
- Kafka/CDC topics match fieldset and recipients.
- ETL raw landing enforces restricted classification/cleanup.
- Warehouse views do not auto-export the field.
- Log sink is active and free of synthetic secret markers.
- Old exports reviewed with known recipients.
- Approved order status workflow keeps working.
- Restoring old snapshots reconciles current labels/permissions.

### 42.10. Incident conclusion

An UNLABELED finding is a confirmed control gap. If evidence shows the field was sent to a third party outside approved purpose, handle it as an incident accordingly. Without evidence of external transfer, do not declare a breach—yet record unknowns and uninspected paths.

## 43. Difficult cases and handling decisions

### 43.1. Asset-level labeled dataset with unlabeled fields

An asset-level RESTRICTED label can act as a conservative table-wide guard, yet field-level governance mapping remains incomplete. Do not report 100% field coverage just because an asset tag exists.

### 43.2. Valid PUBLIC data out of sync in catalog

Metadata discovery sees NULL due to an API cache. Verify authoritative source/policy version, fix connector lag and false positives; do not mark CLOSED until the real source holds the label.

### 43.3. "Anonymized" data from vendors

If a vendor de-identified a dataset, understand the method, linkability, re-identification obligations, and output recipients. Never assign PUBLIC based solely on an unverified marketing self-attestation.

### 43.4. Data in immutable storage

An immutable backup containing an unclassified field may not allow row-by-row edits. Label the source/backup set and current recovery policy, restrict restores/usage, and document evidence within backend capabilities.

### 43.5. Label taxonomy changes

An organization renames INTERNAL_CONFIDENTIAL to RESTRICTED_INTERNAL. Label migration must preserve meaning, permissions, lineage, and audit; never turn an invalid enum into PUBLIC.

### 43.6. Legacy unmanaged datasets

Unowned and lacking metadata for years. Start with independent discovery and risk triage, apply quarantine/export restrictions as needed, find owners/retention, and consider deletion if purpose ended and authority permits.

### 43.7. Long-lived AI/ML training corpora

Corpora may hold unlabeled sources and embeddings/derived artifacts lacking lineage tracking. Simply tagging the training manifest does not mean the model lacks the data. Run processing purpose/copy reviews and feasible remediation.

### 43.8. Authoritative label lost on rename

A migration renames `user_email` to `contact_primary` without preserving field mappings. Type/value similarity can suggest lineage; verify it and avoid auto-lowering classification.

### 43.9. Monitoring scans when source denies permissions

Use provider metadata/assurance if available; document unreachable scope, risk, owner, and compensating controls. Never bypass permissions with shared credentials or unapproved raw exports.

### 43.10. New alert on data that may not need to exist

Rather than only classifying, ask **why the field is collected and retained**. If unnecessary, remove collection, delete scoped data/copies, and shrink classification burden under retention/authorization policies.

## 44. Common mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| NULL label means PUBLIC | Fail-open disclosure | Unknown-risk policy |
| Computing coverage from catalog alone | Forgets shadow assets | Independent discovery |
| Measuring only labeled tables | New fields stay missing | Field-level coverage |
| Failed scan treated as 0 findings | False green | Connector health status |
| Relying only on column names | Misses JSON/free text | Metadata + protected detection |
| Scanning all raw records needlessly | Creates new data copies | Metadata-first, bounded sampling |
| Sending samples to arbitrary AI | New third-party transfer | Approved classifier/purpose |
| High ML confidence = authoritative | Misclassification | Calibration/review |
| Using a detector as its own ground truth | Fake metrics | Independent labeled fixtures |
| Treating all JSON `metadata.*` as INTERNAL | Hidden sensitive fields | Dynamic path/schema guards |
| Tagging everything INTERNAL to meet KPIs | Under-protection | Owner/class reviews |
| Auto PUBLIC for aggregate data | Inference | Disclosure analysis |
| Tokenized data is always public | Mapping/linkage | Context-aware classification |
| Asset label suffices for all fields | New fields unchecked | Multi-granularity catalog |
| UI masking means clean source | Backend raw persists | Source/copy controls |
| Adding label erases past leaks | Historical copies remain | Impact assessment |
| Tagging current file version covers all versions | Old copies unlabeled | Version-aware inventory |
| Kafka consumer filtering after poll is safe | Raw bytes reached consumer | Pre-delivery projection |
| DLP scan PASS means no PII | False negatives | Coverage and limitations |
| Tests use production secrets | Leak created while testing | Synthetic canaries |
| Alerts contain real emails | Monitoring self-leak | Safe finding references |
| Metric labels use `customerId` | PII/cardinality | Service/category labels |
| Shared `READ_ALL` scanner account | Large blast radius | Least-privilege sampling |
| Unbounded exemptions | Permanent policy bypass | Scoped expiry and owner |
| Scanner process heartbeat suffices | Ticket sink may be dead | End-to-end canary |
| Fixing label only on source | Derived copies stay wrong | Propagate/verify |
| Bad public export ignoring past recipients | Missed impact | Timeline/copy graph |
| Dropping column means backups clean | WAL/snapshots remain | Backend-aware lifecycle |
| Restore trusts old catalog | Reopens revoked rights | Current policy reconciliation |
| Assigning severity by label alone | Misses exposure context | Risk dimensions |
| Closing ticket when owner enters label | Enforcement unfixed | Test-based closure |
| 100% dashboard means whole company clean | Unknown sources | Denominators and gaps |
| Silencing noisy rules | Blind spots | Dedup/root cause |
| Dropping unowned findings | Orphans persist | Fallback/escalation |
| Security-only ownership | Business purpose missing | Data owner involvement |
| CI PASS so skip runtime scans | Manual edits/dynamic data | Periodic reconciliation |
| Provider has DPA so labels complete | Contract is not inventory | Service-specific evidence |

## 45. Hands-on lab: building an unlabeled-data monitoring pipeline

**Scenario:** A learning-commerce platform runs Orders DB, Customers, a PostgreSQL-like warehouse, object storage, Kafka-style topics, Spring Boot APIs, monitoring/APM, CI test artifacts, CRM SaaS, and AI support.

### 45.1. Tasks

1. Identify in-scope assets/fields/copies requiring labels.
2. Define taxonomy distinguishing UNLABELED, UNKNOWN, STALE, LOST, MISLABELED, and EXEMPT.
3. Build discovery inventory independent of the label catalog.
4. Assign owners/fallback owners for DB, API, broker, object, and SaaS.
5. Design source schema diff for new field `customerTaxId`.
6. Build label propagation contract from DB to warehouse/CDC.
7. Design controlled content inspection for new JSON/text.
8. Identify failure modes causing false zero findings.
9. Build a synthetic canary and end-to-end alert test.
10. Design a safe finding payload without raw contacts/secrets.
11. Assign priority tiers for public objects, internal staging, and backups.
12. Model finding lifecycle, review, and exception expiry.
13. Write SQL queries for inventory, field labels, and findings.
14. Write YAML monitoring policy and unknown-field egress rules.
15. Add tests for client-supplied PUBLIC headers and fake secrets.
16. Add positive tests confirming legitimate status notifications still work.
17. Address retention/deletion of originals and derived copies.
18. Propose how to audit historical exports during the unlabeled window.
19. Build a dashboard showing denominators, unreachable sources, and SLOs.
20. Write an incident runbook for unclassified raw data sent to the CRM vendor.

### 45.2. Suggested solution outline

~~~text
Monitoring scope:
  db columns, dynamic JSON, API fields, event schemas, object files
  ETL landing, warehouse, logs, test artifacts, derived copies

Discovery:
  metadata-first from independently listed sources
  reconcile against authoritative field catalog
  content inspection only by approved scoped job

Finding:
  assetRef + fieldPath + policyVersion
  status = CONFIRMED_UNLABELED
  owner = relevant data owner
  risk = source class suspicion + exposure/recipient
  evidence = safe metadata and checked boundaries

Handling:
  unknown field cannot silently enter external payload
  approved business status event still works
  prior copies reviewed when sensitive label discovered

Validation:
  synthetic detector canary
  test wrong public downgrade
  test schema drift, headers/logs, ETL propagation
  audit no raw marker, verify collector activated

Reporting:
  field coverage over actual discovered fields
  separate unreachable sources and unknowns
  track time-to-detect, owner, remediation, recurrence
~~~

### 45.3. Acceptance criteria

- Never treats missing labels as PUBLIC.
- Distinguishes suggested labels from authoritative labels.
- Trustworthy coverage denominators with source health and unknowns.
- Scanners create no additional raw data leaks.
- Detection covers schemas, lineage, runtime, and copies.
- Owners, triage, restrictions, and closure tests are in place.
- Both positive and negative paths are observed.
- Retention/deletion/restore do not drop data lifecycle steps.
- Audits and dashboards reflect actual limitations honestly.

## 46. Unlabeled-data monitoring implementation checklist

- [ ] Defined units of asset, field, record group, and copy requiring labels.
- [ ] Taxonomy distinguishes UNLABELED, UNKNOWN, STALE, LOST, and MISLABELED.
- [ ] Never defaults missing labels to PUBLIC.
- [ ] Data classification and data owners serve as authoritative sources.
- [ ] Detector candidate labels do not auto-become approved.
- [ ] Valid exemptions carry scope, owner, and review date.
- [ ] Independent inventory discovery exists rather than querying catalog alone.
- [ ] Asset/field coverage uses clear denominators.
- [ ] Unreachable/unscanned sources are reported explicitly.
- [ ] Scanner health and last successful scans are monitored.
- [ ] End-to-end synthetic canary/activation checks exist.
- [ ] Metadata-first precedes raw content scanning.
- [ ] Content sampling has authority, scope, budgets, and protected execution.
- [ ] Raw samples are never sent to unapproved AI/third parties.
- [ ] Logs, metrics, and tickets contain no raw personal data/secrets.
- [ ] Detection covers new schema/JSON/nested fields.
- [ ] CI validates data field annotations and purpose mappings.
- [ ] Runtime discovery catches manual/dynamic changes bypassing CI.
- [ ] Outbound APIs/messages use only approved fieldsets.
- [ ] Broker tenant/consumer scopes are enforced prior to raw delivery.
- [ ] Headers, topic keys, and tracing baggage are also inspected.
- [ ] Data retains accurate labels across CDC/ETL/warehouse.
- [ ] Copies, exports, files, logs, and backups carry lineage/classification.
- [ ] Derived AI/analytics data never defaults to PUBLIC.
- [ ] Staging/test data carries provenance and follows synthetic-first.
- [ ] Provider-managed copies note visibility/attestation limits.
- [ ] Severity combines data class, exposure, and recipients.
- [ ] Findings deduplicate while preserving affected scope.
- [ ] Every finding has owner/fallback, priority, deadline, and state.
- [ ] High-risk unknown egress enforces safe restriction/deferral.
- [ ] Never auto-labels INTERNAL just to reduce alert volume.
- [ ] Label fixes trigger access/masking/retention updates.
- [ ] Late labels trigger copy-history impact reviews.
- [ ] Tests cover label conflicts/downgrades and invalid values.
- [ ] Tests cover scanner 403/unreachable/partial scans.
- [ ] Precision/recall checked on independent synthetic ground truth.
- [ ] False-positive suppressions carry owner, scope, and expiry.
- [ ] Positive tests exist for legitimate workflows.
- [ ] Findings close only after verifying enforcement/propagation when needed.
- [ ] Retention/deletion for unknown data is never abandoned.
- [ ] Restores apply current authoritative labels/restrictions.
- [ ] Legal holds are not misread as general-use permission.
- [ ] Audit evidence states scope, checked sinks, and gaps.
- [ ] Dashboards present denominators/connector health.
- [ ] Incident runbook covers external leaks and secret rotation.
- [ ] Owners validate label/policy validity after schema changes.
- [ ] When data is no longer needed, consider stopping collection/valid deletion.
- [ ] Never treat technical write PASS as full content/security QA.

## 47. Summary

**Unlabeled data** is a vital signal of the **gap between actual data assets and verified classification/governance**. Missing labels can appear in new database fields, dynamic JSON, API/message schemas, logs, ETL, object storage, test artifacts, SaaS, backups, and representations generated by analytics/AI.

Ten takeaways to remember:

1. **Missing label does not mean public.** Mark UNKNOWN/REVIEW_REQUIRED and apply risk-appropriate controls.
2. **Define the right denominator.** Measure coverage against actual discovery, not only an already labeled catalog.
3. **Metadata-first, authorized content scanning.** Scanners must never become unbounded raw copying engines.
4. **Catch schema drift early.** New fields must not silently enter APIs/ETL/CDC/third parties.
5. **Labels must follow data across lineage.** Copies, views, exports, embeddings, and backups do not lose obligations.
6. **Monitor scanner health too.** Zero findings during connector failures proves nothing about safety.
7. **Triage by exposure and purpose.** An unlabeled public export differs from an exempted internal synthetic field.
8. **Fix root causes and verify.** Tagging alone is insufficient if permissions, egress, or historical copies remain wrong.
9. **Measure quality, not just label counts.** Precision/recall, detection lag, open risk, recurrence, checked sinks, and unknowns all matter.
10. **Continuous lifecycle.** Retention, deletion, legal holds, restores, and recipient permissions must reconcile with current classification.

**Remember:** When encountering an unlabeled dataset or field, do not simply ask **"Can we just tag it INTERNAL?"** Instead ask: **"Where did this data originate, who owns it and for what purpose, why is a valid label missing, who received copies, which policies are failing open, can detectors truly observe it, and what evidence verifies remediation took effect?"** Effective monitoring turns those answers into **inventory, continuous detection, owner reviews, safe restrictions, label propagation, lifecycle controls, and scoped evidence**—not just a green statistics table.
