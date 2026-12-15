# Classification coverage (Supplement 2): Measuring data classification coverage with proper scope and quality

A commerce platform has 900 labeled tables or data assets in its catalog. The dashboard publishes **classification coverage = 99%**. Yet a newly created DLQ topic holds unregistered customer data, a free-text column in a legacy table contains uninspected sensitive information, object storage retains thousands of unowned exports, and AI/RAG jobs copy customer notes into a vector store. The dashboard denominator takes only assets already in the catalog — undiscovered assets are not counted. Furthermore, many labels are default **INTERNAL** values auto-assigned without evidence and past their review deadline.

The **99%** figure can still be mathematically true under the old formula while **failing to prove the infrastructure is properly classified**. If that number is used to decide masking, retention, access restriction, deletion, or recipient approval, an under-specified metric definition creates a false sense of security.

**Classification coverage** measures the portion of data or assets within **the scope requiring classification** that has a **valid classification decision, at the right granularity, still current, and with accepted provenance**. You must separately measure **inventory/discovery coverage, label presence, verified classification coverage, classification accuracy, freshness, policy propagation, enforcement coverage**, and **UNKNOWN** areas. A present label does not prove the label is accurate or that controls are running.

This lesson is **Supplement 2** for **Classification coverage** in the **Metrics** chapter of the **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION** module. The module's objective is to design data classification and minimization from inventory/labeling, processing purposes, and sharing scope to masking, collection restriction, retention, deletion, and protection of logs, backups, and test data. Accordingly, the lesson focuses on **measurement system design, honest denominators, data sources, KPI mathematics, risks, automation, testing, and evidence interpretation**, rather than merely displaying a percentage of labeled items.

## Learning objectives

After this lesson, learners can:

- Design the **measurement unit (asset, field, record group, data flow, copy)** and boundaries (**scope, snapshot time, policy version, environment, owner**) of a metric.
- Distinguish **discovered, inventory-eligible, labeled, reviewed/verified, fresh, correct, inherited, unresolved, unknown, and out-of-scope**.
- Build formulas for **basic coverage, verified coverage, stale-adjusted coverage, weighted risk coverage, sink/flow coverage, accuracy, and discovery gap** with transparent denominators.
- Detect traps such as **denominator shifting, sample bias, incorrect ratio averaging, default labels, unverified inheritance, and "green" coverage when data sources are blind**.
- Build pipelines from databases/catalogs, schema scanners, cloud asset discovery, queue/bucket/BI/CI inventories, and owner approvals to **metadata-only metrics**.
- Use **PostgreSQL SQL, PromQL, Java/Spring Boot Micrometer, YAML contracts, JSON evidence, Mermaid, and pseudocode** to measure and test.
- Connect labels to **masking, RBAC/ABAC, DLP, logs, sharing, retention, deletion, and backup/restore** without confusing coverage with enforcement effectiveness.
- Define **alerts for missing labels, stale labels, drift, failing discovery sources, and unclassified critical paths**, paired with owner-assigned runbooks.
- Execute **100 test scenarios**, a multi-tenant case study, exercises, and a checklist; reporting **PARTIAL/UNKNOWN** areas rather than making an absolute safety claim.

> **Core principle:** Coverage measures state **under a specific scope and method**, not a security certificate or legal compliance proof. Weights, thresholds, deadlines, labels, and policy names in examples are **simulated**; they must be confirmed by data owners/privacy/security for actual environments. Do not copy raw PII, keys, free text, or production data into metrics tooling just to calculate coverage.

## 1. Why is Supplement 2 on coverage needed?

A dashboard tracking "labeled or not" commonly suffers from three flaws:

1. **Incomplete denominator:** Counts only discovered catalog assets; a new S3 bucket or out-of-catalog DLQ is excluded.
2. **Overly broad numerator:** Any label, including UNKNOWN/UNCLASSIFIED or auto-generated defaults, is counted as "classified."
3. **No quality check:** Labels were assigned before schema changes, lack owner review, or sit lower than the actual content sensitivity.

Supplement 2 expands into **confidence, lifecycle, provenance, and relationship to data flows/controls** — prerequisites for a KPI that drives real action.

### 1.1. What this lesson does not assume

It does not assume learners have completed a "Supplement 1" lesson; foundational concepts are presented sufficiently for standalone use. It does not prescribe a single legal taxonomy or retention framework applicable to every enterprise.

### 1.2. A number needs an explanatory statement

Instead of:

> Classification coverage = 99%

Report:

> In the reconciled inventory snapshot at time T, 920/1,000 in-scope assets have a recognized label; 780 are verified within the review window, 140 labels lack evidence or are overdue; 60 are unlabeled and 20 are UNKNOWN/DISPUTED. Discovery has 6/7 connectors healthy; one object archive area is unverified. **Verified classification coverage over known assets = 78%; overall environment coverage remains PARTIAL**.

Figures in this example are hypothetical, not real statistics.

## 2. Terminology: classification differs from controls

| Term | Definition | Counted as verified? |
|---|---|---|
| DISCOVERED | Asset detected by a discovery source | Not yet |
| INVENTORIED | Asset has canonical ref, source, owner, or governance state | Not necessarily |
| IN_SCOPE | Asset falls within the policy requiring measurement | Denominator condition |
| LABEL_PRESENT | Has a non-empty classification value | Not necessarily |
| UNCLASSIFIED | Lacks an accepted label | No |
| UNKNOWN | Class undetermined or source lacks sufficient evidence | No |
| AUTO_CANDIDATE | Machine-suggested label not yet passing acceptance rules | Usually not yet |
| INHERITED | Label inherited from parent/source | Only if lineage policy permits and remains accurate |
| REVIEWED | Owner/reviewer checked per workflow | Possibly, if still valid |
| VERIFIED | Accepted label at proper granularity, provenance, and freshness | Yes |
| STALE | Label or evidence expired / schema changed without recheck | Excluded from verified-current |
| DISPUTED | Conflict across sources/owner/scanner | No, requires review |
| OUT_OF_SCOPE | Excluded with justification and approver | Outside denominator; still must be inventoried |
| CONTROL_ENFORCED | Downstream policy properly applied at runtime | Separate metric |

### 2.1. Labeled ≠ accurate label

A column containing contact emails labeled PUBLIC is **labeled**, and may even be mistakenly **reviewed**, yet is **incorrect**. Therefore, also measure **accuracy/quality sampling** and address high-severity misclassifications.

### 2.2. Classified ≠ access restricted

A CONFIDENTIAL dataset can still have a public S3 ACL, and a SECRET field can leak into logs or CI artifacts. Classification coverage only measures **knowledge and decision metadata**. Policy enforcement, access risk, and observed exposures require separate metrics.

### 2.3. State precedence order

If a label was previously VERIFIED but the schema added a sensitive field, the status must become NEEDS_REVIEW/STALE; do not keep it verified-current just because the old label remains stored. A newly created default INTERNAL label receives no "credit" if policy requires field-level review.

## 3. Designing measurement units: do not lump everything into one asset

A system can contain:
- Business data products.
- Databases/schemas/tables/columns.
- Kafka topics and individual message fields.
- Object buckets/prefixes/objects/datasets.
- File exports and attachments.
- Log sources, event attributes, trace baggage.
- Search indexes, documents, RAG chunks, embedding collections.
- Cache namespaces/key patterns.
- CI fixtures, test dumps, and report artifacts.
- Replicas, backups, vendor data copies.

### 3.1. Asset-level counting

Suitable for evaluating **inventory governance**: each table/dataset/topic/bucket has an approved label. However, a 200-column table and a 2-column table both carry weight 1.

### 3.2. Field-level counting

Suitable for **masking, property authorization, and schema contracts**: a new highly sensitive column must be reviewed even if the table is already labeled. However, fields in dynamic JSON, unstructured notes, or files may lack a fixed schema.

### 3.3. Flow-level and copy-level counting

Suitable for **data-sharing, DLP, retention, and deletion**: a classified source does not make Kafka retry/DLQ, BI exports, or vendor copies automatically accurate. Requires **copy lineage**, recipients, class inheritance, and policy propagation.

### 3.4. Avoid mixing units in one denominator

Adding 1,000 columns, 20 buckets, and 50 topics into "1,070 assets" makes numbers rise or fall merely from changing how things are counted. Separate:
- Asset classification coverage.
- Field classification coverage.
- Critical data-flow coverage.
- Copy classification coverage.
- Owner/purpose/retention metadata completeness.

Summary tables must explicitly state unit and denominator.

## 4. Inventory/discovery coverage as an input metric

Without a **known inventory**, there is no trustworthy denominator. A catalog can miss shadow S3 buckets, unregistered apps, new Kafka topics, cloud log sinks, or third-party subprocessors.

~~~mermaid
flowchart LR
    A["DB schema crawlers"] --> G["Canonical inventory"]
    B["Cloud resources / IAM"] --> G
    C["Kafka topics + consumers"] --> G
    D["Files / BI / search"] --> G
    E["CI / test / log assets"] --> G
    F["Vendor and data-flow register"] --> G
    G --> H["Dedup + scope + owner validation"]
    H --> I["Classification decisions and provenance"]
    I --> J["Coverage and quality calculator"]
    K["Connector health/lag"] --> J
    L["Approved policies/taxonomy"] --> J
    J --> M["Metrics/alerts/safe evidence"]
~~~

### 4.1. Discovery sensor health

An SQL crawler connector that hasn't run for 7 days can make coverage look "stable" because no new columns are detected. Measure **lastSuccessfulScan, scanScope, errors, expected sources, missing sources, and schema drift**, not just asset counts.

### 4.2. Known scope vs actual scope

You cannot prove 100% organization-wide coverage if you cannot discover everywhere. Instead state:
- **Known-inventory coverage:** proportion across assets in the known inventory snapshot.
- **Discovery health:** proportion of expected sources/connectors currently observing and their freshness.
- **Unassessed scope:** sources/regions/vendors lacking evidence.

Do not multiply two ratios and call it global truth if the denominators are incompatible.

### 4.3. Canonical asset identity

A table observed by both a JDBC crawler and an ETL registry must not be counted twice. You need a stable canonical ref by **environment, account/project, region, system, namespace, object type, resource identity/version**. Yet identity keys must still avoid raw customer identifiers.

### 4.4. Do not let the current catalog hide history

If an asset is dropped/renamed or a team removes an unclassified asset from the catalog, the denominator shrinks and the KPI rises artificially. Record **inventory snapshot deltas, additions, removals, rename/move mappings, and approved out-of-scope reasons**.

## 5. Locking the denominator by metric contract

Define at time T:

- **E(T)**: set of discovered canonical assets within policy scope and still applicable at T.
- **C(T)**: set of assets in E(T) having a system-recognized label.
- **V(T)**: set of assets in E(T) having a **verified and still-valid** classification.

With a non-empty denominator:

~~~text
Label presence coverage(T) = 100 * |C(T)| / |E(T)|

Verified classification coverage(T) = 100 * |V(T)| / |E(T)|

Unverified / unknown count(T) = |E(T) \ V(T)|

Missing label count(T) = count(assets in E without label)

Stale or disputed count(T) =
    count(assets in E with invalid / outdated / disputed decision)
~~~

Set subtraction here is mathematical. If denominator = 0, the result is **N/A/NO_IN_SCOPE_ASSETS**, never defaulting to 100% or 0%; verify whether the inventory is genuinely empty.

### 5.1. Label UNKNOWN does not count as classified

A string value **UNKNOWN** or **UNCLASSIFIED** in the database is a pending-classification state, not a protective classification. Counting all non-null labels artificially inflates coverage.

### 5.2. In-scope exclusions must be transparent

A public brochure asset may sit outside sensitive-data classification metrics when policy dictates, but must have an **approved scope rule, owner, reason, and expiration/review**; do not let developers exclude PII-heavy assets simply because they are hard to classify.

### 5.3. Do not change scope between cycles without annotation

T1: 80/100 verified = 80%. T2: 90/200 = 45%. This may reflect increased discovery of cloud assets rather than degraded classification performance. To compare trends:
- Compare along the same frozen cohort.
- Report newly added cohorts and their classification freshness.
- Report coverage by system type/risk.
- Attach inventory/metric spec version.

### 5.4. Deduplicate before counting

An S3 object with 3 discovery event records must not count as 3 assets. If a canonical asset has multiple conflicting decisions, retain status **DISPUTED** instead of picking a convenient label.

### 5.5. Current view vs historical snapshot

The current dashboard shows state at T; audits need to know **which policies and labels existed at the time a request/export occurred**. Do not use the latest label to rewrite the history of prior decisions.

## 6. Numerator: the definition of verified must not be loose

An asset counts in **V(T)** when it simultaneously meets approved conditions:

1. Asset is in scope and has a canonical identity.
2. Classification label belongs to a recognized taxonomy version.
3. Decision has provenance: rule/scanner version, reviewer, source lineage, or reviewed inheritance path.
4. Sufficient granularity per policy: asset-level, field-level, or copy-level.
5. Evidence is current: schema/version/last-reviewed/freshness per data class.
6. No unresolved conflict or suspicious reclassification.
7. Data owner/authority is identified per governance.
8. New fields, unstructured content, or derived data are handled per rules.

### 6.1. Correctness is more than a review timestamp

A reviewer might mistakenly approve a PUBLIC label; having **reviewedAt** alone does not guarantee accuracy. You can compute verified coverage per acceptance protocol, then separately run **quality assurance sampling** and **critical misclassification rate**.

### 6.2. Review requires independence for sensitive labels

A rule tagging unstructured data as PUBLIC should probably not auto-approve; raising classification level or demoting SECRET to INTERNAL may require a different reviewer. Acceptance follows risk and approval policy, not one fixed universal workflow.

### 6.3. Decisions with stale evidence

A column scanned at T0, with the schema adding a column at T1, must not keep the verified count on the T2 dashboard if policy requires re-evaluation. Use **schemaFingerprint/sourceVersion, policyVersion, reviewedAt, expiresAt**.

### 6.4. Granularity matching scope

A bucket tagged CONFIDENTIAL does not automatically prove every object is classified with the right data category/retention. Asset-level coverage can pass while field/copy coverage remains partial.

## 7. What to count for assets, fields, flows, and copies?

| Metric | Denominator | Numerator | Used for |
|---|---|---|---|
| Asset coverage | In-scope canonical assets | Verified current asset decisions | Catalog governance |
| Table coverage | In-scope tables/views | Valid table classifications | DB visibility |
| Field coverage | In-scope columns/paths | Valid field decisions | Masking/projection |
| Unstructured coverage | Files/docs/corpus units per manifest | Reviewed content class | DLP/file handling |
| Flow coverage | Registered in-scope source→sink edges | Valid inherited/re-evaluated class + recipient | Sharing control |
| Copy coverage | Known in-scope copies | Verified compatible classification | Retention/deletion |
| Owner coverage | Assets needing owner | Valid accountable owner | Governance |
| Purpose coverage | Assets/flows needing purpose | Approved purpose ref | Minimization |
| Retention mapping | Copies needing lifecycle policy | Correct policy ref & T0 rule | Expiry/deletion |
| Freshness coverage | Required decisions | Valid review within window | Schema drift |
| Discovery coverage | Expected connectors/assets from authoritative baseline | Healthy/observed | Denominator confidence |

### 7.1. One percentage cannot replace multiple metrics

100% asset coverage and 70% field coverage can both be true if most tables have labels while new columns remain unclassified. Report both with their definitions rather than cherry-picking the prettier number.

### 7.2. Record count is not a default quality weight

A table with billions of rows and a falsely low label can pose major risk; weighting by row count does not directly reflect sensitivity or reachability. Volume can be used as **one risk dimension** after owner approval, never by default.

### 7.3. When an asset fans out into multiple copies

Do not just say "source table verified." Track that **main topic, DLQ, backups, BI staging, APM logs, and vendor storage** have inherited/reviewed classification and separate lifecycles. Lineage edge metrics help find areas where classification fails to propagate.

## 8. Weighted coverage: measuring risk rather than counting uniformly

A public metadata topic and a raw customer database do not necessarily carry the same risk. Assign a **risk weight** to each in-scope asset per policy owner.

~~~text
Weighted verified coverage =
    100 * sum(weight_i for eligible asset i with verified label)
        / sum(weight_i for every eligible asset i)

Weighted unverified risk share =
    100 * sum(weight_i for eligible asset i not verified)
        / sum(weight_i for every eligible asset i)
~~~

Example in a synthetic inventory:

| Asset | Hypothetical weight | Verified |
|---|---:|---|
| Public marketing page | 1 | Yes |
| Application feature flags | 1 | Yes |
| Booking table | 8 | Yes |
| Customer notes export | 10 | No |
| Support DLQ | 8 | No |
| Security audit aggregate | 3 | Yes |

Unweighted verified = 4/6 ≈ 66.7%; weighted verified = (1+1+8+3)/(1+1+8+10+8+3) = **13/31 ≈ 41.9%**. This weight set is illustrative, not a standard scale.

### 8.1. Weights must be confirmed by governance

A model can consider:
- Classification severity/sensitivity.
- Data subject volume and linkability.
- Access reachability and recipient exposure.
- Control criticality or regulatory/contract obligations.
- Data persistence/backup/vendor proliferation.
- Business impact of underclassification.

Do not use volume alone to measure risk. Do not let teams alter weights without review just to turn KPIs green.

### 8.2. Unknown weights must not be dropped from the denominator

If an asset is unclassified, its **risk weight must not default to 0**. Apply a conservative temporary risk tier based on source/environment and report **weight uncertainty**; critical unknowns must be reviewed rather than creating an incentive not to discover sensitive assets.

### 8.3. A risk-weighted ratio cannot replace critical gaps

If weighted coverage = 98% yet a single external SECRET data flow remains UNKNOWN, the release gate may still need to FAIL per policy. Use **critical veto metrics** and a list of high-risk unverified paths.

### 8.4. Do not multiply ratios from two different datasets

Weighted coverage and discovery-health ratio may use different source sets. Multiplying 99% × 95% to claim "94.05% enterprise-wide" is untrustworthy without compatible probability/denominator definitions. Report each metric with its confidence context.

## 9. Classification freshness: a label may have been right, now stale

When schemas and data flows change, classifiers must re-evaluate. A 2-year-old label may still be valid on an immutable document, while a 2-day-old label can be stale if a new column appeared.

### 9.1. Event-driven freshness

- New column/JSON path/unstructured document format.
- New data class/purpose or label taxonomy version.
- New consumer/recipient/region or transfer route.
- New access patterns and retention obligations.
- Data sample/profile drift via an authorized scanner.
- New AI/RAG ingestion or embedding model/process.
- Incident finding or confirmed misclassification.

### 9.2. Risk-based review deadlines

Do not set one review TTL for every class. Owners approve windows based on criticality/rate of change. A critical label needs re-verification immediately after a schema change even before its scheduled deadline.

### 9.3. Freshness formula

~~~text
Current verified(asset, T) =
    label accepted
    AND owner and evidence valid
    AND schemaVersion compatible
    AND taxonomy/policyVersion compatible
    AND reviewDeadline >= T
    AND no blocking drift/conflict
~~~

This is a quality-check criterion. If policy defines `reviewDeadline` as exclusive, keep inclusive/exclusive consistent; do not assume the same rule across all organizations.

### 9.4. Do not delete old labels from history

Mark STALE and retain decision lineage at minimum per policy so auditors can understand the decision that existed prior to drift; do not retroactively apply a new label to an old transfer.

## 10. Classification accuracy: high coverage can still have many errors

Accuracy usually cannot be observed directly across all data. You need **review samples and an error taxonomy**:

- **False negative:** Sensitive content labeled too low as PUBLIC/INTERNAL.
- **False positive:** Public content labeled too high as CONFIDENTIAL/SECRET.
- **Correct classification:** Matches reviewed reference determination.
- **Ambiguous/unknown:** Insufficient evidence, taxonomy missing a class, conflicting reviewers.
- **Granularity error:** Asset-level label broadly right, but field-path wrong/missing.
- **Propagation error:** Source accurate, but copy/flow lost the label.

### 10.1. Do not mix accuracy with completeness

100/100 assets having a label = 100% label presence; if 10 are mislabeled → accepted accuracy is lower, and critical false negatives are especially concerning. Measure these axes independently.

### 10.2. Reference review also has error

Humans are not an absolute oracle. For contentious labels, apply dual review/appeals, stratified sampling, and policy authority. Acknowledge sample benchmark limitations; do not claim full-data detector recall from a single scan.

### 10.3. Risk-based sampling

Uniform random sampling may miss rare SECRET assets; use stratified samples by data class, source, environment, owner, automation method, age, and label conflict. When oversampling high risk, weighted estimates must adjust for sampling probabilities when computing population-level accuracy.

### 10.4. "Unknown" is a signal, not something to penalize wrongly

If KPIs penalize UNKNOWN more than mislabeled PUBLIC, teams have an incentive to assign low labels to "hit coverage." Align incentives: accept **REVIEW_PENDING** with an owner/SLA; block high-risk uses per policy; never let unknown be interpreted as PUBLIC.

## 11. Taxonomy and propagation across data lineage

One system has labels PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED/SECRET; another has its own taxonomy. What matters is **one governance-recognized classification taxonomy** with explicit semantics, precedence, and versioning.

### 11.1. Inheritance is not "copy label and forget"

A CONFIDENTIAL source flowing to an export may keep an equivalent label if content is similar; a properly de-identified aggregate might qualify for a different classification, but requires **transformation proof and approval**. Conversely, joining multiple sources can raise sensitivity.

### 11.2. Label inheritance along flows

~~~mermaid
flowchart TD
    A["Customer source: CONFIDENTIAL"] --> B["Approved field projection"]
    A --> C["Raw CDC / outbox"]
    C --> D["Main broker topic"]
    D --> E["Retry / DLQ"]
    B --> F["Monthly aggregate"]
    F --> G{"Approved reclassification?"}
    G -- "Yes with evidence" --> H["Derived classification"]
    G -- "No/unknown" --> I["Preserve source sensitivity / review"]
    D --> J["Vendor recipient"]
    K["Lineage, purpose, policy and version"] --> G
    K --> J
    L["Coverage auditor"] --> B
    L --> C
    L --> E
    L --> H
    L --> I
    L --> J
~~~

### 11.3. Unknown parent/classification

If a source field is UNKNOWN, a downstream copy must not automatically be marked PUBLIC. Apply a conservative classification and restrict/trigger owner review per policy, recording source provenance.

### 11.4. Multi-source joins

A view combining email, location, and timestamps can be more sensitive than each source alone. Taking the "min source label" is an error; use approved propagation/combination rules verified with synthetic cases.

### 11.5. Retention and recipients are not identical to labels

An inherited copy classification may be accurate while its retention trigger or recipient authorization differs. **Classification coverage** does not prove a copy has an approved purpose, masking, RLS, DLP, or deletion schedule; link other metrics on the dashboard to avoid overclaiming.

## 12. Connecting coverage to data minimization and lifecycle

Metrics are useful when they support decisions:

| Domain | At what level is classification coverage needed? | Complementary control metric |
|---|---|---|
| Collection minimization | Form/input paths, source assets | Unnecessary fields collected |
| Processing minimization | ETL columns, query/feature paths | Purpose scope conformance |
| Sharing minimization | Source→recipient edges | Approved recipient/field contract |
| RBAC/ABAC | Table/record/field labels | Access-denial/enforcement tests |
| Masking/redaction | Sensitive field paths | Runtime masking test pass |
| Logging | Event/log attributes, traces | Raw PII leakage findings |
| Test data | Fixtures, preview DBs, CI artifacts | Production-derived data provenance |
| Retention | Every persisted copy, T0/policy | Expired-purpose use/disposal |
| Deletion | Source and derived copy inventory | Per-sink verified disposition |
| AI/RAG | Documents/chunks/embeddings/prompts | Source ACL/prompt egress tests |
| Backup/restore | Snapshot/archive and copy lineage | Restore reappearance barrier |
| Vendor processing | Outbound flow, recipient copy | Contract/attestation status |

### 12.1. Example of two KPIs needed together

**Field classification coverage = 96%** yet **masking enforcement coverage = 78%**. This can mean you know which data is sensitive but have not protected all runtime paths. Use both metrics together; never infer masking from classification.

### 12.2. Relationship to retention

A properly labeled record without a T0/retention policy remains a lifecycle gap. Classification helps select retention policies, yet KPIs must separate **classification verified** from **copy retention mapping completeness**.

### 12.3. Avoid over-scanning just to boost coverage

Do not pull raw PII into catalogs/dashboards merely to identify data types. Prefer metadata, schema tags, restricted scanning at the source, sampled synthetic fixtures, and safe decision outputs. Improving coverage must not create new data exposure.

## 13. Data model design: canonical inventory and verdict

A coverage measurement system should not treat every cloud tag as "classification truth." Maintain two data layers:

**Inventory layer:** which assets were discovered, which scope, which owner, which source/region/environment, schema version, and discovery health.

**Classification verdict layer:** which decisions are recognized, by whom/which rule, based on what evidence, at what granularity, when they expire, and whether conflicts exist.

### 13.1. Minimum metadata for an asset

| Field | Meaning | Notes |
|---|---|---|
| assetRef | Canonical opaque identity | Must not contain subject/customer ID |
| assetKind | TABLE, COLUMN, TOPIC, FILE_SET... | Standardized enum |
| environment | PROD, STAGING, TEST | Do not use arbitrary strings |
| sourceSystemRef | DB/Cloud/Broker owner | Mandatory provenance |
| dataOwnerRef | Accountable team | Can be UNKNOWN, creates ticket |
| discoveredAt | First detected | Does not imply verified label |
| lastSeenAt | Last seen by source | Must account for connector health |
| inventorySnapshotRef | Census version | Does not replace history |
| inScope | Policy applies at snapshot | Exclusions require approval |
| schemaFingerprint | Hash of policy-relevant schema | Never hash raw PII values |
| sourceVersion | Version of object/schema | For drift tests |
| riskTier | Approved temporary tier | UNKNOWN does not default to weight 0 |

### 13.2. Minimum metadata for a decision

| Field | Meaning |
|---|---|
| targetRef | Canonical asset/field/copy ref |
| taxonomyRef | Reviewed taxonomy/levels version |
| label | Public/Internal/Confidential... or UNKNOWN |
| decisionStatus | PROPOSED/ACCEPTED/DISPUTED/STALE/REVOKED |
| decisionSource | MANUAL, RULE, APPROVED_INHERITANCE, SCANNER |
| classifierVersion | Rule/model/engine ref when applicable |
| decisionVersion | Number/ID for historical traceability |
| reviewerRef | Data owner/reviewer or policy acceptance authority |
| approvedAt | Time decision became effective |
| reviewDueAt | Review deadline if policy applies |
| evidenceRef | Safe link to restricted evidence, no raw samples |
| sourceFingerprint | Policy-defined schema/content-class fingerprint |
| lineageRef | Ref to parent decision if inherited |
| conflictState | No conflict or unresolved disagreement |

### 13.3. Difference between decision events and current verdict

An asset may be tagged CONFIDENTIAL by a scanner, PUBLIC by an owner, then corrected to RESTRICTED on review. Retain **append-only decision events** for auditing, while metrics query a **current resolved verdict** by authority with conflict detection. Never take an arbitrary last record as truth when sources disagree.

### 13.4. Versioned snapshots enable fair comparison

When inventory updates continuously, a coverage query may count a newly appeared asset before its verdict is generated; this is not a bug if the lifecycle allows delay, provided you record **snapshot watermark and reconciliation lag**. Never mix asset counts at T1 with verdict counts at T2 and call it an accurate snapshot.

## 14. State design and reclassification principles

A state machine supporting auditability:

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> UNCLASSIFIED
    UNCLASSIFIED --> PROPOSED: scanner / rule
    PROPOSED --> VERIFIED: accepted with valid evidence
    PROPOSED --> DISPUTED: conflicting sources
    DISPUTED --> VERIFIED: reviewed resolution
    VERIFIED --> STALE: schema / taxonomy drift
    VERIFIED --> REVIEW_DUE: review deadline
    REVIEW_DUE --> VERIFIED: successful recheck
    STALE --> VERIFIED: accepted re-evaluation
    STALE --> DISPUTED: contradictory result
    VERIFIED --> REVOKED: decision invalidated
    REVOKED --> PROPOSED: new evaluation
~~~

### 14.1. Transitions meaningful to KPIs

- DISCOVERED increases the denominator, not yet the verified numerator.
- PROPOSED may increase the pending-review queue, not verified.
- ACCEPTED/VERIFIED increases the numerator if current.
- STALE/REVIEW_DUE decreases the current verified numerator while preserving history.
- REVOKED/DISPUTED must not be counted as verified.
- OUT_OF_SCOPE changes the denominator only after an approved change.
- DELETE asset must have snapshot/delta records to prevent gaming.

### 14.2. Asymmetric upgrades and downgrades of data classes

A scanner detecting a phone number in a PUBLIC field can trigger restrictive classification immediately if policy requires. Downgrading from CONFIDENTIAL to PUBLIC typically requires proof that transformation/de-identification is effective, approved purpose exists, and downstream copies no longer hold old data.

### 14.3. Inherited labels have a chain-of-trust

If a parent verdict transitions to STALE, inherited children require re-evaluation; do not keep a child verified merely because the cached label string still looks right. Use versioned lineage dependencies and invalidation events.

### 14.4. Reclassification must update control mappings

Changing a label is not enough: if an owner upgrades a class, masking, IAM/ABAC, DLP, retention, sharing/egress, backup/restore, and AI/RAG policies may need updates. Measure **policy propagation completion** as a separate metric; do not inflate classification coverage with unapplied downstream changes.

## 15. Sample PostgreSQL schema for auditable metrics

The following model is **educational, using synthetic metadata**; it is not a complete production schema. Real systems must add RBAC/RLS, partitioning/retention, conflict review, and per-source ETL.

~~~sql
CREATE TABLE inventory_asset_snapshot (
    snapshot_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    asset_kind TEXT NOT NULL,
    environment_code TEXT NOT NULL,
    source_system_code TEXT NOT NULL,
    owner_ref TEXT,
    in_scope BOOLEAN NOT NULL,
    scope_reason_code TEXT,
    risk_weight NUMERIC(12, 3) NOT NULL,
    source_fingerprint TEXT NOT NULL,
    last_seen_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (snapshot_ref, asset_ref),
    CHECK (risk_weight > 0)
);

CREATE TABLE classification_current_verdict (
    snapshot_ref TEXT NOT NULL,
    asset_ref TEXT NOT NULL,
    taxonomy_ref TEXT NOT NULL,
    label_code TEXT NOT NULL,
    decision_state TEXT NOT NULL,
    accepted_at TIMESTAMPTZ,
    review_due_at TIMESTAMPTZ,
    source_fingerprint TEXT NOT NULL,
    evidence_ref TEXT,
    reviewer_ref TEXT,
    provenance_code TEXT NOT NULL,
    conflict_state TEXT NOT NULL,
    PRIMARY KEY (snapshot_ref, asset_ref),
    FOREIGN KEY (snapshot_ref, asset_ref)
        REFERENCES inventory_asset_snapshot(snapshot_ref, asset_ref)
);

CREATE TABLE inventory_discovery_source_health (
    snapshot_ref TEXT NOT NULL,
    connector_code TEXT NOT NULL,
    expected BOOLEAN NOT NULL,
    scan_state TEXT NOT NULL,
    last_success_at TIMESTAMPTZ,
    scope_region_code TEXT NOT NULL,
    PRIMARY KEY (snapshot_ref, connector_code)
);
~~~

### 15.1. Why is the PRIMARY KEY snapshot + asset?

Do not use a single mutable row as history. Each snapshot locks canonical assets at measurement time; `current_verdict` in the snapshot is the resolved state. Classification event history can be stored separately. Prevent retries from duplicating the denominator.

### 15.2. Do not store raw data to compute coverage

Metadata tables only need **source_fingerprint**, labels, state, owner, and versions. Do not store original emails, phones, message bodies, SQL bound literals, or source file content. Restricted evidence links require separate ACLs/retention.

### 15.3. Risk weight cannot be negative or arbitrarily zero

`CHECK > 0` only prevents turning UNKNOWN into zero weight, but does not determine the **right weight**. Weight tiers must come from an authority/model ref; if unverified, mark uncertainty and reviewer rather than inflating risk-adjusted results.

### 15.4. Schema does not yet model field-level

This is an asset-level example. Field/flow/copy can use separate canonical tables or a typed target identity with validated relationships, avoiding stuffing everything into `assetKind` without preserving source lineage.

## 16. SQL: computing label coverage, verified coverage, and backlog

The PostgreSQL query below operates on **one snapshot** and an evaluation timestamp passed by an authorized caller. Example convention: a verdict counts as verified only when ACCEPTED, label is valid, evidence/reviewer exist, fingerprints match, no conflict, and `review_due_at` is in the future. Real policies may accept other review methods; update the query to match the acceptance contract.

~~~sql
WITH scoped AS (
    SELECT
        a.asset_ref,
        a.asset_kind,
        a.risk_weight,
        a.source_fingerprint,
        v.label_code,
        v.decision_state,
        v.source_fingerprint AS verdict_fingerprint,
        v.evidence_ref,
        v.reviewer_ref,
        v.review_due_at,
        v.conflict_state
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope = TRUE
),
scored AS (
    SELECT *,
      COALESCE((
        label_code IS NOT NULL
        AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
      ), FALSE) AS has_label,
      COALESCE((
        label_code IS NOT NULL
        AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
        AND decision_state = 'ACCEPTED'
        AND conflict_state = 'NONE'
        AND evidence_ref IS NOT NULL
        AND reviewer_ref IS NOT NULL
        AND verdict_fingerprint = source_fingerprint
        AND review_due_at > CAST(:as_of AS TIMESTAMPTZ)
      ), FALSE) AS is_verified
    FROM scoped
)
SELECT
    COUNT(*) AS eligible_assets,
    COUNT(*) FILTER (WHERE has_label) AS labeled_assets,
    COUNT(*) FILTER (WHERE is_verified) AS verified_assets,
    COUNT(*) FILTER (WHERE NOT is_verified) AS not_verified_assets,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE has_label)
      / NULLIF(COUNT(*), 0), 2
    ) AS label_coverage_pct,
    ROUND(
      100.0 * COUNT(*) FILTER (WHERE is_verified)
      / NULLIF(COUNT(*), 0), 2
    ) AS verified_coverage_pct
FROM scored;
~~~

### 16.1. NULL and boolean conditions in SQL

With a `LEFT JOIN` lacking a verdict, some SQL boolean expressions evaluate to NULL. In PostgreSQL, **COUNT FILTER WHERE null** is not counted; however, **WHERE NOT is_verified** when `is_verified=NULL` is also not counted, dropping assets! Hence the `scored` CTE above normalizes booleans with `COALESCE(..., FALSE)`, even when an asset lacks a verdict. The core logic is:

~~~sql
-- Illustrating the key expressions inside the scored CTE SELECT:
COALESCE((
    label_code IS NOT NULL
    AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
), FALSE) AS has_label,

COALESCE((
    label_code IS NOT NULL
    AND label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
    AND decision_state = 'ACCEPTED'
    AND conflict_state = 'NONE'
    AND evidence_ref IS NOT NULL
    AND reviewer_ref IS NOT NULL
    AND verdict_fingerprint = source_fingerprint
    AND review_due_at > CAST(:as_of AS TIMESTAMPTZ)
), FALSE) AS is_verified
~~~

Tests for orphan/no-verdict assets must keep them in the denominator and in NOT_VERIFIED. Never use **COUNT(is_verified)** to count TRUEs, because COUNT counts FALSE too.

### 16.2. Zero denominator

`NULLIF(COUNT(*), 0)` yields NULL when there are no assets. The UI must display **N/A**, not parse null into 100%, 0%, or suppress inventory alerts.

### 16.3. Reading metrics alongside sensor health

Query results do not know whether a connector is down. Reporting `verified_coverage_pct=95` only has meaning on the snapshot; join/attach discovery health and outstanding source gaps.

### 16.4. No reviewDueAt?

If policy has labels that do not require expiry yet require event-driven revalidation, the schema must model **freshness rule type**, not treat NULL `review_due_at` as permanently valid. Simple models require deadlines; avoid implicit exemptions.

## 17. SQL: weighted verified coverage and high-risk backlog

Use the same `scored` CTE logic normalizing `is_verified`; then:

~~~sql
WITH scored AS (
    SELECT
      a.asset_ref,
      a.risk_weight,
      a.asset_kind,
      COALESCE((
          v.decision_state = 'ACCEPTED'
          AND v.conflict_state = 'NONE'
          AND v.label_code NOT IN ('UNKNOWN', 'UNCLASSIFIED')
          AND v.evidence_ref IS NOT NULL
          AND v.reviewer_ref IS NOT NULL
          AND v.source_fingerprint = a.source_fingerprint
          AND v.review_due_at > CAST(:as_of AS TIMESTAMPTZ)
      ), FALSE) AS verified
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope
)
SELECT
    asset_kind,
    COUNT(*) AS assets,
    COUNT(*) FILTER (WHERE verified) AS verified_assets,
    SUM(risk_weight) AS risk_weight_total,
    SUM(risk_weight) FILTER (WHERE verified) AS risk_weight_verified,
    ROUND(
      100.0 * COALESCE(
        SUM(risk_weight) FILTER (WHERE verified), 0
      ) / NULLIF(SUM(risk_weight), 0),
      2
    ) AS weighted_verified_pct,
    COUNT(*) FILTER (WHERE NOT verified) AS review_backlog
FROM scored
GROUP BY asset_kind
ORDER BY weighted_verified_pct NULLS FIRST, asset_kind;
~~~

### 17.1. Numeric weights must share the same model

If a team switches from 1–10 weights to 1–100 between snapshots, the trend breaks. Attach `weight_model_version` and report formula/denominator; do not average percentages from different models.

### 17.2. Separate high-risk veto metric

Query **COUNT of high-risk unverified assets** by approved `riskTier` or weight cutoff; do not look only at weighted percent. One missing label on an outbound SECRET consumer can trigger a release blocker even when overall coverage is high.

### 17.3. Preventing denominator gaming

Track counts of **new, removed, moved, and approved excluded**. If unlabeled assets are "archived/removed" from inventory to raise KPIs, delta reviews will expose the change and owner.

## 18. Field-level and data-flow coverage: do not mix parent with child

Create a two-layer contract:

~~~text
asset: postgres/booking/customers
asset_label: CONFIDENTIAL
field_paths:
  customer_ref: INTERNAL_LINKABLE
  email: PERSONAL_CONTACT
  phone: PERSONAL_CONTACT
  support_notes: SENSITIVE_FREE_TEXT
  last_login_at: INTERNAL_LINKABLE
asset_field_coverage: 5/5 if every required field is current verified
asset_label_coverage: 1/1
flow:
  customers.email -> reminder-service -> approved-vendor
flow_classification: PERSONAL_CONTACT
flow_purpose: BOOKING_REMINDER
recipient_policy_version: V3
copy:
  kafka:reminder-retry -> restricted-dlq
copy_label_inherited: PERSONAL_CONTACT
copy_review_state: NEEDS_REVIEW
~~~

### 18.1. If table label is valid but new field is UNKNOWN

Asset-level may still PASS if policy accepts table labels and the fingerprint stays compatible; field-level must not auto-PASS. If policy requires all sensitive field paths, the asset verdict must become STALE/REVIEW on schema change.

### 18.2. Nested JSON and unstructured files

An unscanned JSON column path like **customer.contacts[].secondaryEmail** may require field-path review. An unstructured PDF/file lacks a column schema and needs a different unit: document classification decision, detected content categories, and review status.

### 18.3. Flow denominator requires lineage discovery

Counting only registered flows misses shadow jobs/vendor transfers. The data-flow register must be augmented from **runtime egress, cloud config, CDC, topic consumers, and export jobs** within permitted scope. An unknown edge makes coverage partial.

### 18.4. Valid inheritance can be verified

Do not force manual review of every child copy when source lineage is sound and policy permits inherited classification. However, lineage must include version, transformation type, destination/recipient, and invalidation rules; never assign low default labels.

### 18.5. Copy-level can differ from retention-level

A DLQ labeled CONFIDENTIAL that still lacks a lifecycle owner/retention trigger is still classification-verified (if valid) yet **retention mapping incomplete**. Do not double-count that failure into the classification numerator when a separate metric already measures retention.

## 19. Prometheus/PromQL: safe aggregate metrics

Publish **aggregate snapshot counts**, not a time series per `assetRef`/`customerRef`. For example, a periodic exporter publishes these gauges:

~~~text
data_classification_inventory_assets{
  environment="production",
  asset_kind="table",
  scope="in_scope"
} 1200

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="verified"
} 960

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="unclassified"
} 80

data_classification_assets{
  environment="production",
  asset_kind="table",
  state="stale"
} 160

data_classification_connector_health{
  environment="production",
  connector_type="database",
  outcome="healthy"
} 1

data_classification_snapshot_timestamp_seconds{
  environment="production",
  asset_kind="table"
} 1796060000
~~~

Figures are synthetic demonstrations. Labels such as **environment, asset_kind, state, connector_type** must come from allowlisted enums. Never put raw table names containing user data, emails, subject IDs, full object paths, or per-asset identities into a TSDB.

### 19.1. Verified coverage by asset kind

~~~promql
100 *
sum by (environment, asset_kind) (
  data_classification_assets{state="verified"}
)
/
clamp_min(
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  ),
  1
)
~~~

**Caveat:** `clamp_min` prevents division by zero, yet if denominator=0 while verified count is inconsistent, the result can still mislead. Monitor inventory consistency and display N/A/UNKNOWN when denominator is zero rather than inferring 0%/100% from this expression.

### 19.2. The missing-series problem

If **data_classification_assets{state="verified"}** is omitted when count=0, the ratio may return no series instead of 0. A proper exporter should emit a **zero gauge** for every allowed state/asset_kind combination in the snapshot, or use tested join logic — never silently treat missing series as zero.

### 19.3. Display only when inventory has a denominator

~~~promql
(
  100 * sum by (environment, asset_kind) (
    data_classification_assets{state="verified"}
  )
  /
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  )
)
and on (environment, asset_kind)
(
  sum by (environment, asset_kind) (
    data_classification_inventory_assets{scope="in_scope"}
  ) > 0
)
~~~

This expression assumes both gauges share the same snapshot and matching labels. If the sensor loses signal, no result must evaluate to **NO_DATA/UNKNOWN**, not PASS.

### 19.4. Snapshot age

~~~promql
time() - max by (environment, asset_kind) (
  data_classification_snapshot_timestamp_seconds
)
~~~

When age exceeds the approved freshness SLO, report **stale metrics** and do not use coverage as current. The metric timestamp is the timestamp of the inventory/classification snapshot, not the exporter scrape time.

### 19.5. Discovery sensor health

~~~promql
data_classification_connector_health{
  environment="production",
  outcome="healthy"
} == 0
~~~

If the metric disappears completely, this rule may not fire. Supplement with **up/absent and expected connector inventory**; avoid connector labels with millions of dynamic values.

### 19.6. Do not use a Counter for current asset counts

Verified asset counts can decrease when labels go stale or inventory grows. A **Gauge** fits current counts. Counters fit **total classification decisions, total scan attempts, total reclassification events**; never pretend a monotonically increasing counter represents current asset counts.

## 20. Java/Spring Boot Micrometer: aggregate gauges

The snippet uses **Micrometer MeterRegistry** and precomputed snapshots from an authoritative repository; it never reads raw PII. This is a skeleton needing ingestion error handling, scheduled refresh, tests, and security in a real application.

~~~java
import io.micrometer.core.instrument.Gauge;
import io.micrometer.core.instrument.MeterRegistry;
import org.springframework.stereotype.Component;

import java.util.EnumMap;
import java.util.Map;
import java.util.concurrent.atomic.AtomicLong;

enum ClassificationMetricState {
    VERIFIED,
    UNCLASSIFIED,
    STALE,
    DISPUTED,
    REVIEW_PENDING
}

@Component
public final class ClassificationCoverageMetrics {

    private final EnumMap<ClassificationMetricState, AtomicLong> values =
        new EnumMap<>(ClassificationMetricState.class);

    public ClassificationCoverageMetrics(MeterRegistry registry) {
        for (ClassificationMetricState state
                : ClassificationMetricState.values()) {

            AtomicLong gaugeValue = new AtomicLong(0);
            values.put(state, gaugeValue);

            Gauge.builder(
                    "data_classification_assets",
                    gaugeValue,
                    AtomicLong::get)
                .description("Current assets by decision state")
                .tag("environment", "production")
                .tag("asset_kind", "table")
                .tag("state", state.name().toLowerCase())
                .strongReference(true)
                .register(registry);
        }
    }

    public void updateFromVerifiedSnapshot(
            Map<ClassificationMetricState, Long> snapshotCounts) {

        // Caller must verify snapshot source/health/consistency.
        for (ClassificationMetricState state
                : ClassificationMetricState.values()) {

            long newValue = snapshotCounts.getOrDefault(state, 0L);
            if (newValue < 0) {
                throw new IllegalArgumentException("Negative count");
            }
            values.get(state).set(newValue);
        }
    }
}
~~~

### 20.1. Skeleton intentionally omits assetRef

Metrics carry only state enums and aggregates. Finding specific assets requires an authorized restricted catalog query, never per-customer/table labels in Prometheus.

### 20.2. Do not update gauges from incomplete snapshots

If an ETL returns 0 due to a connection timeout, **do not publish "0 assets verified" as fact**. Keep the previous snapshot and track status/age/collector health separately so operators see stale/unknown. A genuinely zero dataset requires verification receipts.

### 20.3. Gauge states must cover the denominator

If you publish only VERIFIED/UNCLASSIFIED/STALE and omit DISPUTED/REVIEW_PENDING, state sums will not equal eligible assets. Add reconciliation assertions and a separate authoritative denominator metric rather than inferring the denominator solely from application state.

### 20.4. Environment config is fixed in the example

In production, environment/asset_kind should come from validated deployment config (allowlisted) instead of fixed strings; verify cardinality and reject dynamic untrusted values. Test actual exporter naming/registry output.

### 20.5. Java alone does not prove label quality

Micrometer merely emits calculated counts. SQL, inventory, reviewer acceptance, class policies, freshness, and quality audits create the meaning of the numerator; monitoring must capture provenance and confidence separately.

## 21. YAML metric contract: defining metrics so teams agree

The YAML example below is a **hypothetical schema for training**, not native configuration for Spring, Prometheus, OpenMetadata, or any DLP product. Production use requires implementing validators, data pipelines, permissions, and organizational reviews.

~~~yaml
metric_id: CLASSIFICATION_COVERAGE_SUPPLEMENT_2
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
chapter: Metrics
topic: Classification coverage (Supplement 2)
metric_spec_version: 2
status: APPROVED_EXAMPLE

governance:
  data_governance_owner_ref: team/data-governance
  privacy_records_reviewer_ref: team/privacy-records
  security_reviewer_ref: team/security
  platform_owner_ref: team/data-platform
  analytics_owner_ref: team/metrics
  unknown_owner: REVIEW_REQUIRED

authority:
  inventory_registry_ref: CANONICAL_DATA_INVENTORY_V5
  taxonomy_ref: ENTERPRISE_DATA_CLASSES_V4
  classification_verdict_registry_ref: ACCEPTED_CLASSIFICATIONS_V4
  lineage_ref: DATA_FLOW_GRAPH_V3
  owner_registry_ref: ACCOUNTABLE_DATA_OWNERS_V2
  purpose_registry_ref: PROCESSING_PURPOSES_V4
  retention_registry_ref: DATA_LIFECYCLE_POLICIES_V3
  risk_weight_model_ref: CLASSIFICATION_RISK_WEIGHTS_V2

measurement:
  population: CURRENT_KNOWN_IN_SCOPE_ASSETS
  unit: CANONICAL_ASSET
  snapshot_time_source: VERIFIED_SNAPSHOT_WATERMARK
  metric_denominator_policy: ALL_ELIGIBLE_IN_SCOPE_ASSETS
  zero_denominator: NOT_APPLICABLE_WITH_INVENTORY_REVIEW
  unknown_labels_count_as_verified: false
  unclassified_labels_count_as_verified: false
  proposed_labels_count_as_verified: false
  disputed_labels_count_as_verified: false
  stale_labels_count_as_verified: false
  approved_inherited_labels_allowed: true
  require_valid_lineage_for_inheritance: true
  require_current_schema_or_source_fingerprint: true
  require_taxonomy_version_compatibility: true
  require_reviewer_or_approved_automatic_acceptance: true
  require_evidence_ref: true
  require_owner_scope: true
  one_current_resolved_verdict_per_asset: true
  no_silent_exclusions: true

measurement_variants:
  - LABEL_PRESENCE_COVERAGE
  - VERIFIED_CURRENT_COVERAGE
  - RISK_WEIGHTED_VERIFIED_COVERAGE
  - FIELD_PATH_COVERAGE
  - FLOW_CLASSIFICATION_COVERAGE
  - COPY_CLASSIFICATION_COVERAGE
  - REVIEW_FRESHNESS_COVERAGE
  - CLASSIFICATION_ACCURACY_SAMPLE
  - HIGH_RISK_UNVERIFIED_ASSET_COUNT
  - DISCOVERY_CONNECTOR_HEALTH

discovery:
  expected_connectors_registry_ref: EXPECTED_DISCOVERY_SOURCES_V3
  missing_connector: COVERAGE_PARTIAL_WITH_OWNER
  late_snapshot: MARK_STALE_AND_ESCALATE
  discovery_scope_not_assessed: UNKNOWN_NOT_ZERO
  canonical_dedup_required: true
  detect_new_and_removed_assets: true
  review_excluded_assets: true
  exclude_has_owner_reason_and_expiry: true

classification_quality:
  review_window_policy_ref: CLASSIFICATION_FRESHNESS_V3
  drift_detection:
    - SCHEMA_FINGERPRINT_CHANGE
    - UNKNOWN_NEW_FIELD
    - TAXONOMY_VERSION_CHANGE
    - NEW_RECIPIENT_OR_FLOW
    - CONTENT_PROFILE_CLASSIFICATION_DRIFT
    - SOURCE_LINEAGE_VERSION_CHANGE
    - EXTERNAL_SENSITIVE_DATA_FINDING
  underclassification_is_high_risk: true
  unresolved_conflict: NOT_VERIFIED
  accuracy_uses_reviewed_reference_sample: true
  sampling_plan_ref: RISK_STRATIFIED_QA_V2
  do_not_infer_full_accuracy_from_coverage: true

risk:
  weight_model_has_version_and_approval: true
  unclassified_risk_weight_not_zero: true
  high_risk_unknown_has_separate_alert: true
  critical_unverified_flow_can_block_release: true
  exclude_control_maturity_from_classification_numerator: true

telemetry:
  metric_labels_allowlist:
    - environment
    - asset_kind
    - state
    - risk_tier
    - data_source_category
    - connector_type
  disallowed_metric_labels:
    - customer_email
    - customer_ref
    - raw_object_path
    - free_text_notes
    - access_token
    - full_url
  safe_evidence_store_ref: RESTRICTED_CLASSIFICATION_METRICS_V2
  raw_record_value_in_evidence: false
  snapshot_age_monitored: true
  collector_health_monitored: true
  require_total_state_reconciliation: true
  publication_requires_completed_snapshot: true

reporting:
  display_numerator_denominator: true
  display_snapshot_time: true
  display_scope_and_unit: true
  display_connector_health: true
  display_unknown_and_review_backlog: true
  display_critical_veto_gaps: true
  trends_require_metric_spec_and_weight_model_version: true
  no_all_enterprise_safe_claim_from_known_inventory_only: true

change_triggers:
  - NEW_ASSET_OR_FIELD
  - NEW_BACKUP_OR_SAAS_COPY
  - NEW_DATA_FLOW_OR_RECIPIENT
  - TAXONOMY_POLICY_CHANGE
  - CLASSIFICATION_DEMOTION
  - RETENTION_OR_SHARING_PURPOSE_CHANGE
  - CONNECTOR_OUTAGE
  - CONFIRMED_MISCLASSIFICATION
  - DATA_EXPOSURE_FINDING
~~~

### 21.1. Metric contract does not create governance on its own

If YAML states **require evidence** while the pipeline still counts a default label in the numerator, the metric is broken. Test SQL, classifier acceptance rules, actual exports, and synthetic regression tests.

### 21.2. Do not use CUSTOMER_PERSONAL field as a per-asset label

Metric labels are **category enums**, not personal data. A **safe evidenceRef** can point to a restricted registry without being emitted in Prometheus.

### 21.3. Review logic by metric version

When acceptance criteria or risk weights change, increment `metric_spec_version`/`weight_model_version`; do not splice old and new line charts together and interpret it as steady performance improvement.

## 22. JSON evidence: a well-grounded coverage report

Example aggregate report for a synthetic snapshot:

~~~json
{
  "reportRef": "classification-coverage-demo-2026w48",
  "metricSpecVersion": 2,
  "snapshotRef": "inventory-demo-snapshot-118",
  "asOf": "2026-11-30T09:00:00Z",
  "environment": "isolated-training",
  "unit": "CANONICAL_ASSET",
  "scope": "KNOWN_IN_SCOPE_ASSETS",
  "taxonomyRef": "ENTERPRISE_DATA_CLASSES_V4",
  "riskWeightModelRef": "RISK_MODEL_V2",
  "counts": {
    "eligible": 1000,
    "verified": 780,
    "acceptedButStaleOrUnproven": 140,
    "missing": 60,
    "unknownOrDisputed": 20,
    "labelPresent": 920
  },
  "indicators": {
    "verifiedCoveragePct": 78.0,
    "labelPresencePct": 92.0,
    "allHighRiskFlowsVerified": false
  },
  "discovery": {
    "healthyExpectedConnectors": 6,
    "expectedConnectors": 7,
    "unassessedAreas": [
      "legacy-archive-connector"
    ]
  },
  "quality": {
    "referenceSampleReviewed": 80,
    "criticalUnderclassificationFindings": 2,
    "accuracyEstimate": "NOT_GENERALIZED_TO_FULL_POPULATION"
  },
  "status": "PARTIAL_WITH_DISCOVERY_GAP",
  "rawSensitiveValuesStored": false,
  "evidenceScope": "SYNTHETIC_KNOWN_INVENTORY",
  "limitations": [
    "Vendor copies outside sampled connector scope",
    "Accuracy sample has risk-stratified selection",
    "Classification coverage does not measure policy enforcement"
  ]
}
~~~

### 22.1. Count decomposition must be consistent

In the example: **780 + 140 + 60 + 20 = 1,000**. `labelPresent` 920 = 780 verified + 140 labeled but stale/unproven. UNKNOWN/DISPUTED must not count as labeled if policy defines those as pending states. Never sum overlapping state groups in a summary report.

### 22.2. Evidence scope must also state what is missing

One archive connector losing signal leaves the known inventory incomplete. Report coverage **78% on known inventory**, alongside overall **PARTIAL**. Never extrapolate 78% as the rate across all company assets.

### 22.3. Accuracy estimates carry sampling limits

Two underclassification findings in a sample of 80 do not justify inferring 2.5% enterprise-wide if the sample was stratified/risk-weighted without adjustment. Report case count and method; avoid false precision.

### 22.4. Retention of evidence

A metadata report can contain sensitive source/owner/policy refs about system architecture. Restrict ACL/retention and avoid sending raw catalogs to public dashboards or unapproved recipients.

## 23. Alerting: missing labels, stale labels, critical gaps, and sensor outages

A coverage program must detect **dangerous changes**, not just page when a percentage falls below a threshold.

### 23.1. Distinct alert classes

| Alert class | Signal | Appropriate action |
|---|---|---|
| New unclassified sensitive flow | In-scope source→recipient edge lacks current verdict | Restrict/review before transfer |
| Verified coverage decreased | Numerator dropped, same denominator/scope report | Triage new assets vs stale |
| Critical unverified asset | High-risk path lacks accepted label | Assigned owner and gate |
| Classification review overdue | `reviewDueAt` passed cutoff | Revalidation |
| Unexpected demotion | CONFIDENTIAL→PUBLIC without approval | Investigate/revert pending review |
| Conflicting classifier decisions | Owner/scanner disagreement | Disputed review queue |
| Missing discovery connector | Expected source unscanned | Sensor health incident |
| Snapshot stale | No recent complete census | Mark dashboard not-current |
| Risk-weighted gap widened | Unverified high-weight assets increased | Prioritize owners |
| New field in verified dataset | `schemaFingerprint` drift | Force field/asset review |
| Lineage parent invalidated | Inherited descendants stale | Propagate invalidation |
| Coverage numerator/denominator mismatch | States do not sum to eligible | Metric correctness incident |
| Approved scope exception expired | Out-of-scope exclusion stale | Re-add/review |
| Known misclassification on high-risk asset | False-negative security impact | Incident or correction workflow |

### 23.2. Prometheus alert rules (example)

~~~yaml
groups:
  - name: classification-coverage-example
    interval: 1m
    rules:
      - alert: ClassificationSnapshotStale
        expr: |
          time() - max by (environment, asset_kind) (
            data_classification_snapshot_timestamp_seconds
          ) > 7200
        for: 5m
        labels:
          severity: warning
          category: data-governance
        annotations:
          summary: "Classification inventory snapshot is stale"
          description: "Review approved discovery SLO and connector health."

      - alert: ClassificationCoverageBelowTargetExample
        expr: |
          (
            100 * sum by (environment, asset_kind) (
              data_classification_assets{state="verified"}
            )
            /
            sum by (environment, asset_kind) (
              data_classification_inventory_assets{scope="in_scope"}
            )
          ) < 90
        for: 15m
        labels:
          severity: warning
          category: data-governance
        annotations:
          summary: "Verified classification coverage below example target"
          description: "Check snapshot consistency and high-risk gaps."

      - alert: ClassificationDiscoveryConnectorUnhealthy
        expr: |
          data_classification_connector_health{
            environment="production",
            outcome="healthy"
          } == 0
        for: 10m
        labels:
          severity: high
          category: monitoring-health
        annotations:
          summary: "Classification discovery connector unhealthy"
          description: "Known-inventory coverage may be incomplete."
~~~

Thresholds **7200s, 90%, 15m** are illustrative only; derive them from real policy/SLO. These rules do not completely handle missing series; real deployments need expected connector inventories, **up/absent**, and evaluator tests for disappearing targets.

### 23.3. Do not let a low alert threshold mask critical assets

90% overall may be a team target, yet one unverified SECRET outbound flow may require a separate blocking policy. Maintain **critical_missing_classification_count** and an escalation path even when overall >90%.

### 23.4. Bounded suppression

If an import creates 50 new unreviewed assets, an expected onboarding window can apply; never suppress an entire area indefinitely. Every exception needs an owner, approval, effective/expiry, risk impact, and re-test.

### 23.5. Alert bodies must also be minimized

Never send raw file paths containing personal names, PII samples, or tokens in notifications. Send source category, safe `assetRef` in a restricted case link, state/reason, `policyRef`, and assigned owner.

## 24. Dashboard: visibility into coverage, quality, and gaps

An appropriate dashboard for data owners or SOC must answer:
- What is the denominator, snapshot timestamp, and spec version?
- How many assets are new or disappeared?
- % labeled, % verified-current, % stale, % pending, % disputed?
- How many high-risk unknown unclassified assets/flows exist?
- How many discovery connectors are healthy, and which areas are blind?
- Which teams/data domains hold backlogs?
- What underclassification findings appeared in reviewed samples?
- Are there gaps in source→sink propagation and retention mapping?
- Does the report have an owner and remediation ETA?

### 24.1. Dashboard beyond a single donut chart

One headline KPI should be supported by:
1. **Verified/eligible** and versioned trend.
2. Status count breakdown.
3. Coverage by source/system/assetKind/criticality.
4. Top prioritized high-risk gaps.
5. Data-flow/lineage copy propagation.
6. Connector health and snapshot age.
7. Sampling accuracy/freshness/conflicts.
8. Owner backlog aging and policy exceptions.

### 24.2. Be careful with drill-downs

Aggregate dashboards may be internally visible per permissions, but drilling down into exact tables/fields holding confidential data requires read authorization. Never put raw customer identifiers/emails in chart tooltips or metric labels.

### 24.3. Distinguish "missing" from "overdue"

A newly discovered unclassified asset, an asset past its review deadline, and a disputed label are all unverified; yet remediation differs: classify, re-verify, conflict resolution. Separating queues in bar charts clarifies ownership.

### 24.4. Do not plot a continuous trend across metric semantic changes

If a team shifts from asset-level to field-level, percentages are not comparable. Place version-change markers and separate metric series; optionally backfill statistics under the new contract if data/provenance permit.

## 25. Data-quality checks for the coverage pipeline

A metrics pipeline also needs **data validation tests**, not just formula unit tests.

### 25.1. Data invariants

- Every canonical asset appears exactly once in a snapshot.
- Every in-scope asset has at most one resolved current verdict (or no verdict).
- Resolved verdicts have a valid taxonomy version/label code.
- **Verified ⊆ labeled ⊆ eligible** by definition.
- Missing + verified + stale + disputed + pending + other exhaustive statuses = eligible.
- Risk weights > 0 for all eligible assets in the weighted model.
- No raw PII values in metric labels/shared evidence sinks.
- Snapshot watermark does not exceed trusted source scan time.
- Owners and approved scope exceptions have provenance.
- When a connector is unhealthy, overall evidence status is not COMPLETE.

### 25.2. Reconciliation query

~~~sql
WITH scoped AS (
    SELECT a.asset_ref, v.asset_ref AS verdict_asset_ref
    FROM inventory_asset_snapshot AS a
    LEFT JOIN classification_current_verdict AS v
      ON v.snapshot_ref = a.snapshot_ref
     AND v.asset_ref = a.asset_ref
    WHERE a.snapshot_ref = :snapshot_ref
      AND a.in_scope
)
SELECT
    COUNT(*) AS eligible,
    COUNT(*) FILTER (WHERE verdict_asset_ref IS NOT NULL)
      AS verdict_present,
    COUNT(*) FILTER (WHERE verdict_asset_ref IS NULL)
      AS no_verdict
FROM scoped;
~~~

Rely on UNIQUE/PK constraints and joins to avoid duplicates. Buggy pipelines sometimes produce orphan verdicts outside `scoped`; run orphan/referential integrity checks in staging before publishing and reject unreconciled snapshots.

### 25.3. Mutually exclusive state invariants

If an asset is both STALE and DISPUTED across tables and the exporter counts both, totals > eligible. Use a **resolved primary state** for summing totals, while **secondary flags** may overlap if reported separately and never summed into the denominator.

### 25.4. Distinguish genuine zero assets from missing events

If SQL/jobs fail and return empty results, do not update gauges to 0 as a complete snapshot. Keep prior data with an old timestamp and alert on stale/missing sources. This test is critical because coverage can falsely look "100%" on an empty denominator.

## 26. Quality sampling: estimating mislabeling without misleading readers

### 26.1. Purposeful representative sample design

Depending on data class, system, and risk:
- Stratify by assetKind/system/owner/label/age.
- Oversample CONFIDENTIAL/SECRET, unstructured, and newer fields to catch dangerous errors.
- Include random controls to measure overall accuracy.
- Keep sample reviews blind or assign a second reviewer on disputes.
- Include unknown/stale assets in the sample, not just verified labels.

### 26.2. Margin of error and confidence intervals

If 100 independent random items yield 95 correct, do not report population accuracy as an exact 95%. Sampling uncertainty and selection bias apply; for stratified or clustered designs, compute appropriate weights/standard errors.

### 26.3. Separate underclassification rate

A wrong PUBLIC label on a secret-containing record has different impact than an overly high CONFIDENTIAL label on a public brochure. Report **false negatives by severity**, not just a rosy overall F1/accuracy.

### 26.4. Evaluations must not store raw PII in metrics

Authorized classifiers may use restricted samples per purpose, while shared evidence stores keep **assetRef (scope-limited), expected/actual label, reviewer, decision reason, classifier version**. Never embed full emails/notes in JUnit XML or Slack.

### 26.5. Sampling does not replace field-level inspection

A 10-row table sample cannot guarantee there is no PII in row 11 million or a rare attachment. Measure methodology coverage and known blind spots; avoid claiming full correctness.

## 27. Drift detection: schema, content, classifier, and purpose

### 27.1. Schema drift

Adding **secondary_email** might not change the table label yet lowers field-level coverage. Track schema fingerprints and field-path inventories, triggering reclassification when newly observed fields fall in policy scope.

### 27.2. Content drift

Free-text/chat logs may begin containing new identifiers. A restricted scanner can emit **class evidence summaries** without copying sample PII into the central catalog. Content drift detectors have false positives/negatives; test known synthetic cases.

### 27.3. Classifier model drift

Changing regexes, ML classifiers, or scanner versions can shift labels. Pin model/rule versions in verdicts; run differential reviews and gate high-risk demotions.

### 27.4. Business purpose/recipient drift

A field once used only in booking reminders is now sent to BI or a new vendor. The classification label may remain unchanged, yet data-flow copy reviews must update. Measure **flow classification freshness** and **recipient authorization** separately.

### 27.5. Renames/migrations

Table/column renames can create a new catalog asset that loses its label or gets double-counted. Maintain reviewed source identity mappings, versions, and migration history. Never auto-inherit labels if transformations/content change materially.

## 28. Ownership and backlog remediation workflow

| Accountable group | Key deliverable |
|---|---|
| Business/data owner | Classification meaning, purpose, and acceptance |
| Data catalog/platform | Canonical inventory, snapshots, dedup, connector health |
| Security | Risk weight model, critical gaps, DLP/ABAC integration |
| Privacy/records | Categories, legal/retention/data-sharing implications |
| DBA | Table/field schema inventory, roles/views |
| Messaging/platform | Topic/headers/retry/DLQ classification lineage |
| Cloud/platform | Buckets, cross-account copies, backups/regions |
| BI/search/AI | Derived datasets, RAG chunks, and transformations |
| QA | Synthetic fixtures, status/metric tests, and sampling |
| Service owner | Classification events/schema changes, runtime enforcement |
| Vendor owner | Third-party data copies and classification compatibility |
| Audit/reviewer | Evidence and limitations, not raw record dumps |

### 28.1. Assign by gap type

- Missing label → classification owner.
- Stale verdict → current owner/reviewer.
- Disputed source → governance decision.
- Connector offline → platform/inventory owner.
- New high-risk flow → security + recipient/data owner.
- Unowned asset → accountable data management.
- Unsafe telemetry (PII labels) → observability + security incident path.
- Missing downstream copy retention → lifecycle/vendor owner.

### 28.2. Do not use metrics to pressure careless labeling

Rewarding teams purely on 100% presence without quality checks causes default INTERNAL labels to surge. Combine verified, quality, and critical-risk metrics; review deadlines and exceptions require authority.

### 28.3. SLAs and escalation must be realistic

Handling an unclassified test file differs from a live external SECRET flow. Do not pick 7 days for every asset; apply severity/approvals by risk, exposure, and business purpose. Metrics alert owners to overdue items but do not by themselves prove legal violations.

## 29. Classification of copies in logs, tests, backups, and vendors

### 29.1. Logs/traces/metrics need field coverage

Loggers can copy directly from DTOs; trace baggage can carry customer emails even when sources are classified. Measure **allowed log attribute schema coverage** and detector findings without storing raw values to calculate them.

### 29.2. Test/staging copies

CI fixtures, screenshots, JUnit XML, DB snapshots, and preview environments may contain production-derived or synthetic data. Require classification/provenance per asset/copy rather than auto-tagging "TEST=PUBLIC."

### 29.3. Backup classification inheritance

Backups inherit source sensitivity matching their content, yet have independent scope/retention/regions. If a source is labeled after a backup was taken, older copies need inventory reconciliation; do not use source-only dashboards to claim backups are classified.

### 29.4. Vendor/third-party

An external processor holds data classified per contract with provenance and recipient categories. When provider internal files cannot be inspected, record **EXTERNAL_COPY_REVIEW_PENDING/UNKNOWN** with owner/evidence rather than counting provider copies as verified.

### 29.5. AI/RAG source lineage

Chunks/embeddings can retain linkable sensitive content. Propagation requires mapping document→chunks→index→prompt/provider; labels do not become PUBLIC just because data is vectorized. RAG corpus classification coverage differs from source document coverage, and prompt delivery needs separate data-sharing controls.

### 29.6. Retention and deletion cannot be measured from class alone

A verified CONFIDENTIAL backup may be retained under an approved DR policy while a DLQ holds expired PII; accurate classification does not prove valid lifecycle execution. Dashboards should display **retention mapping coverage** and **copy cleanup statuses** separately.

## 30. CI/CD and data-quality gates for classification metrics

A metrics system used in release decisions must be tested like a **data product**. If a migration adds a sensitive field while the catalog has not refreshed, the pipeline must detect the coverage gap or restrict the flow per policy.

### 30.1. Build-time checks

- New column/JSON path and API schema diffs.
- New Kafka topic/header schemas.
- New object prefixes/CI artifact stores.
- New enums/risk labels in the taxonomy.
- Missing owner/purpose/retention metadata sources.
- Classification decision source version mismatches.
- New unsafe metric labels or unbounded dimensions.
- Unapproved classification demotions.
- Unit tests for coverage formulas and zero denominators.

### 30.2. Integration checks

- Run isolated catalog + database test snapshots with synthetic assets.
- Create duplicate inventory records and verify deduplication.
- Simulate connector outage; metric status must become PARTIAL.
- Seed UNKNOWN, PROPOSED, DISPUTED, STALE labels; none may count as verified.
- Keep accepted label while changing `schemaFingerprint`; verified drops.
- Build parent→copy inheritance chains; invalidating parent must affect child.
- Add missing field to table; field coverage drops while table label remains.
- Ingest incomplete snapshot; exporter must not overwrite prior data with zero.
- Reconcile SQL KPIs against aggregate gauges/PromQL output.
- Verify report fields contain no raw sensitive values.

### 30.3. Conditional release gates

A new product with an unverified SECRET outbound egress may require blocking/review under classification governance. Conversely, a gap in a public demo fixture may be allowed as a follow-up. **Policy decides critical gates**, rather than hardcoding 100% before every environment deploys.

### 30.4. No-data/error tests

If the collector fails, an expected connector scan is incomplete, or SQL times out, the result must be **NO_VALID_SNAPSHOT/BLOCKED/STALE**, not 0% or 100% coverage. This negative test matters more than many arithmetic checks.

## 31. Trend comparison: clarifying cohorts, time, and inventory churn

### 31.1. Why can ratios drop when the system improves?

Week 1: discovery sees only 100 assets, 90 verified → 90%. Week 2: 100 new shadow assets are found, verified still 90 → 45%. The system **discovered more data**, even though it isn't all classified yet; a lower percentage does not mean the classification team performed worse.

### 31.2. Decomposing changes

~~~text
New denominator = previous eligible
                  + newly discovered
                  + newly in scope
                  - approved removed
                  - approved excluded

New verified = previous verified
               + newly verified
               + reverified stale
               - newly stale/disputed
               - approved removed verified
               + accepted classified new assets
~~~

Groups can overlap if event transitions are unstandardized; production pipelines require mutually exclusive transition codes and reconciliation.

### 31.3. Frozen cohort vs dynamic cohort

- **Frozen cohort:** Tracks the same baseline asset set; measures progress on those assets.
- **Dynamic cohort:** Tracks current inventory; measures current overall coverage.
- **New asset SLA:** Are new assets classified within the approved onboarding window?
- **Critical unknown backlog:** Have new unaddressed high-risk data paths emerged?

Show both frozen and dynamic views when assessing progress rather than picking only the rising curve.

### 31.4. Version breaks

When taxonomy, acceptance criteria, metric units, or risk weights change, insert a **semantic version break** on dashboards. History can be backfilled if versioned evidence and consistent formulas exist, but never silently redraw historical scores.

### 31.5. Input freshness differs from dashboard update time

A UI showing a current `updatedAt` while reading a 3-day-old inventory snapshot is still stale. Display **snapshotAsOf, lastSuccessfulConnectorScan, and metricComputedAt** separately.

## 32. Blind spots of value/content classification

Schema-based classification recognizes **phone_number**, while free-text notes may hold account numbers, images, or medical details. Value/content scanners need risk-based sampling and authorization.

### 32.1. Field-name classification has limits

An **id** column could be a customer ID or a public product ID. A **notes** column can hold multiple classes. Classification requires context, lineage, access, and sometimes restricted content profiling.

### 32.2. Sampling safety

- Scan content only in authorized environments/sources.
- Prefer on-source processing, outputting aggregate findings.
- Do not send raw matching substrings to shared logs/catalogs.
- Do not send PII to unapproved external classifiers.
- Enforce retention/ACLs on scanner artifacts.
- Test with synthetic canaries before enabling on production paths.

### 32.3. Confidence ≠ permission

A 0.98 classifier confidence tagging PUBLIC does not permit auto-sharing if policy requires manual approval. Conversely, low confidence on a high-risk source can trigger a conservative class/review.

### 32.4. Distinguish category discovery from policy classification

A scanner detects an email pattern, yet the actual label may be **PERSONAL_CONTACT** requiring specific masking/retention by business purpose. A multi-category table needs field-level/structured classification rather than a coarse table-wide label when downstream controls need detail.

### 32.5. Errors with data transformations

Hashing, tokenization, aggregation, truncation, embeddings, and de-identification do not automatically make data anonymous. Downgrading classification requires approved evidence on linkability/inference and recipients, not just "no `@` sign left."

## 33. Pseudocode: computing coverage with evidence and uncertainty

~~~text
buildClassificationSnapshot(asOf, requestedScope):
    expectedConnectors = connectorAuthority.expectedSources(requestedScope)
    scans = discovery.collectAtConsistentWatermark(asOf)

    if anyCriticalConnectorMissing(scans, expectedConnectors):
        discoveryStatus = PARTIAL_WITH_COVERAGE_GAPS
    else:
        discoveryStatus = COMPLETE_FOR_KNOWN_SCOPE

    inventory = canonicalizeAndDeduplicate(scans.assets)
    eligible = applyApprovedScopePolicy(inventory, asOf)

    for asset in eligible:
        verdicts = classificationRegistry.decisionsFor(
            asset.canonicalRef, asOf
        )
        resolved = resolveByReviewedAuthority(verdicts)

        if resolved is missing:
            classifyState(asset, UNCLASSIFIED)
            continue

        if resolved has unresolvedConflict:
            classifyState(asset, DISPUTED)
            continue

        if resolved is proposedOnly:
            classifyState(asset, REVIEW_PENDING)
            continue

        if labelUnknownOrTaxonomyInvalid(resolved):
            classifyState(asset, UNKNOWN)
            continue

        if not ownerEvidenceAndGranularityValid(resolved, asset):
            classifyState(asset, REVIEW_PENDING)
            continue

        if schemaOrLineageOrPolicyChanged(asset, resolved):
            classifyState(asset, STALE)
            continue

        if not reviewFreshUnderPolicy(resolved, asOf):
            classifyState(asset, STALE)
            continue

        classifyState(asset, VERIFIED)

    counts = reconcileExclusiveStates(eligible)
    if counts.sum != eligible.size:
        return INVALID_SNAPSHOT

    indicators = {
        labelPresence: ratio(validLabels, eligible.size),
        verified: ratio(verifiedAssets, eligible.size),
        riskWeightedVerified: weightedRatio(
            verifiedAssets, eligible, approvedRiskWeightModel
        ),
        highRiskUnverified: countCriticalUnverified(eligible)
    }

    if eligible.size == 0:
        indicators.coverage = N_A_WITH_DENOMINATOR_ZERO

    validateNoRawSensitiveValuesInMetricsAndReport()
    publishOnlyCompleteReconciledSnapshot(
        indicators, counts, discoveryStatus,
        asOf, metricSpecVersion, limitations
    )
~~~

### 33.1. Exactly one current decision

With multiple classifier sources, resolve the verdict using authority and conflict status. Never take **max(label enum)** or the most recent timestamp arbitrarily; a newer timestamp may come from a less authoritative source.

### 33.2. Inheritance and source invalidation

An inherited CONFIDENTIAL copy is VERIFIED only while its parent/lineage/current transformation remain valid. When the parent becomes stale or data changes, transition children to REVIEW per policy rather than trusting an unchanged tag.

### 33.3. Zero denominator must not compute 0/0

A genuinely empty scope can be N/A; an empty scope from connector failure must be PARTIAL/BLOCKED. **Zero denominator and missing inventory have two different meanings.**

### 33.4. Stale snapshots must not be published as current

A snapshot may still serve historical trends, yet the current dashboard must show STALE_DATA/UNKNOWN. Never overwrite with 0 or raise confidence simply because a producer emits a heartbeat while source scans fail.

## 34. Threat model: flawed KPIs lead to flawed decisions

| Risk | Cause | Mitigation/test |
|---|---|---|
| 100% coverage on incomplete catalog | Shadow assets undiscovered | Expected connectors/asset discovery |
| False 100% when denominator=0 | NULL→100 default | Explicit N/A/health tests |
| UNKNOWN labels counted | Counting non-null labels | Valid taxonomy states |
| Reviewer-only checks miss errors | No accuracy QA | Stratified independent review |
| Default INTERNAL to meet KPI | Incentive pressure | Verified quality gate |
| Stale labels still counted | Schema/lineage changed | Version/fingerprint freshness |
| Duplicate assets skew ratio | Multiple discovery sources | Canonical dedup |
| Asset rename loses lineage | Missing migration mapping | Identity/version review |
| Removing unclassified assets to boost KPI | Silent exclusions | Snapshot deltas/audits |
| Wrong numeric averaging | Averaging team percentages | Sum numerators/sum denominators |
| Lowering risk weights to boost score | Unreviewed weight model | Model versioning/approval |
| Unknown assets given weight=0 | Misclassification risk | Conservative weights/review |
| High-risk gaps hidden by aggregate score | Aggregate masks critical gaps | High-risk veto |
| Sensitive fields unmeasured | Dataset-level unit only | Field-path coverage |
| DLQ/backup copies unmeasured | Source-only tags | Copy/flow inventory |
| Inherited tag wrong after transform | No lineage proof | Propagation tests |
| Category classifier FP | Regex matches public sample | QA precision review |
| Category classifier FN | New identifier format | Synthetic known positives |
| Sample bias inflates accuracy | Reviewing only easy cases | Stratified weighted sampling |
| Production PII copied into metrics | Value-based scanner logs | Metadata-only event contract |
| Metric labels contain customer ID | High-cardinality dimension | Label allowlist |
| No sensor yet no alerts | Missing series = zero | Collector health/absent tests |
| Metric snapshot race | Half inventory/half verdict | Consistent watermark |
| Mismatched taxonomy versions | Old label accepted | Taxonomy compatibility |
| Owner leaves team | Stale approvals | Current owner registry |
| Critical out-of-scope exception endless | No approval expiry | Exception review |
| New unclassified egress | Missing flow discovery | Destination/source policy gate |
| RAG embeddings default PUBLIC | Derived data semantics | Lineage/inference review |
| Misclassification causes missing masking | Class→control drift | Runtime enforcement tests |
| Retention lacks T0 | Label-only policy mapping | Lifecycle completeness metric |
| Deletion not propagated | Missing copy inventory | Per-sink copy status |
| External SaaS uninspectable | Unknown provider copies | Explicit PARTIAL + owner |
| CI artifacts contain PII | Missing test data provenance | CI/test classification gates |
| Report implies compliance | Classification ≠ compliance | Separate claims and evidence |
| Queries/logs leak raw data while computing KPIs | Audit query `SELECT *` | Restricted metadata pipeline |
| Unexplainable KPI | No numerator/denominator in UI | Metric contract review |

### 34.1. Data quality is an indirect security control

Classification drives masking, ACL, retention, and data-sharing behavior. A wrong label can prevent downstream controls from activating. Thus classification coverage/accuracy are **leading indicators**, not proof that controls execute properly.

### 34.2. Do not use KPIs instead of incident investigation

A PUBLIC→SECRET transition may reflect an improved classifier rather than an automatic breach; however, if the data was ever shared externally as PUBLIC, conduct an authorized lineage/recipient review. Metrics trigger triage; they do not confirm exposure without evidence.

### 34.3. Multiple numbers can all be true with different meanings

Asset verified=90%, field verified=72%, flow verified=61%, high-risk weighted=84%, estimated accuracy=unknown. Do not sum or average five numbers into "76.4% compliance." Report each scope/method and critical gaps separately.

## 35. Matrix of 100 Classification coverage (Supplement 2) tests

This suite uses **synthetic inventories/fields/copies, mock discovery connectors, reviewed test verdicts, and fake snapshot times**. No real human data needs to be read to test formulas, aggregation, drift, or metric events. Passing tests yields **PASS_FOR_TESTED_SCOPE**, without implying production coverage/correctness without runtime evidence.

| ID | Scenario | Expected result |
|---|---|---|
| T01 | Canonical asset never discovered | Not automatically counted as classified |
| T02 | DB crawler and cloud inventory see same table | Deduplicated to one asset |
| T03 | New Kafka topic appears outside catalog | Denominator updates/coverage gap |
| T04 | New DLQ stores original messages | Copy asset/flow review |
| T05 | New S3 bucket lacks classification | New unknown in-scope asset |
| T06 | Cloud archive connector has not run | Overall PARTIAL, not 100% |
| T07 | Connector returns empty due to auth failure | NO_VALID_SNAPSHOT |
| T08 | Expected connector removed from config without review | Discovery contract drift |
| T09 | Asset renamed and loses ref mapping | Migration/reconciliation review |
| T10 | Asset excluded without owner/reason/expiry | Exclusion rejected |
| T11 | Asset has NULL label | NOT_VERIFIED |
| T12 | Label string UNKNOWN | NOT_VERIFIED |
| T13 | Label string UNCLASSIFIED | NOT_VERIFIED |
| T14 | Auto scanner proposed label unaccepted | REVIEW_PENDING, not verified |
| T15 | Accepted label with valid evidence/reviewer | VERIFIED if other conditions met |
| T16 | Label code not in current taxonomy | Invalid verdict |
| T17 | Decision sources conflict | DISPUTED, not verified |
| T18 | Accepted decision lacks evidence ref | NOT_VERIFIED |
| T19 | Accepted decision lacks required owner/reviewer | NOT_VERIFIED |
| T20 | Unapproved label demotion | Restricted review |
| T21 | Eligible=100, verified=80 | Verified coverage=80% |
| T22 | Eligible=0 genuinely due to empty scope | N/A, not 100% |
| T23 | Eligible=0 due to connector failure | BLOCKED/PARTIAL |
| T24 | LEFT JOIN missing verdict produces SQL NULL | Counted as unverified |
| T25 | Duplicate verdict events | One resolved verdict per asset |
| T26 | Missing label count miscomputed due to NULL | State reconciliation test |
| T27 | Accepted 80/100, 10 go stale | Verified-current drops accurately |
| T28 | 100 new assets discovered, none classified | Dynamic cohort coverage drops |
| T29 | Approved removal of unclassified asset | Delta report, not silently hidden |
| T30 | 2 teams 1/1 and 10/100 verified | Global = 11/101, not 55% average |
| T31 | Six-asset weighted example | Weighted=13/31≈41.9% |
| T32 | Unknown `riskWeight=0` from source | Reject/assign conservative review |
| T33 | Negative risk weight | Schema validation fails |
| T34 | Risk weight model version changes | Trend semantic break |
| T35 | 1 high-risk unverified asset, overall 99% | Critical veto signal |
| T36 | New external SECRET flow unclassified | Gate/review |
| T37 | Volume weight too large, overwhelms class | Governance model review |
| T38 | Group weighted numerator NULL when 0 verified | COALESCE to zero |
| T39 | Weighted denominator zero | N/A |
| T40 | Team lowers weights to boost KPI | Approval/version drift |
| T41 | Table schema fingerprint changes | Existing label STALE/review |
| T42 | `secondary_email` field added to table | Field coverage drops/review |
| T43 | `reviewDueAt` past cutoff | Not verified-current |
| T44 | `reviewDueAt` NULL without exemption rule | NOT_VERIFIED/REVIEW |
| T45 | Taxonomy version changes level semantics | Re-evaluate verdict |
| T46 | New content scanner model | Detector drift/QA |
| T47 | Wrong PUBLIC label on fake SECRET value | False-negative finding |
| T48 | Overly high SECRET label on public content | False-positive finding |
| T49 | Risk-stratified sample without weight adjustment | No unjustified population accuracy |
| T50 | Reviewer disagreement/appeal pending | DISPUTED evidence |
| T51 | Source dataset verified yet field path UNKNOWN | Field coverage not 100% |
| T52 | Nested JSON array new property | New path in denominator |
| T53 | Unstructured PDF source has only table label | Document-level coverage gap |
| T54 | Source→Kafka topic inheritance valid | Verified with lineage if policy permits |
| T55 | Parent label stale while child cached accepted | Child invalidated/review |
| T56 | Join of email + location/timestamp | Combined class re-evaluation |
| T57 | Approved de-identification aggregate | Reclassify only with evidence |
| T58 | Stable hashed `customerRef` called PUBLIC | Linkability review |
| T59 | RAG embedding copy lacks source lineage | Copy coverage gap |
| T60 | DLQ copy label valid but retention rule missing | Class can pass, lifecycle metric fails |
| T61 | SQL `COUNT(is_verified)` includes FALSE | Regression test catches overcount |
| T62 | SQL LEFT JOIN drops orphan verdicts | Inventory count preserved |
| T63 | Snapshot inventory T1, verdict T2 | Watermark/reconciliation FAIL |
| T64 | State totals > eligible due to overlapping flags | Reject published snapshot |
| T65 | Snapshot has 100 assets yet metrics report 0 on error | Keep stale snapshot + health alert |
| T66 | Gauge states unclassified/stale absent | Export zero for states / test no-series |
| T67 | Classification count drops on stale recheck | Gauge, not Counter |
| T68 | PromQL denominator=0 | N/A/no-data handling |
| T69 | Metric label contains synthetic customer email | Reject/sanitize unsafe label |
| T70 | Cardinality explodes from raw object paths | Label allowlist/rate limit |
| T71 | Alert rule name differs from exporter series | Rule integration test FAIL |
| T72 | Discovery heartbeat OK yet scan failed | Snapshot freshness still stale |
| T73 | Sensor target completely missing | absent/up/expected source alert |
| T74 | Classification coverage drops from new assets | Cohort decomposition |
| T75 | Coverage drops from stale decisions | Freshness backlog assignment |
| T76 | Exception suppresses all unknown flows | Policy suppression rejected |
| T77 | Exclusion approval expired | Reopen scope review |
| T78 | Critical missing label alert suppressed by global 99% | Veto rule still fires |
| T79 | Unsafe email in alert annotation | Sanitization FAIL |
| T80 | Metric spec version changed without chart marker | Trend comparability failure |
| T81 | CI screenshot includes production-like PII fixture | Test data classification/provenance |
| T82 | JUnit XML report holds fake secret accepted credential | QA artifact policy |
| T83 | Backup holds old CONFIDENTIAL rows | Copy inherits sensitivity |
| T84 | Object version older than source label update | Version-aware copy review |
| T85 | New SaaS subprocessor retains copy | Recipient/copy inventory gap |
| T86 | Vendor only ACKs classification update | Not verified downstream propagation |
| T87 | Logs/APM trace baggage contains email | Classification/field-contract gap |
| T88 | BI raw Parquet staging despite aggregate report | Raw copy classification needed |
| T89 | Restore creates new copy in another region | Snapshot/copy inventory delta |
| T90 | Marketing flow has accurate label but wrong purpose | Separate purpose control fails |
| T91 | JSON report: verified 780 + stale 140 + missing 60 + unknown 20 | Totals 1,000 |
| T92 | JSON label presence claims 920 | Verified + stale = 920 |
| T93 | JSON verified 780/1000 | Exactly 78% |
| T94 | Source connectors 6/7 healthy | PARTIAL_WITH_DISCOVERY_GAP |
| T95 | Snapshot asOf T while metric computed T+3 days | Report stale context |
| T96 | Accuracy sample 2/80 critical errors | Findings only; no naive population estimate |
| T97 | 99 low-risk tests pass, 1 high-risk unlabeled external flow | Gate/review remains |
| T98 | Tester lacks permission to inspect actual copy | UNKNOWN, not verified |
| T99 | Report uses latest taxonomy to rewrite old decisions | Audit temporal correctness FAIL |
| T100 | Asset coverage PASS, field/copy/flow UNKNOWN | Overall PARTIAL with owner |

### 35.1. Test groups and clear outcomes

- **T01–T10:** Inventory discovery, dedup, expected connectors, and exclusions.
- **T11–T20:** Label states, taxonomy, provenance, conflicts, and reviewer acceptance.
- **T21–T30:** Arithmetic, numerator/denominator, NULL, zero, cohorts, and averaging.
- **T31–T40:** Risk weights, veto rules, model governance.
- **T41–T50:** Freshness, drift, accuracy, sampling, and disputes.
- **T51–T60:** Field/flow/copy lineage, inheritance, transformations.
- **T61–T70:** SQL reconciliation, gauges/PromQL, cardinality, and safe telemetry.
- **T71–T80:** Alerting, discovery health, exceptions, and versioned trends.
- **T81–T90:** Test/backup/vendor/log/BI/restore copies and purpose separation.
- **T91–T100:** Evidence consistency, limitations, quality uncertainty.

### 35.2. A test needs both positive and negative controls

For example, T12 checks that UNKNOWN is not verified. Include in the same snapshot an ACCEPTED asset with valid evidence to confirm the metric pipeline works; if all assets return null because a connector is down, the result is BLOCKED/INVALID_SNAPSHOT, not a simple PASS.

### 35.3. Test actual published series

A passing SQL query does not guarantee PromQL/metric gauges are right. In an isolated test pipeline, verify real exporter labels, schema versions, snapshot age, and alert rule evaluation; avoid faking source reports purely through unit tests.

### 35.4. Do not proliferate data while testing

Generate fake assets/copies, field paths, and synthetic labels; never pull raw production customer tables into CI. A field containing a fake test marker still has a lifecycle; failure reports record only safe `assetRef`, state, source, and reason.

### 35.5. One hundred tests do not prove world completeness

With shadow services, vendor backups, and user downloads outside the inventory, coverage has unknowns. Explicitly state **which connectors were tested, timeline, scope, denominator, status, and owner**, rather than writing "100% enterprise data classification" from test-only fixtures.

## 36. Runbooks: responding when Classification coverage looks suspicious

A coverage alert should not automatically trigger data deletion or grant broad access to the monitoring team. Classify it as **metric correctness, inventory/discovery gap, classification quality, critical exposure risk, or evidence uncertainty**.

### 36.1. Runbook A — Coverage suddenly jumps from 80% to 100%

1. Verify `metric_spec_version`, denominator, `snapshotRef`, and source timestamps.
2. Check connector health: did any crawler stop discovering assets?
3. Compare inventory deltas: new, removed, renamed, approved excludes.
4. Check SQL JOINs, NULL handling, and state totals; avoid `COUNT(Boolean)`.
5. Check whether default INTERNAL/UNKNOWN labels started counting as accepted.
6. Verify a synthetic known-unverified asset still appears in the denominator.
7. Check whether scope filters, risk weights, or cohort selection changed.
8. If the snapshot is flawed, mark INVALID/STALE and do not publish 100%.
9. Fix the pipeline and backfill if sufficient versioned evidence exists.
10. Report root cause, affected versions, and owner/limitations.

### 36.2. Runbook B — Coverage drops because discovery found many new assets

1. Distinguish denominator growth from numerator drops due to stale labels.
2. Identify newly discovered sources/regions/accounts and estimated data categories.
3. Run dedup/canonical identity to avoid counting duplicate assets.
4. Verify source scanners remain healthy and are not scanning out-of-scope illegally.
5. Assign data owners and approved classification review workflows.
6. Prioritize external/raw PII/SECRET paths by risk rather than blind FIFO.
7. Apply conservative classes and restrict sensitive flows where policy requires.
8. Track approved onboarding/review SLAs.
9. Report dynamic cohort drop separately from frozen cohort progress.
10. Do not remove new assets from the catalog just to restore the KPI.

### 36.3. Runbook C — A field containing PII is labeled PUBLIC

1. Triage the misclassification event from scanner/QA/incident within authorized scope.
2. Restrict unreviewed routes/exports/recipients per classification policy.
3. Inspect source rules/models/taxonomies, reviewer, and prior evidence.
4. Do not copy raw emails/notes into metrics or incident tickets.
5. Identify impacted scope: APIs, DB views, caches, queues/DLQs, logs, BI, RAG, vendors.
6. Assess whether actual unauthorized processing/transfer occurred or only potential exposure.
7. Assign accurate current classification per authority, preserving decision history.
8. Sync downstream masking/ABAC/DLP/retention/egress policies.
9. Run synthetic regressions and targeted high-risk sampling.
10. Report **misclassification corrected** separately from remediation of older copies.

### 36.4. Runbook D — Inherited label while parent changed

1. Identify source parent verdict, `lineageRef`, and transformation.
2. Check children: Kafka topics, ETL outputs, BI, backups, object versions, AI chunks.
3. Mark derived decisions STALE when dependencies become invalid.
4. Do not auto-assign PUBLIC to copies that lost provenance.
5. Re-evaluate class, recipient purpose, and transformation evidence.
6. Block unapproved demotions; apply temporary conservative class if policy permits.
7. Update lineage versions and downstream control mappings.
8. Inspect partial cases, multi-source joins, and schema-changed transformations.
9. Re-run field/flow/copy coverage tests.
10. Report impacted scope and known unknown copies.

### 36.5. Runbook E — Discovery connector stopped while dashboard stays green

1. Inspect expected connector inventory and last successful scan.
2. Check auth/permissions, schema parsers, rate limits, and collector health.
3. Mark **PARTIAL/STALE**, never treating zero new assets as full coverage.
4. Do not enable full data dumps just to restore visibility.
5. Run an isolated synthetic source/known-positive scan.
6. Compare pre- and post-outage snapshots to identify missed assets.
7. Reconcile canonical refs, dedup, and verdict invalidation.
8. Add absent/heartbeat/scan-success alerts with an owner.
9. Review high-risk operations during the blind window per authority.
10. Close only when scans/evidence pass within known scope, without claiming world completeness.

### 36.6. Runbook F — Risk-weighted coverage rises while high-risk backlog grows

1. Check `risk_weight_model_version` and tier assignments.
2. Review model/weight changes with governance.
3. Reconcile high-risk unverified absolute counts and source paths.
4. Check whether unknown weights were zeroed or suppressed.
5. Check group numerators/denominators and SQL `SUM FILTER` NULL handling.
6. Separate missing vs stale vs disputed high-risk cases.
7. Review external SECRET/PII flows needing a critical veto.
8. Prioritize remediation by exposure/persistence/recipient, not just ratio.
9. Add an independent high-risk gap alert.
10. Report weighted percentage alongside critical backlog and model assumptions.

### 36.7. Runbook G — Old label remains verified after schema migration

1. Identify table/column/copy versions and `sourceFingerprint`.
2. Check whether CI schema diffs triggered classification rechecks.
3. Revoke `VERIFIED_CURRENT` if current policy requires re-evaluation.
4. Add new field paths to the denominator.
5. Reconcile against current taxonomy and reviewer authority.
6. Run controlled synthetic content detection/owner review when needed.
7. Sync serializer/masking/retention/egress mappings.
8. Check shadow materialized views and downstream copies.
9. Add schema drift and `reviewDueAt` boundary tests.
10. Close with scope, sample quality, and rollout status.

### 36.8. Runbook H — CI artifact or vendor copy lacks classification

1. Confirm the new asset/copy in inventory, source lineage, and data class.
2. Check test data provenance for production-derived data or credentials.
3. If a real secret leaked, trigger revoke/rotate per incident workflow.
4. Do not pull raw artifacts/vendor data into the shared dashboard to classify.
5. Restrict permissions/recipients per policy while class is unclear.
6. Classify source/copy appropriately and update owner/retention registries.
7. Check artifact retention/backups/regions/subprocessors.
8. Use synthetic fixtures in QA to test pipelines.
9. Record UNKNOWN if vendor internal copies are unobservable.
10. Report coverage on known copies and limitations rather than marking external providers verified.

### 36.9. Runbook I — Data-quality sampler detects high mislabeling

1. Confirm sampling design, strata, and reviewer protocol.
2. Separate critical false negatives from overly restrictive false positives.
3. Do not infer population error rates from oversampled high-risk cases without weighting.
4. Check new classifier model/rule versions and confidence thresholds.
5. Inspect training/test data provenance and privacy authorization for ML scanners.
6. Assign independent reviewers for contentious findings.
7. Adjust acceptance gates and run targeted reclassification.
8. Prioritize source/recipient paths with real enforcement impact.
9. Run holdout synthetic cases and reviewed sample regressions.
10. Report coverage vs accuracy separately; state confidence/limitations.

### 36.10. Runbook J — Operator asks to "delete UNKNOWNs to turn KPI green"

1. Reject classification/scope changes lacking evidence/approval.
2. Explain that UNKNOWN is a governance state, not data marked for deletion.
3. Verify whether the asset is still active/in scope and check preservation/retention obligations.
4. Assign a data owner and review classification in priority order.
5. Never purge production rows, backups, or legal-hold content merely to shrink the denominator.
6. Restrict processing of unknown-sensitive flows if policy requires.
7. Mark out-of-scope only with explicit policy, owner, rationale, and expiry.
8. Separate governance KPIs from lifecycle disposition.
9. Measure honest backlog reduction via accepted verdicts, not deleting records.
10. Escalate the incentive issue and log a metric-contract review.

### 36.11. Runbook conclusions must be scoped

> Inventory snapshot V118 has 1,000 known in-scope assets, 780 verified-current labels (78%), and 220 unverified. One of seven expected discovery connectors is unhealthy and several external copies remain uninspected; therefore this represents **coverage on known inventory**, overall **PARTIAL**. We lack sufficient evidence to conclude all enterprise data is properly classified or that masking/retention controls are enforced.

## 37. Case study: classification KPIs for a multi-tenant booking platform

**Hypothetical architecture:** Spring Boot booking API, PostgreSQL, Kafka outbox/retry/DLQ, Redis, object storage, BI warehouse, AI/RAG support search, monitoring logs/APM, and notification SaaS. Data includes booking/customer records, contact fields, support notes, events, audit metadata, and test artifacts.

### 37.1. Data-flow map

~~~mermaid
flowchart LR
    A["PostgreSQL booking/customer"] --> B["Spring Boot API"]
    A --> C["Outbox/CDC"]
    C --> D["Kafka main topics"]
    D --> E["Retry/DLQ"]
    D --> F["Notification vendor"]
    A --> G["BI staging/aggregate"]
    A --> H["Backups/replicas"]
    B --> I["Redis/cache and exports"]
    B --> J["Logs/APM"]
    A --> K["Support RAG/documents"]
    K --> L["Vector store/provider"]
    M["Discovery/canonical inventory"] --> N["Classification metric evaluator"]
    A --> M
    D --> M
    E --> M
    G --> M
    H --> M
    J --> M
    K --> M
    L --> M
    O["Owner, taxonomy, purpose and lineage"] --> N
    N --> P["Safe dashboard/QA alerts"]
~~~

### 37.2. Synthetic asset set (units are illustrative only)

| Simulated ref | Kind | Risk weight | Current label | Verdict |
|---|---|---:|---|---|
| booking.table | Table | 8 | CONFIDENTIAL | VERIFIED |
| booking.status | Column | 2 | INTERNAL | VERIFIED |
| customer.email | Column | 9 | PERSONAL_CONTACT | VERIFIED |
| customer.secondary_email | Column | 9 | UNKNOWN | UNCLASSIFIED |
| support.notes | Field | 10 | CONFIDENTIAL | STALE |
| booking.events | Topic | 6 | CONFIDENTIAL | VERIFIED |
| reminder.retry | Topic | 8 | PERSONAL_CONTACT | VERIFIED |
| reminder.dlq | Topic | 9 | UNKNOWN | DISPUTED |
| customer.csv.exports | File set | 10 | INTERNAL | REVIEW_PENDING |
| monitoring.traces | Log stream | 8 | INTERNAL | VERIFIED |
| booking.backup | Backup | 9 | CONFIDENTIAL | VERIFIED |
| support.vector | Index | 9 | UNCLASSIFIED | UNCLASSIFIED |

**Note:** This table **mixes assetKinds to illustrate a risk inventory**; it does not replace per-layer field-level/asset-level KPIs. When computing a ratio, explicitly use **one scope/measurement unit = canonical resource entries in the synthetic set** and do not assume tables/fields/topics carry equivalent meaning beyond the published count.

### 37.3. Unweighted and weighted calculations

There are **12 resources**, **7 VERIFIED** (booking.table, booking.status, customer.email, booking.events, reminder.retry, monitoring.traces, booking.backup):

~~~text
Verified resource coverage = 7 / 12 = 58.33%

Total risk weight =
  8 + 2 + 9 + 9 + 10 + 6 + 8 + 9 + 10 + 8 + 9 + 9
= 97

Verified risk weight =
  8 + 2 + 9 + 6 + 8 + 8 + 9
= 50

Risk-weighted verified coverage =
  50 / 97 ≈ 51.55%

Unverified resource count = 5
Risk weight unverified = 47
~~~

Weights/labels are simulated. Do not treat this ratio as "percentage of data safe," as value accuracy, enforcement, and out-of-inventory discovery have not been evaluated.

### 37.4. First failure scenario

A developer adds **secondary_email** to the Customer entity while the booking table is already labeled CONFIDENTIAL. An asset-only dashboard stays unchanged, yet field-level coverage drops. Correct action:
1. Discovery schema diff creates a new `fieldRef`.
2. Label absent/UNKNOWN; status `REVIEW_REQUIRED`.
3. Field-level denominator increases without increasing verified.
4. Field owner/classifier reviews using synthetic evidence.
5. After acceptance and downstream contract checks, transition to VERIFIED.
6. Track masking/export/retention mappings separately.

### 37.5. Second failure scenario

The Kafka DLQ holds original contact payloads yet inherited PUBLIC from a misconfigured message wrapper. Reviewers spot a conflict between source PERSONAL_CONTACT and copy PUBLIC. Correct action:
- Mark the copy DISPUTED; exclude from verified.
- Block/restrict unauthorized consumer access per policy.
- Re-evaluate source→DLQ lineage + data categories/retention.
- Test schema keys/headers/values and historical replay.
- Report per-copy classification rather than assuming source verdicts prove downstream state.

### 37.6. Third failure scenario

An object export carries label INTERNAL yet contains raw customer notes. A risk-weighted metric checking only `LABEL_PRESENT` would count it covered; **verified criteria** require independent acceptance and critical misclassification review. Once validated wrong, exclude from VERIFIED and open a high-priority risk ticket.

### 37.7. Fourth failure scenario: missing connector

The cloud archive connector goes down, missing 200 new objects. The rate over known resources might rise because 3 resources were reviewed, yet overall status = **PARTIAL_DISCOVERY**. The dashboard must note the connector gap rather than estimating hidden objects as zero.

### 37.8. Testing the pipeline with synthetic metadata

~~~mermaid
sequenceDiagram
    participant QA as Test suite
    participant Disc as Discovery mocks
    participant Cat as Catalog snapshot
    participant Ver as Classification verdicts
    participant Calc as Coverage calculator
    participant Met as Prometheus exporter
    participant Review as Governance reviewer

    QA->>Disc: Seed 12 synthetic resources
    Disc->>Cat: Canonical inventory at T
    QA->>Ver: Seed accepted/stale/disputed/unknown verdicts
    QA->>Calc: Evaluate current policy and version
    Calc->>Ver: Resolve current decisions
    Calc->>Cat: Reconcile in-scope denominator
    Calc-->>QA: 7 verified / 12 eligible
    Calc->>Met: Publish low-cardinality aggregate gauges
    QA->>Met: Assert count and snapshot labels
    QA->>Disc: Simulate connector outage
    Calc->>Review: Report PARTIAL discovery and owner
~~~

### 37.9. How do metrics change after remediation?

Suppose the source owner verifies `secondary_email`, `support.notes`, and `reminder.dlq`; 3 assets transition to VERIFIED with no asset/weight changes:

~~~text
Verified resources: 7 + 3 = 10
Eligible resources: 12
Resource verified coverage: 10 / 12 = 83.33%

Added verified risk weight: 9 + 10 + 9 = 28
Weighted verified: (50 + 28) / 97 = 78 / 97 ≈ 80.41%

Remaining unverified: customer.csv.exports, support.vector
High-risk gaps still exist.
~~~

This improves classification decision status, **without proving** old DLQ events were purged, CSV exports are masked, or RAG ACLs are right. Release reviews must inspect those corresponding metrics.

### 37.10. Final report does not rely on a single score

~~~json
{
  "caseRef": "booking-classification-metrics-demo",
  "snapshot": "synthetic-snapshot-v2",
  "metricSpecVersion": 2,
  "unit": "CANONICAL_RESOURCE_ENTRY",
  "knownEligible": 12,
  "verifiedBefore": 7,
  "verifiedAfter": 10,
  "riskWeightModel": "TEST_WEIGHTS_V1",
  "weightedPctBefore": 51.55,
  "weightedPctAfter": 80.41,
  "fieldCoverage": "PARTIAL_NOT_FULLY_ASSESSED",
  "flowCopyCoverage": "PARTIAL",
  "connectorHealth": "ONE_ARCHIVE_SOURCE_UNHEALTHY",
  "externalVendorCopies": "UNKNOWN",
  "controlEnforcement": "NOT_ASSESSED_BY_THIS_METRIC",
  "overallAssurance": "PARTIAL_WITH_OWNER",
  "rawPersonalValuesStored": false
}
~~~

### 37.11. Two questions for the governance group

- Is **new unknown data** appearing outside the catalog?
- Does **known data** carry accurate current classifications, and do downstream copies have complete owner/purpose/retention policies?

The first belongs to discovery, the second to classification quality/propagation; neither can be inferred from the other.

## 38. KPIs and SLIs for the classification coverage program

| Metric | How it is measured | Limitations/conditions |
|---|---|---|
| Inventory known coverage | Discovered expected sources/assets | External shadow areas may be unknown |
| Connector health | Healthy/expected connectors, scan ages | Heartbeat alone is insufficient |
| Label presence | Valid label codes / known eligible | Does not reflect accuracy |
| Verified-current coverage | Accepted fresh valid / known eligible | Needs evidence/owner/version |
| Field-level coverage | Verified field paths / required field paths | Unstructured needs another unit |
| Flow-level coverage | Verified source→sink edges / known edges | Unknown flow discovery |
| Copy-level coverage | Verified copies / known copies | Vendor/backup limitations |
| Risk-weighted coverage | Weighted verified / weighted eligible | Weight model review |
| Critical unverified count | Count of critical gaps | Policy-dependent gating |
| Stale label age | Time since revalidation due | Event-driven triggers still matter |
| Taxonomy conflict backlog | Disputed decisions count/age | Reviewer authority |
| Underclassification findings | High-impact mislabels in QA sample | Sampling bias |
| Sample accuracy | Reviewed correct / reviewed sample | Cannot automatically globalize |
| Reclassification throughput | Accepted decisions over interval | Avoid incentives to mis-approve |
| New asset classification lead time | First seen → accepted verdict | Scope/purpose SLO |
| Verified lineage propagation | Current child/parent verdicts | Depends on transformations |
| Masking control coverage | Runtime masked sensitive fields | Separate metric |
| Purpose mapping coverage | Approved purposes / required flows | Separate metric |
| Retention mapping coverage | Copies with approved lifecycle policy | Separate metric |
| Known unknown-copy backlog | Copies lacking evidence | Discovery incompleteness |
| Safe telemetry conformance | No unapproved labels/PII in metrics | Needs real tests |
| Snapshot quality | Reconciliation + timestamp freshness | Missing source status |
| Exclusion governance | Approved/in-date scope exclusions | Prevent denominator gaming |

### 38.1. SLOs must carry a version and data owner

For example, "100% current verified on critical datasets before production sharing" may be an enterprise policy, yet does not apply blindly to every situation/contract. Record risk class, scope, deadline, and exception workflow.

### 38.2. Metrics when a source lacks data

If an `assetKind` has no data because the collector is down, do not display 100% or 0% as performance. Display N/A/STALE/PARTIAL and alert on source health.

### 38.3. Trends must explain root causes

A ratio drop from expanded discovery can be an inventory success; a ratio rise from deleting unclassified assets is a governance warning. Charts need new/removed/stale/reverified deltas and policy version markers.

### 38.4. Severity matters more than average score

One unclassified SECRET external flow can be more severe than 300 unreviewed test fixtures. Never use overall averages to auto-approve all data flows.

### 38.5. Auditors need different evidence than dashboards

Dashboards aggregate for operations; auditors may need restricted snapshots, versioned verdicts, owner decisions, QA samples, exceptions, connector gaps, and traceability. Never put raw customer content into reports just to create "evidence."

## 39. Fifty common mistakes when measuring Classification coverage

1. **Publishing 100% without stating whether the denominator is known assets or the whole system.**
2. **Counting only assets in the catalog and ignoring undiscovered shadow copies.**
3. **Counting UNKNOWN/UNCLASSIFIED labels as classified.**
4. **Treating a default INTERNAL label as reviewed and accurate.**
5. **Treating a scanner's PROPOSED label as accepted without policy.**
6. **Treating owner review as absolute proof a label is error-free.**
7. **Keeping VERIFIED after schema additions or content drift.**
8. **Omitting classification freshness and `reviewDueAt`.**
9. **Changing the taxonomy without versioning verdicts and reports.**
10. **Taking the decision with the latest timestamp regardless of authority/conflict.**
11. **Failing to deduplicate assets observed by multiple crawlers.**
12. **Counting the same table across two regions twice without defining the copy unit.**
13. **Dropping missing sources from the denominator when connectors fail.**
14. **Turning denominator=0 into 100%.**
15. **Reporting zero unclassified when the scanner is offline, and calling it green.**
16. **Using SQL `COUNT(Boolean)` to count TRUEs.**
17. **Using `LEFT JOIN` NULL then `NOT verified`, dropping assets from the backlog.**
18. **Averaging team percentages instead of summing numerators/denominators.**
19. **Comparing trends when one period measured tables and the next measured columns.**
20. **Omitting source `snapshotAsOf` and metric spec version.**
21. **Deleting unclassified assets from the catalog to raise KPIs.**
22. **Assigning out-of-scope without owner/expiry/approval.**
23. **Setting unknown asset risk weights to zero.**
24. **Arbitrarily lowering weights to make weighted coverage rise.**
25. **Ignoring critical unverified path alerts because overall >95%.**
26. **Equating volume-based weighting with actual sensitivity.**
27. **Assuming a labeled table covers all nested JSON fields.**
28. **Skipping Kafka headers, retry/DLQ, and consumer flows.**
29. **Assuming source classification applies unchanged to all backups/vendor copies.**
30. **Failing to invalidate inherited labels when source/lineage changes.**
31. **Joining multiple sources and taking the lowest label as the result.**
32. **Downgrading class after hashing or embedding without a linkability review.**
33. **Assuming small-group aggregates are automatically anonymous.**
34. **Inferring labels from filenames/column names without quality checks.**
35. **Storing raw PII samples in metadata catalogs/metric labels.**
36. **Using customer emails or exact asset paths as Prometheus labels.**
37. **Exposing a Counter for current classified asset counts that can never drop.**
38. **Failing to test absent series and exporter name/label drift.**
39. **Publishing a partial snapshot as complete when pipeline scans fail.**
40. **Failing to reconcile state counts against the eligible denominator.**
41. **Selecting only easy assets in review samples to report high accuracy.**
42. **Extrapolating enterprise false-negative rates from 20 synthetic cases.**
43. **Omitting confidence/limitations of stratified sampling.**
44. **Skipping schema-change and field-level regression tests before merge.**
45. **Having no owner for disconnected sources or disputed verdicts.**
46. **Equating classification coverage with active masking/RBAC/DLP.**
47. **Equating verified classification with mapped retention and proper deletion.**
48. **Claiming legal/privacy compliance from a single metric.**
49. **Closing an incident once a label is fixed without assessing historical copies.**
50. **Using pretty KPIs instead of real inventory/quality reviews.**

### 39.1. KPIs are easily gamed without quality controls

Rewarding teams solely on label presence leads to mass-filling INTERNAL. Verified-current criteria, accuracy sampling, critical false negatives, and reviewer acceptance reduce incentive gaming.

### 39.2. An accurate label is still not enough

Customer email is accurately labeled PERSONAL_CONTACT, yet the BI export lacks an approved purpose, the DLQ lacks retention, and the RAG index lacks ACLs. Classification coverage can be 100% on these assets while business/security controls still fail. Report separately.

### 39.3. The denominator is part of the policy

Who decides which assets enter or leave the denominator effectively controls the KPI. Every scope change requires versioning, review, and auditing — not just editing a SQL filter.

## 40. Practical exercises: building trustworthy Classification coverage metrics

**Context:** A multi-tenant Spring Boot team runs PostgreSQL, Kafka, Redis, object storage, BI, backups, CI artifacts, RAG/AI, and SaaS vendors. Their data catalog currently counts only table tags. Your task is to build the **Supplement 2 metrics suite** based on sourced snapshots, label quality checks, and explicit limitations.

### Exercise 1 — Define two types of coverage

Write metric contracts for label presence and verified-current. List UNKNOWN, PROPOSED, STALE, and DISPUTED label states and how they affect the numerator.

### Exercise 2 — Design the denominator

Define eligible canonical assets and out-of-scope approvals. Explain when denominator=0 is N/A vs discovery failure.

### Exercise 3 — Inventory discovery

Design data feeds for PostgreSQL schemas, Kafka topics/DLQs, S3 buckets/exports, log collectors, BI, test/CI, RAG, and vendor recipients. Attach owners and scan health.

### Exercise 4 — Deduplicate catalog sources

Use synthetic records to simulate one asset seen by two scanners; construct canonical identity, avoid double-counting, and retain provenance from each source.

### Exercise 5 — State machine

Diagram transitions DISCOVERED → PROPOSED → VERIFIED → STALE/DISPUTED → REVERIFIED. Test policy changes and label demotion reviews.

### Exercise 6 — Field-level paths

A table has 7 fields; one new nested contact field is UNKNOWN. Calculate asset coverage and field coverage separately, explaining why one does not change the other.

### Exercise 7 — Copy-level classification

Trace a PERSONAL_CONTACT source through Kafka main, retry, DLQ, APM logs, and vendor. Determine which copies have valid inherited labels and which require independent review.

### Exercise 8 — Risk weights

Using the six synthetic assets in Section 8, verify 4/6 and 13/31. Create a case with 1 high-risk unverified asset out of 500 total assets and decide whether a veto signal fires.

### Exercise 9 — SQL coverage

Write a PostgreSQL query with `LEFT JOIN` inventory/verdict, `COUNT FILTER`, and `COALESCE`. Test that an asset without a verdict does not vanish from the denominator or NOT_VERIFIED group.

### Exercise 10 — Weighted SQL

Add `riskWeight`; use `SUM FILTER`, `NULLIF`, and an approved weight model version. Test 0 verified items and zero denominator.

### Exercise 11 — Snapshot reconciliation

Seed 100 synthetic assets where state aggregates sum to 102 because STALE and DISPUTED were double-counted. Design validation to reject incomplete/invalid snapshots.

### Exercise 12 — Label freshness

Introduce a new `schemaFingerprint` and expired `reviewDueAt`; verify current verified drops while historical decisions remain for audit.

### Exercise 13 — Taxonomy migration

Rename/redefine INTERNAL/CONFIDENTIAL classes. Create a compatibility map and reclassification workflow without silently treating old labels as perpetually valid.

### Exercise 14 — Prometheus gauges

Use aggregate gauges verified/unclassified/stale/disputed and an authoritative denominator. Ensure no raw source IDs or emails enter labels.

### Exercise 15 — No-data/absent series

Simulate an exporter omitting `verified=0`, then stop the collector. Test PromQL and alert rules so missing series never become meaningful 0% or 100%.

### Exercise 16 — Alert rules

Design alerts for high-risk unknown outbound flows, stale snapshots, downed connectors, drastic coverage drops, and approved exclusion expiries. Assign owners/runbooks.

### Exercise 17 — Risk-stratified QA

Create a synthetic reference sample across PUBLIC, INTERNAL, PERSONAL, and SECRET. Compute sample accepted accuracy and explain why oversampling SECRET prevents inferring population accuracy via raw averages.

### Exercise 18 — False negatives in free text

A `notes` column has a non-sensitive name yet contains a synthetic contact marker. Design a restricted on-source scan and safe evidence without sending raw samples into metrics.

### Exercise 19 — Lineage invalidation

Change the source label/taxonomy version and verify inherited verdicts on Kafka retry/DLQ/BI copies are re-evaluated per policy. Test transformation-approved class reduction.

### Exercise 20 — Cohort trends

Week 1 has 90/100 verified; Week 2 discovers 100 more assets. Compute dynamic 90/200 and frozen 90/100; explain why the two numbers do not contradict each other.

### Exercise 21 — Owner backlog

Assign unclassified/stale/disputed assets to data owners with severity-based SLAs and exclusion review/expiry. Build a priority queue rather than FIFO.

### Exercise 22 — Classification vs controls

A dataset is verified CONFIDENTIAL while caches and BI exports leak raw emails. Define separate masking/access/sharing metrics and explain why classification does not prove runtime enforcement.

### Exercise 23 — Data retention mapping

Build a classification/copy registry for logs, DLQ, exports, backups, and vendors; check owner/purpose/T0/retention mappings. Do not call classification coverage "verified copy deletion."

### Exercise 24 — End-to-end 100-case plan

Select at least 30 from T01–T100, including critical cases on zero denominator, SQL NULL, missing connectors, inherited stale, new fields, risk weights, sampling bias, PromQL missing series, PII in metric labels, and unknown backups/vendors. Record environment, versions, and expected evidence.

### Exercise 25 — Governance acceptance memo

Write a memo stating scope, metric spec version, taxonomy, denominator/numerator, connector health, current verified/label presence, risk-weight model, high-risk gaps, QA samples, snapshot freshness, unknown copies, release gating, and owners. Never claim "the entire enterprise is safe" from a catalog snapshot.

### 40.1. Evaluation rubric

| Category | Passing criteria |
|---|---|
| Definition | Transparent denominator, numerator, states/units, version |
| Discovery | Sources/connectors have health and canonical refs |
| Label quality | Verified ≠ present; stale/disputed not auto-counted |
| Time | Snapshot watermark and review freshness accurate |
| Lineage | Versioned field/flow/copy propagation |
| Risk | Approved weight model; separate high-risk veto |
| SQL | `COALESCE` NULL, `COUNT FILTER`, zero denominator |
| Metrics | Gauges, safe cardinality, missing-series handling |
| Alerting | Threshold/health/critical gaps with runbooks |
| Quality | Stratified sample, underclassification review |
| Governance | Owner, exclusions, audit, and remediation |
| Honesty | PARTIAL/UNKNOWN instead of false "all data safe" |

### 40.2. Safe testing scope

Use **synthetic inventories**; do not read full production customer data using unauthorized monitoring accounts. Never embed real PII in metric labels or CI logs; never send canaries to unapproved external endpoints. If provider/backup/tenant permissions are insufficient to evaluate, conclude **UNKNOWN/PARTIAL** and assign an owner rather than altering data or escalating privileges to make KPIs green.

## 41. Acceptance checklist for Classification coverage (Supplement 2)

This checklist helps reviewers assess **KPI honesty, ability to detect missing/wrong classification risks, and evidence quality**. Checked boxes apply only to the scope, snapshot, metric/policy version, and method actually tested.

### 41.1. Metric contract, scope, and denominator

- [ ] Metric has a name, purpose, owner, and version.
- [ ] Measurement unit is defined: asset, field, flow, or copy.
- [ ] Canonical asset identity is clear and deduplicated.
- [ ] In-scope population has a policy/owner and snapshot watermark.
- [ ] Every exclusion has approval, rationale, and review/expiry.
- [ ] Denominator does not drop assets lacking verdicts.
- [ ] Zero denominator reports N/A and checks inventory health.
- [ ] Unknown/unclassified are not counted as verified.
- [ ] Current/dynamic cohort and frozen-cohort trends exist when needed.
- [ ] New, removed, renamed, and moved assets have delta audits.
- [ ] Assets across different regions/accounts/environments have explicit copy semantics.
- [ ] Tables, fields, flows, and copies are not mixed in an unexplained ratio.
- [ ] Reports state "known inventory" scope rather than claiming all enterprise data.
- [ ] All formulas are verified with synthetic arithmetic fixtures.

### 41.2. Discovery, lineage, and source health

- [ ] Expected DB/cloud/Kafka/BI/log/CI/vendor connector lists have authority.
- [ ] Each connector tracks `lastSuccessfulScan`, scope, and owner.
- [ ] Scan failures are not treated as "no assets."
- [ ] Missing sources trigger PARTIAL/UNKNOWN and review tickets.
- [ ] Crawler duplicates/late arrivals are canonicalized.
- [ ] A snapshot publishes only after reconciliation passes.
- [ ] Snapshot age, source scan time, and `computedAt` are displayed separately.
- [ ] Lineage source→derived→copy is versioned.
- [ ] Stale parent labels trigger dependent copy re-evaluation per policy.
- [ ] Kafka retry/DLQ, object versions, backups, and AI/RAG are inventoried.
- [ ] External vendors/subprocessors have owners and unknown-copy status.
- [ ] Any new shadow data flow undergoes discovery/trust-boundary review.
- [ ] New schemas/recipients/regions/sources trigger updated classification reviews.

### 41.3. Classification decisions and accuracy

- [ ] Taxonomy labels are valid under the current taxonomy version.
- [ ] Each asset has one current resolved verdict or no verdict.
- [ ] Unaccepted PROPOSED labels are not verified.
- [ ] DISPUTED/REVOKED/STALE labels are not verified.
- [ ] Evidence/reviewer/approved automation provenance meets requirements.
- [ ] `reviewDueAt` and event-driven freshness are checked.
- [ ] Schema/`sourceFingerprint` matches the verdict or triggers recheck.
- [ ] New field paths/nested JSON/unstructured documents have appropriate granularity.
- [ ] Source and copy inherited labels have transformation/lineage proof.
- [ ] Downgrading classification requires approval and linkability/inference review.
- [ ] Underclassification and false-positive findings are reported separately.
- [ ] Accuracy QA has sample design/independent reviewers.
- [ ] Stratified samples are interpreted properly; no global extrapolation from oversampling.
- [ ] Critical secret/PII findings are prioritized by risk, not masked by scores.

### 41.4. Formulas, SQL, and risk weighting

- [ ] Verified is a subset of valid labeled; valid labeled is a subset of eligible.
- [ ] SQL `LEFT JOIN` keeps assets without verdicts in the denominator.
- [ ] SQL boolean NULLs are normalized so NOT_VERIFIED is not lost.
- [ ] `COUNT(boolean)` is not used to count TRUE values.
- [ ] State breakdowns are exhaustive and mutually exclusive when summing totals.
- [ ] Zero denominator does not auto-output 100%.
- [ ] Ratios sum counts rather than averaging percentages across different denominators.
- [ ] Weighted numerator/denominator use the same eligible population.
- [ ] Risk weights have an approved model version and are never negative/arbitrarily zero.
- [ ] Unknown-risk assets are not dropped via `weight=0`.
- [ ] Risk weight/model migrations are marked on trend charts.
- [ ] High-risk unverified count/veto is reported alongside weighted percent.
- [ ] Asset-level, field-level, flow-level, and copy-level KPIs are clearly separated.
- [ ] Classification coverage is not arbitrarily multiplied by discovery/accuracy ratios.
- [ ] Case study/SQL/PromQL results are reconciled on the same synthetic snapshot.

### 41.5. Telemetry, dashboards, and alert quality

- [ ] Prometheus uses gauges for current asset counts.
- [ ] Counters are used only for appropriate event totals.
- [ ] Labels are low-cardinality controlled enums, not raw asset paths/customer IDs.
- [ ] No emails, phones, tokens, or raw data appear in metrics/alert annotations.
- [ ] Zero-state gauges and missing-series behavior are integration-tested.
- [ ] Actual exporter series match PromQL/rule naming.
- [ ] Connector health and snapshot freshness have independent alerts.
- [ ] UI distinguishes stale/no-data/unknown/zero assets.
- [ ] Dashboard displays numerator, denominator, metric spec version, and snapshot time.
- [ ] Dashboard includes state breakdown, critical gaps, and owner backlog.
- [ ] Thresholds/SLIs/SLOs are approved by owner/policy, not arbitrarily hardcoded.
- [ ] Alert suppressions/exclusions have owner, scope, approval, and expiry.
- [ ] Alerts route to the proper app/data governance/security/platform owners.
- [ ] Asset drill-down details are protected by RBAC/ABAC.
- [ ] Trends include markers when taxonomy/metric unit/weight model changes.
- [ ] A green dashboard is not used as proof of zero data exposure.

### 41.6. Purpose, copies, controls, and lifecycle

- [ ] Data classification links properly to approved purposes and processing scopes.
- [ ] Cross-tenant/record ownership is enforced at runtime for sensitive data.
- [ ] Masking/redaction enforcement coverage is measured separately.
- [ ] Data-sharing/recipient approval is measured separately from classification.
- [ ] Retention mapping/T0/lifecycle completeness is measured separately.
- [ ] Copies in logs/APM, CI/test, exports, DLQ, and backups are classified.
- [ ] RAG documents/chunks/embeddings and provider prompt flows are reviewed.
- [ ] Pseudonymized/aggregate/hashed data do not default to PUBLIC.
- [ ] Corrected/deleted data have per-sink propagation/lifecycle evidence.
- [ ] Vendor ACK does not equate to verified downstream classification/disposal.
- [ ] Accurate source labels do not prove copies were deleted or access restricted.
- [ ] Unknown sensitive data may require conservative restriction per policy.
- [ ] Data owners and privacy/security review new paths before sharing.

### 41.7. Testing, evidence, and reporting

- [ ] Synthetic fixtures are the default for unit/integration tests.
- [ ] T01–T100 are selected by risk with clear test coverage denominators.
- [ ] UNKNOWN, PROPOSED, STALE, DISPUTED, and no-verdict labels are tested.
- [ ] New field/schema drift and inheritance invalidation are tested.
- [ ] Risk weights, critical vetoes, and false score improvements are tested.
- [ ] Connector outages, partial snapshots, and positive health controls are tested.
- [ ] SQL NULL, zero denominator, state reconciliation, and duplicates are tested.
- [ ] Weighted examples and case study arithmetic are tested.
- [ ] Real metric exporters, missing series, and rule evaluations are tested.
- [ ] Source-only metrics vs field/flow/copy-level gaps are tested.
- [ ] Underclassification QA is tested with an independent synthetic sample.
- [ ] Evidence contains only safe refs, method, policy/version, time, and limitations.
- [ ] All BLOCKED/UNKNOWN/PARTIAL states are accurately reported, never auto-PASS.
- [ ] Classification registry/metric reports have separate ACLs, retention, and audits.
- [ ] No raw PII/secrets are attached to CI logs, dashboards, or incident tickets.
- [ ] Findings have owners, priorities, and remediation strategies.
- [ ] Technical review and academic domain QA are performed at the proper steps.

**Remember:** **Classification coverage (Supplement 2)** is not counting how many tables have a "label" cell filled in. To be trustworthy, a metric must measure **a properly scoped asset denominator, a verified-current numerator with provenance, taxonomy, freshness, and exact granularity**, while surfacing **discovery health, label quality, fields/flows/copies, risk weights, critical unknown gaps, and ownership of unknown areas**. A 99% catalog rate does not prove that assets outside the catalog have been discovered, that PUBLIC labels are accurate, or that masking, retention, sharing, and deletion are enforced. Use **NULL-safe SQL, snapshot reconciliation, gauge metrics with safe labels, synthetic QA, sensor-health alerting, lineage invalidation, and scoped evidence**. When catalog/backup/vendor/AI/test copies cannot be observed, report **PARTIAL/UNKNOWN** with specific remediation accountability; never use a pretty percentage to hide classification gaps or data exposure.
