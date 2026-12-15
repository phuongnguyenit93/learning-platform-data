# Classification coverage

In the **Monitoring** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module, **Classification coverage** is the set of metrics, evidence, and monitoring processes that indicate **which in-scope data assets, fields, or copies have been identified, assigned a valid classification label, verified as sufficiently fresh, and had appropriate controls applied**, while also showing what is **undiscovered, unclassified, uncertain, stale, or unobservable**.

The module's goal is to design **data classification and minimization** policies across inventory, labeling, defining intended use, sharing scope, masking, collection limitation, retention, data deletion, and protecting logs, copies, and test data. Therefore, coverage is not a decorative number on a dashboard. It is a **signal of how well data is understood and controlled across its lifecycle**: a labeled source database whose API returns raw contact data to a vendor, or a labeled warehouse whose backups/CI exports have not been inventoried, are gaps that a "100% datasets tagged" metric easily obscures.

For example, a team reports "100% of tables classified" because all 30 main tables have a classification attribute. After a change, a new event topic contains an unlabeled `recipientPhone`, an S3 object containing customer CSVs is missing from the data catalog, and Log Analytics automatically captures `supportNote`. The 100% metric based on 30 tables **remains accurate under the old count**, but does not reflect the actual scope. A good monitoring system must state the **denominator, inventory source, counting unit, evidence freshness, confidence, unscanned channels, and link to enforcement**.

> **Core principle:** **"Labeled" differs from "correctly classified," "inventoried" differs from "covered," and "classified" differs from "access/retention controls enforced."** Every coverage result must answer: **Within what scope? At what point in time? Under which policy version? On what measurement unit? How many Unknown/unobservable sources exist? What evidence confirms the result?**

Field names, data labels, dashboards, code examples, SLOs, thresholds, and retention references in this lesson are **illustrative**, not an organization's policy or universal legal requirement. In practice, sources must be taken from catalogs, owners, and authoritative regulations.

## 1. Learning objectives

After this lesson, learners can:

1. Define classification coverage by **asset, dataset, table, column, field, record, object, document, event, API, copy, and data flow**.
2. Distinguish **inventory coverage, label assignment coverage, valid/verified classification coverage, field completeness, policy enforcement coverage, and copy lifecycle coverage**.
3. Construct properly scoped numerators/denominators **without dropping UNKNOWN, unscanned, unreachable, or failed connectors**.
4. Understand why **count-based coverage** differs from coverage **by volume, sensitivity, risk, or business criticality**, and avoid misleading metrics.
5. Identify **direct, inherited, automated, manual, overridden, expired, unsourced, and conflicting labels**.
6. Evaluate **C/I/A** labels, data obligations, purpose, owner, retention, and data lineage without collapsing distinct dimensions.
7. Design inventory coverage for **databases, cloud object storage, SaaS, file shares, logs, backups, CI/test, APIs, event buses, analytics, and AI/RAG**.
8. Compute **coverage snapshots, freshness, scan lag, time-to-classify, unclassified exposure duration, and unknown coverage**.
9. Design **SQL metrics, PromQL, JSON evidence, policy YAML, and Java/Spring Boot aggregation** with clear measurement definitions.
10. Build **monitoring pipelines, alerting, incident triage, owner remediation, and exception governance**.
11. Protect **metric labels, metadata, dashboards, exports, and evidence** from creating additional copies of sensitive data.
12. Test **false positives, false negatives, connector outages, schema drift, label inheritance, derived data, and restore/replay**.

## 2. What classification coverage is and is not

In a narrow sense, **classification coverage** answers what proportion of *known* data units are assigned a label according to a taxonomy. In a useful operational sense, it must separate at least **three layers**:

| Layer | Question | Does not prove on its own |
|---|---|---|
| **Inventory/discovery coverage** | How many sources/assets are within discovery capability and scanned? | Every piece of data in the world has been discovered |
| **Valid classification coverage** | How many eligible objects have a valid, fresh, sourced label? | The label necessarily reflects all actual contents |
| **Control application coverage** | How many objects have label-appropriate protective policies applied and verified? | No leaks remain through any side channel |

### 2.1. Being labeled does not mean correctly labeled

An object defaulted to PUBLIC may contain contact information, credentials, or free-text regulated data. Reporting "100% tagged" without inspecting confidence, ownership, and review can incentivize arbitrary labeling.

### 2.2. Scope is part of the metric

"95% coverage" is meaningless without knowing whether that is 95% of databases, columns, files, or bytes; production or nonprod; live sources only or also retained copies; scanned over what timeframe and under which taxonomy version.

### 2.3. Monitoring is not enforcement

A scanner may recognize a Restricted object, but if the cloud ACL remains public, the data is not protected. Report **classification status** and **effective control status** separately, linking findings for remediation.

### 2.4. Coverage must support decisions

A good dashboard shows **which team has work to do, urgency level, potentially affected data, result certainty, and remediation path**, rather than just displaying a green percentage.

## 3. Counting units: asset, field, record, byte, and flow

The same system can calculate coverage in multiple ways, each answering a different question.

| Unit | Example | Strengths | Limitations |
|---|---|---|---|
| Source/system | PostgreSQL cluster, SaaS CRM | Shows connectors and platforms | One source has many assets |
| Data asset | orders table, bucket, topic | Easy for governance/catalog | Differs in size and risk |
| Dataset/table | 30 tables | Easy operational tracking | Misses new columns/JSON |
| Field/column/path | recipientPhone, payload.contact | Suitable for field-level control | Nested/unstructured is hard |
| Record/object | One file or one record | Close to processing target | High cardinality, cost |
| Bytes | Volume of labeled/eligible bytes | Shows large exposures | Raw bytes vary in sensitivity |
| Row/event count | N records/events | Tracks flow volume | One record has diverse fields |
| Processing flow/edge | API → partner, event → warehouse | Detects unreviewed transfers | Requires reliable lineage |
| Copy/replica | Backup, export, DLQ, test snapshot | Lifecycle and duplication | One data asset has many copies |
| Access surface | Export endpoint, download link | Ties classification to control | Does not replace asset inventory |

### 3.1. Do not mix units in one ratio

Do not divide *labeled fields* by *datasets*. Do not compare 2026 field coverage with 2025 asset coverage and call it an upward trend. Every time series must have a metric contract and unit.

### 3.2. One large object can outweigh thousands of small files

A CSV bucket holding millions of customers may count as one asset, while thousands of configuration files are all tagged. High asset-count coverage can mask a major exposure.

### 3.3. Do not assume byte-weighting is always best

Byte volume is affected by compression, backup replication, encoding, and log growth. For regulated secrets, one token in a small file can be riskier than gigabytes of public data. Use multiple views and risk tiers rather than a single score.

### 3.4. Dataset-level labels may be insufficient for field access

An orders table labeled Confidential may still require consumers to output masked status, raw phone, and paymentRef under different permissions. Coverage at the field/profile level supports better minimization control.

## 4. Classification states that must be separated

A data unit is not simply "classified/unclassified." A suggested operational state model:

| State | Meaning | Impact on trustworthy coverage |
|---|---|---|
| DISCOVERED | Identified by inventory | Included in denominator if eligible |
| UNCLASSIFIED | Lacks a valid label | Excluded from valid numerator |
| UNKNOWN_CONTENT | Inner data is unknown | Excluded from valid numerator |
| LABEL_PROPOSED | Detector/AI suggested a label | Not approved if policy requires review |
| LABEL_ASSIGNED | Has label and provenance | Counts toward assignment, not necessarily verified |
| INHERITED | Label derived from parent/source | Subject to inheritance policy/conflicts |
| VERIFIED | Verified per rules and freshness | May enter valid numerator |
| CONFLICTED | Multiple inconsistent labels/contexts | Needs review, does not auto-pass |
| STALE | Past freshness threshold or scope changed | Excluded from current valid numerator |
| INVALID | Label outside taxonomy or bad provenance | Excluded from valid numerator |
| EXEMPT_APPROVED | Exception with owner/scope/expiry | Reported separately, not counted as classified |
| UNREACHABLE | Scanner/connector cannot read | Unknown coverage, does not pass |
| PARTIAL_SCAN | Missing pages/paths/contents | Record limitations, not full verified |
| DECOMMISSIONED | Inactive, though copies may remain | Verify lifecycle before excluding |
| HELD | Has hold/disposition restriction | Does not itself mean classification complete |

### 4.1. Unknown is not Public

A scanner finding no phone pattern in a file does not prove the file is Public. Free text, images, encrypted documents, Unicode, encoded data, and combined content can be missed.

### 4.2. Expired labels should not count equally with fresh labels

When field schema, owner, producer version, purpose, or source classification changes, an old inherited/manual label may no longer be trustworthy. Report labeled-at-some-time separately from current-valid.

### 4.3. Exemptions are governance outcomes, not numerator fillers

An object approved for exclusion from scanning requirements may still belong in the inventory. Define versioned denominators and excluded scopes; report excluded/expiry counts separately rather than silently dropping them to inflate coverage.

## 5. Metric definition and metric contract

Before building a dashboard, each metric must define:

- **Metric ID and version**: e.g., CLASSIFICATION_VALID_FIELD_COVERAGE_V1.
- **Population**: all production *eligible fields* in the approved inventory snapshot.
- **Unit**: distinct fieldRef at the defined version/source.
- **Denominator**: count of unique eligible fields, including Unknown/unclassified/stale.
- **Numerator**: eligible fields with a valid label, trusted provenance, sufficient freshness, and appropriate review level.
- **Exclusions**: policy-supported, reason, owner, expiry; published separately.
- **Snapshot time/freshness**: event-time, scan-time, and watermark.
- **Taxonomy version**: label dictionary/C-I-A policy.
- **Coverage scope**: business units, environments, data stores, and discovery sources.
- **Evidence**: scannerRef, classificationRef, lastVerifiedAt, policyRef.
- **Unknown/partial**: connector failures, unreadable items, unobserved locations.
- **Result handling**: zero denominator → N/A, never default to 100%.
- **Quality constraints**: no duplicates, unique identities, maximum lag, and exception rules.

### 5.1. Two reports with the same name may be incomparable

If last week's coverage included 5 databases and this week added cloud drives, the ratio may drop even as more labels are added. Do not conclude a team "performed worse" when denominator/scope changed; include the scope delta.

### 5.2. Stable definitions before incentives

If a team is graded on a single number, they may bulk-assign PUBLIC or drop unscanned data from inventory. Use multiple metrics, QA sampling, owner reviews, and unknown transparency.

### 5.3. Snapshot vs event stream

A "LabelAssigned" event only proves an operation occurred. Current coverage ratios must reconcile actual asset state, label validity, and pending events; do not permanently increment the numerator by event count.

## 6. Core coverage formulas

Notation:

- \(U_t\): set of eligible inventoried units at time \(t\), deduplicated by approved identity/version.
- \(V_t\subseteq U_t\): units with **valid classification per metric contract**, provenance, and freshness.
- \(A_t\subseteq U_t\): units *with an assigned label* even if not yet verified.
- \(E_t\subseteq U_t\): units with verified actual policy enforcement for applicable controls.
- \(D_t\): set of sources/connectors expected to be discovered/scanned (not only those that succeeded).

The ratios can be expressed as:

\[
C_{\mathrm{assigned}}(t)=\frac{|A_t|}{|U_t|},\qquad
C_{\mathrm{valid}}(t)=\frac{|V_t|}{|U_t|}
\]

\[
C_{\mathrm{enforced}}(t)=\frac{|E_t|}{|U_t|}
\]

To avoid conflating labels with controls, **enforced-among-valid** can be measured separately:

\[
C_{\mathrm{enforced\mid valid}}(t)
=\frac{|E_t\cap V_t|}{|V_t|}
\]

All ratios are defined only when the denominator is greater than 0. When the denominator is 0, the status is **N/A with population size=0**, not 100% achieved.

### 6.1. Illustrative numerical example

Suppose there are 100 eligible fields in the known inventory: 93 have labels, 82 labels remain valid, and 65 have verified appropriate controls applied. Report **assigned 93/100**, **valid 82/100**, **verified enforced 65/100**. Do not collapse into "93% data protection complete." If the 65 are within the 82, enforced-among-valid=65/82.

### 6.2. One ratio does not replace source coverage

If 20 SaaS apps have never been scanned, the 100 known fields are only the population of observable sources. Discovery/connector coverage and unknown locations must be reported rather than claiming "82% enterprise-wide" when the true denominator is unknown.

### 6.3. Ratios can drop as governance improves

When scanning new data stores, the denominator grows sharply; the percentage drops temporarily while discovery genuinely improves. Surface scope delta and newly discovered unclassified counts rather than forcing metrics to only go up.

## 7. Denominator: a harder problem than division

### 7.1. The denominator is not "what the scanner returned"

If a scanner misses sources due to lack of permissions, quota, API pagination, or encryption, using only scan results as the denominator inflates coverage. Include planned source inventory, scan health, and unreachable counts.

### 7.2. Eligible by policy, not by operational convenience

Restricted data that cannot be scanned because a vendor API lacks support remains an uncovered risk, not automatically "out of scope." If an authorized exclusion is needed, keep separate counts and reasons.

### 7.3. Identity and deduplication

An asset may have multiple URIs/aliases, object versions, or mirrored topics. Choose an identity such as sourceRef+assetRef+versionRef appropriate to the use case; explain why copies are counted separately or aggregated. Do not double count when a metric measures logical source fields, yet do not hide physical copies in lifecycle metrics.

### 7.4. Deleted vs retained

A deleted source record may persist in backups, snapshots, or exported CSVs. Do not exclude retained copies from coverage while those copies remain present; track lifecycle status and verified disposition.

### 7.5. Ephemeral assets

Temporary tables, CI artifacts, debug exports, staging workspaces, and short-lived buckets can still receive sensitive data. Use discovery cadence, ephemeral tagging, and time-weighted exposure so they do not vanish between two scans.

## 8. Asset-level and field-level coverage

A table labeled Confidential can still contain a new unreviewed column `paymentCredential`. A JSON column with nested paths also needs handling per data contract.

### 8.1. Asset-level is easy to start with

You can count tables/buckets/topics with a valid classification label. This is useful for governance ownership, but does not mean all field paths are understood.

### 8.2. Field-level is valuable for minimization

For each output field, define its label, meaning, purpose, raw/masked representation, and allowed audience. Trace the field's source (physical column, JSON path, computed field, free text) and applicable controls.

### 8.3. Derived/computed fields

A computed `riskScore` may contain no raw phone number yet still be sensitive data because it infers attributes about an individual. Do not automatically downgrade its label just because it is the output of a calculation/ML model.

### 8.4. Structural fields vs dynamic keys

A `Map<String,Object>` or `arbitraryAttributes` field can receive new keys at runtime. If the key universe cannot be determined, classification coverage of the declared schema does not cover the actual payload. Apply schema validation and UNKNOWN_UNREVIEWED_FIELDS.

### 8.5. API/consumer-specific views

A Confidential source field can become `maskedPhone` for support, `aggregateCount` for BI, and raw contact for an approved partner. Separate **source label** from **output representation classification**; retain lineage/transformation evidence.

## 9. Classification dimensions: C/I/A is not one-dimensional

### 9.1. Confidentiality

Impact of unauthorized access/disclosure. For example, raw phone/contact, access token, internal financial report. Coverage needs to examine field share paths and confidentiality labels, though it does not replace access control audits.

### 9.2. Integrity

Impact if data is tampered with, forged, or stale. `PaymentStatus` may carry less PII than `supportNote` yet be integrity-critical. Monitoring must inspect data contracts/validation and authorization of UPDATE/PUBLISH.

### 9.3. Availability

Impact if data/keys/backups become unavailable. Delete permissions and KMS key access can have high availability impact. Do not arbitrarily delete backups or held data just to improve coverage.

### 9.4. Obligation tags

Data residency, purpose, recipient restrictions, retention schedules, holds, rights requests, and contractual conditions cannot be inferred solely from a Confidential label. Measure **obligation metadata completeness** separately from label coverage.

### 9.5. Unknown per dimension

C=Confidential may be known while I/A=Unknown. If a metric only requires C to be labeled, state clearly "Confidentiality label coverage," not "full C/I/A coverage."

## 10. Sources of classification and provenance

Labels can come from:

- Manual verification by data owner/steward.
- Schema/column metadata and field registry.
- Policy-based rules (e.g., field name + source lineage + trusted owner).
- Content inspection, DLP/regex/checksums.
- Exact data match/fingerprint/structured detector.
- ML classifier or semantic analysis.
- Label inheritance from source/parent/record.
- External producer-provided labels.
- Contract annotations in OpenAPI/AsyncAPI/Proto.
- Consumer discovery and runtime schema observation.
- Incident/security findings resulting in an override.

### 10.1. Trust weighting does not depend solely on engine name

An ML classifier with confidence=0.98 does not itself prove the right class on a new distribution. A phone regex has false positives/negatives. Trusted manual overrides can also go stale. Store evidence type, coverage, and verification process.

### 10.2. Manual overrides require governance

If a user changes Restricted → Public to share, policy requires authority, justification, scope, expiry, or re-review. Do not count an overridden label as verified merely because its timestamp is recent.

### 10.3. Provenance protects against spoofed labels

Do not trust a client sending `"classification":"PUBLIC"` in JSON as authoritative. The controlling party must resolve approved label policy from the catalog/data owner and validate producer identity.

### 10.4. Fallback when the classifier is uncertain

Content that a detector cannot identify in an encrypted/scanned document is UnknownContent, not Public. Route it to manual review or conservative controls depending on risk.

## 11. Label inheritance and artificial coverage

A directory/folder/bucket labeled Confidential can cause 100,000 objects to become "labeled" via inheritance. That is useful, but it does not equal inspecting each file.

### 11.1. When is an inherited label usable?

It requires an inheritance rule/version, parent source, freshness, owner, policy for child overrides, and the ability to detect exceptions. For nested objects or derived views, a parent label can provide conservative protection but lacks field-level semantics.

### 11.2. Where does inheritance break?

- Copying files to a bucket that does not preserve tags.
- Converting PDFs to a text index without retaining metadata.
- ETL creating a derived dataset with new columns/joins.
- Event mapping dropping classification headers.
- Backup snapshots keeping data without current label mappings.
- Clients downloading CSVs and creating unmanaged local copies.
- RAG ingestion creating chunks/embeddings missing ACLs/labels.
- Restoring an older object version after taxonomy changes.

### 11.3. Report inherited separately

A dashboard can separate DIRECT_VERIFIED, INHERITED_VALID, AUTO_PROPOSED, STALE, and UNKNOWN. If all inherited labels are counted as valid, prove policy permits it and track inherited-rule drift without hiding evidence type.

### 11.4. When a source label is escalated

If a source moves Internal → Restricted, downstream copies require lineage reconciliation. A table copying raw data that still holds an Internal label is classification drift; monitoring must detect it and report the breach window.

## 12. Layered coverage monitoring diagram

~~~mermaid
flowchart LR
    A["Approved source inventory / owners"] --> B["Discovery connectors"]
    B --> C["Asset + field snapshot"]
    D["Trusted label/obligation registry"] --> E["Classification validation"]
    C --> E
    F["Source lineage + copy inventory"] --> E
    E --> G["Coverage fact table + quality flags"]
    H["Connector health, scan watermark"] --> G
    I["Runtime policy/enforcement evidence"] --> G
    G --> J["Metrics: discovered / assigned / valid / verified"]
    G --> K["Findings and owner remediation"]
    J --> L["Scoped dashboards and alerts"]
    K --> M["Approve, classify, repair, re-scan"]
    M --> B
~~~

### 12.1. Versioned snapshots

Do not treat an asset just deleted from the catalog as though it never existed. Store snapshotAt, sourceVersion, taxonomyVersion, and scope to compare trends and support audits.

### 12.2. Separate health signals from data signals

If a connector loses scan permissions, labeled asset counts may freeze or vanish. A "scanner unreachable" alert differs from a "data classification drift" alert, though both affect coverage confidence.

### 12.3. Do not ingest raw business data into the metric store

Coverage dashboards need stable opaque refs, labels, and counts; they do not need phone numbers, addresses, supportNotes, or file contents copied into the metrics system. Content inspection should have its own secure boundary.

## 13. Discovery coverage: what is seen and what is not

Trustworthy classification coverage begins with an **inventory of where data can exist**. A scanner only knows the sources it is configured with; outside it may exist SaaS apps, file exports, local downloads, or test artifacts.

### 13.1. Planned sources vs discovered assets

Define the list of sources to scan \(D_t\), including accounts/projects, database instances, storage buckets, SaaS apps, drives, message topics, analytics stores, test environments, and approved external recipients. For each source, store connector state, permissions, last successful scan, and discoverable asset types.

### 13.2. Connector coverage is not data coverage

If 9/10 connectors are healthy, you cannot infer "90% of assets scanned" because the 10th connector may hold most of the Restricted data. Report two numbers: **healthy connectors / planned connectors** and **eligible assets observed / expected assets** when a trusted expected asset inventory exists.

### 13.3. Unmanaged/shadow sources

An unregistered bucket or a SaaS app connected directly by an employee may not appear in the catalog. Use infrastructure inventories, cloud account discovery, network/egress observations, procurement/SSO/OAuth lists, and security reviews to find gaps, without claiming all shadow data has been discovered.

### 13.4. Do not equate "no errors" with scan success

An API returning HTTP 200 on the first page while dropping the pagination token, or a scanner reading only object metadata and not content, must be PARTIAL. Record exact coverage capabilities: metadata-only, content-sampled, content-full, field-scanned, ACL-scanned.

### 13.5. Unobservable sources without permissions

If a connector hits 403, API quota exhausted, key decryption denied, or a vendor does not expose local file permissions, **do not silently exclude the source from the denominator**. Create a coverage gap, owner, and next action.

## 14. Coverage by data store type

| Source | Objects to count | Specific pitfalls |
|---|---|---|
| Relational DB | Table, column, JSON path, view | SELECT * in exports, derived views |
| NoSQL/document DB | Collection, document shape/path | Dynamic schema, sparse fields |
| Object storage | Bucket, object/version/prefix | Prefix tags do not reflect every object |
| File share/cloud drive | Folder, file, link/copy | Sharing/link scope, local downloads |
| SaaS CRM/ticketing | Object type/field/export | API lacks access to unstructured attachments |
| Data warehouse/BI | Dataset, columns, materializations | Joins, inferred data, query results |
| Message broker | Topic, schema version, event payload paths | Multiple consumers, DLQ/replay |
| API/gRPC/GraphQL | Operations, response/request fields | Actual runtime payload differs from schema |
| Logs/traces/metrics | Event schema, attributes, destinations | Raw request body, dynamic labels |
| Backups/snapshots | Snapshot/copy/restore capability | Do not retain current label metadata |
| CI/test/developer | Fixture, ephemeral DB, artifacts | Short lifetime, shadow copies |
| Search/vector/RAG | Index, chunk, embedding, source lineage | ACL lost, derived content inference |
| ML training/features | Dataset/feature/prompt/eval | Label reuse, vendor/model copies |
| Mobile/browser cache | Managed offline copy classes | Unmanaged devices hard to verify |
| External partner | Recipient dataset/copy ref | Reported deletion differs from verified |

### 14.1. Do not force an artificial single unit

A bucket with a million objects is not like a column. An overall metric can serve as an executive view, but must allow drilldown by sourceType, riskTier, and unit. Do not mix bytes and counts.

### 14.2. Track unknown schema paths

JSONB/Map, GraphQL dynamic fields, proto unknown fields, arbitrary log attributes, and event payload extensions are places where "declared schema" does not cover actual data. Runtime drift detectors must flag out-of-contract paths.

### 14.3. Copies can change the audience

A database read only by data engineers whose CSV export goes to a partner, or an event topic mirrored to analytics, changes the receiver. Classification coverage does not automatically verify recipient authorization; use separate downstream propagation + sharing coverage metrics.

## 15. Unstructured content: email, files, images, notes, chat

Unstructured data is a major source of classification gaps because the schema has only a single field like `bodyText`, `notes`, or `attachmentBlob`, while contents may hold many types of data.

### 15.1. Document-level classification

A scanned email file showing an account number may require a Restricted label, yet the detector may fail to read attachments or embedded images. Record scan modality, coverage, and confidence; do not report "document verified" when only inspecting the subject line.

### 15.2. OCR and media

Scanned PDFs, screenshots, and images can contain contacts, ID documents, QR codes, or secrets. If a tool reads only the text layer, report content capability text_only, image_unscanned. OCR has false negatives, unsupported formats, and cost; do not scan endlessly without purpose.

### 15.3. Free-text notes

`supportNote` can contain health information, credentials, or other customer data. Do not assign Public merely because a column is named "note" or regex finds nothing. Apply conservative policy, safe manual review, and data minimization at collection.

### 15.4. Encrypted archives/unsupported files

A scanner unable to decrypt an encrypted ZIP does not make its content safe. Record UNREADABLE_WITH_POLICY, requiring a source owner and compensating controls rather than dropping it from scope.

### 15.5. Precision/recall and manual QA

A regex-based DLP rule for phones can match order numbers (false positive) and miss unusual formats (false negative). Count-based coverage does not measure classification accuracy; measure **labeled correctness** and **missed sensitive fields** on a verified sample.

### 15.6. Sampling does not equal full inspection

If only 5% of documents are scanned, prevalence can be estimated with an appropriate sampling method, but do not mark the unscanned 95% as "verified." Record the sampling frame, inclusion probability, and confidence/limitations.

## 16. Classification coverage for API data contracts

An API may declare a complete schema while the runtime serializer returns extra fields. Therefore, check three sets:

1. **Declared fields** in OpenAPI/JSON Schema/gRPC/GraphQL.
2. **Observed fields** in approved runtime synthetic/prod-like traffic.
3. **Approved field profiles** by purpose, recipient, and action.

### 16.1. Coverage for output projections

For each endpoint/operation, a contract fieldRef must map to a trusted source label or approved derivation, along with its allowed representation (raw/masked/aggregate/omitted). Unknown output fields are findings even when the HTTP response succeeds.

### 16.2. Inputs also need classification

A request with an unknown free-text field or a GraphQL mutation allowing overposting can collect unnecessary data. Separate request field classification coverage from response egress coverage.

### 16.3. Client-selected fields do not expand authorization

A GraphQL query returning only status in a sample test does not prove `rawPhone` cannot be requested by another client. Check schema paths and field resolver authorization, not just frontend screenshots.

### 16.4. Errors and debug endpoints

API error responses, stack traces, development endpoints, and query filters/sorts can disclose Restricted values even when the success schema is labeled. Monitoring coverage should include an operation/error-path inventory.

### 16.5. Versioning changes the denominator

Adding an optional field is wire-compatible, yet if it contains PII and is emitted to existing consumers, privacy scope changes. Alert when a new field lacks classification/purpose/recipient review.

## 17. Messaging and events: coverage by schema version

A broker topic can hold multiple event versions within the same retention window; a "latest fully labeled" schema registry does not automatically cover historical messages.

### 17.1. Units to measure

- TopicRef + environment + tenant compartment.
- EventType + schemaVersion.
- Payload field paths + nested fields.
- Message header/key classifications.
- Consumer applications and mirror destinations.
- Outbox/DLQ/archive copies.
- Replay and retention policy version.

### 17.2. Event keys can also be PII

Phone/email used as a partition key can flow into broker metrics/logs and be visible to many consumers. Classification coverage must inspect keys/headers, not just the JSON body.

### 17.3. Producer vs consumer contracts

A producer adding `rawContact` does not automatically authorize analytics consumers to receive it. A topic with an unreviewed subscribed consumer is a **recipient coverage gap** even if event labels are complete.

### 17.4. DLQ/replay and stale labels

A DLQ may hold v1 events containing fields forbidden in v3. On replay, enforce current classification, deletion/correction tombstones, and consumer permission checks rather than relying on old labels to bypass policy.

### 17.5. Do not use event count as data asset count

One million messages of the same eventType do not equal one million unique schemas. When measuring volume exposure, count events/bytes separately; when measuring field schema coverage, count unique eventType/version/path.

## 18. Logs, telemetry, and CI artifacts: areas outside traditional catalogs

### 18.1. Loggers can create new data assets

A Spring controller `log.info("request={}", dto)` can copy raw phone numbers to stdout, sidecar, and SIEM. An already classified API database does not mean log events are classified and minimized.

### 18.2. APM attributes and baggage

Traces can carry URL queries, DB bind values, exception messages, AI prompts, tenantRef, or HTTP headers. Track instrumentation profiles, allowed structured fields, unreviewed attributes, and vendors.

### 18.3. Metrics label cardinality

If metric labels use `customerEmail`/`orderRef`, the observability backend becomes an index linkable to individuals. Count/suppress unapproved labels rather than placing raw values into dashboards to explain findings.

### 18.4. Dev/test artifact discovery

CI screenshots, HTTP fixtures, build traces, heap dumps, test DB snapshots, and copied files in remote dev workspaces can hold production-like data. Include them in the source inventory with type/lifetime/owner despite short lifetimes.

### 18.5. Log retention and classification

A log labeled "Internal" can acquire raw JWTs or `supportNote` after a feature change. Run synthetic canary tests, schema allowlists, scanning, and label policy reviews; do not treat a stream label as proof all events are clean.

## 19. Backups, archives, and versioned objects

### 19.1. Retained copies differ from logical sources

A labeled source table whose backup snapshot lacks a mapping to current classification/retention/hold has **insufficient copy coverage**. Track snapshotRef, sourceVersion/lineage, classificationRef, owner, and access scope.

### 19.2. Immutable backups

A backup kept under an approved policy may not allow immediate selective modification/deletion. Coverage monitoring must track labels, retention expiry, holds, restores, and privileged access without breaking recovery just to achieve "100% cleanup."

### 19.3. Object versions

A current object version scanned as Public does not prove older versions containing raw contacts were deleted. With object versioning, define units and lifecycles per version rather than scanning only latest object metadata.

### 19.4. Snapshot security mismatch

Restoring a production backup into staging can lose IAM/RLS rules. Classification labels must propagate and current authorization/tombstone gates must run before data is served.

### 19.5. Deletion does not equal classification complete

A record processed for deletion at the source may remain in retained backups/outbox. Track disposition coverage separately: how many known copies have outcomes VERIFIED/PENDING/HELD/UNKNOWN.

## 20. Data lineage and propagation coverage

A good source label delivers value only when transformations and recipients apply corresponding policies.

### 20.1. What a flow edge must contain

sourceRef, destinationRef, fieldMapping, transformationRef, producerVersion, consumer owner, purpose, classificationPropagationRule, and observedAt. For external partners, include recipient contract/scope and copy tracking.

### 20.2. Defining edge coverage

For the set of eligible edges \(L_t\), let \(P_t\subseteq L_t\) be edges with valid source/destination classification mappings and current policy review:

\[
C_{\mathrm{lineage}}(t) = \frac{|P_t|}{|L_t|}
\]

If the lineage graph fails to detect edges to unmanaged SaaS, this is **coverage within the observed graph**, not proof that no shadow flows exist.

### 20.3. Source and sink mismatch

If a source is Restricted while a destination is Internal, there may be a conflict. However, classification does not always stay identical: approved aggregation/redaction/declassification can alter sensitivity. Check transformation evidence, inference risk, and approver instead of comparing string labels alone.

### 20.4. Metadata loss in ETL

CSV export, JSON reshape, Protobuf conversion, Parquet transformation, or BI materialization can drop classification tags. Monitor source-to-sink label attachment, new output columns/paths, and unknown derived datasets.

### 20.5. Label propagation alone is insufficient for protection

A sink with a Restricted tag whose viewer role lets the whole organization read raw exports remains risky. Link label coverage with applicable control evidence (RBAC/ABAC, masking, DLP, encryption, retention) without combining them into "one number."

## 21. Freshness: is the label still trustworthy today?

A label verified a year ago may remain accurate for immutable content, whereas a label on a dynamic table updated daily may become stale within hours. Do not apply the same TTL to all data.

### 21.1. Timestamps to distinguish

- discoveredAt: when the asset was first discovered.
- lastObservedAt: most recent snapshot/metadata observation.
- lastContentScannedAt: last successful content inspection.
- labelAssignedAt: when the label was assigned.
- labelVerifiedAt: when the classification decision was verified.
- sourceSchemaChangedAt: when schema/payload version changed.
- policyTaxonomyVersion: version used for evaluation.
- lastEnforcementObservedAt: current control evidence.
- connectorLastHealthyAt: whether scans from the source remain reliable.
- retentionDecisionAt: last lifecycle/hold review if applicable.

### 21.2. Invalidation triggers

A label may need reclassification upon a new column, changed source content, new data purpose, external recipient, transformed dataset, upgraded detector, new policy version, or incident. Do not wait for TTL if an explicit invalidation event occurs.

### 21.3. Stale fraction metric

Define:

\[
C_{\mathrm{stale}}(t)
=\frac{|\{u\in U_t : \mathrm{labelStale}(u,t)\}|}{|U_t|}
\]

Separate staleness due to time policy from staleness due to structural/source changes. If an item has never been labeled, it is unclassified rather than a stale label.

### 21.4. Scan lag is not processing lag

A content scan may have succeeded yesterday, but a new asset was created afterward. Measure discovery delay, classification lag, and event ingestion delay separately to identify root causes.

## 22. Time-to-classify and exposure window

Snapshot coverage does not show **how long it takes** before new data is classified. A Restricted export that exists for 10 hours and is deleted between two daily scans may never appear in a daily snapshot.

### 22.1. Time-to-classify

For new assets, take the difference from the first eligible observed/discovered timestamp to the **first valid verified label**, bounded by policy if applicable. Report p50/p95/p99, % within target, and unresolved age. Do not use createdAt if the source does not record it reliably.

### 22.2. Time spent unknown

\[
T_{\mathrm{unknown},u}
=\max(0, t_{\mathrm{resolved}}-t_{\mathrm{first\_seen}})
\]

For unresolved items, measure current age rather than dropping them from the metric. Duration/risk weighting can be used to prioritize remediation.

### 22.3. Exposure time is not classification lag

An unclassified public bucket poses a different immediate risk than a locked-down internal test table. Correlate actual access/sharing controls rather than claiming every Unknown was exposed.

### 22.4. Ephemeral source monitoring

Cloud event logs, object-create notifications, CI artifact registries, and batch scans work together to catch short-lived assets. Full coverage cannot be assumed if event delivery drops messages or accounts are disconnected.

## 23. Confidence, evidence, and QA sampling

### 23.1. Two independent questions

**Classifier confidence**: likelihood a detector is right for a finding under model assumptions. **Coverage evidence confidence**: whether we accurately observed all in-scope fields/content/versions using a trusted source at the right time.

### 23.2. Illustrative evidence levels

| Level | Example | What can be concluded |
|---|---|---|
| CATALOG_ONLY | Catalog says asset is Confidential | Metadata declared |
| SOURCE_TAG_CONFIRMED | Provider tag readback | Label exists at source |
| RULE_CLASSIFIED | Approved rule with trusted lineage | Rule output has evidence |
| CONTENT_SAMPLED | A sample was scanned | Only sampled subset inspected |
| CONTENT_FULL_SCOPE | Content/field scan in scope | Inspected scope, not absolute |
| OWNER_VERIFIED | Data owner reviewed content/rule | Approved decision in scope |
| RUNTIME_FIELD_VERIFIED | Actual output schema fields checked | Path/version tested |
| ENFORCEMENT_VERIFIED | Access/masking/DLP checks | Control works in tested context |
| PARTIAL_OR_UNKNOWN | 403, unsupported, timeout | Cannot conclude clean |

### 23.3. False positives/negatives and gold sets

A human-reviewed gold set with approved synthetic/de-identified examples measures precision and recall across data categories; avoid using raw PII as a public benchmark. If datasets shift, performance may drift.

### 23.4. Do not confuse confidence with calibrated probability

A model output of 0.9 does not necessarily mean 90% accurate. If using thresholds for auto-approval, require calibration, validation, and false-negative cost analysis by risk tier.

### 23.5. Unknowns must have a resolution path

Unscannable PDFs, encrypted archives, vendor API gaps, or missing owners must create findings with status, priority, owner, and next review, rather than auto-labeling to boost coverage.

## 24. Risk-weighted coverage and pitfalls

If every asset has equal weight, thousands of Public files can mask 1 Restricted dataset. Use risk-tier views and governed weights.

### 24.1. Illustrative formula

For each unit \(u\in U_t\), assign weight \(w_u>0\) per approved risk policy:

\[
C_{\mathrm{risk\ weighted}}(t)
=\frac{\sum_{u\in V_t}w_u}{\sum_{u\in U_t}w_u}
\]

Illustrative risk tiers might use LOW=1, MODERATE=3, HIGH=10. This is not a legal scale or absolute precision metric; it can be gamed if weights lack an owner.

### 24.2. Do not drop raw HIGH risk to improve ratios

A metric showing 99% overall yet 0% for Restricted fields is a critical warning. Dashboards must display per-tier numerators/denominators and unknowns, not only weighted composites.

### 24.3. Weighting from an Unknown label?

If risk tier is known only after classification, Unknown items can easily default to LOW and artificially inflate metrics. Use a conservative prior, context-based risk, or a separate unknown risk bucket with owner review.

### 24.4. Both volume and risk need context

Use record/byte counts when inventory is sufficient and purpose is permitted; do not put raw PII values into metric labels. One credential token carries high exposure despite small volume, so surface top high-impact findings.

### 24.5. Do not compare weights across different policy versions

When risk weighting changes, time series can jump without any actual classification change. Record policyVersion and rebaseline history when comparing trends.

## 25. PostgreSQL: foundational data for classification coverage

For repeatable reporting, build a **snapshot fact table** at uniform granularity, a source health table, and a findings table. The DDL below is a learning example, not a production schema. Production requires tenant-aware access, proper identity/deduplication, indexing/partitioning, event ordering, retention, and policy approvals.

~~~sql
CREATE TABLE classification_scope_sources (
    snapshot_ref             TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    environment_ref          TEXT NOT NULL,
    source_type              TEXT NOT NULL,
    owner_ref                TEXT,
    planned_in_scope         BOOLEAN NOT NULL,
    expected_scan_mode       TEXT NOT NULL,
    observed_scan_mode       TEXT,
    connector_state          TEXT NOT NULL,
    expected_asset_count     BIGINT,
    observed_asset_count     BIGINT,
    last_successful_scan_at  TIMESTAMPTZ,
    snapshot_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, source_ref)
);

CREATE TABLE classification_coverage_facts (
    snapshot_ref             TEXT NOT NULL,
    unit_ref                 TEXT NOT NULL,
    source_ref               TEXT NOT NULL,
    environment_ref          TEXT NOT NULL,
    unit_kind                TEXT NOT NULL,
    risk_tier                TEXT NOT NULL,
    eligible                 BOOLEAN NOT NULL,
    label_ref                TEXT,
    classification_state     TEXT NOT NULL,
    label_provenance_ref     TEXT,
    evidence_ref             TEXT,
    taxonomy_version_ref    TEXT,
    last_observed_at         TIMESTAMPTZ,
    last_verified_at         TIMESTAMPTZ,
    weight_value             NUMERIC(12,3) NOT NULL DEFAULT 1,
    snapshot_at              TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, unit_ref),
    FOREIGN KEY (snapshot_ref, source_ref)
      REFERENCES classification_scope_sources(snapshot_ref, source_ref),
    CHECK (weight_value > 0)
);

CREATE TABLE classification_coverage_findings (
    finding_ref              TEXT PRIMARY KEY,
    snapshot_ref             TEXT NOT NULL,
    unit_ref                 TEXT,
    source_ref               TEXT NOT NULL,
    finding_category         TEXT NOT NULL,
    severity_tier            TEXT NOT NULL,
    owner_ref                TEXT,
    workflow_state           TEXT NOT NULL,
    first_detected_at        TIMESTAMPTZ NOT NULL,
    last_observed_at         TIMESTAMPTZ NOT NULL,
    next_action_due_at       TIMESTAMPTZ,
    evidence_ref             TEXT
);
~~~

### 25.1. snapshot_ref and unit_ref are controlled references

Do not use customer email, phone, full object paths containing PII, or raw file names as metric keys. When drill-down is needed, only authorized users should look up mappings in a protected catalog.

### 25.2. expected_asset_count can be unknown

Do not fill in 0 when a connector cannot estimate counts. NULL represents Unknown; sources that are planned but not yet successfully scanned must be surfaced separately rather than substituting observed_asset_count as expected.

### 25.3. One row per unit per snapshot

Unique `(snapshot_ref, unit_ref)` prevents double counting from scanner retries. If the same logical unit has physical copies, define canonical identity and copy dimensions clearly in the metric contract.

### 25.4. NULL label_ref and classification_state

Do not force an unclassified object to carry a label. Only verified valid states with matching taxonomy and valid freshness enter the numerator in queries; reject fake "PUBLIC" labels substituting for NULL to evade alerts.

### 25.5. Protecting the inventory database

Schema/table/topic names, tenantRef, or ownerRef can also be sensitive. Enforce RBAC/ABAC, audit/export controls, retention per evidence family, and do not copy raw content into coverage tables.

## 26. SQL: valid field coverage by snapshot

Assume the pipeline has populated facts for all **discoverable fields** in the snapshot, each field belongs to the eligible scope, and classification_state is normalized by a trusted evaluator. Illustrative query:

~~~sql
WITH eligible AS (
    SELECT
        f.unit_ref,
        f.classification_state,
        f.last_verified_at,
        f.taxonomy_version_ref,
        f.risk_tier
    FROM classification_coverage_facts f
    WHERE f.snapshot_ref = :snapshot_ref
      AND f.environment_ref = 'production'
      AND f.unit_kind = 'field'
      AND f.eligible = TRUE
),
summary AS (
    SELECT
        risk_tier,
        COUNT(*) AS eligible_count,
        COUNT(*) FILTER (
          WHERE classification_state = 'VERIFIED'
            AND last_verified_at IS NOT NULL
            AND last_verified_at >= :freshness_cutoff
            AND taxonomy_version_ref = :current_taxonomy_version
        ) AS valid_count,
        COUNT(*) FILTER (
          WHERE classification_state IN (
            'UNCLASSIFIED',
            'UNKNOWN_CONTENT',
            'UNREACHABLE',
            'PARTIAL_SCAN',
            'CONFLICTED',
            'STALE',
            'INVALID'
          )
        ) AS unresolved_count
    FROM eligible
    GROUP BY risk_tier
)
SELECT
    risk_tier,
    eligible_count,
    valid_count,
    unresolved_count,
    ROUND(
      100.0 * valid_count / NULLIF(eligible_count, 0),
      2
    ) AS valid_coverage_pct
FROM summary
ORDER BY risk_tier;
~~~

### 26.1. Why count only state VERIFIED?

Because this metric claims **valid verified**. If you want "assigned label coverage," query the appropriate state and name it differently. An inherited label can enter VERIFIED once verified for rule/freshness; do not blindly exclude or include all inherited labels.

### 26.2. Freshness cutoff is a versioned policy

The query example uses a single cutoff for simplicity. Production needs per-source/per-risk/per-content-mode freshness rules, invalidation events, immutable object treatment, and policyVersion rather than an arbitrary TTL for all data.

### 26.3. Facts table does not represent sources hitting 403

If a planned source has not been scanned, it may produce no field rows and thus be absent from this query's denominator. Always publish **source discovery/connector coverage** alongside field coverage; do not call this result full enterprise coverage.

### 26.4. Zero denominator

NULLIF prevents division by zero; a NULL result means N/A, not 0% or 100%. Dashboards should display population size and indicate metric not applicable.

## 27. SQL: source coverage and scan health

A source is healthy only if it scanned with the right scope/capability, not merely because an API returned success for one page of data.

~~~sql
SELECT
    source_type,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
    ) AS planned_sources,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
        AND connector_state = 'SUCCESS_COMPLETE'
        AND observed_scan_mode = expected_scan_mode
        AND last_successful_scan_at >= :source_freshness_cutoff
    ) AS fully_observed_sources,
    COUNT(*) FILTER (
      WHERE planned_in_scope = TRUE
        AND connector_state IN (
          'FAILED',
          'UNREACHABLE',
          'RATE_LIMITED',
          'PARTIAL',
          'UNKNOWN'
        )
    ) AS unhealthy_or_partial_sources
FROM classification_scope_sources
WHERE snapshot_ref = :snapshot_ref
GROUP BY source_type
ORDER BY source_type;
~~~

### 27.1. Scan mode is a capability hierarchy, not always equality

For example, METADATA_ONLY, CONTENT_SAMPLED, CONTENT_FULL, and FIELD_PATHS have ordering/relationships that are not strictly linear. Equality comparison is only an illustrative simplification; production defines capability sets and validates whether observed meets policy.

### 27.2. New planned sources must not disappear

If a connector has no row in the snapshot, this query misses it too. The snapshot builder must pull planned sources **from the authoritative scope registry** and create rows even before scanning completes.

### 27.3. Health count is a different measure

9/10 sources completing does not mean 90% of bytes, 90% of fields, or 90% of high-risk data. Display alongside classification units/critical assets and unknown asset counts.

## 28. SQL: risk-weighted coverage and drift findings

### 28.1. Approved risk weights

~~~sql
WITH scoped AS (
    SELECT
        risk_tier,
        weight_value,
        classification_state,
        taxonomy_version_ref,
        last_verified_at
    FROM classification_coverage_facts
    WHERE snapshot_ref = :snapshot_ref
      AND unit_kind = 'field'
      AND environment_ref = 'production'
      AND eligible = TRUE
)
SELECT
    SUM(weight_value) AS eligible_weight,
    SUM(weight_value) FILTER (
      WHERE classification_state = 'VERIFIED'
        AND taxonomy_version_ref = :taxonomy_version
        AND last_verified_at >= :freshness_cutoff
    ) AS valid_weight,
    ROUND(
      100.0 *
      COALESCE(
        SUM(weight_value) FILTER (
          WHERE classification_state = 'VERIFIED'
            AND taxonomy_version_ref = :taxonomy_version
            AND last_verified_at >= :freshness_cutoff
        ), 0
      ) /
      NULLIF(SUM(weight_value), 0),
      2
    ) AS risk_weighted_valid_pct
FROM scoped;
~~~

Weights must have an owner, risk definitions, and policyVersion; the query uses `weight_value` normalized under a single policy revision.

### 28.2. Detecting downgraded or lost labels

~~~sql
SELECT
    old.unit_ref,
    old.label_ref AS previous_label,
    now.label_ref AS current_label,
    old.classification_state AS previous_state,
    now.classification_state AS current_state,
    now.source_ref
FROM classification_coverage_facts old
JOIN classification_coverage_facts now
  ON now.unit_ref = old.unit_ref
WHERE old.snapshot_ref = :previous_snapshot_ref
  AND now.snapshot_ref = :current_snapshot_ref
  AND (
      old.label_ref IS DISTINCT FROM now.label_ref
      OR old.classification_state IS DISTINCT
          FROM now.classification_state
  );
~~~

### 28.3. Do not treat every label change as an incident

A label change can be a correction, approved declassification, taxonomy migration, or copy transformation. Review source, owner approval, affected downstream paths, and exposure window.

### 28.4. New/missing units also need diffing

An inner join sees only units present in both snapshots. Production needs full outer join / newly discovered / decommissioned analysis, source/asset identity mapping, and retention lifecycle tracking. If a unit vanishes due to a connector failure, do not treat it as deletion.

## 29. Prometheus/PromQL: publish aggregate metrics, not raw identifiers

A monitoring exporter can publish gauges by **environment, unit_kind, risk_tier, state** with bounded labels. Example series:

~~~text
classification_units{environment="production",unit_kind="field",risk_tier="high",state="valid_verified"} 820
classification_units{environment="production",unit_kind="field",risk_tier="high",state="unclassified"} 35
classification_units{environment="production",unit_kind="field",risk_tier="high",state="stale"} 22
classification_units{environment="production",unit_kind="field",risk_tier="high",state="unknown"} 15
classification_snapshot_timestamp_seconds{environment="production",unit_kind="field"} 1796000000
classification_source_scan_status{source_type="database",environment="production",state="healthy"} 5
classification_source_scan_status{source_type="database",environment="production",state="failed"} 1
~~~

### 29.1. Valid verified ratio among observed eligible units

~~~promql
sum by (environment, unit_kind) (
  classification_units{state="valid_verified"}
)
/
sum by (environment, unit_kind) (
  classification_units
)
~~~

This query assumes every eligible unit belongs to **exactly one mutually exclusive state** in the same snapshot and the exporter publishes no out-of-scope units. If states are not disjoint or exporter updates lag, the denominator can double count.

### 29.2. Ratio by risk tier

~~~promql
sum by (environment, unit_kind, risk_tier) (
  classification_units{state="valid_verified"}
)
/
sum by (environment, unit_kind, risk_tier) (
  classification_units
)
~~~

### 29.3. Monitoring snapshot staleness

~~~promql
time()
-
classification_snapshot_timestamp_seconds{
  environment="production",
  unit_kind="field"
}
~~~

The unit is seconds. Set alert thresholds per approved monitoring freshness SLO rather than assuming 24h or 1h is universal. The example timestamp only illustrates format.

### 29.4. Prometheus is not a data catalog

Do not place unitRef, fieldName, customerRef, tenantRef, object path, phone, or email into metric labels. Export **aggregate counts**; drill down into the authorized catalog/finding system.

### 29.5. PromQL 0/0 division

If series are absent or sum=0, PromQL may return NaN/no data depending on expression/vector matching. Dashboards must interpret N/A with source counts rather than turning it into 100%. Include exporter-absent and stale-timestamp alerts.

### 29.6. Snapshot consistency

Gauge metrics updated at different times across sources can yield ratios above 100% or artificial swings. Publish an immutable snapshot with version/watermark or use an exporter ensuring atomic state updates, checking `numerator <= denominator`.

## 30. YAML: illustrative metric contract and alert policy

The YAML below **is not automatically applied by Prometheus, Grafana, OpenTelemetry, or Spring Boot**. It is a governance specification to translate into runtime metrics, tests, and alerting per specific system.

~~~yaml
policy_id: CLASSIFICATION-COVERAGE-MONITORING-EXAMPLE
version: 3
approval_state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
lesson: Classification coverage

governance:
  data_catalog_owner_role: data_governance_owner
  security_monitor_role: data_security
  source_connector_owner_role: platform_owner
  data_owner_role: accountable_domain_owner
  policy_registry_ref: TRUSTED_CLASSIFICATION_TAXONOMY
  purpose_registry_ref: APPROVED_PROCESSING_PURPOSES
  retention_registry_ref: APPROVED_RETENTION_SCHEDULE

scope:
  environments: [production, approved_nonproduction]
  eligible_units: [dataset, field, object, event_field, copy]
  expected_source_registry: APPROVED_DATA_SOURCE_INVENTORY
  unknown_sources: report_and_escalate
  excluded_sources:
    require_owner_reason_and_expiry: true
    publish_separately: true
  no_auto_exclusion_when_connector_fails: true

classification:
  accepted_taxonomy_ref: CURRENT_APPROVED_VERSION
  label_provenance_required: true
  classification_owner_required: true
  inherited_label_requires_rule_evidence: true
  model_proposed_label: not_valid_until_policy_review
  conflicted_or_stale: not_in_valid_numerator
  unknown_content: not_equivalent_to_public
  manual_declassification:
    independent_approval_when_high_impact: true
    expiry_or_review_trigger: required
  freshness:
    rule_registry_ref: APPROVED_PER_SOURCE_FRESHNESS
    invalidation_events:
      - schema_changed
      - source_label_changed
      - new_derived_dataset
      - new_external_consumer
      - classification_policy_changed

metrics:
  inventory_source_health: required
  assigned_label_coverage: required
  verified_valid_coverage: required
  risk_tier_coverage: required
  field_level_coverage: required_for_sensitive_data
  lineage_propagation_coverage: required
  enforcement_coverage: independent_from_label_coverage
  unclassified_age_distribution: required
  unknown_and_partial_counts: required
  count_and_weighted_views: both_with_documented_weights
  zero_denominator: NA
  publish_snapshot_ref_and_taxonomy_version: true
  no_raw_data_in_metric_labels: true

alerts:
  high_risk_new_unknown_asset: owner_triage
  unexpected_public_or_external_sensitive_copy: security_incident_review
  high_risk_label_downgrade: independent_review
  scan_connector_unhealthy: coverage_unknown_alert
  old_verified_label_after_schema_change: stale_label_alert
  high_risk_purpose_or_recipient_drift: owner_triage
  repeated_failed_scans: platform_remediation
  alert_threshold_registry_ref: RISK_BASED_MONITORING_OBJECTIVES

data_protection:
  scanning_content_storage: no_raw_copy_by_default
  evidence_schema: metadata_only
  dashboard_access: role_and_tenant_scoped
  findings_export: separately_authorized
  metric_series_label_allowlist:
    - environment
    - source_type
    - unit_kind
    - risk_tier
    - classification_state
  no_field_values_or_secrets_in_alerts: true
  audit_and_retention_ref: GOVERNED_MONITORING_EVIDENCE_SCHEDULE

lifecycle:
  copies_in_scope: [logs, events, exports, backups, test, analytics, ai]
  deletion_and_restore_require_current_label_policy: true
  actual_disposition_outcomes: report_verified_pending_held_unknown
  unknown_external_copies: explicit_gap
~~~

### 30.1. Thresholds must not be elevated into legal requirements

Thresholds/severity must be based on risk, environment, contractual obligations, and owner approval. Do not use sample numbers like 95% as universal standards across all data or companies.

### 30.2. Missing policy is also a health issue

If the registry fails to return a taxonomy version or retention schedule, the evaluator should report POLICY_UNKNOWN/PARTIAL rather than treating all old labels as valid.

### 30.3. Data classification coverage differs from control enforcement coverage

Both must be measured in parallel, yet adding a label does not itself prove ACL, DLP, encryption, masked APIs, or deletion are working.

## 31. JSON: safe finding and snapshot evidence

A finding must give the owner enough to act **without copying raw sensitive data** into the alert stream.

~~~json
{
  "findingRef": "finding-demo-040",
  "snapshotRef": "snapshot-demo-2026-11-30",
  "sourceRef": "source-opaque-object-storage",
  "unitRef": "asset-opaque-4e8d",
  "unitKind": "object",
  "environment": "production",
  "riskTier": "high",
  "findingCategory": "LABEL_MISSING",
  "classificationState": "UNCLASSIFIED",
  "contentInspectionMode": "METADATA_ONLY",
  "taxonomyVersionRef": "TAXONOMY-V3",
  "ownerRef": "owner-role-ref",
  "firstDetectedAt": "2026-11-30T08:30:00Z",
  "lastObservedAt": "2026-11-30T09:00:00Z",
  "coverageLimitations": [
    "CONTENT_NOT_FULLY_INSPECTED",
    "EXTERNAL_COPIES_NOT_ENUMERATED"
  ],
  "severity": "HIGH_REVIEW",
  "workflowState": "OPEN",
  "evidenceRef": "evidence-controlled-ref",
  "nextAction": "OWNER_CLASSIFICATION_REVIEW"
}
~~~

### 31.1. Keep raw data out of finding messages

Avoid "Object contains phone +84..."; use category and controlledEvidenceRef. A detector log/event containing matched strings is also a data copy that must be suppressed/restricted and managed across its lifecycle.

### 31.2. EvidenceRef is not a credential

The ref only routes to an authorized evidence store; it must not be a bearer signed URL opening the raw file to anyone with the link.

### 31.3. Confidence and unknown

For example, metadata-only should not be marked VERIFIED_CONTENT without inspection. Include owner, nextAction, scan limitations, and timestamps to aid triage.

## 32. Java/Spring Boot: computing coverage from normalized facts

The sample below only calculates **coverage of eligible units already placed into the snapshot**. It does not discover hidden cloud sources, does not prove classification accuracy, and assumes an evaluator normalized the evidence. Records/enums are used for clarity.

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.HashSet;
import java.util.List;
import java.util.Objects;
import java.util.OptionalDouble;
import java.util.Set;

enum QualityState {
    VERIFIED,
    ASSIGNED_UNVERIFIED,
    INHERITED_UNVERIFIED,
    UNCLASSIFIED,
    UNKNOWN_CONTENT,
    CONFLICTED,
    STALE,
    INVALID,
    UNREACHABLE,
    PARTIAL_SCAN
}

record ClassificationFact(
    String unitRef,
    boolean eligible,
    QualityState state,
    Instant lastVerifiedAt,
    String taxonomyVersionRef,
    boolean trustedProvenance
) {}

record CoverageResult(
    long eligibleUnits,
    long validVerifiedUnits,
    long unresolvedUnits,
    OptionalDouble validRatio
) {}

public final class ClassificationCoverageCalculator {
    public CoverageResult calculate(
        List<ClassificationFact> snapshot,
        String currentTaxonomyVersion,
        Instant evaluatedAt,
        Duration allowedEvidenceAge
    ) {
        Objects.requireNonNull(snapshot);
        Objects.requireNonNull(currentTaxonomyVersion);
        Objects.requireNonNull(evaluatedAt);
        Objects.requireNonNull(allowedEvidenceAge);

        Set<String> uniqueRefs = new HashSet<>();
        long eligible = 0;
        long verified = 0;

        Instant cutoff = evaluatedAt.minus(allowedEvidenceAge);

        for (ClassificationFact fact : snapshot) {
            if (!uniqueRefs.add(fact.unitRef())) {
                throw new IllegalArgumentException("DUPLICATE_UNIT");
            }
            if (!fact.eligible()) {
                continue;
            }
            eligible++;

            boolean current = fact.state() == QualityState.VERIFIED
                && fact.trustedProvenance()
                && currentTaxonomyVersion.equals(
                    fact.taxonomyVersionRef()
                )
                && fact.lastVerifiedAt() != null
                && !fact.lastVerifiedAt().isBefore(cutoff)
                && !fact.lastVerifiedAt().isAfter(evaluatedAt);

            if (current) {
                verified++;
            }
        }

        return new CoverageResult(
            eligible,
            verified,
            eligible - verified,
            eligible == 0
                ? OptionalDouble.empty()
                : OptionalDouble.of((double) verified / eligible)
        );
    }
}
~~~

### 32.1. Do not accept verified from client-provided labels

ClassificationFact must come from a trusted snapshot/evaluator, not user-submitted JSON claiming state VERIFIED. Source owner, version, evidence, and provenance validation belong upstream.

### 32.2. allowedEvidenceAge is illustrative only

Production may require per-source rules: immutable objects differ from streaming tables. Separate a policy resolver if freshness is non-uniform, and invalidate on schema/content/purpose changes.

### 32.3. Duplicates are data pipeline bugs

Do not silently drop duplicates with a Set and report pretty metrics. If a physical copy and a logical asset share the same unitRef, fix the identity scheme rather than accepting double counts.

### 32.4. No population does not equal 100%

OptionalDouble.empty represents N/A. The UI/service contract should display population size=0 and source coverage status; do not convert empty to 1.0.

### 32.5. Unresolved includes unverified

The sample calculates `eligible - verified`, so unresolved can include Assigned-but-not-verified, Stale, Invalid, and Unknown. Categorizing causes requires additional breakdown rather than assuming all unresolved items lack labels.

## 33. Snapshot-based coverage evaluation pipeline

A workable operational pipeline can follow these steps:

1. **Read approved scope registry:** sources, business areas, environments, expected scan modes, risk priorities, owner refs.
2. **Create snapshotRef:** pin taxonomyVersion, policyVersion, snapshotAt, and watermarks.
3. **Discover sources/assets:** enumerate per provider pagination/quota with checkpoints/retries and permission awareness.
4. **Determine eligible units:** normalize identities, deduplicate while preserving physical copy dimensions per contract.
5. **Resolve labels:** source tags, catalog, inherited rules, content detector outputs, manually approved overrides.
6. **Validate evidence:** provenance/trust, taxonomy version, freshness, conflicts, content-mode limitations.
7. **Link lineage and copies:** downstream flows, outputs, event versions, backups/AI/exports.
8. **Check applicable controls:** field exposure, ACL/ABAC/masking/retention/deletion observations in scope.
9. **Materialize fact table:** one unit/state per snapshot, preserving unknown/partial.
10. **Publish aggregate metrics:** no raw PII in metric labels, snapshot consistency.
11. **Create findings:** unknown/unclassified/stale/downgrade/gaps, owner/risk/nextAction.
12. **Triage and remediate:** data steward, platform/SRE, security, owner resolve by type.
13. **Re-scan and verify:** actual field/label readback, monitor drift/regressions.
14. **Retain evidence:** approved schedule, access controls, no raw data copies by default.

### 33.1. A failing data pipeline must not report zero issues

On collector/connector outage, the pipeline must record scan health unknown. A failed scan must not mark previously discovered assets as "not found therefore deleted."

### 33.2. Eventual consistency and watermarks

Data catalogs, IAM providers, SaaS syncs, and object events have lag; a snapshot at T may hold source states from multiple timestamps. Record watermarks and partial labels without promising strong consistency where none exists.

### 33.3. Reconciliation after structural changes

A database ALTER TABLE ADD COLUMN or new API schema version should immediately create expected fields and classification review triggers rather than waiting for a periodic content scan.

## 34. Classification coverage and enforcement effectiveness

**Classified** means sensitivity is known; **protected** means appropriate controls are enforced. A fully labeled Restricted data source with public-read IAM remains unsafe.

### 34.1. Control mapping by label

| Data class/obligation | Controls that may apply | Illustrative evidence |
|---|---|---|
| Confidential contact | Field-level masked/raw access | API negative/positive tests |
| Restricted credential | No raw logging/export, secret management | Runtime payload/log canaries |
| Tenant-bound data | Row/object scope authorization | Cross-tenant tests |
| Sensitive export | DLP/recipient/expiry | Broker/export policies + audit |
| Regulated data | Purpose/residency/retention | Approved policy/route/copy map |
| Business critical status | Integrity validation/SoD | Update/publish authorization tests |
| Recovery-critical backup | IAM/KMS/restore safeguards | Scoped restore evidence |
| Free-text Unknown | Conservative handling/manual review | Detector+review status |

### 34.2. Control applicability must have an owner

A masking requirement may not apply to an encrypted storage blob the same way as UI output. Do not divide "control pass count" by the entire controls checklist regardless of applicability.

### 34.3. Evidence is context-specific

A 403 negative test for user U on resource R from IP A proves denial **in the tested context**, not that every other principal is blocked. Store verified scope and residual unknowns.

### 34.4. Multi-path effective access

Direct grants, group memberships, role trusts, OAuth app consents, signed URLs, public links, vendor copies, or backup restores can bypass a single test. Classification coverage metrics are only one input to access review/DLP control monitoring.

### 34.5. Correctly labeled data can still be processed outside purpose

Raw phone data in a warehouse labeled Restricted may still be queried by an analytics consumer and used for marketing against purpose. Purpose/recipient controls must be evaluated independently rather than treating labeling as processing authorization.

## 35. Alerting: from coverage gaps to verifiable action

Do not alert merely because a percentage shifts a few points; tie alerts to **sensitivity, count/volume, exposure path, freshness, severity, owner, and actionability**.

### 35.1. Alert categories

| Alert category | Example condition | Handling direction |
|---|---|---|
| NEW_HIGH_RISK_UNKNOWN | High-risk asset appears unlabeled | Immediate owner triage per policy |
| LABEL_DOWNGRADE | Restricted → Internal/Public without approval | Independent review |
| CONNECTOR_UNREACHABLE | Planned connector 403/timeout | Platform access repair |
| STALE_CLASSIFICATION | Label invalidated after schema change | Reclassification |
| LINEAGE_LABEL_LOST | Raw fields copied to untagged sink | Data flow review |
| NEW_EXTERNAL_RECIPIENT | New API/vendor/topic subscriber | Recipient approval |
| PUBLIC_SENSITIVE_EXPOSURE | Classified Restricted public/shared | Security incident process |
| UNCLASSIFIED_BACKUP_COPY | Snapshot lacks label mapping | Infra/records review |
| CLASSIFIER_QUALITY_DROP | QA recall drops on gold set | Detector calibration |
| COVERAGE_SNAPSHOT_STALE | Monitor not updating | Observability health |
| DELETION_RESURRECTION | Restored deleted record active | Block serving + lifecycle incident |

### 35.2. Severity depends on state, not just percentages

A newly public Restricted object, even at 99.99% overall coverage, can be an urgent incident, whereas a few new Internal schema fields may be a governance backlog item. Prioritize risk per approved rules.

### 35.3. Avoid alert storms and gamification

Group findings by source/owner/cause where possible rather than capturing 50,000 raw label screenshots. Maintain dedupe keys, episodes, expiring suppressions, and metrics comparing alert acknowledgment vs actual remediation.

### 35.4. Triage does not mean waiting to fix labels first

If an Unknown object is public, containment under authorized incident authority may be required before content classification completes. Do not wait for an AI classifier to be "95% confident" while exposure is ongoing.

### 35.5. Remediation verified vs requested

A ticket requesting reclassification is only a planned action; mark Resolved when source label, propagation, and applicable control readback pass in scope. Record Pending, Held, or Unknown when evidence is missing.

## 36. Dashboards and evidence must minimize data

To reduce risk, **coverage dashboards must not turn into a raw PII catalog**.

### 36.1. Access levels

- Executive: aggregate coverage, unknown share, high-risk counts, and trends only.
- Data steward: source/asset refs, label provenance, owners, and remediation.
- Security: authorized risk/control evidence, scope.
- Platform: connector health, scan mode, retries, and quotas.
- Incident/forensic: scoped case evidence, authorized direct source access when genuinely needed.

### 36.2. Do not use customer IDs as metric labels

Safer labels include environment, source_type, unit_kind, risk_tier, and label_state. Avoid raw object paths, owner emails, account numbers, tenant IDs, phones, or table keys carrying personal data. Metadata itself needs classification and access policies.

### 36.3. Findings must not contain match text

A DLP detector may spot a string resembling a card number or secret. Do not put raw matched substrings into Slack/email alerts; use detector category, count, and evidenceRef in a protected store.

### 36.4. Signed URLs and drill-down

Linking a dashboard to raw files via presigned URLs creates a bearer capability. Use an authenticated app detail view with current authorization; enforce TTLs and logs if presigned links exist.

### 36.5. Exporting coverage reports is data sharing

A CSV containing source paths, owner names, risk labels, or tenant mappings can be sensitive. Exports require actor, purpose, audience, permission, retention, and audit; do not equate dashboard read access with bulk export rights.

### 36.6. Evidence retention

Source scanner logs, classification findings, approval overrides, snapshots, and test canaries have their own lifecycle. Maintain approved schedules/holds and disposal processes rather than keeping raw matches or debug exports forever for audit convenience.

## 37. Quality assurance for classification, not just completeness

A system can label 100% of objects yet mislabel 20% of actual content. Reports therefore need both **metadata coverage** and **classification quality**.

### 37.1. Sourced reference/gold sets

Build a sample set reviewed by data owners/stewards across classes/cases, preferring synthetic or approved de-identified examples; cover free text, encrypted attachments, multilingual content, structured identifiers, and derived records. Do not use production PII as a public benchmark.

### 37.2. Precision and recall

For a target label (e.g., Restricted content) on a verified test set:

\[
\mathrm{Precision}=\frac{TP}{TP+FP},\qquad
\mathrm{Recall}=\frac{TP}{TP+FN}
\]

- TP: detector correctly identifies a case belonging to the class.
- FP: detector assigns the class when it does not actually belong.
- FN: detector misses the class.
- TN: remaining cases correctly classified as not belonging to the class.

When a denominator is 0, record N/A and sample size. Detector precision/recall does not equal system-wide coverage; it only evaluates accuracy on the tested population/distribution.

### 37.3. Multi-class, multi-level data labels

A file holding both PII and business secrets may be labeled via multi-label taxonomy or most-restrictive propagation. When computing a confusion matrix, define the target class/rule first; do not collapse everything into binary Public/Restricted while ignoring Integrity/Availability.

### 37.4. Risk-stratified sampling

Sampling high-risk data, new schemas, and underrepresented sources more heavily increases failure detection, yet a stratified sample **is not automatically statistically representative** of the whole population. When estimating overall prevalence, apply proper inclusion probabilities/weights and report confidence/limitations.

### 37.5. Reviewer disagreement

Two data stewards may disagree on a label when purpose is unclear. Record the conflict, taxonomy rule, adjudicator, and policyVersion; do not apply "majority vote → Public" for data with unresolved risk.

### 37.6. Drift detection

A detector with previously high recall can degrade when new data introduces QR codes, multiple languages, nested JSON, or encoded content. Track false negatives by source/content type and trigger versioned retraining/rule revisions.

## 38. SLIs/SLOs for classification monitoring

An **SLI** is a measured quantity; an **SLO** is an approved target; an **alert threshold** is a response rule. Do not infer legal SLAs from examples.

### 38.1. Recommended SLI suite

- Source connector success/coverage within planned scope.
- Time since last successful inventory scan.
- Eligible field count, valid verified count, unresolved count.
- High-risk valid coverage and unknown exposure age.
- Time-to-classify from first seen to verified.
- Label changes requiring approval and downgrade incidents.
- New fields/versions without source classification.
- Missing/stale lineage propagation.
- Control verification coverage within applicable scope.
- Owner remediation latency and unowned findings.
- Classification QA recall/precision on approved gold sets.
- Data-copy classification/retention completeness.
- Monitoring exporter/queue errors and missed-event counts.

### 38.2. Illustrative target examples

A team might propose: "New production Restricted assets must be reviewed within the risk-tier target window; all failing source connectors detected before the next reporting window; no unresolved publicly exposed Restricted objects beyond the incident response window." Actual time targets must be set by owners with appropriate on-call coverage.

### 38.3. Coverage SLOs need explicit exceptions

If a planned SaaS connector lacks API field enumeration, the objective must document the capability gap and compensating controls. Do not silently exclude it or set `asset_count=0` to meet an SLO.

### 38.4. SLOs must not incentivize fake labeling

A team pressured to hit 99% may bulk-assign Internal/Public. Pair SLOs with evidence validity, label QA, sensitive-source coverage, and downgrade approvals to curb gaming.

### 38.5. Monitoring availability

If the pipeline fails, gauge metrics may retain their last known values, keeping dashboards green while the scanner is dead. Track `snapshot_age_seconds`, source health, exporter heartbeats, and data-quality checks independently.

## 39. Event-driven triggers and risk-based scan schedules

Nightly/weekly batch scans are insufficient for all data. A public Restricted object can be created and deleted between two scans.

### 39.1. Triggers to watch

| Trigger | Checks required |
|---|---|
| New table/column/JSON path | Classification + purpose + downstream API |
| New bucket/object/version | Label, ACL, content capability |
| New external share/public link | Sensitive class + effective recipients |
| New OAuth/SaaS integration | Fields, scopes, region, vendor retention |
| New API response field | Source label + output profile |
| New broker event/schema version | Payload/key/header labels, consumers |
| New CI artifact/test snapshot | Test data label + TTL |
| New log/APM attribute | Secret/PII/log minimization coverage |
| Data owner override/declassification | Approval + history + related copies |
| Source label upgraded | Downstream propagation/controls |
| New analytics/RAG index | Derived classification + ACL lineage |
| Restore/backfill/replay | Current label/tombstones/policy |
| Retention or hold changed | Copy disposition and access |
| Scanner failure/permission revoked | Unknown coverage + owner |
| Incident or policy taxonomy revision | Re-evaluate affected labels |

### 39.2. Do not treat event arrival as ground truth

An OBJECT_CREATED event may never arrive if provider configuration is wrong or a queue is full. Combine event-driven detection with periodic reconciliation, watermarks, and scan health.

### 39.3. Risk-based cadence

Streaming Restricted exports may need near-real-time detection, while static documentation that rarely changes can be scanned less often. Cadence must follow business impact, data change frequency, scan cost, provider quotas, and operational SLOs rather than a single interval for every source.

### 39.4. Blast radius of taxonomy updates

When label definitions change, a million inherited labels may require re-evaluation. Prevent load spikes via batch scheduling, dependency graphs, and incremental scans, while reporting stale/pending status rather than assuming validity.

## 40. Incident runbook: unlabeled Restricted object appears publicly

### 40.1. Context

An object storage scanner detects a contact export CSV with public read permission, missing classification, and `lastModified` after the previous scan. Data may be exposed, yet the scanner only reads metadata and is not authorized to open raw content.

### 40.2. Response procedure

1. **Verify the finding:** sourceRef, object/versionRef, environment, scanner mode, label state, public policy signal, timestamp, and confidence.
2. **Establish authority:** storage/data owner, security on-call, incident workflow; do not access Restricted content directly if unauthorized.
3. **Contain per policy:** for active exposure, apply scoped/authorized containment before waiting for full classification when policy allows.
4. **Check effective access:** public/bucket policies, signed URLs, object versions, anonymous links, and alternate paths within provider scope.
5. **Classify via authorized methods:** data owner/context + safe detectors; if evidence is lacking, keep Unknown/HighRiskReview.
6. **Record metadata-only evidence:** controlled objectRef, policyVersion, decision, time, scan mode, and evidenceRef; do not paste CSV/phone into alerts.
7. **Assess data lineage:** export source, events, CI jobs, partner transfers, retained logs, and backups.
8. **Inspect access logs if available:** state coverage and limitations; empty logs do not prove nobody downloaded it.
9. **Revoke/narrow sharing:** verify change accepted and actual effective denial in test context.
10. **Handle copies:** if downloads or vendor recipients exist, link lifecycle/incident workflows without equating revoke with data erasure.
11. **Re-scan:** verify current classification/ACL state, source/child versions, and regressions.
12. **Root cause:** source export defaults, missing schema label propagation, IaC policy, scanner gaps; fix at the source.
13. **Report results:** Verified paths, Pending, Held, Unknown, risk owner, and next action.

### 40.3. Do not read raw data merely to boost confidence

If raw content is not needed for containment, do not copy the CSV to a local laptop or support chat. Classification can often be established first from trusted source schema/copy lineage with an appropriate confidence level.

### 40.4. Evidence must be time-bound

An object public at T and fixed via ACL at T+10 minutes will look private in a later scan, which does not prove no exposure happened before T+10. Store observedAt, changeAt, verificationAt, and log coverage.

### 40.5. Different paths require evaluation

A direct object grant may be removed while a signed URL remains valid, a CDN cache holds a copy, or downloaded files persist. Report data access closure separately from copy disposal.

## 41. Runbook for periodic classification coverage operations

### 41.1. Prepare snapshot

- Retrieve approved source scope and taxonomyVersion.
- Confirm unit_kind, eligibility/exclusions with owners and validity.
- Check connector credentials/permissions, pagination, and scan capability.
- Lock snapshotRef, time window, watermark, and policyVersion.
- Ensure no unauthorized scanning of production raw content.

### 41.2. Collect and normalize

- Enumerate sources/assets/fields/versions; deduplicate identities.
- Resolve labels and provenance; separate direct/inherited/proposed.
- Apply freshness, conflicts, and policy-driven invalidation.
- Link lineage and copies; check for missing tags at sinks.
- Separate known eligible from excluded/unknown source counts.
- Materialize fact table and validate totals.

### 41.3. Evaluate results

- Check C_assigned, C_valid, high-risk, source health, unknown, stale, and enforcement coverage.
- Compare with previous snapshot under stable scope; analyze new assets.
- Review label downgrades/conflicts and high-impact unclassified items.
- QA sample by risk and content modality.
- Distinguish data changes from scanner outages.

### 41.4. Triage

- Assign owner and next action for each source/field finding.
- Escalate public/high-risk exposures via the incident path.
- Repair connector failures and unobserved sources.
- Route classification decisions to data owners/stewards.
- Track provider/site limitations and approved exceptions.
- Do not assign Public merely to close a ticket.

### 41.5. Verify

- Re-scan actual source tag/content profiles in scope.
- Check runtime API/event/warehouse propagation.
- Confirm control evidence if required.
- Record verifiedAt/policyVersion/evidenceRef.
- Do not mark full coverage while missing sources remain outside the denominator.

## 42. Case study: delivery system with a 97% dashboard yet high risk

### 42.1. Architecture

A simulated enterprise runs an Order Service (Spring Boot), PostgreSQL, MongoDB notes, Redis, Kafka, cloud object storage, support CRM, partner gateway, data warehouse, observability backend, nightly backups, CI test environments, and a RAG support bot.

Illustrative fields:

| Field/asset | Classification | Notes |
|---|---|---|
| orderRef/status | Internal/linkable | Tenant/record authorization |
| recipientPhone/address | Confidential | Task-based sharing/masking |
| paymentCredentialRef | Restricted | No raw export/logging |
| supportNote | Unknown unstructured | May contain secrets/PII |
| deliveryStatistics | Derived, review-specific | Small cohort inference |
| event outbox/DLQ | Derived from source labels | Retained copies |
| backup snapshot | Inherited + obligations | Restore/tombstones |
| RAG chunks | Source lineage + current ACL | Not automatically Public |

### 42.2. Monitoring baseline

There are **12 planned connectors**: 10 healthy, 1 partial due to pagination, and 1 failed due to 403. Across the **10 scannable sources in the snapshot**, there are **1,000 eligible fields**. Classification states:

| Risk tier | Verified | Assigned unverified | Stale | Conflicted | Unknown | Total |
|---|---:|---:|---:|---:|---:|---:|
| High | 100 | 50 | 25 | 10 | 15 | 200 |
| Other | 680 | 50 | 45 | 10 | 15 | 800 |
| **Total** | **780** | **100** | **70** | **20** | **30** | **1,000** |

By definition, assigned labels comprise Verified + Assigned-unverified + Stale + Conflicted = **970/1,000 = 97%**. However, **valid verified is only 780/1,000 = 78%**, and within high-risk only **100/200 = 50%**. This is the meaningful picture for managing risk.

### 42.3. What is unknown

The partial/failed connectors may hold additional fields absent from the 1,000; therefore do not claim "78% of all enterprise data." The metric applies only to 78% of known eligible observed fields with documented source coverage gaps.

### 42.4. Actual findings

- Free-text `supportNote` had content scans missing attachments.
- New API field `rawRecipientPhone` declared in OpenAPI lacked a field profile.
- New object storage export CSV lacked a label and had a public link.
- Kafka event v2 added `address` in payload with an unreviewed consumer registry.
- RAG chunks from Restricted documents were labeled Internal due to lost source tags.
- APM logger captured `supportNote` even though diagnostic schema allowed only error categories.
- Backup snapshot carried V1 source classification despite a current upgrade to Restricted.
- CI fixture was seeded with an unapproved data copy.

### 42.5. Decisions and owners

| Finding | Priority | Remediation |
|---|---|---|
| Public CSV Restricted/Unknown | Incident priority | Contain + verify access + copy review |
| Unreviewed API raw field | High | Block/restrict output + data owner approval |
| Kafka payload expansion | High | Minimal event profile, recipient review |
| RAG lost label | High | Source lineage + ACL gate/reindex |
| APM free text | High | Source omission + vendor copy review |
| Backup stale classification | High/Medium by context | Tag/restore current policy gate |
| Support attachment scan gap | Review | Modality coverage, manual handling |
| Nonprod fixture | Review/incident per actual data | Synthetic replacement + cleanup |
| Partial/failed connector | Coverage unknown | Fix auth/pagination + rescan |

### 42.6. Fluctuation after expanding inventory

Suppose the team labels/verifies **110 fields** from the old snapshot, while scanning a new source discovers **120 eligible fields** not yet valid. With no other changes, the valid numerator = 780+110=890; denominator = 1,000+120=1,120; valid coverage is about **79.46%**. The rate rose slightly despite a substantial increase in valid fields and broader inventory; report absolute gains, discovery delta, and high-risk scope.

### 42.7. Do not use 97% as "OK" to ignore field reality

97% assigned does not prove the API raw field is permitted or the public CSV is contained. Dashboards should prioritize high-risk unknown/public exposures even when overall coverage barely moves.

### 42.8. Deliverable summary

An accurate report states: observed field coverage, source health (10/12 healthy with one partial/one failed), classification quality caveats, high-risk backlog, control evidence, incident dispositions, owners, and next scan. Do not claim all backups/vendor copies are resolved without actual evidence.

## 43. Monitoring pipeline testing strategy

### 43.1. Unit tests for evaluators and metric contracts

- Correctly classify Verified, Assigned, Proposed, Unknown, Stale, and Conflict states.
- Taxonomy/label provenance updates invalidate states per policy.
- Division by 0 never yields 100%.
- Deduplicate canonical identities and handle duplicate physical copies per unit contract.
- Label inheritance is valid only when rule/provenance/freshness are approved.
- High-risk weights/buckets never default Unknown to LOW.
- Snapshot timestamps and watermarks are comparable.
- Manual overrides/exceptions carry owner, expiry, and reviewer.
- Findings include severity, sourceRef, owner, and no raw matched text.
- Eligibility filters never silently drop failing sources.

### 43.2. Illustrative Java/JUnit verification calculation

~~~java
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import org.junit.jupiter.api.Test;
import static org.junit.jupiter.api.Assertions.*;

public class ClassificationCoverageCalculatorTest {
    private final ClassificationCoverageCalculator calculator =
        new ClassificationCoverageCalculator();

    @Test
    void verifiedAndUnknownAreNotEquivalent() {
        Instant now = Instant.parse("2026-11-30T10:00:00Z");

        List<ClassificationFact> snapshot = List.of(
            new ClassificationFact(
                "field-safe-1", true, QualityState.VERIFIED,
                now.minusSeconds(3600), "taxonomy-v3", true
            ),
            new ClassificationFact(
                "field-safe-2", true, QualityState.UNKNOWN_CONTENT,
                null, null, false
            )
        );

        CoverageResult result = calculator.calculate(
            snapshot, "taxonomy-v3", now, Duration.ofDays(1)
        );

        assertEquals(2, result.eligibleUnits());
        assertEquals(1, result.validVerifiedUnits());
        assertEquals(1, result.unresolvedUnits());
        assertEquals(0.5, result.validRatio().orElseThrow(), 1e-9);
    }

    @Test
    void noEligiblePopulationIsNotFullCoverage() {
        CoverageResult result = calculator.calculate(
            List.of(),
            "taxonomy-v3",
            Instant.parse("2026-11-30T10:00:00Z"),
            Duration.ofDays(1)
        );
        assertEquals(0, result.eligibleUnits());
        assertTrue(result.validRatio().isEmpty());
    }

    @Test
    void staleEvidenceDoesNotEnterValidNumerator() {
        Instant now = Instant.parse("2026-11-30T10:00:00Z");
        CoverageResult result = calculator.calculate(
            List.of(
                new ClassificationFact(
                    "field-safe-3", true, QualityState.VERIFIED,
                    now.minus(Duration.ofDays(5)), "taxonomy-v3", true
                )
            ),
            "taxonomy-v3", now, Duration.ofDays(1)
        );
        assertEquals(0, result.validVerifiedUnits());
    }
}
~~~

### 43.3. Limitations of unit tests

Passing calculator tests proves only the logic over normalized facts. They do not catch a scanner hitting 403, missing SaaS apps, API pagination bugs, or wrong provenance. Source integration tests and E2E data-flow tests are required.

### 43.4. Integration tests for connectors

- Database metadata reads and column listings under proper authority.
- Cloud object enumeration including versions if required by policy.
- API pagination, rate limits, short reads, retries/checkpoints.
- SaaS permissions/unsupported field endpoints.
- Label readback/source mutations and conflict resolution.
- Broker event schema history and DLQ/replay paths.
- Files: encrypted, archive, text, image, unsupported formats.
- Backup snapshot label mappings and restore gates.
- RAG source label/ACL propagation.
- Runtime new/unknown fields in API responses.

### 43.5. End-to-end tests with synthetic content

Create fake assets with Internal/Confidential/Restricted, nested fields, and Unknown; run discovery → classification → evidence → materialized metrics → alert → remediation → rescan. Do not use production phones/credentials to test metrics.

### 43.6. Positive and negative coverage

Test not only "unclassified objects trigger alerts," but also "new assets with valid labels and evidence are counted accurately," "healthy connectors do not raise false failures," "approved labels preserve valid business processing," and "mandatory audits are not dropped by sampling."

## 44. Classification coverage test matrix

| Scenario | Expected result |
|---|---|
| 10 assets, 8 valid | Valid coverage 8/10 in scope |
| 10 assets, 10 assigned but 2 stale | Assigned 10/10; valid at most 8/10 |
| Denominator = 0 | N/A, do not report 100% |
| Unlabeled field | Unclassified in denominator |
| Field label=UNKNOWN | Not treated as Public/Verified |
| Classifier only proposes label | Assigned proposed, not auto verified |
| Valid human owner override | Evaluated per appropriate rule/version |
| Owner self-downgrades Restricted to Public | Independent review/policy violation |
| Label past validity window | Stale, excluded from valid numerator |
| Schema/source changed after verification | Invalidate/re-review |
| Policy taxonomy version changed | Rebaseline/stale review |
| Label conflict between source/sink | CONFLICTED finding |
| Valid inherited label from parent | Has provenance and rule |
| Inherited label lacking sourceRef | Not verified |
| Parent label escalated | Re-evaluate downstream |
| Small derived aggregate with inference risk | Classification review |
| ML model confidence 0.99, uncalibrated | Not auto-assumed correct |
| Detector false-negative | Caught by QA recall test |
| RegEx matches fake phone | Precision/false-positive review |
| Unreadable encrypted ZIP | Unknown content, not Public |
| Un-OCRed PDF image | Partial modality coverage |
| Email subject scanned, attachment skipped | Partial, not full |
| Raw phone inside dynamic JSON key | Runtime field discovery/review |
| Table labeled but new column missing | Field-level gap |
| OpenAPI v2 adds raw field | Contract/classification drift |
| Unscoped GraphQL nested field | Field auth/control finding |
| Kafka schema registry covers only latest version | Historical version gap |
| Kafka key contains email | Classify metadata; privacy finding |
| Event mirrored to warehouse | Lineage and recipient review |
| DLQ retains old raw event | Copy/retention classification gap |
| API error log contains token | High-risk observability finding |
| New APM exception attribute | Unknown attribute/detection alert |
| Metrics label contains customerRef | Metric privacy regression fail |
| CI artifact contains production snapshot | Test-data governance finding |
| Old backup object version lacks label | Copy coverage incomplete |
| Restore resurrects deleted record | Restore gate fail |
| SaaS connector returns 403 | Source UNREACHABLE, no false 100% |
| SaaS API returns 200 but drops pages | PARTIAL_SCAN, not healthy |
| Source scanned metadata-only | Do not claim content verified |
| Planned source emits no fact rows | Health metric still reports missing |
| Source holding most Restricted data fails | High risk despite connector count |
| Inventory expands by 200 assets | Scope delta and denominator change |
| Duplicate scanner retries | No double counting |
| Physical copy differs from logical source asset | Clear unit contract/copy metric |
| Source asset disappears on connector outage | Do not treat as deleted |
| Approval exception expires | Coverage finding with owner |
| Valid data label yet public ACL | Separate enforcement finding |
| Negative read test 403 | Test scope only, not universal deny |
| Public signed link exists | Separate effective access |
| Unenumerated vendor copy | Unknown copy/recipient coverage |
| Deletion request Accepted | PENDING, not Verified |
| Active hold blocks disposal | HELD, preserve lawful scope |
| Missing owner on high-risk asset | Governance gap/escalation |
| Client-sent label PUBLIC | Untrusted provenance rejected |
| 100% assignment via auto Public | QA/provenance fail |
| Snapshot age exceeds threshold | Monitoring stale alert |
| Prometheus exporter drops data | No-data/health alert |
| Coverage gauge numerator > denominator | Pipeline consistency fail |
| Weight policy changes unversioned | Noncomparable history |
| High-risk 50%, overall 95% | Expose risk-tier gap |
| Unclassified source exists only 2 minutes | Event-driven discovery limitation |
| Metric store holds raw object path | Evidence privacy violation |
| Finding alert contains raw phone match | Privacy leak |
| Dashboard analyst queries another tenant | Denied |
| Classification ticket closed without readback | Not verified |
| Source scan succeeds but labels wrong | QA accuracy finding |
| Multiple source names map same asset | Identity/dedup validation |
| Non-uniform snapshot timestamps | Watermark/partial warning |
| Approved declassification via transformation | Validate inference/authority |
| New AI/RAG index loses source ACL | Propagation/control gap |
| Human reads high-risk object via backup | Privileged access review |
| Security scanner suddenly loses permissions | Connector health alert |
| 0 Unknown due to offline scanner | Never report clean |

### 44.1. Test scope

Each test records synthetic data, connector/service version, taxonomy/policy version, observation path, timestamp, and expected and actual states. Do not put raw source data into failure reports.

### 44.2. Dashboard publication criteria

Publish verified counts/coverage only if snapshot and data-quality checks pass. If partial, display last known **with a clear stale/partial banner or state**, rather than treating stale data as real-time truth.

### 44.3. Do not demand "everything at 100%" regardless of reality

A source that does not yet support full content inspection can still be governed via conservative classification and compensating controls per owner. Report coverage type and unknowns rather than faking completeness.

## 45. Anti-patterns that distort classification coverage

| Anti-pattern | Consequence | Better approach |
|---|---|---|
| "Every asset has a tag = 100%" | Wrong/old tags still counted | Valid + verified + freshness |
| Denominator is scan success only | Failing sources vanish | Separate planned source health |
| Unreachable excluded from scope | False green dashboard | Explicit unknown coverage |
| Marking Unknown as Public | Sensitive data exposure | Conservative review |
| Bulk-assigning Public to meet KPI | Metric gaming | Provenance/QA/SoD |
| Counting tables only | Misses new fields/dynamic paths | Field-level coverage |
| Measuring bytes only | Small critical credentials hidden | Risk tiers and counts |
| Mixing assets and fields | Meaningless ratios | Stable unit definitions |
| Unversioned taxonomy | Incomparable trends | Policy version + rebaseline |
| Counting LABEL_ASSIGNED as VERIFIED | Overclaiming | Separate metrics |
| Inherited = direct verified | Misses propagation failures | Inheritance evidence |
| Unsupported OCR treated as empty | False Public | Scan modality limitations |
| ML confidence=90% means accuracy=90% | Miscalibration | Gold-set validation |
| Scanning only current object version | Old raw versions remain | Version-aware inventory |
| Scanning only primary DB | Logs/CI/backups/SaaS missed | Cross-copy inventory |
| Latest event schema represents all messages | Old DLQ/replays missed | Versioned topic coverage |
| Scanner API 200 = full success | Missed pagination/capabilities | Completeness checks |
| 100% field labels = protected | ACLs/exports remain open | Separate control evidence |
| Single score grading all teams | High-risk gaps hidden | Risk buckets + unknowns |
| One freshness TTL for all sources | Inaccurate/stale | Per-source policy |
| Missing from snapshot => asset deleted | Outage mistaken for deletion | Lifecycle verification |
| Label mismatch auto-downgrades source | Sensitive sink becomes Public | Data owner/transform review |
| Alerting only on % drops | Public critical files missed | Risk/event triggers |
| Not tracking time-to-classify | Ephemeral exposure hidden | Time-based metrics |
| Metric labels are raw file paths | Metadata/PII leak | Aggregate labels |
| Findings store matched secrets | Monitoring itself leaks | Metadata-only evidence |
| Ticket closed on API accepted | Remediation unverified | Provider readback |
| Skipping positive tests | Overly restrictive monitoring | Healthy data flow tests |
| No alerts = no issues | Pipeline may be dead | Scan/exporter heartbeat |
| Sample thresholds treated as law | Broken governance | Approved risk-based SLOs |
| Exemptions without expiry | Permanent blind spots | Scoped exceptions |
| Ignoring external vendors | False universal claims | Pending/Unknown recipients |

## 46. Scenario exercises and hints

### A. 100/100 tables labeled, yet 15 new columns unreviewed

**Question:** Which dashboard is accurate?

**Hint:** Asset-level label coverage may be 100% within the known population, yet field-level valid coverage is lower; report denominator and schema delta clearly.

### B. SaaS connector returns 403, asset count drops

**Question:** Can the vanished assets be assumed deleted?

**Hint:** No. The source is unreachable; retain the last known snapshot with a stale flag, report Unknown coverage, and route to owner repair.

### C. System bulk-assigns PUBLIC to reach 99%

**Question:** Does this number prove accurate classification?

**Hint:** No. Check provenance, owner approval, detector QA, and downgrade governance.

### D. A small bucket holds an unlabeled Restricted credential

**Question:** Should it be prioritized despite high weighted coverage?

**Hint:** Yes. High-risk findings/potential exposures require action under incident policy regardless of overall %.

### E. Regex finds no PII in a scanned file

**Question:** Can it be marked VERIFIED_PUBLIC?

**Hint:** Not yet. Detector false negatives, scan modality, source context, and owner review must be considered.

### F. Email subject scanned, attachment is an image

**Question:** Is the scan complete?

**Hint:** No if content inspection policy requires it; report text-only/attachment-unscanned and Unknown.

### G. Table is Confidential, yet mirrored partner events lose labels

**Question:** Which metric catches this?

**Hint:** Lineage/label propagation coverage and recipient approval, distinct from the source label metric.

### H. Same field copied to backups three times

**Question:** Should it be counted four times?

**Hint:** Depends on the unit contract. Logical source-field coverage counts once; physical copy/lifecycle coverage may count four with clear identifiers.

### I. Schema registry reports event v2 compatible, yet adds raw phone

**Question:** Should it pass merely because it is wire-compatible?

**Hint:** No. Privacy/recipient/classification reviews must be independent.

### J. Snapshot hits 90%, yet 2 sources were never scanned

**Question:** Can we state "90% of company data is classified"?

**Hint:** No. State only "90% of eligible observed units" plus source coverage gaps.

### K. A new source doubles the denominator

**Question:** Does a coverage drop mean worse performance?

**Hint:** Not necessarily. Report discovery expansion, absolute verified counts, scope changes, and like-for-like trends.

### L. API status field is valid, yet any user can export raw CSV

**Question:** Does complete classification mean protected?

**Hint:** No. Enforcement/effective access and export actions are separate.

### M. Prometheus dashboard shows no series

**Question:** Should it report 100% because nothing is unclassified?

**Hint:** No. Missing telemetry/zero denominator must yield N/A and an alert.

### N. Data owner approves declassification after aggregation

**Question:** Is the output automatically Public?

**Hint:** Require valid transform evidence, small-cell/inference risk assessment, and approved output classification.

### O. Outbox replay restores deleted contact from an old event

**Question:** What needs checking?

**Hint:** Copy lineage/retention, current deletion registry, tombstones, and restore/replay gates.

### P. Security scanner logs literal matched phone in a Slack alert

**Question:** What is the issue?

**Hint:** The alert creates a new data copy. Use category/count/opaque evidenceRef and access-controlled details.

## 47. Maturity model and rollout roadmap

### 47.1. Level 0: No reliable denominator

Teams report percentages from spreadsheets or raw scanner outputs without knowing planned sources, asset identities, versions, owners, or unknowns. **First step:** define scope, metric contracts, and source inventory—not buying prettier dashboards.

### 47.2. Level 1: Inventory and label assignment

Maintain a source registry, basic labels, and owners for production tables/buckets. Report assignment coverage and unknowns by source. Prioritize detecting credentials/PII on high-risk surfaces first.

### 47.3. Level 2: Verified classification and freshness

Enforce taxonomy versions, provenance, inherited rules, conflicts, stale invalidation, manual review, field-level QA, and per-tier coverage. Metrics stop equating "has a tag" with verified.

### 47.4. Level 3: Cross-copy propagation and control evidence

Expand to APIs, events, logs, backups, SaaS, nonprod, and AI. Measure lineage, recipient/copy coverage, and verification of effective access/masking/DLP/retention; establish on-call findings and time-to-classify.

### 47.5. Level 4: Event-driven and feedback-driven assurance

Implement schema/object/share triggers, synthetic canary tests, classifier QA drift tracking, incident integration, owner feedback, business-risk prioritization, stable SLOs, and runtime data-flow reconciliation—while still reporting known limitations without promising perfect detection.

### 47.6. Risk-first execution

You do not need to scan every low-value file before resolving a public Restricted dataset. Start with high-risk sources and export/share/restore paths, then expand scope deliberately.

## 48. Metric and reporting design checklist

### 48.1. Definitions

- [ ] Every metric has a name/version, unit_kind, approved scope, and population.
- [ ] Numerator and denominator are stated explicitly by formula.
- [ ] Zero denominator = N/A, never fake 100%.
- [ ] Snapshot time, taxonomyVersion, policyVersion, and freshness are reconcilable.
- [ ] Assigned vs valid verified vs enforced labels are defined separately.
- [ ] Inherited/manual/auto-proposed/conflicted/stale/Unknown states are distinguished.
- [ ] Exemptions have owner/scope/expiry and are reported separately.
- [ ] Risk weights have owners/policies; Unknown is never defaulted to LOW.

### 48.2. Inventory and quality

- [ ] Planned sources include failing/403 connectors.
- [ ] Scan modes (metadata/content/sampled/field) are accurately recorded.
- [ ] Pagination/rate-limit/partial scans carry health evidence.
- [ ] Asset/field/version identities are deduplicated per unit contract.
- [ ] Dynamic schemas, free text, images, and encrypted files have Unknown handling.
- [ ] High-risk fields are classified at the granularity needed for enforcement.
- [ ] Labels have trusted provenance, review, and invalidation triggers.
- [ ] Gold-set QA/false negatives are monitored separately from coverage.

### 48.3. Cross-copy and policy

- [ ] API/event/warehouse outputs have source-to-sink lineage.
- [ ] Kafka keys/headers/old schemas/DLQs are reviewed.
- [ ] Logs/APM/CI/test artifacts are in the appropriate source inventory.
- [ ] Backups/object versions have label/retention/hold/copy refs.
- [ ] AI/RAG indexes/source ACLs/derived classifications have lineage.
- [ ] External partners/SaaS recipients and exports have review scope.
- [ ] Enforcement evidence is reported separately from classification metadata.
- [ ] Deletes/restores/replays do not drop from tracking merely because a source row was deleted.

### 48.4. Dashboards

- [ ] Display source scan health, eligible population, valid %, and Unknowns.
- [ ] Display high-risk tiers and worst unclassified exposure age.
- [ ] Display trends with scope deltas; never compare snapshots with differing units/policies.
- [ ] Alert on public sensitive exposure independently of overall %.
- [ ] Metric labels contain no PII, raw paths, object names, or secrets.
- [ ] Dashboard drill-down enforces role/tenant/purpose scopes and export permissions.
- [ ] Missing exporters/data are never colored green.
- [ ] Reports state evidence coverage, uncertainty, and next actions.

## 49. Operational checklist and key takeaways

### 49.1. Before running a scan

- [ ] Scope registry, owners, and taxonomy are confirmed.
- [ ] Connector IAM and scan capabilities are verified.
- [ ] Content inspection scope is authorized without arbitrary raw copying.
- [ ] Sampling is designed and documented if used.
- [ ] SnapshotRef, watermark, and source freshness objectives are locked.
- [ ] Fallbacks exist when sources are unreachable/partial without artificially shrinking denominators.

### 49.2. During calculation

- [ ] Canonical identity/duplicates/versions and unit_kind are valid.
- [ ] Classification states are mutually exclusive per the metric contract.
- [ ] Untrusted/stale/conflicted labels do not count as valid.
- [ ] Missing C/I/A and obligations are reported on their proper dimensions.
- [ ] Weighting, per-tier breakdowns, and raw counts are consistent.
- [ ] Zero/no-data is treated as N/A/Unknown, never 100%.
- [ ] SQL/PromQL outputs match the approved source snapshot.
- [ ] Numerator never exceeds denominator and exporter heartbeat is alive.

### 49.3. When handling findings

- [ ] Public high-risk data routes to the right incident priority.
- [ ] Connector scan failures have platform owners and remediation.
- [ ] Manual classification/declassification has authority/SoD.
- [ ] Source label changes trigger downstream re-evaluation.
- [ ] Enforced controls (ACL, masking, DLP, retention) have separate evidence.
- [ ] Reclassification tickets are not marked VERIFIED before source readback.
- [ ] Expiring exceptions have owners/deadlines and re-reviews.
- [ ] Raw matches/phones/credentials are never logged in findings or alerts.

### 49.4. When reporting and closing work

- [ ] Use "within known eligible units" when source gaps exist.
- [ ] Explicitly state planned/healthy/partial/unreachable sources.
- [ ] Include eligible denominator, numerator, unit, policy, and snapshot version.
- [ ] Report full assigned/valid/high-risk metrics rather than a single number.
- [ ] State detection QA limitations and reasonable confidence.
- [ ] Separate Verified, Pending, Held, and Unknown across copies.
- [ ] Maintain runtime monitoring and triggers for schema/vendor/label changes.
- [ ] Evidence/copy files follow policy for access, retention, and deletion.
- [ ] Conclude only what was observed and verified.

---

**Key takeaway:** **Classification coverage** is not simply counting how many assets carry a tag. Trustworthy metrics must specify **scope and denominator, counting unit, inventory source, field granularity, taxonomy/policy version, provenance, freshness, inherited labels, Unknown/partial sources, and detector quality**. Report **assigned**, **valid verified**, **high-risk/risk-weighted**, **source discovery/scan health**, **lineage/copy propagation**, and **effective control coverage** as related yet **distinct** measures. A "97% achieved" dashboard must never conceal a public Restricted object or an unscanned SaaS source. Logs, backups, CI/test data, APIs/events, analytics, AI/RAG, and external copies must all be tracked in the data map and retention/deletion lifecycle. All findings, metrics, alerts, and evidence must also **minimize sensitive data**. Finally, **claim "covered" only within the scope backed by evidence**, openly surface Unknown/Pending/Partial items, and attach owners with actions, deadlines, and the next verification check.
