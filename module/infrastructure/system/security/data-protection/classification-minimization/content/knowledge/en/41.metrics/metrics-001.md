# Inventory coverage

## Learning objectives

After studying **Inventory coverage**, learners can:

- Explain **data inventory coverage** as the proportion and extent to which **data assets, storage systems, data fields, processing flows, copies, and accountable owners** within a defined scope are discovered, recorded, verified, and governed; without equating the number of rows in a catalog with the amount of data actually known.
- Distinguish **asset coverage, discovery coverage, classification coverage, field coverage, ownership coverage, purpose coverage, lineage/flow coverage, copy coverage, retention coverage, access-control coverage, and freshness/verification coverage**.
- Define **numerator, denominator, unit of measurement, scope, point in time, independent sources, exclusion conditions, confidence level, and UNKNOWN state handling** before publishing a percentage.
- Design a measurement model capable of identifying **shadow data, orphaned buckets, unknown SaaS connectors, database replicas, logs/traces, analytics/AI artifacts, backups, test copies, unscannable assets, schema drift, and cross-region processing**.
- Calculate coverage by **asset unit** and **risk weight**, without using a single aggregate score to hide restricted assets or unobservable surfaces.
- Distinguish **discovered, registered, classified, purpose-approved, owner-assigned, retention-policy-mapped, evidence-verified, and deleted**; each state requires separate supporting evidence.
- Implement **SQL/PostgreSQL, Java, JSON, YAML, and Mermaid** examples, build counters with deduplication, handle zero denominators, and handle late-arriving data.
- Design dashboards, service-level indicators, remediation backlogs, owner recertification, cross-source reconciliation, and incident response when out-of-inventory data is discovered.
- Identify **metric gaming, false completeness, denominator drift, sampling bias, stale catalogs, sensitive metadata leakage, contradictory evidence, and excessive scanning**.
- Practice through a **multi-tenant case study, risk register, synthetic test matrix, exercises, and checklist** to evaluate coverage with explicit scope and confidence.

This lesson belongs to the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's objective is to inventory, classify, minimize data collection/sharing, control masking/retention/deletion, and protect copies, logs, and test data. Therefore, **Inventory coverage** does not merely measure how many tables a catalog contains: it is the foundational metric for knowing **where data resides, why it is processed, and which governance gaps remain unseen**.

## 1. What is Inventory coverage?

**Inventory coverage** describes the degree to which **the in-scope population of data assets and data processing activities** has been discovered, recorded by the inventory, and supported by **sufficiently fresh and reliable evidence** against a defined reference set.

For example, a company owns:
- Application databases storing customer/order/shipment records.
- Object storage holding images/invoices/exports.
- A data warehouse and scheduled ETL pipelines.
- Support SaaS, email, analytics, and AI inference.
- Application logs, traces, and SIEM/DLP events.
- Snapshots/backups/DR vaults.
- Caches, search indexes, Kafka topics, and DLQs.
- Developer laptops, CI/test databases, and temporary exports.

An inventory table containing only production databases and the warehouse can have **very low completeness**, even if every row recorded in that table is accurately classified.

### 1.1. Distinguish between knowing and controlling

An asset can be:
1. **Existing** in the managed environment.
2. **Observed** by a discovery source.
3. **Registered** with a canonical asset ID.
4. **Assigned an owner** and service/tenant scope.
5. **Assigned a data classification** from a trusted source.
6. **Assigned a purpose/processing activity**.
7. **Modeled** with flows, copies, and recipients.
8. **Configured** with retention, deletion, and access controls.
9. **Backed by verification evidence** that is still valid.
10. **Covered by remediation** when fields are missing or policies drift.

Do not record a single `covered=true` column to replace all ten steps.

### 1.2. Coverage is not security posture

A catalog that accurately knows about a public bucket containing PII can achieve **high inventory discovery coverage** yet have a **poor security posture**. Conversely, an undiscovered encrypted bucket might be well protected at the storage layer yet **not properly governed** if no one knows its data, retention, and accountable owner.

### 1.3. Coverage is not a full privacy compliance score

An organization that knows 100% of its declared assets can still:
- Collect unnecessary fields.
- Grant permissions to the wrong tenant.
- Retain data longer than the retention period.
- Share data outside the approved purpose.
- Leave raw data in logs.
- Fail to propagate deletion requests to backups/SaaS.

Inventory coverage is an **input**, not a certification of compliance with all obligations.

### 1.4. Simple numerical example

Suppose the governance team has **120 asset IDs** in a reference list from cloud accounts and service registries; **90** have valid inventory records, **72** have verified labels, and **60** have approved owners and retention policies.

Using the same denominator of 120:
- Registered coverage = 90/120 = **75%**.
- Verified classification coverage = 72/120 = **60%**.
- Owner-and-retention coverage = 60/120 = **50%**.

These hypothetical percentages **do not claim** that 120 is the entire asset universe: unknown personal SaaS accounts or workstation files may not yet be in the denominator. Reports must state **the reference population and confidence level**.

## 2. Core problem: the true denominator is rarely fully known

### 2.1. Counting only assets already in the catalog creates a false 100%

If an inventory contains 80 assets and all 80 have labels, the calculation `80/80=100%` only proves **classification completeness within the catalog**, not that all organizational assets have been inventoried.

### 2.2. The reference population must come from independent sources

Examples of sources:
- Cloud organization/account/project/resource inventory.
- Database instance/schema metadata.
- Kubernetes/workload/service registries.
- IaC/deployment manifests.
- Application data-product/API registries.
- Object bucket inventories.
- Data warehouse datasets/tables/views.
- SaaS procurement/SSO/OAuth/expense registers.
- Backup/DR/snapshot inventory.
- ETL/CDC/message-broker connection registries.
- In-scope endpoint/DLP/device inventories.
- Vendor/subprocessor and data-sharing registers.

**No single source guarantees completeness on its own**; multi-layer reconciliation is required. Using a discovery source as the denominator and then using that same source to "prove everything was discovered" is circular logic.

### 2.3. Three sets and clear naming

Notation:
- \(U\): the actual in-scope population; often **not fully observable**.
- \(E\): the set of assets **expected/asserted to exist** from authoritative reference sources.
- \(D\): the set of assets **observed by discovery**.
- \(I\): the set of assets with **valid inventory records**.
- \(V\): the set of assets with **satisfactory verification evidence**.

In practice, intersections can only be computed across **identified** sets. If both `E` and `D` miss an independent shadow SaaS, coverage measured over `E∪D` still does not cover `U`.

### 2.4. Illustrative formulas

Given a reconciled reference universe `R` with an explicit timestamp and scope:

\[
C_{\mathrm{inventory}|R}
=\frac{|I\cap R|}{|R|}\times100\%.
\]

\[
C_{\mathrm{verified}|R}
=\frac{|V\cap I\cap R|}{|R|}\times100\%.
\]

When `R` is incomplete, write **"Coverage of observed/reconciled reference population"**, not **"Coverage of all organizational data"**.

### 2.5. Unscannable assets remain in the denominator

If 100 assets are identified and 8 cannot be scanned due to key/permission/API limitations, do not drop the 8 from the denominator and announce `92/92=100%`. The report should include:
- **In-scope known coverage:** 92/100 if 92 pass.
- **Scannability:** 92/100 assets have an effective inspection method.
- **Evidence state:** 8 `UNSCANNABLE/UNVERIFIED`.
- **Conditional scan-success rate:** 92/92, **only for the scannable subset**.

### 2.6. Zero denominator

If there are no assets in the reference scope, \(\frac{0}{0}\) **must not automatically display 100%**. Record `N/A (NO_IN_SCOPE_ASSETS)` along with evidence of scope, owner, and measurement period; if this is caused by discovery failure, the state must be `UNKNOWN_POPULATION`, not a valid empty scope.

## 3. Lock scope and unit of measurement before computing percentages

### 3.1. Mandatory dimensions

A metric definition should specify:
- Business unit/service and responsible owner.
- Production/staging/dev/test.
- Cloud accounts/projects/regions.
- Tenant/data-product families.
- Asset types: DB/table/column/bucket/object/stream/report/API...
- Data classification/categories and sensitivity.
- Processor/SaaS/on-prem/remote endpoints.
- Discovery sources and effective period.
- Evidence criteria, refresh interval, allowed lag.
- Approved exclusions and expiration dates.
- Numerator/denominator logic, dedup keys.
- Rule/registry version and output audience.

### 3.2. Do not mix units

| Unit | Example | Limitation |
|---|---|---|
| Cloud resource | A bucket or DB instance | Can contain multiple data classes |
| Dataset/table | `shipping.shipments` | Not the number of fields/records |
| Field/column | `recipient_phone` | Nested arrays/dynamic keys |
| Data product | Approved shipping KPI output | Can draw from multiple source tables |
| Flow/edge | Controller→carrier | One connection can carry multiple payloads |
| Copy/replica | Snapshot/version/backup export | Separate lifecycle |
| Processing activity | Purpose/service operation | Can involve multiple assets |
| Subject | A person/tenant entity | Avoid collecting raw identities just to measure |
| Permission/role | Grant to an actor | Not equivalent to a data asset |

Do not add **10 tables + 4 buckets + 5 API flows** and claim "19 assets" if the metric definition expects coverage at the data-product level.

### 3.3. Hierarchical coverage

A DB instance having a record in the inventory does not prove every schema/table/column has been inventoried. Maintain separate levels:

```text
Organization
  └─ Cloud account / on-prem zone / vendor contract
       └─ Data store / SaaS application
            └─ Dataset / table / topic / bucket prefix
                 └─ Field / nested key / document type
                      └─ Subject / business record classes
```

You can report **resource coverage=100%** while **sensitive-field coverage=60%** in the same scope. Avoid "inheriting coverage" from parent to child without scanning.

### 3.4. Tenant scope

A multi-tenant table can be inventoried as 1 physical dataset. However, **data governance** may need to know which tenants/regions/retention classes are using the dataset. Do not turn tenant counts/sizes into public metrics if sensitive; report tenant-group coverage in a controlled dashboard.

### 3.5. Time scope

A snapshot at T0 must state the exact date, time, and freshness. Two monthly reports cannot be compared directly if one adds 3 cloud accounts or changes the asset definition without noting it.

## 4. State levels and conditions for proving coverage

### 4.1. Proposed state model

```text
UNSEEN_OR_UNKNOWN
  → DISCOVERED_CANDIDATE
  → CANONICAL_ASSET_MATCHED
  → INVENTORY_RECORDED
  → OWNER_CONFIRMED
  → DATA_CLASSIFICATION_VERIFIED
  → PURPOSE_RETENTION_LINKED
  → FLOW_COPY_MAP_REVIEWED
  → ACCESS_CONTROL_EVIDENCE_LINKED
  → CURRENT_VERIFICATION_PASS

Possible non-happy states:
  UNKNOWN_SOURCE
  UNREACHABLE
  UNSCANNABLE
  DUPLICATE_ALIAS
  CLASSIFICATION_CONFLICT
  OWNER_UNASSIGNED
  STALE_EVIDENCE
  TOMBSTONED_PENDING_COPY_CHECK
  OUT_OF_SCOPE_APPROVED
  INCIDENT_QUARANTINED
```

Do not force everything into a single sequential enum if an asset has `owner confirmed` while `flow unknown`. In real systems, use **independent state dimensions** with quality gates.

### 4.2. `DISCOVERED` is not yet `VERIFIED`

API metadata shows that a bucket exists, but does not prove the bucket has been checked for data classification/purpose/retention. Verified may require:
- The resource exists at measurement time.
- Canonical identity/resource scope is accurate.
- Owner has confirmed.
- Classification follows a reviewed mechanism.
- Purpose and retention are linked.
- Evidence/current checks fall within the freshness window.

### 4.3. Unknown does not mean No

A warehouse field not yet supported by the scanner must be recorded as `UNKNOWN_CLASS`, not auto-filled as `PUBLIC`. A vendor copy that fails to return via API must not be treated as having no data. This is a core principle throughout.

### 4.4. Duplicate aliases

The same bucket can appear through:
- Cloud resource discovery.
- IaC inventory.
- DLP scanner.
- Asset catalog.
- Backup destination register.

If 4 rows are counted as 4 assets, both the coverage numerator and denominator will be wrong. Canonicalize using **provider account/resource ID/region + immutable ID when available**, preserving aliases and provenance; do not use a mutable display name as the unique key.

### 4.5. Owner confirmed differs from owner guessed

Tags like `owner=team-a` can be stale or copied from a template. Combine with a service ownership registry and recertification. Do not treat every resource with a tag as "owned and approved"; measure **owner attestation freshness** separately.

### 4.6. Lifecycle end states

An asset deleted from the source does not automatically mean all snapshots/caches/exports/logs have been deleted. When an asset is tombstoned:
- Verify source deletion.
- Enumerate known downstream copies.
- Apply retention/hold/delete paths.
- Retain necessary alias/evidence metadata per policy.
- Do not silently shrink the denominator to improve coverage.

## 5. Coverage layers that must be measured separately

| Code | Metric | Illustrative definition |
|---|---|---|
| **DISC** | Discovery coverage | Assets in the reference population observed by discovery sources |
| **REG** | Registration coverage | Assets with a canonical record in the catalog |
| **OWN** | Ownership coverage | Assets with a verified active accountable owner |
| **CLASS** | Classification coverage | Assets/fields with valid, unexpired labels |
| **PURP** | Purpose coverage | Assets linked to a valid documented processing purpose |
| **RET** | Retention coverage | Assets linked to the corresponding retention/hold/deletion policy |
| **FLOW** | Flow/lineage coverage | Known source→sink/processor edges recorded and verified |
| **COPY** | Copy/backup coverage | Known replicas/snapshots/exports/caches with inventory and lifecycle |
| **ACC** | Access-control coverage | Critical assets with grant/effective permission evidence |
| **FRESH** | Evidence freshness coverage | Records with recent validation within the policy window |
| **SENS-FIELD** | Sensitive-field coverage | In-scope expected/observed sensitive fields classified and controlled |
| **VENDOR** | Processor coverage | Known services/copies/recipients reviewed in scope |
| **INSTR** | Instrumentation coverage | In-scope stores/flows with telemetry/scan capability and health |
| **COMPOSITE** | Fully governed coverage | Assets simultaneously passing all mandatory criteria for the use case |

**Each metric requires its own denominator and quality gate.** Do not infer from a catalog containing a record that classification, flow, or retention is 100%.

### 5.1. Full-governed coverage

Given set `R` and mandatory criteria \(M\):

\[
C_{\mathrm{governed}|R}
=\frac{|\{a\in R:\forall m\in M,\ m(a)=\mathrm{PASS}\}|}{|R|}\times100\%.
\]

If `M` includes owner, classification, purpose, retention, copies, and freshness, an asset missing flow will not pass composite even if all other fields are complete.

### 5.2. Do not average percentages without denominators

If DB coverage is 95% across 200 tables and SaaS coverage is 20% across 50 apps, the average 57.5% is a **macro-average**, not asset-level coverage. If sharing the same unit and disjoint union, the micro-average would be `(190+10)/(200+50)=80%`. However, DB tables and SaaS apps are not uniform in risk or size, so they still must be reported by slice.

### 5.3. Do not equate evidence across metrics

`OWN=PASS` may rely on a verified service owner, `CLASS=PASS` requires field catalog/scanner/review, and `RET=PASS` requires lifecycle enforcement evidence. Each percentage has its own lineage; using a single shared boolean destroys auditability.

## 6. Formulas for measuring coverage properly

### 6.1. Defining the reference set

Let `R(t,s,v)` be the set of **canonical in-scope assets** at time `t`, within scope `s`, under policy/definition version `v`. Every measurement must lock all three.

For criterion `k`, define:

\[
\mathrm{Pass}_k(a,t)=
\begin{cases}
1 & \text{when asset }a\text{ has valid evidence }k\text{ at }t,\\
0 & \text{when failed, unknown, or expired.}
\end{cases}
\]

\[
\mathrm{Coverage}_k(t,s,v)=
\frac{\sum_{a\in R(t,s,v)}\mathrm{Pass}_k(a,t)}
{|R(t,s,v)|}\times 100\%,\quad |R|>0.
\]

In reports, **do not merge UNKNOWN into FAILED when explaining root causes**: for the numerator, both fail to pass; for remediation, the reasons are completely different.

### 6.2. Reporting disjoint status counts

```text
Total eligible / reconciled: 120
PASS/current:             72
FAIL/invalid:             18
UNKNOWN/not verified:     12
UNSCANNABLE:              8
STALE:                   10
--------------------------------
Sum:                    120
Coverage PASS / eligible: 60.0%
```

In this example, states are mapped to **one primary status with a precedence order** for the snapshot report. Detailed failures can overlap in the evidence store; do not double count when summing totals.

### 6.3. Conditional rate vs population coverage

If 8/120 assets are unscannable, you can publish:
- `verified / eligible = 72/120 = 60%`.
- `verified / scannable = 72/112 ≈ 64.3%`, **conditional**.
- `unscannable = 8/120 ≈ 6.7%`.
- `unknown/estimated beyond reference population` must be described separately.

Do not present `64.3%` as the primary coverage number if readers will interpret it as being out of 120.

### 6.4. Formula for owner-and-classification completeness

Count the intersection, do not multiply or add percentages:

\[
C_{\mathrm{owner+class}|R}
=\frac{|R\cap O\cap C|}{|R|}.
\]

For example, 90% owner coverage and 80% class coverage do not mean combined = 72%; if the overlap is unknown, combined could range from 70% to 80% on the same universe. Compute from **asset-level records**, not by multiplying two rates as if they were independent events.

### 6.5. Risk weighting

With an approved weight \(w(a)>0\) fixed per period:

\[
C_{\mathrm{weighted},k}
=\frac{\sum_{a\in R}w(a)\mathrm{Pass}_k(a)}
{\sum_{a\in R}w(a)}\times 100\%.
\]

An educational policy might assign restricted assets weight 5, confidential 3, and internal 1. This **is not a mandatory standard scale**, and weights cannot replace reporting raw counts and the uncovered high-risk list.

### 6.6. Do not use weighted scores to hide critical assets

If 99 public datasets are complete and 1 restricted production database is uninventoried, simple coverage = 99%; yet risk is very high. The dashboard must display:
- `Restricted uncovered count=1`.
- `Critical environment uncovered count`.
- Risk-weighted coverage.
- Owner and remediation deadline.
- Status of evidence/no monitoring.

Do not publish only a single "green" average score.

### 6.7. Denominator drift and period comparisons

Coverage increasing from 60%→75% could result from:
- 15 assets genuinely remediated.
- 20 assets improperly excluded from scope.
- Alias deduplication shrinking the denominator.
- The inventory missing a new cloud account.
- Rules relaxing the `PASS` condition.
- Stale evidence no longer being checked.

Therefore, store **population snapshots, definition versions, and movement decomposition**: added, removed, reclassified, verified, stale, excluded, and newly discovered.

## 7. Discovering assets via multiple sources and reconciliation

### 7.1. Discovery ≠ data sampling

Discovery can determine that a resource/dataset exists via metadata without scanning raw rows. Content scanning can detect data classes in selected fields/objects. The two should be governed separately so as **not to expand PII collection solely to improve a coverage metric**.

### 7.2. Architectural flow

```mermaid
flowchart TD
    A[Cloud accounts and resource inventory] --> F[Normalize identifiers]
    B[DB / warehouse / broker metadata] --> F
    C[IaC / CI / service and data-product registry] --> F
    D[SaaS procurement / SSO / OAuth registry] --> F
    E[Backup, object-copy and vendor registers] --> F
    F --> G[Canonical asset identity + aliases]
    G --> H[Reconcile expected vs discovered]
    H --> I[Coverage eligibility and exclusions]
    I --> J[Ownership / classification / purpose checks]
    J --> K[Flow / retention / access evidence]
    K --> L[Coverage snapshots and gap backlog]
    L --> M[Data owner / security / privacy review]
    N[Source health and scan freshness] -.-> H
    O[Restricted evidence store] -.-> K
```

### 7.3. A source registry is required

Each discovery source needs:
- Source ref/owner/type.
- Assets/accounts/regions it is **expected** to observe.
- Last successful scan and scan result.
- Permissions/scopes/rate limits.
- Sampling/exclusions/errors.
- Version/API shape.
- Source quality status.
- Last incident/credential changes.
- Evidence hash/ref and retention.

If a scanner loses read permission to 2 cloud accounts, coverage must **lower its confidence**, not stay green based on cached results.

### 7.4. Reconciliation sets

```text
Expected resource refs (E) -------+
                                   |
Discovered resource refs (D) -----+--> canonical union / join
                                   |       |
Catalog records (I) --------------+       +--> E not in D: visibility gap
                                           +--> D not in E: shadow/new asset
                                           +--> D not in I: unregistered
                                           +--> I not in E or D: stale/orphan
```

The set `E∪D∪I` is the **observed/reconciled universe**, not by default the entire `U`. Discrepancies require triage, not automatically "deleting catalog rows" to make rates look better.

### 7.5. Scope exclusions must be governed

For example, an automatically generated temporary test fixture with a TTL of a few minutes may be tracked by **resource class/parent workflow** instead of treating each object as a top-level asset. When excluding from the metric, record:
- Exclusion rule/purpose.
- Owner/approver.
- Effective date and expiry.
- Valid justification.
- Parent coverage and copy/retention rules.

Do not exclude unscannable/restricted datasets simply because they are hard to measure.

## 8. Shadow data and unofficial inventories

### 8.1. Where does shadow data reside?

- Personal SaaS/cloud accounts outside procurement.
- Manually created object buckets without IaC.
- Local databases/CSV exports on developer laptops.
- Support ticket attachments.
- SQL notebook snapshots and BI extracts.
- Unmanaged shared drives.
- Temporary ETL staging and ad-hoc backfills.
- Unregistered vendor connectors/app OAuth grants.
- AI prompt files, embeddings/vector stores, model dataset caches.
- CI artifacts/test DB dumps, screenshots/logs.
- Old backup/DR vaults and legacy storage accounts.

### 8.2. Unfound shadow data cannot be measured as an exact percentage

If 15 shadow assets are detected in a month, **shadow asset count=15** is observed; you cannot conclude `15 / all shadow assets = 100%` when the denominator is unknown. A good program reports:
- Newly discovered shadow assets.
- Percentage reconciled/remediated **among those detected**.
- Independent source participation.
- Time-to-register/classify.
- Repeat discovery and source blind spots.
- Risk-tiered backlog.

### 8.3. Shadow assets are not always violations

A new bucket might be legitimate but not yet updated in the catalog; a SaaS app might already be enterprise-purchased but not yet connected to SSO; a test export might have a valid TTL. Triage **ownership/purpose/approval/data class** before calling it an incident, avoiding false positives.

### 8.4. Do not scan personal machines unboundedly

Endpoint discovery must follow policy, purpose, and employee privacy, using only necessary metadata; do not collect all personal files just to expand the inventory.

### 8.5. Remediation choices

- Register + classify/assign owner.
- Replace ad-hoc copy with a governed data product.
- Restrict access/quarantine.
- Set retention/expiry.
- Move to an approved region/account.
- Delete after legal/retention checks.
- Investigate incident and copies.
- Add prevention to the resource creation workflow.

## 9. Data-store coverage: cloud, databases, objects, and message brokers

### 9.1. Database instance vs table vs column

A PostgreSQL cluster can contain multiple DBs/schemas/tables, along with dynamic JSONB keys. A resource inventory knows the cluster but not every personal field. Measure:
1. Cluster/instance discovered.
2. Database/schema/table listed.
3. Column/nested field mapping/classification.
4. Owner/purpose/retention.
5. Connection/consumer flows.
6. Access roles/backup copies.

### 9.2. Object storage granularity

A single bucket can contain:
- Source uploads.
- Generated invoices.
- Exports.
- Test fixtures.
- Backups.
- Search snapshots.
- App logs.

`bucket_count=1` does not represent 6 data families. Use **prefix/object-type/data product** by contract; when prefixes are unreliable, rely on event producers/object tags/schemas and reviewed safe sampling.

### 9.3. Cloud accounts and regions

A policy "scan account A, region X" does not cover account B or region Y. Use organization account inventory/assumed-role grants, cross-account resource shares, and cloud audits to detect **assets off the main path**.

### 9.4. Message brokers and DLQs

A Kafka topic can hold records with retention times, schema registries, and consumers. Besides the topic, inventory must cover:
- Producers/consumers.
- Payload schema/classification.
- Replay/backfill semantics.
- Dead-letter queues.
- Connector sinks.
- Backup/replication.
- Deletion propagation limits.
- Access roles and processor recipients.

### 9.5. Caches, search indexes, and materialized views

Redis/search indexes can store masked copies or raw fields. Parent DB inventory does not automatically cover caches. When source data deletion/retention changes, copy coverage and TTL policies must account for secondary stores.

### 9.6. Ephemeral resources

Containers, temp tables, signed download files, and short-lived object prefixes have short lifetimes. Rather than expecting periodic polling to always catch them, supplement with **resource creation hooks, job manifests, audit events, and parent service ownership**, measuring the % of temp workflows with a lifecycle policy. Do not run a long-interval scan and conclude no ephemeral assets exist.

## 10. Field-level classification and sensitive-data coverage

### 10.1. Asset-level classification can hide multiple data types

An `orders` table contains email, phone, delivery address, payment reference, behavioral attributes, and synthetic test flags. A table label of `INTERNAL` cannot replace specific field-by-field assessment under policy.

### 10.2. Field population and schema drift

To compute field-level classification coverage, you need:
- Expected fields from schema.
- Fields actually observed at runtime (especially JSON/document schemas).
- Nested paths.
- Type and producer contract versions.
- PII/secrets categories.
- Label confidence/review status.
- Unknown/unsupported scans.
- Dynamic/free-text fields.
- New fields requiring re-review.

### 10.3. "Not detected" does not mean "not sensitive"

Regex/ML classification scanners have false positives and false negatives. A `payload` field may contain PII missed by the detector during sampling. Use **unknown-unreviewed** when ground truth is missing, combined with schema owner/developer assessment and targeted tests.

### 10.4. Different ways to measure

- `field_record_coverage` = fields with an inventory entry / expected fields.
- `field_classification_coverage` = fields with a valid label / expected fields.
- `sensitive_field_control_coverage` = identified sensitive fields with protection checks / known sensitive fields.
- `unknown_field_rate` = fields with undetermined class / observed in-scope fields.

The third rate **does not prove all actual sensitive fields have been found**, because unknowns lie outside the known-sensitive set. The dashboard must also display unknowns.

### 10.5. Null/empty/masked examples

An empty field in 100 sample rows does not prove the field never contains PII. A field masked in an API response but raw in the warehouse/snapshot still needs inventory/copy lineage. **Classify by source and processing flow**, not by inferring from a single sample.

### 10.6. Role of schema contracts

Explicit contracts can force new fields into a review workflow before release to SaaS/export/AI. This is a **preventive control** complementing coverage metrics. Do not allow output serializers to add fields automatically, causing downstream inventory to become stale.

## 11. Ownership, accountability, and purpose coverage

### 11.1. Owner is more than a tag

An asset with `owner=payments-team` where the team has disbanded or no one accepts retention duty may not meet **ownership verified**. Required:
- Accountable owner/role exists in the registry.
- Linked service/process owner.
- Owner attested within the freshness window.
- Fallback/escalation exists if absent.
- Review during migrations, reorganizations, or acquisitions.
- Clear access review and data classification ownership.

### 11.2. Owner coverage by risk tier

A policy can specify:
- Restricted/critical assets must have a named accountable business/data owner and security reviewer.
- Internal datasets have a service owner with periodic recertification.
- Ephemeral assets inherit parent workflow owner and expiry.

Do not impose a single cadence for every enterprise; review criteria and dates belong to the approved policy.

### 11.3. Purpose coverage

An asset **declared** under `P-DELIVERY-FULFILLMENT` is not sufficient if it is also used for `AI-TRAINING` or `MARKETING-ENRICHMENT` outside the purpose register. Must check:
- For which purposes is the asset processed?
- Which actors/processors consume it?
- Was the purpose approved by the proper authority?
- Is there legal/contract context when needed?
- Are fields/subjects/populations proportionally minimized?
- When the purpose expires, how are data/copies handled?

### 11.4. Many-to-many

One dataset can serve multiple purposes; one purpose uses multiple datasets. Design a **mapping table** `asset_ref × purpose_ref × consumer_ref × evidence_version` rather than forcing `purpose` into a single string that loses lineage.

### 11.5. Ownership drift

When a repository changes teams, IAM ownership tags may update before the data catalog; reporting coverage from tags alone creates false confidence. Reconcile across **service registry, HR/team registry, cloud tags, and attestation**; a mismatch is a backlog item, not an automatic PASS.

### 11.6. Owner of copies

A backup/ETL export may be created by platform engineering, while the data owner remains accountable for purpose and retention. Distinguish **data accountable owner** and **technical custodian**, especially when copies reside in a vendor or DR vault.

## 12. Data-flow and lineage coverage

### 12.1. Inventorying assets does not mean knowing transfer paths

An application may inventory:
- `customer_db`.
- `support_saas`.
- `analytics_warehouse`.
- `ai_endpoint`.

However, if **customer_db→support_saas** and **support_saas→ai_endpoint** are not recorded, and the flow's fields/purpose/location are unknown, the organization still lacks control over data sharing. **Flow coverage** must be computed by **edge**, not just by node.

### 12.2. Directed graph

```mermaid
flowchart LR
    A[(Order DB)] --> B[Spring Boot API]
    B --> C[Carrier Processor]
    B --> D[Support SaaS]
    B --> E[Observability Pipeline]
    A --> F[Warehouse ETL]
    F --> G[Weekly KPI]
    D --> H[Optional AI Summary]
    A --> I[Encrypted Backup Vault]
    I --> J[DR Restore]
    K[Catalog classification/purpose] -.-> A
    L[Flow evidence/approval] -.-> C
    L -.-> D
    L -.-> H
    L -.-> I
```

**Node coverage** may reach 100%, yet if flow `D→H` is unregistered, there is still a gap in **processor AI use**.

### 12.3. Edge evidence

A `source→destination` edge should record:
- Producer/consumer identity.
- Source and destination asset refs.
- Event/API/file/snapshot channel.
- Data product/schema/allowed fields.
- Data classification/purpose.
- Tenant/subject scope.
- Processing location.
- Processor/subprocessor (if applicable).
- Frequency/window and retention.
- Owner/approval ref.
- Last observed/config verified evidence.
- Correction/deletion propagation path.

### 12.4. Flow population is hard to determine

Instrumentation may observe network calls without knowing whether they carry personal data. IaC may define configured connections that have never been used. A SaaS may perform internal processing unreadable from the controller's cloud account. Therefore report:
- `declared_flow_coverage` across declared flows.
- `observed_flow_reconciliation` between logs and registry.
- `unregistered_observed_edges`.
- `unknown_vendor_internal_edges`.
- `coverage_source_quality`.

### 12.5. Every flow can spawn new copies

If an API export writes Parquet and moves it to the warehouse and backups, **derived assets** must be added to lineage. A parent asset having an owner/classification does not automatically give derived products valid retention.

### 12.6. Cross-border and cross-region

Flow coverage can be sliced by source/destination region/account/processor. Do not rely solely on primary storage region to conclude there is no cross-border remote access, vendor support, or backup copies.

## 13. Copy, backup, snapshot, and deletion coverage

### 13.1. Copy inventory

A record does not live only in the source database. There may be:
- Read replicas/materialized views.
- Caches/search indexes.
- Message brokers/DLQs.
- Object export files.
- Data warehouse copies.
- Local notebook exports.
- Backups/snapshots/object versions.
- Vendor SaaS caches/logs.
- Test/staging snapshots.
- AI prompts/embeddings/vector indexes.

Hence **copy coverage** is a separate metric with significant uncertainty at external recipients.

### 13.2. Parent-child copy graph

```text
customer_db.table
 ├─ redis_contact_cache (TTL policy)
 ├─ search_customer_index (update/delete job)
 ├─ support_saas_case_export (recipient/retention)
 ├─ analytics_warehouse_table (purpose)
 ├─ backup_snapshot_2026... (vault/restore rules)
 ├─ ai_case_context_cache (inference retention)
 └─ dev_test_snapshot (needs provenance/classification)
```

A parent asset achieving inventory status PASS does not guarantee its child copies have been verified.

### 13.3. Backup eligibility and universe

If policy requires inventorying **all recoverable snapshots**, the sample can be pulled from the backup control plane. Reporting only `daily backup jobs configured` without knowing existing/overdue/cross-region snapshots leaves copy coverage incomplete.

### 13.4. Deletion coverage differs from inventory coverage

To govern data deletion, copy targets and actions must be known:
- Source deletion requested/executed.
- Cache/index invalidated.
- Warehouse refresh/correction.
- Vendor deletion/return requested and reported.
- Backup expiry/restore reconciliation.
- Unknown/unreachable targets.
- Legal hold/exception review.

`copies_known=12` does not mean `copies_deleted=12`.

### 13.5. Immutability/hold

An immutable archive may still have in-scope metadata and access permissions, even when per-record physical deletion is not feasible. Mark **policy exception/retention+restore protections** rather than removing it from the inventory. Compliance assessment is a separate responsibility under applicable frameworks/contracts.

### 13.6. Asset retired while copies remain

Do not drop a retired DB from the lifecycle denominator as soon as the app stops running if its backups/exports still exist. You can track:
- Active-asset inventory population.
- Retired-but-retained copy population.
- Deletion/disposal backlog.
- Historical evidence under bounded retention.

These metrics are not homogeneous, but together they reveal remaining obligations.

## 14. Logs, telemetry, and monitoring asset coverage

### 14.1. Logs are often unintended copies

A system may have inventoried the customer DB, yet the application logs full request bodies, SQL bind parameters, error dumps, or Authorization headers. Data inventory must include log pipelines:
- Application logs.
- API gateway access logs.
- Database statement/audit logs.
- APM/trace attributes.
- Metrics labels.
- Exception reporters.
- SIEM/DLP alert payloads.
- Vendor observability.
- CI/debug logs.

### 14.2. Log coverage has at least two layers

1. **Log pipeline known/registered:** Source→collector→store→viewer/processor.
2. **Log data class and safe schema verified:** Is there assurance it does not contain raw secrets/PII outside purpose within test scope?

Having a catalog entry for SIEM does not prove those logs comply with minimization rules.

### 14.3. Do not inventory by dumping raw logs into the catalog

Collect metadata: logger name, stream ref, schema fields/categories, retention, region, owner, forwarding destination. To detect PII in logs, use **privacy-safe scanning, findings counts/refs, and restricted evidence** instead of storing all matched values.

### 14.4. Monitoring source health

A log source scanner that loses permissions after a deployment may miss new pipelines. Inventory freshness and detection completeness must rely on audit/permissions health sources; do not trust cached snapshots indefinitely.

### 14.5. Metrics labels are also assets

A metrics series with labels `customer_email` or `subject_id` can create wide data copies into dashboards and retention stores. Inventory schema/label allowlists and cardinality; do not store raw identities just to calculate coverage.

### 14.6. Incident investigation copies

An incident evidence bundle may contain screenshots/CSVs with raw data. It also needs an owner/classification/retention/access, and does not automatically fall under "log data already governed".

## 15. Development/testing and synthetic data coverage

### 15.1. Do not exclude test environments from data governance

A staging DB may contain old production dumps, developer local CSVs, test runner logs, or CI artifacts. 100% production inventory coverage does not prove **organizational data copy coverage** if test/staging are out of scope.

### 15.2. Synthetic vs production-derived

- **Rule-based synthetic:** Generated from schemas/rules without using production records.
- **Masked production-derived:** Still has lineage from real sources; may be linkable via quasi-identifiers.
- **Pseudonymized:** Can be re-identified under certain conditions; still requires appropriate controls.
- **Anonymized:** Requires risk/context assessment; not assumed simply because name/email were removed.

Metrics should include `test_data_provenance_coverage` rather than assuming all test databases are synthetic.

### 15.3. Ephemeral CI resources

CI jobs create temporary test DBs/container volumes/object stores. You should not count every build as a "new permanent asset" if the business population definition is the parent pipeline, but you must inventory **the workflow and policy for temp outputs/retention/cleanup**. Event-driven discovery helps avoid missing short-lived resources.

### 15.4. Test secrets and connected resources

A test environment may connect to a production API due to misconfiguration. Inventory coverage of test resources should include external endpoints, credentials, cloud accounts, and network egress; not just dummy table counts.

### 15.5. Legacy fixture quarantine

A CSV named `synthetic.csv` with unknown provenance needs status `UNKNOWN_SOURCE` / `REVIEW_REQUIRED`, not an automatic PASS. When migrating to new synthetic data, continue governing historical Git/CI/vendor copies per policy.

### 15.6. Unscannable local machines

Endpoint inventory must balance user privacy and organizational requirements. Measure coverage by managed-device enrollment/classified data handling within approved scope, without forcing collection of raw private files.

## 16. SaaS, third-party, and AI coverage

### 16.1. Do not look only at your own cloud account

A customer-support SaaS, marketing automation, payment vendor, or AI provider can process data whose assets/copies **do not appear in AWS/GCP/Azure account inventories**. Cross-source reconciliation is needed:
- Procurement/vendor contracts.
- SSO/federation apps.
- OAuth grants.
- API outbound telemetry.
- Billing/expense registrations.
- Data processing agreements.
- Subprocessor notices.
- Data flow/product owner declarations.

### 16.2. Processor vs recipient roles

Do not label every external vendor a legal processor. Roles depend on processing activities and applicable law/contracts. Metrics should record `recipient_role_assessment_status` and `approved_processing_purpose`, rather than inferring roles from brand names.

### 16.3. Vendor internal copies

A controller may know transfers to a vendor yet cannot observe internal support logs/backups/subprocessors. Report:
- **Controller-visible outbound transfer coverage**.
- **Known vendor data asset mapping coverage**.
- **Vendor assurance/contract evidence freshness**.
- **Unverified internal copies**.

Do not record `vendor_copy_coverage=100%` solely from a vendor ACK or a public security page.

### 16.4. Unapproved SaaS apps

A new OAuth app with permission to read the full contact list may be a shadow processor/recipient. Triage permission/data purpose, disable/restrict if needed, and inventory the app/token, owner/region/subprocessor, and generated data copies. Do not simply add a row to the catalog to boost the percentage.

### 16.5. AI data assets and flows

An AI pipeline can create:
- Prompt/input context.
- Retrieved documents/chunks.
- Embeddings/vector indexes.
- Model outputs/summaries.
- Feedback/evaluation datasets.
- Provider request logs.
- Training/fine-tune artifacts, if any.
- Inference caches, tool-query results.

Each component can retain source-linked data. A model artifact carries memorization risk if trained on sensitive data; classify and evidence separately, without treating "synthetic" or "embedding" as anonymous.

### 16.6. Agent tool inventory

An AI agent with tools reading SQL/CRM/file storage via a service account can create paths outside the main API diagram. Inventory must include tool registrations, granted scopes, source data products, approval/purpose, output recipients, model endpoints, and logs. Do not treat a prompt saying "only read needed data" as enforcement.

## 17. Freshness, last-seen, and verification latency

### 17.1. A record accurate last year may be wrong today

To be meaningful, coverage must include **last verified**. An asset can:
- Move accounts/regions.
- Add fields/columns.
- Change owners.
- Enable a new SaaS subprocessor.
- Create a backup outside the old vault.
- Change retention.
- Lose scanner permissions.
- Open an export/public link.

### 17.2. Do not equate last discovery with last verification

`last_seen_at` shows when a source last saw the asset; `last_classified_at`/`last_owner_attested_at`/`last_retention_verified_at` may differ. To PASS composite, valid evidence is needed for each criterion.

### 17.3. Freshness window chosen by risk

Example policy:
- Critical/restricted active assets: require more frequent verification.
- Internal/stable assets: longer intervals if evidence suffices.
- New schema fields: immediate trigger.
- Ephemeral test resources: event-driven registration.
- Vendor/subprocessor changes: event-driven.
- Retired copies: per retention/expiry milestones.

Do not treat a "7-day" threshold as a universal standard; examples must tie to policy version/owner.

### 17.4. Metric defining freshness

For asset `a`, check whether evidence `e` is within window \(F_k\):

\[
\mathrm{fresh}_k(a,t)=
1[\mathrm{verifiedAt}_k(a)\ge t-F_k]
\]

When `verifiedAt` is absent or the source is unavailable, `fresh=0` in coverage PASS, while the state clarifies `UNKNOWN/UNREACHABLE` rather than automatically marking `FAILED_CLASSIFICATION`.

### 17.5. Stale detection does not auto-delete records

A stale catalog record is remediation backlog. Do not auto-drop it from the denominator to raise coverage. Only tombstones with scope/lifecycle evidence should affect the active population.

### 17.6. Timezone/event lag

Source scans use UTC/timezone-aware timestamps; late-arriving scan results may represent state at T0 while ingested into the catalog at T1. Reports should distinguish **observed_at, captured_at, evaluated_at** and not use upload time as the actual verification time.

## 18. Confidence, sampling, and coverage error

### 18.1. The concept of confidence

A coverage value such as 92% should be accompanied by:
- Reference universe quality.
- Source coverage/health.
- Scan reachability.
- Evidence criteria/freshness.
- Classification accuracy/false negatives.
- Missing/unknown external assets.
- Dedup/canonical identity quality.
- Sampling method, if any.
- Relevant changes/versions.

You do not necessarily need a formal confidence probability if no measurement model exists; **evidence quality tiers** can be used.

### 18.2. Proposed evidence tiers

| Level | Meaning | Example |
|---|---|---|
| **L0 UNVERIFIED** | Insufficient source/evidence | Verbally mentioned vendor copy |
| **L1 DECLARED** | Owner declared, not corroborated | Manually entered catalog |
| **L2 DISCOVERED** | Source identified the resource | Cloud API list result |
| **L3 CORROBORATED** | Independent source or review exists | Cloud + IaC + owner |
| **L4 VERIFIED** | Tests/evidence meet policy | Field label + retention + owner review |
| **L5 MONITORED** | Continuous verification/health | Event-driven registration + controls |

These tiers are an **educational schema**, not a certification standard. L5 evidence can still have coverage gaps if the entire source registry misses a shadow account.

### 18.3. Sampling bias

A classifier scanning 1% of objects randomly can miss rare, highly sensitive fields. Sampling can support estimates over a **defined population** with valid sampling design, stratification, weighting, and uncertainty, but cannot justify concluding "the entire bucket contains no PII." Critical unknowns require targeted scans/schema controls.

### 18.4. Sampling confidence intervals

If a true probability survey exists over a stable population and reliable sampling frame, proportions can be estimated with intervals; however, **missing assets outside the frame** cause coverage bias that statistical intervals do not solve. Do not place a "99% confidence" figure from scanner vendor marketing in a report without design/assumptions.

### 18.5. Classification false positives and false negatives

A field mistakenly tagged as PII by a scanner inflates `sensitive_classified`, yet precision may be low. An undetected PII field makes coverage appear falsely "good." Measure:
- Label coverage.
- Review quality/confirmed labels.
- Sampled precision/recall against controlled ground truth.
- Unknown/unsupported data types.
- Incident-driven detector updates.

Do not automatically treat scanner-output labels as ground truth.

### 18.6. 100% coverage in scope can still be credible — if stated accurately

You can say: **"100% of the 40 named production DB instances in the approved cloud account were registered and verified within the last 24 hours."** Do not say: **"100% of all company data is cataloged,"** unless backed by enterprise-wide evidence (usually very difficult).

## 19. Data model for inventory snapshots and evidence

### 19.1. Logical schema

```text
AssetIdentity
  asset_ref
  asset_type
  environment_ref
  account_ref
  region_ref
  canonical_resource_ref
  parent_asset_ref
  lifecycle_state

AssetEvidence
  evidence_ref
  asset_ref
  source_ref
  criterion
  status
  evaluated_at
  observed_at
  policy_version
  scope_ref
  measurement_quality

CoverageSnapshot
  snapshot_ref
  scope_ref
  timestamp_utc
  definition_version
  universe_population_ref
  eligible_count
  pass_count
  fail_count
  unknown_count
  unscannable_count
  stale_count
  exclusion_count
  source_health_ref

GapCase
  gap_ref
  asset_ref
  criterion
  reason
  severity
  owner
  due_at
  evidence_ref
  remediation_state
```

### 19.2. Why are canonical ID and alias tables needed?

The same resource is called `db-prod-1` in CMDB, a cloud ARN in APIs, and `orders_prod` in BI. Store a normalized ref + aliases/provenance to deduplicate without losing asset traceability. Alias collisions require review when a name is reused.

### 19.3. Point-in-time immutable snapshots

Historical coverage reports must preserve:
- Which assets constituted the population.
- Which criteria/versions applied.
- Evidence states as-of timestamp.
- Source health and missing sources.
- Exclusions/overrides.
- Numerators/denominators and warnings.

Do not re-run a query on the current catalog and call it last month's coverage if records have changed.

### 19.4. Evidence minimization

Do not store raw PII samples solely to prove a label. Store signed metadata finding refs, scan jobs, schema versions, and restricted evidence vault links. Resource metadata paths can contain customer names/secrets and need sanitization or opaque IDs.

### 19.5. Evidence confidence/authority

Owner self-attestation and automated scanners have different reliability for each criterion; policy defines evidence acceptance. Do not let an owner mark PASS for every criterion when checks require technical proof.

### 19.6. Consistency and state conflicts

If a cloud API reports a resource deleted, the backup registry says a restore copy still exists, and the catalog says ACTIVE, **do not arbitrarily pick one state**. Open a conflict case with source timestamps/versions and the data lifecycle owner, separating active source from retained copies.

## 20. PostgreSQL: data model and basic calculation formulas

### 20.1. Illustrative DDL in an isolated environment

```sql
-- Illustrative inventory metrics schema.
-- Review migrations, keys, IAM, indices and data-retention
-- before use; do not run destructive setup in production.
CREATE TABLE inventory_assets (
    asset_ref text PRIMARY KEY,
    scope_ref text NOT NULL,
    asset_type text NOT NULL,
    environment_ref text NOT NULL,
    canonical_resource_ref text NOT NULL,
    lifecycle_state text NOT NULL,
    eligible_in_snapshot boolean NOT NULL DEFAULT true
);

CREATE TABLE inventory_criterion_evidence (
    asset_ref text NOT NULL REFERENCES inventory_assets(asset_ref),
    criterion text NOT NULL,
    evidence_state text NOT NULL,
    verified_at timestamptz,
    evidence_ref text NOT NULL,
    policy_version text NOT NULL,
    PRIMARY KEY (asset_ref, criterion)
);

CREATE TABLE inventory_scope_snapshots (
    snapshot_ref text PRIMARY KEY,
    scope_ref text NOT NULL,
    captured_at timestamptz NOT NULL,
    definition_version text NOT NULL,
    population_source_ref text NOT NULL
);
```

In production, store **historical evidence versions/immutable snapshots** instead of a current-only table as illustrated; avoid overwriting `verified_at` and losing the audit trail.

### 20.2. Coverage SQL avoiding double-counting

```sql
-- :scope_ref and :as_of must come from trusted reporting context.
-- This query measures a *named* eligible population; it does
-- not establish that all organizational assets are discovered.
SELECT
    COUNT(*) AS eligible_count,
    COUNT(*) FILTER (
      WHERE ev.evidence_state = 'PASS'
        AND ev.verified_at IS NOT NULL
        AND ev.verified_at <= :as_of
        AND ev.verified_at >= :minimum_fresh_at
    ) AS verified_count,
    CASE
      WHEN COUNT(*) = 0 THEN NULL
      ELSE ROUND(
        100.0 * COUNT(*) FILTER (
          WHERE ev.evidence_state = 'PASS'
            AND ev.verified_at IS NOT NULL
            AND ev.verified_at <= :as_of
            AND ev.verified_at >= :minimum_fresh_at
        ) / COUNT(*), 2
      )
    END AS inventory_criterion_coverage_pct
FROM inventory_assets a
LEFT JOIN inventory_criterion_evidence ev
  ON ev.asset_ref = a.asset_ref
 AND ev.criterion = :criterion
WHERE a.scope_ref = :scope_ref
  AND a.eligible_in_snapshot = true;
```

**Limitation:** Because `inventory_assets` holds current assets, this query **is not sufficient** to report an accurate historical as-of snapshot when assets/evidence have changed; use snapshot membership and versioned evidence in a real system. `:minimum_fresh_at` must come from criterion-specific policy, not be hardcoded identically for all asset types.

### 20.3. Why LEFT JOIN?

If an asset lacks an evidence row, an INNER JOIN drops it from the denominator and artificially inflates coverage. `LEFT JOIN` keeps the asset in the eligible universe; unmatched evidence does not PASS.

### 20.4. Why not join multiple evidence rows directly?

An asset with owner/class/retention evidence can cause **join multiplication** when joining multiple tables. Before computing coverage, deduplicate/normalize or use `EXISTS` per criterion. Count canonical asset IDs, not raw scan event rows.

### 20.5. Empty denominator

If `COUNT(*)=0`, the result is `coverage_pct=NULL` (N/A) and requires a reason state. Do not arbitrarily display 100 or 0 when a missing inventory source may be the cause.

### 20.6. Audit/source quality is outside this SQL

Even accurate SQL over existing rows does not guarantee the scope population is complete or scanners are healthy. Reports must separately join **population source evidence, scan coverage, and exclusions**.

## 21. Multi-source SQL reconciliation and gap classification

### 21.1. Separate expected population and discovery results

To reconcile the inventory, you need **two (or more) sources** with canonicalized keys. Illustrative SQL logic:

```sql
-- Illustrative normalized relations. Not complete DDL.
WITH expected AS (
    SELECT DISTINCT canonical_asset_ref
    FROM approved_resource_registry
    WHERE scope_ref = :scope_ref
      AND active_at_snapshot = true
),
discovered AS (
    SELECT DISTINCT canonical_asset_ref
    FROM trusted_discovery_observations
    WHERE scope_ref = :scope_ref
      AND scan_ref = :scan_ref
      AND observation_state = 'OBSERVED'
),
catalogued AS (
    SELECT DISTINCT canonical_asset_ref
    FROM approved_asset_catalog
    WHERE scope_ref = :scope_ref
      AND catalogue_state = 'REGISTERED'
),
population AS (
    SELECT canonical_asset_ref FROM expected
    UNION
    SELECT canonical_asset_ref FROM discovered
    UNION
    SELECT canonical_asset_ref FROM catalogued
)
SELECT
    p.canonical_asset_ref,
    (e.canonical_asset_ref IS NOT NULL) AS in_expected,
    (d.canonical_asset_ref IS NOT NULL) AS in_discovery,
    (c.canonical_asset_ref IS NOT NULL) AS in_catalog,
    CASE
      WHEN e.canonical_asset_ref IS NOT NULL
       AND d.canonical_asset_ref IS NULL
        THEN 'EXPECTED_NOT_OBSERVED'
      WHEN d.canonical_asset_ref IS NOT NULL
       AND c.canonical_asset_ref IS NULL
        THEN 'DISCOVERED_UNREGISTERED'
      WHEN c.canonical_asset_ref IS NOT NULL
       AND e.canonical_asset_ref IS NULL
       AND d.canonical_asset_ref IS NULL
        THEN 'CATALOG_ORPHAN_OR_STALE'
      ELSE 'RECONCILED_OR_REVIEW'
    END AS gap_class
FROM population p
LEFT JOIN expected e USING (canonical_asset_ref)
LEFT JOIN discovered d USING (canonical_asset_ref)
LEFT JOIN catalogued c USING (canonical_asset_ref);
```

This is a **reconciliation of what the sources saw**. If both Expected and Discovery miss the same cloud account, its rows will not appear, so it cannot be treated as "no shadow data."

### 21.2. Cardinality relationships

`UNION` removes duplicate canonical refs; it cannot fix a **false merge** if canonical identity mapping is wrong. A resource existing in two accounts with the same display name must have two canonical keys. When merging/splitting IDs, coverage snapshots need a mapping change record.

### 21.3. Do not auto-delete orphans

A catalog having an old row that the scanner currently misses may be because:
- The resource was genuinely deleted.
- The scanner lost permissions.
- An account/region was omitted.
- A temporary permission error occurred.
- The asset was renamed/moved.
- An alias conflict exists.
- A network/API outage occurred.

`CATALOG_ORPHAN_OR_STALE` is a **review case**, not an instruction to delete the catalog entry.

### 21.4. Coverage matrix per source

```text
Cloud organization registry:   HEALTHY, accounts 10/10 confirmed
Resource discovery:            PARTIAL, accounts 9/10 scanned
Database catalog introspection: HEALTHY, 43/43 known instances
SaaS registry:                PARTIAL, 2 procurement sources missing
Backup inventory:             HEALTHY for registered vaults
Endpoint local copies:        NOT_INSTRUMENTED in declared scope
Vendor internal backup copies: UNVERIFIED
```

These numbers are entirely hypothetical to illustrate how evidence is published. When a source is missing, **keep the flagged gap** rather than shrinking the denominator for resources it could not scan.

### 21.5. Data-class slice

A useful count breakdown:
- Restricted in-scope assets PASS/FAIL/UNKNOWN.
- Personal-data assets PASS/FAIL/UNKNOWN.
- Unknown-class assets (unknown risk, not assumed low).
- Public/internal assets PASS/FAIL/UNKNOWN.
- Multi-class assets with label conflicts.

Do not tag an asset only at its highest level and lose field-level classification details needed for downstream decisions.

### 21.6. Reporting SQL permissions

Inventory SQL often contains account IDs, asset paths, cloud resources, and data processors, which can reveal attack surface. Reporting DB roles must have scoped read access, avoiding putting credentials/object locations with bearer tokens into materialized views.

## 22. Java: computing coverage with explicit types and states

### 22.1. Do not use a single covered boolean

In Java 17+, states can be modeled as:

```java
enum CoverageState {
    PASS,
    FAIL,
    UNKNOWN,
    UNSCANNABLE,
    STALE
}

record AssetCriterionResult(
    String assetRef,
    String criterionRef,
    CoverageState state,
    String evidenceRef
) {}

record CoverageReport(
    long eligible,
    long passed,
    long failed,
    long unknown,
    long unscannable,
    long stale,
    java.math.BigDecimal percentage,
    String populationRef,
    String definitionVersion
) {}
```

`UNKNOWN` and `UNSCANNABLE` do not contribute to the PASS numerator, but must appear in the quality report.

### 22.2. Calculating rates and handling zero

```java
import java.math.BigDecimal;
import java.math.RoundingMode;
import java.util.Collection;

final class InventoryCoverageCalculator {

    CoverageReport calculate(
        Collection<AssetCriterionResult> onePerEligibleAsset,
        String populationRef,
        String definitionVersion
    ) {
        // Caller must already validate:
        // - only in-scope eligible canonical assets;
        // - exactly one state per asset per criterion;
        // - no duplicated aliases;
        // - evidence freshness as-of the report time.
        long eligible = onePerEligibleAsset.size();
        long passed = count(onePerEligibleAsset, CoverageState.PASS);
        long failed = count(onePerEligibleAsset, CoverageState.FAIL);
        long unknown = count(onePerEligibleAsset, CoverageState.UNKNOWN);
        long unscannable = count(
            onePerEligibleAsset, CoverageState.UNSCANNABLE);
        long stale = count(onePerEligibleAsset, CoverageState.STALE);

        BigDecimal percentage = eligible == 0 ? null
            : BigDecimal.valueOf(passed)
                .multiply(BigDecimal.valueOf(100))
                .divide(
                    BigDecimal.valueOf(eligible),
                    2,
                    RoundingMode.HALF_UP
                );

        return new CoverageReport(
            eligible, passed, failed, unknown, unscannable,
            stale, percentage, populationRef, definitionVersion);
    }

    private long count(
        Collection<AssetCriterionResult> input,
        CoverageState state
    ) {
        return input.stream().filter(x -> x.state() == state).count();
    }
}
```

This is an **educational example**, not guaranteed to compile if combined with another domain model without adjusting packages/imports. Most importantly, **canonical population membership is decided before calculation**. `eligible==0` returns `null/N/A`, not 100%.

### 22.3. Java record input invariants

If `onePerEligibleAsset` contains two rows for the same asset, `eligible` is inflated. Production code must validate set uniqueness by `assetRef+criterionRef`, ensure disjoint states, cross-check `counts sum = eligible`, and reject unrecognized enums/criteria. This is better than "silent deduplication," which hides source bugs.

### 22.4. Risk-weighted BigDecimal

To compute weighted coverage:
- Weights come from approved classification/risk policy.
- Group by a unique canonical asset.
- `weight > 0` and numeric precision.
- Denominator = sum of weights of eligible assets.
- PASS numerator = sum of weights of PASS assets.
- Zero denominator → N/A.
- Report alongside unweighted counts and uncovered critical assets.

Do not let dashboard authors adjust weights arbitrarily to make KPIs greener.

### 22.5. Composite coverage

Build a mapping `assetRef → criterion state map`, passing if **all mandatory criteria** are PASS and current. If a criterion row is missing, default to `UNKNOWN`. Do not average `(owner+class+retention)/3` instead of taking the intersection.

### 22.6. Minimal Java test cases

```java
// JUnit 5-style illustrative assertions.
@Test
void unknownAndStaleStayInDenominator() {
    var items = List.of(
        new AssetCriterionResult("A", "CLASS", CoverageState.PASS, "EV1"),
        new AssetCriterionResult("B", "CLASS", CoverageState.UNKNOWN, "EV2"),
        new AssetCriterionResult("C", "CLASS", CoverageState.STALE, "EV3"),
        new AssetCriterionResult("D", "CLASS", CoverageState.FAIL, "EV4")
    );

    CoverageReport report = new InventoryCoverageCalculator()
        .calculate(items, "SCOPE-TEST-01", "METRIC-V3");

    assertEquals(4, report.eligible());
    assertEquals(1, report.passed());
    assertEquals(new BigDecimal("25.00"), report.percentage());
}
```

Import `List`, `BigDecimal`, `Test`, and JUnit 5 assertions in a real test module. This test **does not** prove the universe has been fully discovered; it only verifies the calculation on defined inputs.

## 23. YAML: metric contract, source health, and approval

### 23.1. Sample metric definition

```yaml
metric_ref: INVENTORY_VERIFIED_CLASSIFICATION_V3
metric_family: INVENTORY_COVERAGE
version: 3
status: illustrative_only

scope:
  service_ref: shipping_platform
  environments: [production]
  locations: [approved_account_region_set]
  eligible_asset_types:
    - database_table
    - object_dataset
    - event_topic
    - data_product
  population_ref: RECONCILED_ASSET_POPULATION_V5
  excluded_asset_classes:
    - ref: ephemeral_test_objects
      exclusion_policy_ref: approved_parent_workflow_inventory

units:
  counted_entity: canonical_asset_ref
  numerator: assets_with_current_verified_classification
  denominator: eligible_reconciled_canonical_assets
  unknown_handling: IN_DENOMINATOR_NOT_IN_NUMERATOR
  zero_denominator: NOT_APPLICABLE_WITH_REASON
  duplicate_handling: ALIAS_RECONCILIATION_REQUIRED

evidence:
  accepted_sources:
    - data_catalog_validation
    - schema_introspection_with_owner_review
  verification_max_age: policy_defined
  scanner_unavailable: UNVERIFIED
  label_conflict: FAIL_REVIEW_REQUIRED
  unknown_data_class: NOT_PASS
  source_health_required: true

reporting:
  slices:
    - environment
    - data_class
    - asset_type
    - accountable_owner
    - processing_region
    - source_quality
  show_unscannable_and_stale: true
  show_newly_discovered_shadow_assets: true
  forbid_global_100_percent_claim_without_scope: true

governance:
  metric_owner_ref: security_data_governance
  approver_ref: data_protection_owner
  policy_change_audit: required
  next_review: policy_defined
```

This **is not native YAML** from a specific product/monitoring vendor. You must implement parsers/schema validation, integration connectors, and runtime policies. A clean YAML alone does not make scanners work.

### 23.2. Dashboard queries are versioned artifacts

Record:
- Query/code version.
- Population ref and snapshot.
- Criteria/freshness rules.
- Sources used and health.
- Last successful refresh.
- Intended audience/privacy tier.

If the dashboard pulls from a live catalog while the reference population snapshot is outdated, numerator and denominator can drift in time.

### 23.3. Metric contract changes

Adding `AI prompts` to eligible asset types lowers coverage; that can be **visibility progress**, not a sudden drop in team quality. Report the change reason, new universe, and comparable cohort.

### 23.4. Do not put secrets in configs

Do not put database passwords, bearer tokens, signed scan URLs, or raw matched PII in YAML metric policies. Use references to credential management, restricted evidence, and provider SDK configs.

### 23.5. Distinguish public and internal metrics

Risk-weighted uncovered asset counts, external endpoints, named cloud accounts, and missing scan credentials are security-sensitive information. Public-facing dashboards should show only approved aggregates; remediation backlogs require separate IAM.

## 24. Dashboard: showing more than a single "% coverage"

### 24.1. Minimum metric set

A trustworthy dashboard includes:
1. **Scope** and population snapshot (regions, environments, time, definition).
2. **Registered coverage**.
3. **Verified classification coverage**.
4. **Ownership, purpose, retention coverage**.
5. **Fully governed coverage**.
6. **Scannability, unknown, stale, source-unavailable**.
7. **New/discovered-shadow assets**.
8. **Critical/restricted uncovered**.
9. **Flow/copy/SaaS coverage** by group.
10. **Aging remediation backlog** and trend.
11. **Change in numerator and denominator** since prior period.
12. **Confidence/coverage limitations**.

### 24.2. Illustrative dashboard table

| Slice | Eligible known | PASS | UNKNOWN / UNSCANNABLE / STALE | Coverage PASS | Notes |
|---|---:|---:|---:|---:|---|
| Production DB tables | 100 | 90 | 4 / 2 / 4 | 90% | All 3 accounts verified |
| Object datasets | 80 | 56 | 10 / 8 / 6 | 70% | New bucket inventory incomplete |
| SaaS applications | 20 | 10 | 6 / 2 / 2 | 50% | Procurement source partial |
| Backup sets | 30 | 18 | 5 / 4 / 3 | 60% | Cross-region review pending |
| Analytics data products | 40 | 30 | 6 / 0 / 4 | 75% | AI connector discovery ongoing |

**Hypothetical numbers**, for illustration only. Rows may represent **different units** and must not be summed directly to claim global asset coverage. The remaining column here combines only three states; if separate FAIL counts exist, they must be added so total state counts reconcile accurately.

### 24.3. Mandatory badge/report for reference completeness

Not a decorative colored badge; in professional reports, include an explicit field like `population_assurance=PARTIAL` or `source_quality=UNVERIFIED`. Readers must not mistake 90% of known DB tables for 90% of all company data.

### 24.4. Drill-down by owner and criticality

Display:
- Critical assets missing owner/class/retention.
- New unknown destinations.
- Data products with unclassified fields.
- Backups without restore/deletion policy.
- SaaS apps without role review.
- Source failures.
- Gaps past SLA and repeat offenders.

Do not put raw customer names/secret filenames into the dashboard for illustration.

### 24.5. Waterfall of changes

This month's coverage score can be decomposed:

```text
Last month eligible:   100
+ Newly discovered:    20
- Verified retirements: 5
This month eligible:   115

Last month PASS:        75
+ Remediated to PASS:  18
- Became stale:        3
- Retired PASS:        2
This month PASS:        88

Rate: old 75/100 = 75%
      new 88/115 ≈ 76.5%
```

In this example, **numerator and denominator move differently**. These are illustrative numbers; in a real system, full movement accounting is needed for failed/unknown/stale cases.

### 24.6. Macro vs micro and comparability

If an aggregate metric is needed, explicitly state:
- Whether units match.
- How it is weighted.
- Aggregation by disjoint partitions vs overlap.
- Denominator compatibility across periods.
- Hidden high-risk gaps shown separately.

Do not average 5 coverage types with different denominators into an unexplained "enterprise coverage."

## 25. Risk-weighted coverage and remediation SLAs

### 25.1. Why must criticality be prioritized?

A restricted multi-tenant data lake holding contacts/payment data without classification can be far riskier than 100 public demo datasets. Raw-count coverage remains useful for progress tracking, but a **risk-based queue** is essential.

### 25.2. Transparent risk weighting

An internal policy can derive weights from:
- Sensitivity/classification.
- Subject counts (using bands, not raw subject IDs).
- Criticality, external recipients.
- Access exposure/privileged paths.
- Location/cross-border complexity.
- Retention/deletion obligations.
- Incident history and unknown copies.

Values must be approved, versioned, and reviewed to prevent manipulation; do not use hard-to-verify behavioral variables to fabricate false certainty.

### 25.3. Risks of weights

If `UNKNOWN` classification is assigned a low weight, the risk-weighted metric looks artificially good when inventory is lacking. Rules should use a **conservative default** for unknown high-impact environments or report unknown weight separately; do not equate unknown with public.

### 25.4. Use two metrics side by side

- **Asset-count coverage**: easy to explain progress.
- **Risk-weighted verified coverage**: reflects risk priorities.

Pair with a mandatory **critical uncovered count**; 99% weighted coverage is still not a "pass" if one highly sensitive asset lacks an owner/retention policy.

### 25.5. Remediation SLAs

Do not impose a single universal SLA on every asset. Policy-based targets can vary for:
- Newly discovered restricted production assets.
- Unknown SaaS access to PII.
- Unscannable backups with open cross-account shares.
- Low-risk internal nonpersonal datasets.
- Ephemeral test outputs with expired TTLs.

Track **age since discovery**, **time-to-first-owner**, **time-to-verified**, and **overdue gaps**; if an actor avoids discovery to evade SLAs, source coverage KPIs must catch it.

### 25.6. Escalation and risk acceptance

An asset unscannable due to vendor internal restrictions may require compensating controls/assurances and an owner-signed exception; do not change it to `PASS` if evidence is unmet. Status `EXCEPTION_ACCEPTED` is a separate category with expiry and review.

## 26. Governance of ownership and remediation backlog

### 26.1. A gap case is more than an open/closed ticket

A gap should store:
- Canonical asset ref and risk tier.
- Scope/source detection timestamp.
- Missing criterion and evidence quality.
- Business/data owner and technical custodian.
- Remediation action and due date.
- Dependencies/blocked sources.
- Status transitions and comments.
- Review and verification by a qualified source.
- Copy/retention/incident follow-up.

### 26.2. Separating types of work

| Gap type | Appropriate action |
|---|---|
| Undiscovered expected asset | Restore scanner permissions, examine source registry |
| Discovered not catalogued | Canonical registration and owner |
| Unknown classification | Schema/field review or safe scan |
| Orphan owner | Ownership confirmation/escalation |
| Purpose missing | Business/legal/data owner review |
| Retention undefined | Policy mapping and enforcement check |
| Flow unknown | Producer/consumer/recipient data map |
| Copy not governed | Backup/vendor/retention inventory |
| Evidence stale | Revalidate current config, not only refresh date |
| Unscannable | Document blocker, compensating verification |
| Conflict | Reconcile contradictory source evidence |
| Out-of-scope claim | Require approved exclusion criteria |

### 26.3. Closing a ticket must change evidence

Do not treat `ticket_state=CLOSED` as `inventory_criterion=PASS`. PASS occurs only when the asset record/evidence is updated and actual readback/verification succeeds. If an issue is closed "won't fix," report exception/unknown rather than raising coverage.

### 26.4. Quality of ownership

An owner may be assigned on paper without authority to change policies or verify data classes. Record escalation routes and reviewer authority. Avoid auto-assigning everything with unclear purpose to a shared "platform-team."

### 26.5. Feedback into preventive controls

If many shadow buckets stem from manual IaC bypasses, fix the provisioning workflow to require:
- Resource registration.
- Owner/purpose/class tags.
- Storage region/retention defaults.
- Access policies.
- Event emission/catalog webhooks.
- Expiry/cleanup for temp datasets.

Metrics do not just measure backlog cleanup; they help **reduce the rate at which new gaps are created**.

### 26.6. Anti-metric-gaming controls

- Do not raise coverage by deleting unknown assets from scope.
- Do not auto-PASS via unsupported self-attestation.
- Do not change units from column→table without versioning.
- Do not create 100 fake small assets to pull up the average.
- Do not bundle multiple roles/owners without accountability.
- Do not stop scanning to avoid bad findings.
- Do not treat security exceptions as verified implementations.
- Do not refresh timestamps without checking actual state.

## 27. Instrumentation coverage: scanner health and observability

### 27.1. Measuring the measurement tools themselves

For an inventory metric to be trustworthy, you must know whether **the data feeds are working**:
- Discovery scan success/failure.
- Resource listing permissions.
- Expected vs reached accounts/regions.
- Last scan time and lag.
- API pagination/truncation.
- Unsupported schemas/objects.
- Rate limits/timeouts.
- Repeated event duplicates.
- Source registry version.
- Data contract changes.
- Reconciliation failures.
- Evidence expiry.
- Dashboard refresh errors.

### 27.2. Instrumentation numerator/denominator

```text
Known cloud accounts in scope:   12
Accounts with healthy scanner:  10
Accounts unable to scan:         2
Instrumented account coverage:  10/12 = 83.3%

Datasets discovered in scanned accounts: 530
Datasets that exist in unscannable accounts: UNKNOWN
Global dataset inventory coverage: NOT_ESTABLISHED
```

Do not use 530 datasets as the company-wide denominator and report 100% cataloged.

### 27.3. Health alerts beyond scanner downtime

A scanner can return HTTP 200 while API pagination reads only the first page, permissions omit a new region, or responses are filtered. Test **expected resource canaries, next-page traversal, account mapping, and schema coverage**, not just uptime.

### 27.4. Silent detector failure

A connector whose permissions expired may still have cached data, making the dashboard look normal. Compare `last_observed_at` against expected scan cadence and raise coverage degradation alerts; do not call "no new changes" "all up to date."

### 27.5. Sampling scope

If object metadata is scanned for only 10% of files, report **metadata resource coverage** and **content-inspection sample quality** separately. Do not merge "has object key" with "inspected for sensitive content."

### 27.6. Sensitive canaries

You can use **synthetic test datasets** with known schemas/classifications to verify scanner coverage; do not create real PII/secret canaries or push fake tokens to production recipients. Canaries have limits and do not replace assessment on real dynamic content.

## 28. Metrics must tie to business decisions

### 28.1. Why measure coverage?

To answer:
- Which assets lack an owner?
- Which data classes are undetermined?
- Are flows sending data to out-of-scope vendors?
- Which data lacks retention/deletion rules?
- Where are AI/test/logging creating new copies?
- Which cloud accounts cannot be scanned?
- Did policy changes create new blind spots?
- Where should remediation be prioritized by risk?

### 28.2. Metrics are actionable indicators

A metric without an owner/action/exception process becomes a presentation-only dashboard. Every gap must map to a **concrete action**:
- Assign owner.
- Classify field.
- Restrict share.
- Register processor.
- Apply retention.
- Restore scanner.
- Verify deletion.
- Quarantine unsafe copy.
- Change deployment gate.

### 28.3. Do not measure easy assets while missing data products

A system might have 1,000 cloud objects yet only 4 data products carrying out-of-scope PII. Counting objects creates noise and hides risk. Choose units aligned with policy decisions while preserving descendant visibility.

### 28.4. Trends must explain denominator movement

If coverage drops from 80% to 70% after onboarding a new SaaS registry, that can be **discovery progress**. Report the count of assets newly brought under governance and the remediation plan rather than punishing the team because the KPI dropped.

### 28.5. Leading vs lagging metrics

- **Leading:** % of new data products passing pre-release registration; % of resource creations with owner tags; % of schema additions with classification review; % of new connectors approved before use.
- **Lagging:** % of existing assets verified; unknown/overdue gaps; shadow discoveries; incident-derived missing copies.

Both are needed; leading gates reduce new gap creation, while lagging metrics show current backlog.

### 28.6. Do not replace audit/compliance decisions

High inventory coverage does not establish valid data minimization/consent/legal basis; those belong to other controls. Reporting should link metrics to support decisions, not claim universal regulatory compliance without evidence.

## 29. Privacy, security, and retention of the inventory itself

### 29.1. Asset metadata can be sensitive

An inventory can contain:
- Internal database names/hosts.
- Cloud account/project IDs.
- Bucket paths containing customer names.
- Processors, regions, system owners.
- Schema fields like `health_condition`, `salary`.
- Data classification/incident gaps.
- Access roles/KMS relationships.
- Vendor identities and contract refs.
- Historical deletion evidence.

This material can **expose attack surface** even without containing raw customer rows.

### 29.2. Data minimization in the catalog

Prefer:
- Opaque asset refs.
- Bounded classification categories.
- Parent product/field schemas.
- Safe counts/risk bands.
- Evidence pointers instead of raw matches.
- Credentials managed in a secret store.
- Classification/region in the registry, not customer contact values.

### 29.3. Access control and audit-of-audit

An engineer may need to view their service's inventory, SOC sees risk gaps, and privacy owners see processor flows; not everyone needs permission to view all asset paths. Enforce IAM/RBAC/ABAC, row-level controls for multi-team/tenant scopes, and audit inventory reads/exports.

### 29.4. Scanner permissions

To retrieve metadata, scanners can accumulate broad privileges and become a security risk. Use read-only discovery scopes whenever feasible, avoiding `SELECT *` on all production tables if schema metadata suffices; separate content classification scanner and metadata scanner identities.

### 29.5. Retention of historical inventories

Historical snapshots support audits/trends but can contain legacy infrastructure/owner identities. Apply bounded retention/holds, access restrictions, and deletions/corrections when applicable; there is no need to retain raw personal data indefinitely to compare coverage trends.

### 29.6. External dashboards and SaaS processors

Sending inventory data to BI/SIEM/SaaS creates a new **data sharing flow**. Review classification, minimization, region/recipient/subprocessors, and access controls. Do not publish public CSVs of full asset paths with sensitive permissions.

## 30. Incident response when discovery detects suspicious assets

### 30.1. Triggers

- An object bucket containing PII with no owner.
- An external SaaS OAuth grant with permission to read customer contacts.
- A test environment containing a production-derived dump.
- Uninventoried AI prompt files or vector DBs.
- A backup snapshot in an unapproved region/account.
- Logs containing raw secrets/PII.
- A cloud account unreached by scanners for a long period.
- A data export file past retention.
- A classification conflict causing a restricted field to be exported under a low label.
- An app deleted at source while vendor caches/copies remain.

### 30.2. Discovery finding vs confirmed incident

Discovering an "unregistered bucket" does not by itself prove a data breach; discovering a "public bucket containing a restricted sample" requires appropriate triage/containment. Record states:
- `NEW_UNREGISTERED_ASSET`.
- `SENSITIVE_CONTENT_SUSPECTED`.
- `SOURCE_VALIDATION_REQUIRED`.
- `UNAPPROVED_RECIPIENT_POSSIBLE`.
- `EXPOSURE_CONFIRMED_IN_SCOPE`.
- `INCIDENT_REVIEW_REQUIRED`.
- `REMEDIATION_VERIFIED`.
- `UNKNOWN_COPIES`.

### 30.3. Eight-step workflow

1. **Triage:** Discovery source, asset identity, class, owner, location, timestamp, false positives.
2. **Protect:** Prevent new exposure/exports, quarantine or restrict permissions per approved response; do not auto-delete evidence/DR snapshots needed for retention.
3. **Determine source:** Producer/workflow, purpose, tenant, recipients, and lifecycle.
4. **Scope copies:** Replicas, logs, backups, CI/test, SaaS/AI/models, downloads.
5. **Review obligations:** Security/privacy/legal/data owner determine obligations by context.
6. **Remediate:** Register/classify/assign owner, fix access/retention, delete/migrate when valid.
7. **Prevent recurrence:** Provisioning/CI/connector controls and synthetic regressions.
8. **Verify/close:** Per-target evidence, gap state, owner, remaining unknowns, and timeline.

### 30.4. Diagram

```mermaid
flowchart TD
    A[New inventory/discovery gap] --> B[Verify source quality and identity]
    B --> C{Sensitive or unapproved sharing?}
    C -->|Unknown| D[Restricted triage and evidence review]
    C -->|Yes| E[Contain access and assess incident]
    C -->|No| F[Register/assign/classify as appropriate]
    D --> E
    D --> F
    E --> G[Map active resources, flows and copies]
    F --> G
    G --> H[Correct ownership/purpose/retention/access]
    H --> I[Re-run verification and copy lifecycle checks]
    I --> J[Update coverage and record unknowns]
```

### 30.5. Do not replicate sensitive content in tickets

When a scanner detects PII, emit only **finding ref, data class, source asset, risk tier, owner, evidence vault ref** into the workflow; raw snippets, if strictly required, belong in a controlled store with IAM/TTL, never pasted into Slack/email.

### 30.6. Metric movement is not containment proof

Coverage rising from 60% to 80% after registering a shadow bucket does not prove public read access was blocked or files were deleted. Verify access/remediation outcomes in a separate channel; do not use inventory PASS as confirmed incident closure.

## 31. Risk register: 60 scenarios that distort or degrade Inventory coverage

**The scenarios below are hypothetical for training purposes**, not findings on a real system. Each item should be confirmed with evidence, assigned an owner, given context-based severity, remediation, and review cadence.

### 31.1. Universe, denominator, and canonical identity

| ID | Risk | Cause | Control to verify |
|---|---|---|---|
| **INV-R01** | Catalog has 80/80 classified and reports 100% enterprise-wide | Denominator = catalog | Independent reference population |
| **INV-R02** | A new account is omitted from scope | Stale account registry | Reconcile organization accounts |
| **INV-R03** | A region is skipped by the scanner | Incomplete region allowlist | Account×region health |
| **INV-R04** | SaaS outside cloud accounts still holds PII | Cloud-only discovery | Procurement/SSO/OAuth/egress sources |
| **INV-R05** | One resource is counted four times | Aliases from scanner/IaC/catalog | Canonical identity dedup |
| **INV-R06** | Two resources in different accounts merge due to same name | Display name used as key | Provider immutable resource identity |
| **INV-R07** | Retired asset removed from universe while backups remain | Lifecycle mis-scoping | Retained-copy population |
| **INV-R08** | Unscannable asset dropped from denominator | Denominator gaming | Keep eligible unknown in denominator |
| **INV-R09** | Scope exclusion lacks owner/expiry | Silent opt-out | Approved exclusion register |
| **INV-R10** | Same asset assigned to two partitions and summed | Overlapping slices | Disjoint grouping and clear units |
| **INV-R11** | Table and bucket counts summed as the same unit | Incompatible units | Report by type/separate denominator |
| **INV-R12** | Zero denominator displays 100% | Incorrect default | N/A with scope and source health |

### 31.2. Discovery, evidence, and classification

| ID | Risk | Cause | Control to verify |
|---|---|---|---|
| **INV-R13** | Scanner returns HTTP 200 but reads only page 1 | Pagination bug | Multi-page canary tests |
| **INV-R14** | Scanner lost permissions yet dashboard stays green | Cached data | Last verified/source health |
| **INV-R15** | Bucket unscanned due to key restriction | Unscannable | Preserve UNKNOWN and remediation |
| **INV-R16** | New JSONB field holds PII not in catalog | Schema drift | Runtime/schema contract discovery |
| **INV-R17** | Scanner regex misses custom identifier | False negative | Owner/controlled ground-truth review |
| **INV-R18** | Scanner mislabels fake identifier as PII | False positive | Classification review and precision |
| **INV-R19** | Empty field in sample labeled non-sensitive | Sampling bias | Unknown state/owner classification |
| **INV-R20** | New field flows straight to SaaS before classification | Late governance | Pre-release schema gate |
| **INV-R21** | Owner tag copied from template, unconfirmed | Fake ownership | Attestation and service registry |
| **INV-R22** | Accountable owner changed teams, catalog stale | Ownership drift | Event-driven recertification |
| **INV-R23** | "Purpose=analytics" unapproved | Self-declared purpose | Governed purpose registry |
| **INV-R24** | Metric PASS despite expired evidence | Freshness ignored | Criterion-specific expiry checks |

### 31.3. Flows, copies, lifecycle, and external data

| ID | Risk | Cause | Control to verify |
|---|---|---|---|
| **INV-R25** | All stores in catalog but flow edges unmapped | Node-only inventory | Directed flow coverage |
| **INV-R26** | Redis cache of raw contacts uninventoried | Secondary store omitted | Copy graph and TTL policy |
| **INV-R27** | Kafka DLQ retains PII messages longer than source | Untracked event copy | DLQ/schema/retention coverage |
| **INV-R28** | Cross-region backup vault lacks asset record | Primary-location-only | Snapshot/DR discovery |
| **INV-R29** | Restore at T2 resurrects record deleted at T1 | Copy lifecycle gap | Deletion ledger reconciliation |
| **INV-R30** | Downloaded CSV export falls out of source inventory | Recipient copy omitted | Export/recipient lifecycle |
| **INV-R31** | Vendor deletion ACK treated as all copies purged | Evidence inflation | Per-target copy status |
| **INV-R32** | Source deleted while vendor index/cache remains | Missing propagation | Source→processor copy map |
| **INV-R33** | Telemetry logs contain raw credentials uninventoried | Log pipeline omitted | Schema/sink inspection |
| **INV-R34** | Metrics labels contain subject IDs | Inventory privacy gap | Metric label allowlist |
| **INV-R35** | Developer laptop stores production dump | Local shadow copy | Managed endpoint governance |
| **INV-R36** | CI artifact contains real test export | CI overlooked | Artifact lineage/TTL/scanning |
| **INV-R37** | Test DB has production-derived rows labeled synthetic | Wrong provenance | Test-data lineage review |
| **INV-R38** | OAuth SaaS app reads CRM outside registry | Shadow processor | SSO/OAuth/egress reconciliation |
| **INV-R39** | AI prompt/output/model artifact retains customer data | AI data surfaces omitted | AI pipeline asset mapping |
| **INV-R40** | Vendor adds new subprocessor processing logs in region B | Onward change | Subprocessor/location recertification |
| **INV-R41** | Data product has owner but unapproved retention | Composite metric too shallow | Full-governed criteria |
| **INV-R42** | Subject deletion coverage inferred from source DELETE | Copy states ignored | Copy-level lifecycle evidence |

### 31.4. Metric quality, operations, and governance

| ID | Risk | Cause | Control to verify |
|---|---|---|---|
| **INV-R43** | Coverage rises when UNKNOWN assets are dropped | Denominator shrink | Population movement audit |
| **INV-R44** | % rises by changing field-level to table-level | Metric version drift | Unit/definition versioning |
| **INV-R45** | Dashboard mixes live numerator with old denominator | Time skew | Snapshot-consistent query |
| **INV-R46** | Evidence JOIN multiplies rows | Join cardinality | Canonical distinct/EXISTS |
| **INV-R47** | Incomplete scanner result treated as full scan | Source quality ignored | Completeness/health flags |
| **INV-R48** | Weighted score green despite unclassified critical DB | Risk aggregation hides gap | Explicit critical uncovered |
| **INV-R49** | Unknown label given low weight | Incentive distortion | Conservative unknown policy |
| **INV-R50** | 100 public fixtures added to boost score | Asset gaming | Scope/unit checks and risk slices |
| **INV-R51** | Security exception auto-converted to PASS | Exception ≠ evidence | Separate accepted-risk status |
| **INV-R52** | Ticket closed while criterion unverified | Workflow conflation | Evidence gate before PASS |
| **INV-R53** | 1% sample used to claim no PII in entire bucket | Sampling overclaim | Method/interval/unknown |
| **INV-R54** | Source canary skips pagination/regions | Shallow scanner health | Multi-scope synthetic canaries |
| **INV-R55** | Public reporting metrics expose asset paths | Metadata disclosure | RBAC/redaction/aggregation |
| **INV-R56** | Scanner uses production DB superuser for schemas | Overprivileged collector | Least-privilege scan identity |
| **INV-R57** | Historical inventory snapshots retain secrets indefinitely | Evidence overcollection | Retention/evidence vault |
| **INV-R58** | Incident fix marked PASS while public ACL remains | Access risk unmeasured | Separate control verification |
| **INV-R59** | 100% coverage of known assets claimed enterprise-wide | Scope overstatement | Qualified report language |
| **INV-R60** | Unobservable SaaS/internal data copy recorded as zero | Visibility gap masked | UNVERIFIED with owner and risk |

### 31.5. Risk case YAML

```yaml
risk_ref: INV-RISK-TEST-016
status: NEEDS_VERIFICATION
metric_ref: SENSITIVE_FIELD_CLASSIFICATION_COVERAGE_V3
asset_ref: ecommerce.orders_table_test
environment_ref: PROD_LIKE_TEST_ONLY
hypothesis:
  event: new_nested_json_field
  weakness: schema_inventory_scans_only_top_level_columns
  consequence:
    - unclassified_sensitive_field
    - unauthorized_downstream_export_risk
  reference_population_note: dynamic_fields_may_be_unobserved
controls_to_verify:
  preventive:
    - schema_contract_change_gate
    - unknown_field_export_rejection
  detective:
    - runtime_nested_field_discovery
    - field_level_classification_review
    - catalog_source_health
  corrective:
    - update_field_schema_and_label
    - restrict_downstream_projection
    - reverify_flow_and_retention
owners:
  data: order_data_owner
  security: data_protection
  engineering: orders_platform
evidence:
  synthetic_test_ref: IC-T045
  observed_state: PENDING
review_triggers:
  - source_schema_change
  - new_saas_export
  - owner_recertification
```

This is a **risk-modeling example**, not a real source scan result. Never flip `NEEDS_VERIFICATION` to PASS solely from a YAML file.

### 31.6. Priority risk groups

- **Reference universe gaps:** Unknown cloud accounts/regions and shadow SaaS.
- **Critical asset gaps:** Restricted PII/logs/backups lacking owner/class/purpose.
- **Data sharing paths:** External exports, processors, AI, unregistered flows.
- **Lifecycle gaps:** Retired sources with remaining vendor/backups.
- **Measurement integrity:** Pagination, aliases, stale evidence, denominator gaming.
- **Privacy of inventory:** Metadata/secret disclosure and overly privileged scanners.

Assess severity by affected data and permissions, not by the sequential number of the risk ID.

## 32. Case study: measuring Inventory coverage for a multi-tenant delivery platform

### 32.1. Hypothetical context

An e-commerce platform has:
- Spring Boot services: Checkout, Shipping, Customer Support, Reporting.
- PostgreSQL application databases.
- Redis cache and search index.
- Kafka topics/CDC and dead-letter queues.
- Object storage for invoices, proof-of-delivery, and exports.
- BI warehouse for weekly KPIs.
- Support SaaS and carrier/payment processors.
- AI support assistant with RAG/vector store.
- Application logs, APM/SIEM.
- Backup/DR vault and restored snapshots.
- CI/staging/test databases and developer workspaces.

The data governance team wants to answer: **how many assets/flows/copies have been identified**, which assets lack classification or owner/retention, and whether percentage changes reflect genuine improvements?

### 32.2. Initial state

1. Catalog has 80 database tables entered by the DBA team.
2. Dashboard reports "Classification coverage = 80/80 = 100%."
3. Only production Postgres was inventoried; no SaaS.
4. No one counts Redis caches or Kafka DLQs.
5. An analyst routinely exports CSVs to a shared drive.
6. Customer support SaaS creates attachments outside the data map.
7. An AI pilot vector DB exists in another cloud project.
8. CI artifacts previously retained production-derived files.
9. A backup vault in region B is missing from the asset catalog.
10. A new cloud account is not covered by discovery credentials.
11. One scanner reads only the first page of the object list.
12. Labels rely mostly on table names; JSON nested fields are unreviewed.
13. Owner tags were copied from an IaC template and are stale.
14. A data product has purpose "operations" yet is also used for AI evaluation.
15. Retention policies are documented in a Wiki but unmapped to datasets.
16. Retired source tables were deleted from the catalog despite remaining backups.
17. The dashboard shows only one green aggregate KPI.
18. There is no concept of `UNSCANNABLE` or `UNVERIFIED`.
19. Employees can export full asset paths/locations from the dashboard.
20. An "unknown SaaS export" incident was closed simply by adding the app name to the catalog.

### 32.3. Step 1 — establish an authoritative reference universe

Design sources:
- Cloud organization account inventory.
- DB metadata/introspection.
- Object storage resource/manifest listing.
- Kafka/CDC connection/topic registry.
- IaC/service catalog.
- SaaS procurement/SSO/OAuth grants.
- Backup/DR inventory.
- Data product/purpose register.
- CI/test resource governance.
- AI tool/model endpoint registry.

Separate **resource-listing** sources from **classification/purpose/retention-verification** sources.

### 32.4. Step 2 — reconciled snapshot

Suppose after canonicalization there are **160 known eligible datasets/assets** within a strictly defined scope. Statuses for the `verified classification` criterion are:

| Status | Assets | Meaning |
|---|---:|---|
| PASS_CURRENT | 96 | Label and evidence valid at snapshot |
| FAIL_REVIEW_REQUIRED | 24 | Incorrect/conflicting label |
| UNKNOWN_UNCLASSIFIED | 20 | No evidence yet |
| UNSCANNABLE | 8 | In scope but uninspectable |
| STALE_EVIDENCE | 12 | Had evidence, now expired |
| **Total known eligible** | **160** | Not necessarily the full real universe |

\[
C_{\mathrm{verified\ classification}} = 96/160 = 60\%.
\]

Do not compute 96/(96+24)=80% as primary coverage, because **UNKNOWN/UNSCANNABLE/STALE** remain in the population.

### 32.5. Step 3 — break down results by asset type

| Asset group | Known eligible | PASS classification | Gaps |
|---|---:|---:|---|
| Database tables | 80 | 64 | 16 |
| Object datasets | 30 | 14 | 16 |
| Kafka/CDC products | 15 | 6 | 9 |
| BI/analytics | 10 | 6 | 4 |
| SaaS/AI data products | 15 | 3 | 12 |
| Backup/test copy products | 10 | 3 | 7 |
| **Total** | **160** | **96** | **64** |

These are **mutually exclusive groups in the example**, not a recommendation to mix incompatible units arbitrarily. A SaaS app with 5 data products should follow the canonical asset granularity declared in the definition.

### 32.6. Step 4 — adding a newly discovered population

The next week, **20 more in-scope assets** missed by old sources are discovered; 4/20 have current classification from trusted sources and 16 do not. Assuming the remaining assets stay unchanged:

\[
C_{\mathrm{new}}=(96+4)/(160+20)=100/180\approx55.6\%.
\]

Coverage **dropped from 60% to 55.6%**, yet discovering 20 previously unknown assets is **discovery progress**. Teams must not be penalized for a "falling" KPI without explaining population expansion and the remediation backlog.

### 32.7. Step 5 — coverage across other layers

In the same 180-asset snapshot, suppose:
- 160 have a canonical catalog record.
- 135 have a confirmed active owner.
- 120 have a current documented purpose.
- 110 have retention mapping.
- 100 have verified classification.
- 70 simultaneously pass all mandatory gates above.

Results:
- Registration: `160/180 ≈ 88.9%`.
- Ownership: `135/180 = 75%`.
- Purpose: `120/180 ≈ 66.7%`.
- Retention: `110/180 ≈ 61.1%`.
- Classification: `100/180 ≈ 55.6%`.
- Composite: `70/180 ≈ 38.9%`.

Sets can overlap. Do not average the five metrics or multiply them assuming independence to infer composite; count **which assets PASS all of them**.

### 32.8. Step 6 — uncovering critical gaps beyond the total %

On drill-down:
- A backup vault lacks verified owner/retention.
- An AI vector index has customer-linked sources but unknown processing purpose.
- Two SaaS connectors lack processor access review.
- An app log stream contains a synthetic secret marker in testing.
- An exported CSV was downloaded and vendor copy status is `UNVERIFIED`.
- A resource scanner lacks permissions for a new account.

Each item receives a **risk-specific case/owner** rather than using the 55.6% aggregate to decide specific remediation.

### 32.9. Step 7 — data flow sources and copy graph

```mermaid
flowchart TD
    A[Approved source registries] --> C[Canonical inventory catalog]
    B[Active discovery scanners] --> C
    C --> D[Asset classification, owner, purpose]
    D --> E[Flow and copy graph]
    E --> F[Retention and access evidence]
    F --> G[Coverage snapshot by criterion]
    G --> H[Gap backlog and owner actions]
    H --> I[Reverification]
    I --> G
    J[SaaS/AI/backup inventories] --> C
    K[Scanner health and expected accounts] -.-> G
```

### 32.10. Step 8 — reporting with transparent limitations

```text
Report scope:
  Shipping platform, approved production data-product population
  and named attached data stores/processors as of T.
  Canonical asset definition version V3.

Reference population:
  180 known eligible assets from reconciled sources.
  Newly discovered since prior snapshot: 20.

Verified classification:
  100 / 180 = 55.6% (known eligible population).

Fully governed:
  70 / 180 = 38.9%.

Gaps:
  80 not currently classified-verified.
  Unknown/unscannable/stale remain in denominator.
  One cloud account scan permission incomplete.
  Vendor-internal copies not directly observed.

High-priority:
  Backup vault, AI vector index, SaaS processors, raw logging.

Limitations:
  Not a claim about all undiscovered organizational assets.
  Not evidence that every inventory asset is access-compliant.
  Not a statement of total deletion across external recipients.
```

**This is a hypothetical report template, not a scan of a real system.** Measurement period and policy version must be populated from real evidence upon deployment.

### 32.11. Step 9 — remediation order

1. Restore scanner account visibility and pagination.
2. Quarantine/review high-risk external SaaS/AI/backup gaps.
3. Link data owners and purposes.
4. Verify field classification and schema drift.
5. Define retention/copy/access policies.
6. Test flows and source-side restrictions.
7. Reconcile retired-but-retained copies.
8. Build release gates for new data products.
9. Re-run evidence freshness.
10. Publish numerator/denominator deltas and unknowns.

### 32.12. Key takeaways

A catalog with **80/80 classified** cannot replace **universe reconciliation**. Coverage dropping after better discovery can indicate a maturing program. What matters is having **an honest denominator, unknown states, current evidence, risk analysis, and concrete remediation paths**, rather than engineering a dashboard that always shows 100%.

## 33. Change controls: from resource creation to coverage regression

### 33.1. Infrastructure provisioning gate

When creating a new bucket/database/topic, the pipeline can require:
- Service/owner reference.
- Environment/account/region.
- Data class and intended fields.
- Purpose/consumers.
- Retention and deletion behavior.
- Access policy.
- Expected copy/backup flows.
- Catalog registration event.
- Evidence of appropriate review.

The gate can **deny/quarantine/review** high-risk resources lacking metadata. Do not force every temporary resource through the same ceremony as a production DB; use parent workflow registration with a TTL where appropriate.

### 33.2. Schema-change gate

When an application adds `recipient_phone` or a nested free-text field:
1. Schema diff.
2. Classification/purpose review.
3. Data minimization decision.
4. API/BI/SaaS/AI output projection review.
5. Retention/logging review.
6. Update catalog field and flow mapping.
7. Test synthetic path.
8. Verify post-deploy actual schema and scanner.

If the gate inspects only field names without reading contracts/context, many sensitive data types can be missed.

### 33.3. SaaS/AI connector-change gate

Any new OAuth app/tool permission, vendor subprocessor, AI model endpoint, or external destination can create a data flow. Combine procurement/SSO/egress data and owner review to update the asset/flow inventory; do not wait for a DLP incident to register it.

### 33.4. Backup/DR change gate

A new cross-region snapshot copy creates a new copy asset and location. Check IAM/KMS/retention/restore/deletion, add it to the copy graph and source health, and do not let DR automation escape the inventory as "system owned."

### 33.5. Metric regression gates

When a deployment lowers coverage:
- If caused by a source scanner losing permissions, alert on coverage quality.
- If caused by a new asset lacking metadata, open a gap case.
- If caused by a valid data product scope expansion, update the denominator and report movement.
- If caused by a policy version change, preserve comparable historical series.
- If caused by an expired temp asset, verify disposal/parent workflow before removal.

### 33.6. A change event does not automatically generate PASS

A catalog event "dataset registered" is only `REGISTRATION`; owner/classification/retention/copy evidence must have separate checks. Do not treat a green pipeline build as proof that all data lifecycle controls are enforced.

## 34. Inventory coverage test matrix

The following test cases should be executed against **synthetic assets, test cloud accounts, simulated SaaS manifests, and safe metadata**. They describe expected outcomes, **not actual module measurement results**. Each case should include `fixture_version, scope_ref, canonical_asset_ref, source_health, as_of, criterion, evidence_ref, expected/actual, owner`.

### 34.1. Population, canonical identity, dedup, and exclusions

| Test ID | Scenario | Expected result |
|---|---|---|
| **IC-T001** | 10 expected assets, 8 catalogued | Registration coverage = 8/10 |
| **IC-T002** | 8 catalog assets all classified, 2 expected assets uncatalogued | Classification over expected population ≠ 100% |
| **IC-T003** | A new cloud account registers in the organization | Denominator expands / new asset discovery |
| **IC-T004** | A cloud region is unreachable by the scanner | In-scope source gap/UNSCANNABLE |
| **IC-T005** | Cloud asset appears in IaC, CMDB, and DLP | Canonical asset counted once |
| **IC-T006** | Two accounts share the same bucket display name | Do not falsely merge canonical IDs |
| **IC-T007** | An alias is renamed while immutable resource remains | Maintain identity/evidence lineage |
| **IC-T008** | Alias mapping conflict | Review, do not auto-merge or PASS |
| **IC-T009** | Asset in expected source but absent in discovery | EXPECTED_NOT_OBSERVED gap |
| **IC-T010** | Asset discovered by scanner but missing from catalog | DISCOVERED_UNREGISTERED |
| **IC-T011** | Catalog asset no longer in source/discovery | STALE/ORPHAN review, do not auto-remove |
| **IC-T012** | Scanner pagination returns only first page | Health/coverage test fails |
| **IC-T013** | Source register lacks clear account scope | Confidence/source gap |
| **IC-T014** | Asset belongs to temp workflow registered under parent | Exclusion handled per approved policy |
| **IC-T015** | High-risk unscannable resource requests exclusion | Do not auto-remove from denominator |
| **IC-T016** | Exclusion expires | Asset returns to eligible scope/review |
| **IC-T017** | Eligible population genuinely empty, source healthy | Coverage = N/A, not 100% |
| **IC-T018** | Broken scanner causes empty population | UNKNOWN_POPULATION, not N/A "no assets" |
| **IC-T019** | Asset retired while backups have not expired | Retained-copy population remains |
| **IC-T020** | Table and bucket counts summed as same unit unexplained | Report validation fails |

### 34.2. Owner, classification, purpose, and retention

| Test ID | Scenario | Expected result |
|---|---|---|
| **IC-T021** | Asset has current verified classification | PASS for criterion CLASS |
| **IC-T022** | Asset lacks classification row | UNKNOWN, stays in denominator |
| **IC-T023** | Asset has expired label | STALE, not PASS |
| **IC-T024** | Asset has two conflicting labels | CONFLICT/REVIEW_REQUIRED |
| **IC-T025** | Scan detector unaware of nested JSON field | Unknown field gap |
| **IC-T026** | Field added to schema after release | Triggers classification/purpose review |
| **IC-T027** | 1% sample has no PII match | Do not auto-conclude field is non-sensitive |
| **IC-T028** | Regex flags fake identifier as PII | False-positive review |
| **IC-T029** | Known secret field missed by scan | Ground-truth false-negative test |
| **IC-T030** | Bucket labeled INTERNAL yet holds restricted asset type | Asset/field mapping conflict |
| **IC-T031** | Owner cloud tag exists, team unconfirmed | Ownership does not default to PASS |
| **IC-T032** | Owner attestation expired | STALE ownership |
| **IC-T033** | Service changes team, registry and catalog diverge | Ownership drift gap |
| **IC-T034** | Asset has technical custodian but no accountable data owner | Ownership criterion fails per policy |
| **IC-T035** | Dataset linked to self-declared unapproved purpose | Purpose not verified |
| **IC-T036** | Same asset used for two purposes, one unapproved | Purpose mapping incomplete |
| **IC-T037** | Existing purpose expired while data remains | Lifecycle review trigger |
| **IC-T038** | Asset has retention policy ref without enforcement evidence | Retention claim not fully verified |
| **IC-T039** | Legal hold exception approved, cannot delete | Separate approved exception, no false PASS deletion |
| **IC-T040** | Asset has owner/class PASS but flow/retention UNKNOWN | Composite does not PASS |

### 34.3. Flow, copy, SaaS, AI, and secondary environments

| Test ID | Scenario | Expected result |
|---|---|---|
| **IC-T041** | Two nodes catalogued, flow edge unregistered | Flow coverage gap |
| **IC-T042** | API response sends field outside declared data contract | Schema/lineage review |
| **IC-T043** | Carrier connector transmits exact assigned shipment DTO | Approved edge verification |
| **IC-T044** | SaaS app appears only in OAuth grants | Shadow vendor asset registration |
| **IC-T045** | Runtime nested field appears without schema | Sensitive-field coverage gap |
| **IC-T046** | Kafka topic registered but DLQ missing | Copy/retention gap |
| **IC-T047** | Redis stores raw contacts from source DB | Cache child copy inventory |
| **IC-T048** | Search index created by new job | Copy graph update |
| **IC-T049** | Backup snapshot in another region | Snapshot asset/location inclusion |
| **IC-T050** | Snapshot deleted at source while replica remains | Copy lifecycle remains pending |
| **IC-T051** | Export CSV downloaded by vendor | Separate receipt and downstream status |
| **IC-T052** | Source DELETE yet SaaS cache unpurged | Deletion propagation gap |
| **IC-T053** | Old snapshot restored before deletion ledger | Lifecycle negative regression |
| **IC-T054** | Immutable archive under valid hold | Managed exception + access controls |
| **IC-T055** | Vendor ACK deletion without copy status evidence | PENDING/UNVERIFIED |
| **IC-T056** | APM traces contain synthetic contact sentinel | Logging data class risk finding |
| **IC-T057** | Metrics labels contain email/subject ID | Privacy schema review |
| **IC-T058** | CI logs/volumes contain old test export | Test-copy inventory and TTL |
| **IC-T059** | Test fixture called synthetic yet sourced from production dump | Provenance classification fails |
| **IC-T060** | Developer notebook CSV unknown to registry | Shadow asset discovery |
| **IC-T061** | AI agent has tool reading full CRM | Tool identity/source flow mapping |
| **IC-T062** | RAG vector store missing from catalog | Derived asset inventory |
| **IC-T063** | LLM output contains subject-linked case summary | Derived classification review |
| **IC-T064** | AI provider internal logging unobservable | External copy UNVERIFIED |
| **IC-T065** | Vendor adds subprocessor in region B | Data-flow/recipient change trigger |

### 34.4. Calculations, snapshots, freshness, and metric integrity

| Test ID | Scenario | Expected result |
|---|---|---|
| **IC-T066** | 120 eligible, 72 PASS, 8 unscannable | Coverage = 60%, not 72/112 |
| **IC-T067** | 120 eligible, all 120 PASS | 100% *named reference population* |
| **IC-T068** | PASS count > eligible due to JOIN | Query/data integrity failure |
| **IC-T069** | Duplicate aliases inflate denominator | Reconciliation required |
| **IC-T070** | One asset has 5 evidence events | Criterion counted once per canonical asset |
| **IC-T071** | 90% owner, 80% class, unknown overlap | Do not infer 72% composite by multiplying |
| **IC-T072** | Snapshot A differs in timestamp from evidence B | Reject or flag temporal mismatch |
| **IC-T073** | Classification last_verified exceeds policy window | STALE, not PASS |
| **IC-T074** | Scanner succeeds yet hasn't scanned new region | Partial instrumentation |
| **IC-T075** | Scanner loses access to account C | Coverage source unavailable, not zero assets |
| **IC-T076** | Dashboard uses cached numerator and live denominator | Snapshot consistency failure |
| **IC-T077** | 20 new shadow assets discovered, 4 PASS | Population increases, rate recalculated |
| **IC-T078** | 5 retired assets with remaining backups | Lifecycle slice preserved |
| **IC-T079** | Definition version changes field→table granularity | Historical comparison annotated |
| **IC-T080** | UNKNOWN weight set to 0 to beautify score | Risk-weight policy rejects |
| **IC-T081** | Critical restricted asset unverified, overall 99% | Critical gap still highlighted |
| **IC-T082** | Source health metadata only has old scan timestamp | Freshness/source warning |
| **IC-T083** | New schema v4 while classifier understands only v3 | Version gap detected |
| **IC-T084** | Sampling biased toward small objects | No unsupported statistical claim |
| **IC-T085** | Estimated classification coverage called exact | Confidence/report validation failure |

### 34.5. Remediation, privacy, incident, and audit

| Test ID | Scenario | Expected result |
|---|---|---|
| **IC-T086** | Gap ticket closed while asset evidence remains UNKNOWN | Coverage does not increase |
| **IC-T087** | Owner manually changes label without approval | Evidence validity fails |
| **IC-T088** | Scanner granted unnecessary DB superuser | IAM least-privilege finding |
| **IC-T089** | Inventory dashboard contains cloud account credentials | Secret scanning/access control fails |
| **IC-T090** | Asset path contains real customer email | Sanitize or restrict metadata |
| **IC-T091** | Inventory exported to unapproved SaaS | Recipient/purpose review fails |
| **IC-T092** | Historical report keeps full PII finding snippet | Data minimization/retention fails |
| **IC-T093** | Alert finding raw secret pasted into ticket | Evidence vault policy required |
| **IC-T094** | Unknown public bucket contains synthetic restricted marker | Incident review and registration |
| **IC-T095** | Bucket discovered without verified access fix | Inventory PASS ≠ security remediation |
| **IC-T096** | Unscannable asset has approved exception | Exception status separate, not PASS |
| **IC-T097** | New data product bypasses required metadata in CI | Provisioning gate regression |
| **IC-T098** | Multi-period source gap without owner | Overdue/escalation metric |
| **IC-T099** | Dashboard claims "all company data covered" from 10 known accounts | Reject unsupported scope claim |
| **IC-T100** | Vendor internal copy lacks telemetry | UNVERIFIED and accountable owner, no zero claim |

### 34.6. Given–When–Then: numerator/denominator

```text
Given:
  A verified reference population of 10 synthetic asset IDs.
  8 assets have current classification evidence.
  1 asset is unscannable, 1 asset has no class evidence.
When:
  Classification coverage is calculated as-of the snapshot.
Then:
  Eligible = 10, PASS = 8, UNSCANNABLE = 1, UNKNOWN = 1.
  Coverage = 80%, not 100% of the scannable subset.
  Source quality and limitations are displayed.
```

### 34.7. Given–When–Then: discovery expands denominator

```text
Given:
  At T0: 100 known eligible assets, 80 current PASS.
  A new independent scanner finds 20 additional in-scope assets.
  5 of the new assets have accepted current evidence.
When:
  The T1 reference population and scope snapshot are reconciled.
Then:
  Eligible = 120, PASS = 85, coverage ≈ 70.8%.
  Newly discovered assets are recorded as a positive discovery result.
  T0 and T1 snapshots show population movement and definition.
  The decrease from 80% is not silently hidden or called regression alone.
```

### 34.8. Given–When–Then: duplicated canonical resource

```text
Given:
  One synthetic bucket B has:
    cloud inventory ref,
    IaC ref,
    data catalog ref,
    scanner alias.
When:
  Discovery observations are ingested.
Then:
  All four aliases resolve to one canonical asset ID.
  Population and pass numerator count B exactly once.
  Alias provenance remains available for troubleshooting.
  If two distinct buckets share a name, they are not merged.
```

### 34.9. Given–When–Then: source outage

```text
Given:
  The cloud organization registry expects 5 accounts.
  Discovery connector can scan only 4 accounts.
  The missing account has unknown number of datasets.
When:
  Inventory coverage report is generated.
Then:
  Account scan coverage = 4/5.
  Dataset count in the fifth account remains UNKNOWN.
  The report does not call discovered datasets
  the complete organizational population.
  Scanner IAM gap triggers remediation.
```

### 34.10. Given–When–Then: copy and deletion

```text
Given:
  Synthetic customer source record exists at T0.
  A warehouse copy and a DR snapshot also contain the record.
  Source deletion is requested/executed at T1.
When:
  Data inventory and deletion coverage are reconciled at T2.
Then:
  Active source state reflects deletion.
  Warehouse and snapshot remain listed as known copy targets.
  Each target has own deletion/retention/restore evidence state.
  The source delete does not auto-mark all copies as deleted.
```

### 34.11. Given–When–Then: sensitive field drift

```text
Given:
  Application schema V2 has 10 reviewed fields.
  Deployment V3 adds one nested sensitive field.
  Downstream data product still declares schema V2.
When:
  Runtime and declared schema inventories are reconciled.
Then:
  Field population expands or a drift finding is created.
  Field classification coverage cannot remain 100% silently.
  Export/AI/BI release paths are reviewed before new data flows.
  No raw subject values are copied into catalog metrics.
```

### 34.12. Given–When–Then: metric gaming

```text
Given:
  100 eligible assets, 60 current classification PASS,
  and 40 FAIL/UNKNOWN/STALE.
When:
  An operator proposes excluding 35 uncovered assets
  because their scanners cannot read them.
Then:
  Exclusion requires explicit policy authority/justification.
  Unscannable assets remain visible in the in-scope denominator
  unless a legitimate scoped definition change is approved.
  A metric version/population change is published.
  Historical comparisons are not reported as apples-to-apples.
```

### 34.13. Given–When–Then: inventory privacy

```text
Given:
  Scanner identifies a test asset containing a synthetic PII marker.
  The finding is reviewed by a security analyst.
When:
  Coverage and classification evidence is emitted.
Then:
  Inventory stores data-class ref, field/schema ref and finding ref.
  Raw marker/secret values are absent from shared dashboard/logs.
  Restricted evidence (if required) has separate access and TTL.
  Classification result does not grant raw data access to all users.
```

### 34.14. Verification scope

A passing SQL test only verifies the calculation; a passing scanner canary only verifies the canary path; a vendor attestation does not provide visibility into every internal copy; an asset with classification PASS does not guarantee access/retention PASS. Conclusions must always **state the source, scope, time, definition, coverage gaps, and what was actually measured**.

## 35. Lab exercise: building an Inventory coverage measurement system

**Problem:** A multi-tenant Spring Boot order/delivery platform uses PostgreSQL, Kafka, Redis, object storage, BI, support SaaS, AI/RAG, cloud backup/DR, and CI/test. The team needs to design inventory coverage that reflects **data classification, minimization, sharing, retention, and secondary copies** without scanning/dumping raw customer records into dashboards.

### 35.1. Tasks

1. Write the scope: accounts, regions, environments, asset families, vendor services, snapshot time.
2. Define the canonical asset measurement unit and resource/dataset/field/flow/copy hierarchy.
3. Create a synthetic `expected_resource_registry` with 30 assets.
4. Create `discovery_observations` from two independent sources, with aliases and overlaps.
5. Create catalog records for 24 assets, leaving 6 assets uncatalogued.
6. Create one asset appearing in three sources but counted only once.
7. Create two buckets in different accounts with the same display name to test false merges.
8. Intentionally omit one cloud region from the scanner to test source-health/denominator.
9. Design `inventory_status` for PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE.
10. Compute registered coverage and classification coverage over the exact eligible population.
11. Test the `eligible=0` case and decide N/A vs UNKNOWN_POPULATION.
12. Create assets with stale owner tags and missing accountability.
13. Create many-to-one and one-to-many purpose mappings, adding one unapproved purpose.
14. Create retention mappings and one expired policy.
15. Create a new nested JSON field without classification and test schema drift.
16. Diagram the dataflows DB→API→Carrier and API→Support SaaS→AI summary.
17. Add cache, DLQ, warehouse, export, and DR snapshot to the copy graph.
18. Design the processor/internal copy evidence state.
19. Create a cloud snapshot in an unapproved region, triggering review.
20. Create a synthetic CI artifact with an old production-derived source marker per simulated provenance, without using real data.
21. Test source deletion at T1, snapshot restore at T2, and keep the copy inventory accurate.
22. Design short-lived test resource parent-workflow tracking vs per-object tracking.
23. Define scanner source-health metrics and pagination tests.
24. Design owner recertification/freshness intervals by risk tier.
25. Write SQL `LEFT JOIN` to retain assets lacking evidence in the denominator.
26. Write SQL `UNION` reconciliation across expected/discovery/catalog aliases.
27. Write a Java calculator with BigDecimal, enum states, and zero-denominator handling.
28. Write unit tests guarding against duplicated aliases, join multiplication, and stale evidence.
29. Compute per-criterion and composite intersection coverage.
30. Design weighted coverage with approved weights while still displaying raw counts.
31. Design a scoped dashboard with population source quality and an uncovered critical list.
32. Generate population movement when adding 10 shadow assets at T1.
33. Record risk case, owner, due date, and remediation verification for each gap.
34. Create a policy YAML with metric version and exclusion approvals.
35. Simulate scanner permission loss; the dashboard must lower confidence rather than reporting "zero assets."
36. Design safe findings so raw PII/secrets/object signed URLs are not logged.
37. Practice a discovery incident: a public object bucket containing a synthetic restricted marker.
38. Plan changes to avoid creating unregistered assets in the next deployment.
39. Select 30 test cases from IC-T001..IC-T100 including positive/negative/unknown.
40. Report conclusions with **scope and unknowns**, without writing "100% of company data has been inventoried" if evidence is lacking.

### 35.2. Synthetic input manifest

```yaml
exercise_ref: INVENTORY_COVERAGE_LAB_V3
status: illustrative_only
population:
  scope_ref: SHIPPING_TEST_SCOPE
  definition_version: 3
  at_utc: 2026-11-30T00:00:00Z
  expected_canonical_assets: 30
  environments: [ISOLATED_TEST]
sources:
  - source_ref: cloud_resource_registry_test
    health: HEALTHY
    assets_reported: 24
  - source_ref: data_catalog_test
    health: HEALTHY
    assets_reported: 24
  - source_ref: scanner_test
    health: PARTIAL
    assets_reported: 20
    missing_region_ref: REGION-TEST-B
controls:
  canonicalize_by: provider_account_region_immutable_resource_ref
  no_production_data: true
  raw_sample_uploads: forbidden
  unknowns_in_denominator: true
  empty_population: NOT_APPLICABLE_WITH_REASON
  copy_graph_required: true
  owner_and_policy_freshness: policy_defined
expected_tests:
  - duplicate_alias_is_one_asset
  - missing_expected_asset_is_gap
  - scanner_outage_is_not_zero_assets
  - stale_classification_is_not_pass
  - new_field_changes_population_or_gaps
  - retired_asset_copy_still_inventory
  - zero_denominator_returns_na
  - no_sensitive_values_in_metrics
```

The `assets_reported` counts belong to **potentially overlapping** sets and do not sum to 68 distinct assets. Inspecting the canonical ID list is required to know the union/intersection; the sample does not provide the full list.

### 35.3. Sample rows from the registry

| Canonical asset ref | Expected | Discovered | Registered | CLASS | Owner | Copy |
|---|---|---|---|---|---|---|
| `DB-TEST-ORDERS` | Yes | Yes | Yes | PASS | PASS | DB backup known |
| `BUCKET-TEST-INVOICES` | Yes | Yes | Yes | STALE | PASS | Object versions unknown |
| `KAFKA-TEST-SHIPMENTS` | Yes | Yes | Yes | PASS | UNKNOWN | DLQ known |
| `VECTOR-TEST-SUPPORT` | No | Yes | No | UNKNOWN | UNKNOWN | Vendor processor under review |
| `SNAPSHOT-TEST-DR` | Yes | No | Yes | UNSCANNABLE | PASS | Pending region access |
| `SAAS-TEST-SUPPORT` | Yes | Yes | Yes | UNKNOWN | PASS | Internal vendor copies UNVERIFIED |

These are only **6 illustrative rows**, insufficient to calculate coverage across all 30 assets without the rest.

### 35.4. Final lab report

```text
Scope and population:
  SHIPPING_TEST_SCOPE, V3, as-of T.
  30 expected canonical assets with independent source registry.
  Scanner health: partial because Region B not reached.

Findings:
  Known registered/verified categories reported separately.
  One new observed-but-not-expected vector store.
  One stale object-classification evidence.
  One unscannable backup snapshot.
  Vendor internal copies remain UNVERIFIED.

Controls:
  Duplicate aliases deduplicated.
  Unknown and stale assets remain in denominator.
  Source and copy lifecycle not inferred from catalog rows.
  Raw synthetic markers do not appear in report metadata.

Limitations:
  This is a synthetic exercise, not a production audit.
  Unknown assets outside all source registries may exist.
  Classification coverage does not prove authorization compliance.
  Source deletion does not prove downstream copy deletion.
```

### 35.5. Self-check questions

**Question 1:** "The catalog has 100 assets, all 100 have owners; can we say ownership coverage is 100%?"

**Answer:** Only within the population of **100 registered assets**, provided owners are verified and still valid. To speak about all in-scope organizational assets requires an independent reference population/source assurance; shadow assets may still exist.

**Question 2:** "The scanner cannot access 8/100 assets. Should we drop those 8 from the denominator?"

**Answer:** Not if they are in scope. Report verified/eligible and `UNSCANNABLE` separately; a conditional scan-success rate can be presented but does not replace primary coverage.

**Question 3:** "A 30-field table is cataloged, so is field classification coverage 100%?"

**Answer:** No. You need to know nested/dynamic schema fields, label evidence, freshness, and source confidence. A parent table in the inventory does not verify individual fields.

**Question 4:** "Why did coverage drop after adding a new cloud scanner?"

**Answer:** The scanner may have found previously unknown in-scope resources, expanding the denominator. That can be a visibility improvement rather than a regression; report added assets and remediated counts.

**Question 5:** "Does having a backup record in the catalog mean data was deleted upon source DELETE?"

**Answer:** No. The inventory records existence and lineage; deletion status requires per-copy/target evidence and restore reconciliation.

**Question 6:** "Can raw customer samples be used to test the scanner?"

**Answer:** Prefer synthetic test fixtures with labels/edge cases scanned in an isolated environment. If inspecting real data is strictly necessary, there must be reviewed purpose/access/minimization/retention; never copy raw data into dashboards.

### 35.6. Rubric

| Criterion | Passing bar |
|---|---|
| Scope | Clear canonical population and reference sources |
| Formula | Accurate numerator/denominator/units/zero handling |
| Dedup | Same asset across multiple aliases counted once |
| State | PASS, FAIL, UNKNOWN, UNSCANNABLE, STALE separated |
| Freshness | Current evidence per criterion-specific policy |
| Data layers | Assets, fields, flows, copies, recipients |
| Governance | Owner, purpose, retention, change review |
| Source quality | Scanner health and unknown population stated |
| Risk | Critical uncovered assets not hidden by aggregates |
| Privacy | No raw PII/secrets in dashboards/evidence |
| Testing | Synthetic positive/negative tests and state consistency |
| Reporting | Accurate definition version, scope, date, limitations |

## 36. Common pitfalls when measuring Inventory coverage

| Pitfall | Why the conclusion is wrong | Improvement |
|---|---|---|
| "100% of catalog rows labeled = 100% of organizational data." | Denominator is only the catalog | Use independent reference/discovery reconciliation |
| "If an asset is unknown, it doesn't need to be counted." | Unknown universe is hidden | Publish scope/source confidence and shadow findings |
| "Scanner couldn't reach the asset so drop it from denominator." | Denominator is shrunk | Keep in-scope unscannable in denominator |
| "Source scan succeeded means all assets were listed." | Pagination/permissions may be missing | Source health + completeness tests |
| "One cloud account scanned means all regions scanned." | Scope drift | Account×region coverage |
| "IaC contains the resource so it must be active." | Declared ≠ observed | Reconcile live resource state |
| "Resource missing from current scan means deleted." | Scanner outage/permission | Orphan vs stale vs deleted evidence |
| "One bucket is one data product." | Bucket can contain multiple families | Prefix/producer/product contracts |
| "One database instance = every table/field classified." | Hierarchical scope differs | Dataset/field metrics |
| "Column schema unchanged means no new fields." | JSONB/free-text have nested keys | Runtime schema drift + contracts |
| "Field not flagged by PII scanner must be PUBLIC." | False negatives/sampling | Unknown + owner review |
| "Regex match is ground truth." | False positives/semantics | Controlled validation/precision |
| "Empty field in sample never contains PII." | Sampling bias | Schema/purpose-based classification |
| "Table class automatically holds for API output." | Projection may differ | Source-to-output lineage |
| "Asset has owner tag = owner confirmed." | Copied template/stale team | Attestation freshness |
| "Technical operator is the accountable owner." | Custodian ≠ purpose owner | Separate roles |
| "Bundling multiple purposes into string 'operations' suffices." | Unclear recipients/authority | Many-to-many purpose register |
| "Having retention policy text means retention enforced." | Configurations/copies differ | Policy + implementation evidence |
| "Source-deleted asset leaves the inventory." | Backups/exports remain | Retired/copy population |
| "Knowing source DB means knowing all copies." | Cache/BI/AI/log/snapshot remain | Copy graph |
| "Backup job success means snapshots are governed." | Region/key/expiry/grants unknown | Per-snapshot or scoped backup inventory |
| "SaaS app outside cloud account is not company data." | External processor receives data | Procurement/SSO/OAuth/transfer reconciliation |
| "Vendor has DPA so all internal copies are verified." | Contract ≠ observation | Assurance with UNVERIFIED gaps |
| "Embeddings are anonymous so skip inventory." | Linkability/memorization possible | AI/vector asset classification |
| "Test environments are synthetic by default." | May contain production-derived data | Test provenance checks |
| "Logs are just operational metadata." | May contain PII/tokens | Log schema and copy inventory |
| "Metrics labels with subject IDs are harmless." | Identity disclosure/cardinality | Label allowlist and RBAC |
| "Ticket attachments are not a data store." | Copy has its own lifecycle | Support artifact inventory |
| "A dashboard viewer needs to see all resource paths." | Attack-surface information leakage | Role-scoped views |
| "More scanner permissions make measuring easier with no risk." | Overprivileged service | Least privilege/scoped secrets |
| "Putting raw PII findings in the catalog helps verification." | Creates secondary PII copy | Opaque evidence refs/vault |
| "Join evidence rows and COUNT(*) gives asset count." | Join multiplication | Canonical IDs/EXISTS/distinct |
| "Same alias name = same asset." | False merge across accounts | Canonical immutable keys |
| "One asset in 3 sources = 3 assets." | Duplicates | Reconciliation and aliases |
| "Group counts can be summed despite overlap." | Double counting | Disjoint partitions/unit metadata |
| "90% owner × 80% class = 72% composite." | Intersection unknown | Asset-level all-criteria PASS |
| "Average of 90% tables + 40% SaaS = 65% system-wide." | Different denominators/units | Separate slices/clear macro average |
| "99% coverage guarantees safety." | One restricted gap can be critical | Critical uncovered count |
| "Weight 0 for unknown assets reduces noise." | Hides risk | Conservative unknown treatment |
| "A policy exception can be counted PASS." | Accepted risk ≠ verified control | Separate exception state |
| "Zero denominator means 100% coverage." | Undefined | N/A with reason and source health |
| "No assets in source due to broken scanner means empty scope." | Visibility failure | UNKNOWN_POPULATION |
| "Retagging an asset makes evidence automatically current." | Label timestamp ≠ verification | Validation and freshness |
| "UI refresh timestamp means check ran." | Display time differs from observed_at | Source/evidence timestamps |
| "A month with more accounts than last month is an apples-to-apples comparison." | Universe/version drift | Population movement decomposition |
| "Decreasing coverage always means the team performed worse." | Better discovery can expand denominator | Explain new findings/remediation |
| "Raising coverage by deleting orphan rows means fixed." | May erase evidence | Review tombstones/copies |
| "Ticket CLOSED means data class PASS." | Workflow ≠ control evidence | Reverification gate |
| "Scanner run 200 OK means pagination was complete." | Partial result can still return HTTP 200 | Page/token/completeness checks |
| "Source heartbeat OK means scanner supports all fields." | Capability gaps | Field type coverage/source quality |
| "1% sampling lets you claim no PII in 100% of objects." | Frame and selection bias | Qualified estimates/unknown |
| "Tool's 95% confidence is absolute truth." | Needs model/assumptions | Evidence methodology |
| "No shadow data found means no shadow data exists." | Insufficient detection coverage | Independent sources and caveats |
| "Unobservable processor cache has count=0." | Absence ≠ zero | UNVERIFIED + assurances |
| "Source deletion deletes backups too." | Restore/copy lifecycle differs | Ledger propagation and copy statuses |
| "Inventory metrics replace privacy legal review." | Different objectives | Cross-functional governance |
| "Adding 100 low-risk test assets boosts security posture." | Denominator gaming | Risk-tiered reporting/approved units |
| "Only one % number is needed on the dashboard." | Not actionable | Status slices/source health/gaps |
| "Dashboard listing 1,000 asset names may expose all grants." | Inventory also needs least privilege | Role-based details/audit |
| "Scan only production; CI/SaaS are irrelevant." | May hold real copies | Purposeful expanded scope |
| "New data product auto-inherits all parent policies." | Different fields/purpose/recipients | Versioned data-product review |
| "Observed flow means valid flow." | Flow observation ≠ approval | Purpose/destination checks |
| "Source inventoried means all outbound flows covered." | Edges/copies unknown | Independent flow coverage |
| "Reporting 100% metrics allows closing security incident." | Coverage ≠ access remediation | Incident evidence/verification |
| "No need to store definition version." | Metrics become incomparable | Versioned contracts and snapshots |
| "Many decimals in metrics imply exactness." | Unknown universe still exists | Confidence and rounded honest reporting |
| "One false-positive scanner finding proves all scanners untrustworthy." | Error depends on class/context | Ground-truth review and tuning |
| "One passing synthetic test means production is 100% covered." | Runtime sources/permissions differ | Scoped test evidence |
| "Unknown external copies after offboarding are assumed removed." | No evidence | Per-target pending/unknown |
| "Any classified data is already minimized." | Field count/purpose/rights differ | Separate minimization metrics |

## 37. Implementation roadmap for measuring Inventory coverage

### 37.1. Phase 0 — Define scope and objectives

- Select **business questions**: unknown assets, owner gaps, sensitive-field risks, copies, retention.
- Lock independent population sources and scope/environment/region.
- Choose **canonical asset unit** and parent-child hierarchy.
- Define metrics/quality gates/versioned definitions.
- Specify class/owner/purpose/data-flow/copy requirements.
- Design audience/access and catalog privacy.
- Avoid requiring scanners to pull raw customer contents unnecessarily.

### 37.2. Phase 1 — Reference registry and discovery

- Connect organization cloud account and region registries.
- Read DB/warehouse/broker/object metadata.
- Reconcile IaC/services/data products.
- Add SSO/OAuth/procurement/SaaS sources.
- Add backup/DR/CI/test/AI model/tool registers.
- Canonicalize aliases and preserve provenance.
- Instrument scan health/pagination/sampling.
- Record population gaps and unscannable sources.

### 37.3. Phase 2 — Classification and ownership gates

- Every new data product has an owner/purpose.
- Field-level metadata and data classes.
- Unknown sensitive fields fail/review before release.
- Owner attestation and recertification.
- Schema-change event review.
- Active vs retired asset states.
- Mandatory retention mapping by classification.
- Accepted evidence sources/version/freshness.

### 37.4. Phase 3 — Flows, copies, and processors

- API/event/ETL and data-sharing edges.
- Cache/index/DLQ/export chains.
- Backup/snapshot/DR vaults and KMS locations.
- SaaS processors/subprocessors and audits.
- AI prompt/embedding/output/evaluation artifacts.
- Test/staging/CI copies/provenance.
- Retention/deletion/hold propagation.
- Copy targets with separate verification state.

### 37.5. Phase 4 — Metrics platform and dashboard

- Versioned metric contract.
- Named reference snapshot and timing.
- Deduplicated canonical asset refs.
- PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE statuses.
- NULL/N/A on empty denominator.
- Risk-tiered/count and weighted reports.
- Population movement waterfall.
- Drill-down by asset owner/data class/region/type.
- Source health/recency indicators.
- Remediation backlog and overdue alerts.

### 37.6. Phase 5 — Change/CI integration and operations

- Provisioning/registry gates.
- Schema and data-product change gates.
- New SaaS/AI/processor onboarding triggers.
- Event-driven recertification.
- Synthetic scanner canaries and negative tests.
- Incident runbook for unregistered sensitive assets.
- Source credentials rotation and least-privilege tests.
- Periodic independent reference reconciliation.
- Report QA/review before executive publication.
- Retire outdated metrics/aliases without deleting needed evidence.

### 37.7. Rollout instead of "big-bang 100%"

Start with a bounded scope, such as 3 production DBs/2 known SaaS services/1 backup vault, to measure precision/source health, then expand. **Do not present pilot coverage as enterprise-wide**. Each scope expansion may lower the rate while increasing visibility into risk.

## 38. Definition of Done, SLI, and acceptance criteria

### 38.1. A computable metric does not mean a mature program

A pipeline returning `85%` by formula yet missing SaaS accounts has not met inventory expectations. A DoD requires both **calculation correctness and source assurance**.

### 38.2. Layered acceptance criteria

| Layer | Passing condition in scope | Evidence |
|---|---|---|
| Definition | Versioned unit, scope, denominator, state semantics | Approved metric contract |
| Discovery | Expected accounts/regions/systems covered by healthy sources | Source inventory/health |
| Identity | Canonicalization and alias conflict resolution | Reconciliation tests |
| Evidence | Criteria verified, fresh, conflicts handled | Criterion evidence snapshots |
| Security | Least-privilege catalog/scanners and safe metadata | IAM/log/data inspection |
| Completeness | Unknown/unscannable and high-risk gaps visible | Coverage breakdown |
| Lifecycle | Retired sources/copies/retention treated appropriately | Copy graph and DR checks |
| Reliability | Pagination, retries, lag, missing API failures detected | Synthetic source tests |
| Governance | Owner, remediation, exception, recertification | Backlog and approvals |
| Reporting | Time/definition/population movement, no overclaims | Reviewed dashboard/export |

### 38.3. SLI definitions

Some SLIs can be:
- `healthy_discovery_sources / expected_discovery_sources`.
- `eligible_known_assets_with_current_criterion_evidence / eligible_known_assets`.
- `new_assets_registered_within_policy_window / new_assets_detected`.
- `unclassified_high_risk_assets_count`.
- `unscannable_assets_count`.
- `overdue_gap_cases / open_gap_cases`.
- `flows_with_verified_recipient/purpose / known_in_scope_flows`.
- `known_copies_with_lifecycle_policy / known_in_scope_copies`.
- `new_source_schema_changes_reviewed_before_release / eligible_changes`.

All require sample/reference quality; do not treat **zero expected sources** as zero missing coverage without review.

### 38.4. SLOs must match practical feasibility

Do not impose a 100% daily target for all vendor internal backups when providers lack visibility. Instead prioritize:
- Zero unknown owners on new critical production stores (gate).
- Short verification lag for critical schemas.
- No unapproved external shares for restricted data (control).
- Defined cadence for low-risk catalogs.
- Mandatory visibility into sources missing scan permissions.

Specific targets and acceptable residual risks are decided by the organization.

### 38.5. Remaining UNKNOWN items stay recorded

An item blocked by a vendor API can complete engineering effort while its inventory status remains `UNVERIFIED`; reports include owner/compensating evidence/next review rather than flipping to PASS to meet an SLA.

### 38.6. Do not conclude compliance from a green dashboard

Inventory coverage answers **how much we know and have inventoried**. Decisions on collection minimization compliance, lawful purpose, encryption, access, deletion, and breach notification require separate sources and reviews. Metrics can be linked, not merged into an unsupported claim.

## 39. Implementation and review checklist for Inventory coverage

### 39.1. Scope and denominator

- [ ] Scope states service, environment, accounts, regions, and asset types.
- [ ] `menuLevel2` metric is defined with explicit units.
- [ ] Independent expected/reference sources exist, not just the catalog.
- [ ] Expected/discovered/catalogued reconciliation exists, avoiding circular reasoning.
- [ ] Reference population is treated as **observed/reconciled**, not automatically the entire universe.
- [ ] Every canonical asset has an ID and aliases/provenance.
- [ ] Same asset is not double-counted across IaC/CMDB/scanner.
- [ ] Same display names across accounts/regions are not falsely merged.
- [ ] Parent resource coverage does not auto-inherit down to fields.
- [ ] Table/bucket/topic/API/copy units are separated per definition.
- [ ] New cloud accounts/regions are detected and brought into scope review.
- [ ] Asset exclusions have owner/reason/approval/expiry.
- [ ] Unscannable/unknown assets are not hidden from the denominator.
- [ ] Empty reference population displays N/A with reason.
- [ ] Source outages are not treated as an actual population of 0.
- [ ] Retired assets with remaining copies have a separate population.

### 39.2. Classification and accountability

- [ ] Inventory includes owners, technical custodians, and purpose mappings.
- [ ] Owner tags do not automatically count as attested ownership.
- [ ] Owner recertification has timestamps/policy.
- [ ] Field-level/nested schema classification is appropriately reviewed.
- [ ] New JSON/free-text fields are not automatically treated as PUBLIC.
- [ ] Scanner false positives/false negatives have controlled review.
- [ ] Sampling methodology/limitations are documented.
- [ ] Unknown sensitivity is not rated low risk by default.
- [ ] Classification/owner/purpose evidence has source refs.
- [ ] Criterion freshness is checked according to risk.
- [ ] Label/purpose conflicts do not auto-PASS.
- [ ] Retention/hold/deletion mappings have separate evidence.
- [ ] Composite coverage is the intersection of mandatory criteria.
- [ ] Risk-weighted score is accompanied by raw counts and uncovered critical list.

### 39.3. Flows, copies, and data minimization

- [ ] Source→processor/recipient→destination mappings exist.
- [ ] Data-flow edges are inventoried separately from asset nodes.
- [ ] Access actor/role/tenant/purpose are recorded per required scope.
- [ ] Cache/search index/materialized view/warehouse copies are known.
- [ ] Kafka topics, CDC, DLQ, and backfill copies are covered.
- [ ] Object exports, signed URLs, and download metadata have lifecycle rules.
- [ ] Snapshots, backups, DR restore/KMS grants are accounted for.
- [ ] Source deletion does not auto-mark all copies deleted.
- [ ] Vendor/SaaS logs, support attachments, and subprocessors are reviewed.
- [ ] Unobservable external internal copies carry status UNVERIFIED.
- [ ] CI/test/dev copies and provenance are inventoried.
- [ ] Test databases are not assumed synthetic by default.
- [ ] AI prompts/chunks/embeddings/model outputs/tool flows are evaluated.
- [ ] Data class/copy/region status is evaluated at the recipient boundary.
- [ ] Inventory does not create additional raw PII copies via content sampling.

### 39.4. Metrics engineering and source quality

- [ ] Metric definition/ref and version exist.
- [ ] Numerator/denominator/time/source/units/cadence are explained.
- [ ] % of registered assets is not taken as % of the entire organization.
- [ ] Coverage always includes population snapshot ref.
- [ ] PASS/FAIL/UNKNOWN/UNSCANNABLE/STALE are reported separately.
- [ ] Zero denominator returns N/A, not 100% by default.
- [ ] SQL joins do not multiply assets due to multiple evidence rows.
- [ ] Asset-level intersection is computed before composite metrics.
- [ ] Source scan pagination/permissions/timeouts are tested.
- [ ] Scanner sources track health/last_seen/last_verified/lag.
- [ ] Missing sources are not treated as "no assets found."
- [ ] Synthetic canaries test source coverage.
- [ ] Coverage freshness is per criterion, not UI refresh time.
- [ ] Snapshot reports have a consistent as-of time.
- [ ] Historical snapshots/definition versions enable comparability.
- [ ] Population added/removed/reclassified deltas are decomposed.
- [ ] Metric trend drops due to better discovery are explained.
- [ ] Averages across different units are not used without methodology.
- [ ] Risk weighting is approved and does not hide critical gaps.
- [ ] Source confidence/sampling limitations are disclosed.

### 39.5. Security and operational governance

- [ ] Scanner identity has minimal required metadata permissions.
- [ ] Inventory/catalog dashboard has role-based read/export permissions.
- [ ] Asset paths and cloud topology are not unnecessarily public.
- [ ] No raw subject IDs/emails/secrets in metrics/logs.
- [ ] Evidence contains only safe refs and restricted vaults when needed.
- [ ] Historical inventories/snapshots have retention/audit-of-audit.
- [ ] SaaS processors receiving inventory metadata undergo purpose/region/recipient review.
- [ ] Unknown sensitive assets trigger risk triage.
- [ ] Gap cases have owner/due date/action/evidence status.
- [ ] Closed tickets do not automatically make coverage PASS.
- [ ] Policy exceptions do not automatically become verified evidence.
- [ ] Change gates exist for new resources/schemas/SaaS/AI/backups.
- [ ] Incident response exists for shadow PII data and unauthorized sharing.
- [ ] Incident containment/deletion are verified separately from inventory registration.
- [ ] Synthetic positive/negative scenarios from IC-T001..IC-T100 have been tested.
- [ ] Academic content QA and publication are governed in a separate step.
- [ ] Reports do not claim "all enterprise data" without sufficient evidence.

## 40. Summary: a good percentage starts with an honest denominator

Ask six questions before publishing **Inventory coverage**:

1. **What is the universe?** Which accounts, regions, SaaS, data products, fields, flows, copies, and environments are in scope? Which sources prove the population, and which remain invisible?
2. **What is counted?** Canonical asset, dataset, field, flow, copy, or subject? Are aliases properly deduplicated?
3. **What counts as PASS?** Merely discovered/registered, or also having owner, classification, purpose, retention, copy/access evidence, and freshness sufficient under policy?
4. **How current and reliable?** How are timestamps, scanner reachability, sampling, evidence confidence, missing sources, and unknown states represented?
5. **What changed?** Did coverage rise/fall due to genuine gap remediation, denominator changes, new shadow discoveries, stale evidence, policy version changes, or asset retirements?
6. **What must happen next?** Which high-risk assets/copies remain ungoverned, who owns remediation, and what are final verification, retention/deletion, and incident obligations?

**Remember:** **Inventory coverage is not the number of rows entered in a data catalog divided by that same number of rows.** A meaningful metric must begin with an **independent, reconciled reference population**, explicitly state **numerator/denominator/units/time/version**, keep **UNKNOWN, UNSCANNABLE, STALE** in transparent states, verify **owner–classification–purpose–retention–data flows–copies**, and control **scanner health, data minimization, and the privacy of the inventory itself**. A drop in rate when finding more shadow assets can be progress; a high rate achieved by ignoring SaaS, AI, logs, backups, or test copies may just be an illusion. **Conclude coverage only within the verified scope**, and never use a 100% score to claim all data is known, all permissions are right, or all copies are deleted.
