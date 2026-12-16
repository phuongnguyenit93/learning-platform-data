# Estimating the Scope of Data and Reports Needing Remediation

## Learning Objectives

After completing this lesson, learners will be able to:

1. Build an **affected-scope inventory** for a data quality incident, separating **records, entity keys, data periods, processing runs, report versions, distribution copies, and recipients**.
2. Establish the **temporal and version boundaries** of an incident using last-known-good, first-known-bad, deployment windows, source manifests, lineage, and uncollected evidence gaps.
3. Classify assets as **confirmed affected**, **verified unaffected**, **potential/needs audit**, and **unknown outside observed inventory**, without confusing unaudited with valid or invalid.
4. Independently quantify **record keys requiring repair, extra rows, numeric deltas per unit, affected batches/runs, report artifacts with wrong content, distributed copies, and downstream exposure**.
5. Avoid **double-counting the same underlying defect** when one defective batch feeds daily reports, weekly reports, dashboards, features, and exports.
6. Use **PostgreSQL** to construct source/run/report manifests, reconcile source vs. published records by key, measure deltas, and audit the report catalog per input run/version.
7. Use **Java 17+** to reproduce record-scope verification and report classification, keeping unassessed assets visible and never equating the dependent set with the published-error set.
8. Estimate conditionally when **artifacts are missing**, transparently stating denominators, audit completeness, bounds, and extrapolation limits.
9. Produce a **correction manifest**, prioritization matrix, regenerate/retract/resend/recompute plan, and verification evidence proving downstream recovery.
10. Apply these practices across the six dimensions—**completeness, validity, accuracy, consistency, uniqueness, and timeliness**—of the **DATA_QUALITY** module across SQL/Java, data profiling, pipeline monitoring, and error-record handling.

**Place in the chapter:** "Root Cause Analysis" does not end when a rule fails. Once the discrepancy is verified and a plausible mechanism isolated, the data team must answer practical questions: **Which records and reports must be fixed, which still require auditing, who received them, and how do we prove recovery succeeded?** This self-contained lesson focuses on **scope estimation and remediation cataloging**, without equating technical error scope with cash loss or the number of people who made bad decisions.

> **Principle:** The set **"depends on bad data"** is not necessarily equal to **"contains erroneous content"**; **"incorrect report"** is not necessarily equal to **"sent"**; **"sent"** is not necessarily equal to **"read and acted upon."** Every figure must specify **grain, source, `as_of`, version, unit, evidence, and verification status**.

## 1. End-to-End Scenario: One Source Bug Propagating Across Reports

A data product `order_revenue_usd` must publish strictly **one row per order per run**, with `amount_cents` stored as integer **USD cents**. The order source emits **four order IDs per day**; an order may have multiple shipments, yet **`amount` must never multiply by shipment count**.

In this simulated fixture, three periods have been processed:

| Source day (UTC) | Run | Transform Build | Expected Source Orders | Published Rows | Distinct Published Orders | Source USD Cents | Published USD Cents |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2026-12-07 | `RUN-07` | `revenue-v1` | 4 | 4 | 4 | 100,000 | 100,000 |
| 2026-12-08 | `RUN-08` | `revenue-v2` | 4 | **5** | 4 | 100,000 | **120,000** |
| 2026-12-09 | `RUN-09` | `revenue-v2` | 4 | **5** | 4 | 100,000 | **130,000** |
| **3-Day Total** | | | **12** | **14** | **12** | **300,000** | **350,000** |

Source amounts per day are **10,000, 20,000, 30,000, and 40,000 cents** (total **$1,000**). An `orders LEFT JOIN shipments` query failed to preserve *order grain* across two days:

- **Dec 08:** order `O-20261208-02` had two shipments; its **$200** amount was emitted twice ⇒ reported total overstated by **$200**.
- **Dec 09:** order `O-20261209-03` had two shipments; its **$300** amount was emitted twice ⇒ reported total overstated by **$300**.
- **Dec 07:** the earlier build emitted one row per order and had zero fan-out in the fixture.

Thus across the three **audited** runs:

```text
Expected source order versions:              12
Distinct published order versions:           12
Published rows:                              14
Duplicate logical order keys:                 2
Extra published rows:                         2
Confirmed affected source order keys:         2
Confirmed affected processed batches:         2
Authoritative source amount:             $3,000.00
Published amount:                        $3,500.00
Unique reported metric overstatement:       $500.00
Relative reported overstatement:            16.67%
```

**Important:** `$500` is the **total discrepancy across the published revenue set for those three runs**, not automatically **$500 in actual settlement loss**. If a weekly report and two daily reports all display those inflated amounts, **do not sum all three report deltas and claim double the underlying source damage**.

### 1.1. From Defective Data to the Report Catalog

Assume a catalog of **7 report artifacts** directly linked to those three runs:

| ID | Type / Source | Distribution State | Content Audit | Current Finding |
| --- | --- | --- | --- | --- |
| `RPT-D07` | Daily revenue Dec 07, RUN-07 | SENT | AUDITED | **Accurate**; no content repair needed |
| `RPT-D08` | Daily revenue Dec 08, RUN-08 | SENT | AUDITED | **Wrong by $200**; rebuild & reissue needed |
| `RPT-D09` | Daily revenue Dec 09, RUN-09 | DRAFT | AUDITED | **Wrong by $300**; fix before sending |
| `RPT-WEEK` | Summary Dec 07–09, all three runs | SENT | AUDITED | **Wrong by $500**; rebuild & reissue needed |
| `RPT-COUNT08` | Distinct orders Dec 08 | SENT | AUDITED | **Accurate at 4 orders** for audited metric |
| `RPT-SALES08` | Operations dashboard using RUN-08 | PUBLISHED | **UNASSESSED** | At risk; **not yet confirmed wrong** |
| `RPT-FEATURE09` | Materialization using RUN-09 | MATERIALIZED | **UNASSESSED** | At risk; **not yet confirmed wrong** |

**Catalog total is 7 artifacts**, properly classified as:

<text color="secondary" size="xs">Figures apply solely to the declared inventory in this lesson and do not claim discovery of every copy or export outside the catalog.</text>

- **3 confirmed incorrect artifacts:** `RPT-D08`, `RPT-D09`, `RPT-WEEK`.
- **2 verified correct for audited metrics:** `RPT-D07`, `RPT-COUNT08`.
- **2 unassessed/potential artifacts:** `RPT-SALES08`, `RPT-FEATURE09`.
- Among the **3 confirmed incorrect**, **2 SENT** require remediating distributed copies, while **1 DRAFT** needs rebuilding/review prior to first release.

The two unassessed artifacts **must neither be automatically labeled defective** nor declared safe merely due to absent findings. Assuming the catalog is **complete and in scope**, the number of reports needing content fixes lies between **at least 3 and at most 5** prior to auditing the remaining two. If exports or copies exist outside the catalog, **never treat 5 as a system-wide upper bound**.

### 1.2. Delivery Does Not Mean Read and Acted Upon

The two confirmed-incorrect SENT reports were dispatched as follows:

```text
RPT-D08  -> FINANCE, SALES
RPT-WEEK -> FINANCE, EXECUTIVE

Transport retry:
RPT-WEEK -> FINANCE (same artifact/version resent)
```

Therefore:

```text
Raw successful delivery attempts:       5
Distinct report-recipient pairs:         4
Distinct recipient identities:           3
Distinct incorrect artifacts SENT:       2
Human readers / decisions made:          UNKNOWN
```

Transport returning `SUCCEEDED` only proves **a copy was delivered/accepted by the endpoint** under fixture assumptions—**not that recipients opened, read, or acted upon it**. When one recipient receives a retry of the same artifact, do not turn it into **two distinct defective reports**.

### 1.3. Three Questions to Answer Separately

1. **Which data needs fixing?** Two directly multiplied order keys, 2 extra published rows, and 2 defective runs requiring corrected outputs matching source/version.
2. **Which reports need fixing?** Three confirmed-incorrect artifacts; two additional artifacts requiring audit before deciding; two verified accurate for audited metrics do not get content edits solely due to lineage dependency.
3. **Which distributions require notice, retraction, or replacement?** Two sent artifacts covering **4 distinct report-recipient pairs**, one unsent draft, plus scoping downstream consumers on PUBLISHED/MATERIALIZED unassessed assets.

## 2. Scope Axes That Must Stay Independent

| Axis | Grain | How to Measure & Common Pitfalls |
| --- | --- | --- |
| **Source record** | `(batch_id, order_id, version)` | Expected source identities; do not count duplicate deliveries |
| **Published row** | `(run_id, emission_id)` | Multiple rows may exist per source key |
| **Logical published entity** | `(run_id, order_id, source_version)` | `GROUP BY` and multiplicity checks |
| **Confirmed affected entity** | Distinct source key violated in scope | Never substitute finding count for entity count |
| **Finding** | `(rule_id, entity_key, scope, run)` | One entity can violate multiple rules |
| **Batch/run** | `(batch_id, run_id, build)` | One batch can be replayed multiple times |
| **Data product** | Product ID + published version | One defective source can feed multiple products |
| **Report artifact** | `(artifact_id, artifact_version)` | Distinguish report family from individual immutable versions |
| **Report input lineage** | `(artifact_version, input_run_id)` | One report can aggregate multiple runs |
| **Delivery attempt** | `(delivery_id, artifact_version, recipient)` | Retries multiply attempt counts |
| **Distinct delivery obligation** | `(artifact_version, recipient)` | Count once per replacement artifact owed to a recipient |
| **Consumer service** | `(consumer_id)` | Not equivalent to human end-users |
| **Human/business decision** | Audited decision or downstream transaction | Never infer strictly from transport logs |
| **Financial impact** | Ledger, payment, or contract evidence | Never infer directly from reported metric deltas |

### 2.1. Never Collapse Every Count into "Bad Records"

In the same incident:

```text
2 affected orders
2 extra published rows
2 affected batches
3 confirmed incorrect report artifacts
4 distinct report-recipient obligations
5 delivery attempts
```

These quantities **cannot be summed** because their units and grains differ. A report can still remain **accurate** despite depending on a broken run if its metric is invariant to the defect (e.g., `COUNT(DISTINCT order_id)` remains 4).

### 2.2. One Report Family Can Have Multiple Versions

`RPT-D08@v1` is the defective sent version. Post-remediation, publish `RPT-D08@v2` with `supersedes=RPT-D08@v1`, verify new totals, and dispatch to required recipients. **Never overwrite `v1` and lose proof of what was originally sent.** Even after daily reports are repaired, a weekly summary must also be **regenerated** if materialized rather than dynamically queried.

### 2.3. One Source Defect Has Multiple Downstream Manifestations

A single duplicated order `O-20261208-02` appears once in the **directly defective source keys set**, yet can affect:

- the order-revenue table for `RUN-08`;
- daily report `RPT-D08`;
- weekly report `RPT-WEEK`;
- cached dashboards or feature materializations lacking direct traceability;
- exported files or forwarded emails.

Never mistake 5 propagation paths for **5 bad source orders**.

## 3. Four Evidence States in the Remediation Inventory

Each data scope or report artifact should carry an **evidence status**, not merely a boolean `affected` flag.

| Status | Condition | Proper Action |
| --- | --- | --- |
| `CONFIRMED_INCORRECT` | Reconciled against source/contract and confirmed mismatch within scope/version | Schedule correction tailored to artifact type |
| `VERIFIED_CORRECT_FOR_AUDITED_METRICS` | Mandatory audited metrics match source and evidence | Do not alter content; preserve scope-limited badge |
| `UNASSESSED_POTENTIALLY_EXPOSED` | Lineage links to a defective run, yet output/semantics remain unverified | Prioritize audit; apply containment by criticality |
| `UNKNOWN_NOT_IN_INVENTORY` | Completeness of report catalog/exports unproven | Run discovery; exclude from closed upper bounds |

**Status is not equivalent to "confirmed unaffected":** an artifact showing an accurate `COUNT(DISTINCT orders)` does not prove **every other chart, sheet, or metric in the workbook is right**. Record `verified_metric_scope` explicitly whenever auditing covers only a subset of metrics.

### 3.1. Separating Content Audit from Distribution State

```text
Content audit:
  CONFIRMED_INCORRECT | VERIFIED_CORRECT | UNASSESSED

Distribution:
  DRAFT | PUBLISHED | MATERIALIZED | SENT

Correction:
  NOT_PLANNED | NEEDS_REVIEW | QUEUED | REBUILT
  | VALIDATED | APPROVED | REISSUED | ACKNOWLEDGED
```

A **DRAFT** report may be confirmed defective yet need zero retraction from recipients. A **SENT** report may be verified correct and require no replacement. An `UNASSESSED + PUBLISHED` asset is **unquantified exposure risk** demanding investigation before clearing.

### 3.2. Never Treat `UNKNOWN` as `0`

"Reports not yet audited" is an independent metric. If a catalog holds 7 artifacts and 5 were audited, audit completeness is `5/7 ≈ 71.43%`; never use denominator 5 to claim "100% audit completeness because 5/5 assessed items finished."

### 3.3. Raising Certainty with Verification Evidence

```mermaid
flowchart LR
    A["Lineage exposure suspected"] --> B["Locate exact artifact version and input runs"]
    B --> C{"Artifact available and metric semantics known?"}
    C -->|"No"| D["UNASSESSED / evidence gap"]
    C -->|"Yes"| E["Recompute expected and compare actual"]
    E --> F{"Mismatch?"}
    F -->|"Yes"| G["CONFIRMED_INCORRECT"]
    F -->|"No"| H["VERIFIED_CORRECT for audited metrics"]
    G --> I["Plan correction by distribution state"]
    H --> J["Keep evidence and monitor"]
```

## 4. Temporal Boundaries: Confirmed Window vs. At-Risk Window

Build `revenue-v2` deployed before the Dec 08 run. Source days in the fixture:

```text
Dec 07: RUN-07 revenue-v1  -> verified good in audited metrics
Dec 08: RUN-08 revenue-v2  -> confirmed bad
Dec 09: RUN-09 revenue-v2  -> confirmed bad
Dec 10: next run planned   -> not yet published in fixture
```

We can assert **two confirmed bad runs out of three audited runs**, yet must not assert "every run on `revenue-v2` fails across every segment" without knowing whether multi-shipment orders occur.

### 4.1. Key Timestamps to Record

```text
last_known_good_run_id
first_confirmed_bad_run_id
last_confirmed_bad_run_id
build_deployed_at and config effective_at
source business period and snapshot version
raw ingestion cutoff / evaluation_as_of
report generated_at / published_at / distributed_at
consumer access and retention cutoff
containment effective_at
corrected artifact approved_at / reissued_at
```

Never equate **detection time** with **incident start time**. A flawed report may have shipped hours or days before an alert fired.

### 4.2. Scan an Authoritative Run Registry Rather Than Folders

Assessing full production scope requires an **authoritative run registry**: every run, source batch/version, deployed build/config, published artifact refs, and run state. If the run registry has missing gaps or untracked ad-hoc replays, **never claim full scan coverage** just because SQL over available rows returned 2 bad runs.

### 4.3. Do Not Fix Future Scheduled Jobs as Though Already Published

If Dec 10 has not executed yet while scheduled on `v2`, that is **risk requiring containment prior to execution**, **not published data needing backfill**. "Planned run at risk" routes to a different workflow than "confirmed wrong report already delivered."

### 4.4. One Summary Report Can Mix Good and Bad Runs

`RPT-WEEK` pulls RUN-07 (good), RUN-08, and RUN-09 (bad). Never claim **all three days in the report failed**; break it down:

```text
RUN-07: 100000 expected / 100000 published -> 0 delta
RUN-08: 100000 expected / 120000 published -> +20000
RUN-09: 100000 expected / 130000 published -> +30000
Weekly: 300000 expected / 350000 published -> +50000
```

That is why report lineage must store the **exact set of input run IDs** and formulas rather than just a `created_at` date.

## 5. Preventing Double Counting When One Fault Feeds Multiple Reports

### 5.1. Two Types of Deltas That Must Not Be Summed Together

Observe:

```text
Daily 08 report:   +$200
Daily 09 report:   +$300
Weekly report:     +$500
Naive sum:        +$1,000  <-- WRONG as unique underlying effect

Underlying distinct order-level overstatement:
  +$200 + $300 = $500
```

**+$1,000** sums **discrepancies printed across three artifacts**; if tracking "displayed discrepancy occurrences across report copies," explicitly state the unit **report-metric occurrences** and never call it **unique wrong revenue** or **cash loss**.

### 5.2. Anchor Impact on Distinct Source Fact Keys

An *impact graph* shows:

```text
O-20261208-02/V1 -> RUN-08 -> RPT-D08
                          -> RPT-WEEK
                          -> RPT-SALES08 (UNASSESSED)

O-20261209-03/V1 -> RUN-09 -> RPT-D09
                          -> RPT-WEEK
                          -> RPT-FEATURE09 (UNASSESSED)
```

To compute **unique source amount overstatement**, group by **`(source fact key, run semantics)`** and amount delta—never by report. To count **artifacts requiring replacement**, group by **`(report ID, version)`**. Both figures matter, yet answer different questions.

### 5.3. Entity Sets and Overlapping Report Horizons

Let:

\[
A_{\mathrm{daily08}}=\{\text{O-20261208-02}\},\quad
A_{\mathrm{daily09}}=\{\text{O-20261209-03}\}
\]

\[
A_{\mathrm{weekly}}=
A_{\mathrm{daily08}}\cup A_{\mathrm{daily09}}
\]

Then:

\[
\left|A_{\mathrm{daily08}}\cup A_{\mathrm{daily09}}\cup
A_{\mathrm{weekly}}\right|=2,
\]

not \(1+1+2=4\) distinct affected orders. For revenue totals, each fact amount must be accounted **once** within the source/run scope prior to aggregation.

### 5.4. Never Rely Strictly on `DISTINCT amount`

Two distinct orders can share the exact same `$200` amount; `SUM(DISTINCT amount_cents)` drops a valid order. Deduplicate by **logical identity with version/grain** and inspect **conflicting payloads**. Running `SELECT DISTINCT` before auditing masks retries, fan-out, and sink duplication.

## 6. Six Quality Dimensions and How They Shape Remediation Scope

| Dimension | Example Root Violation | Scope Metric Unit | Remediation Approach & Caution |
| --- | --- | --- | --- |
| **Completeness** | Missing source day or partition | Expected IDs / files / periods | Backfill/replay; audit downstream missing records |
| **Validity** | Invalid type or currency code | Distinct affected records / paths | Fix source/parser/policy; retry proper version |
| **Accuracy** | Amount diverges from authoritative ledger | Currency/field per source key | Fix per-key mapping and affected reports |
| **Consistency** | Header, detail, and ledger sums disagree | Groups / windows / metric units | Reconcile at matching grain; stop join fan-out |
| **Uniqueness** | Order rows multiplied by shipments join | Duplicate logical groups and extra rows | Fix 1:n join/sink; never delete rows blindly |
| **Timeliness** | Late arrivals; stale publications | Affected windows, minutes, consumers | Preserve historical SLA breach; refresh copies |

**A single failure can breach multiple dimensions** without becoming separate independent incidents. For example, a join fan-out causes both a uniqueness breach and a reported-amount accuracy breach; store all findings per rule while keeping affected order counts **distinct**.

## 7. Data Repair vs. Report Repair

| Scenario | Corrective Target | Additional Checks Needed |
| --- | --- | --- |
| Verified wrong raw source | Source correction / new source version | Producer authority, raw lineage |
| Valid raw, transform multiplies order rows | Transform + new published run | Target identity/fidelity, old run invalidation |
| Valid published run, report `SUM` query wrong | Report logic + new report artifact version | Query version, output recipients |
| Defective published run, report distinct-order count still right | Fix underlying run; **do not assume** report content needs edits | Audit other metrics inside report |
| Sent report carries wrong content | Regenerate, reissue, notify/retract per policy | Recipient/version/delivery receipts |
| Unsent draft report carries wrong content | Regenerate and approve before release | Do not send spurious retraction notices |
| Unaudited report depends on defective run | Trace metric semantics, accesses, recompute | Hold as potential/unknown; never auto-correct |
| ML feature trained on defective run | Recompute feature/training snapshots and assess drift | Model/version lineage, downstream decisions |

**Fixing an upstream table once does not automatically update downstream reports, caches, or materializations.** Conversely, sending one corrected PDF does not repair the **published data product** if other consumers query the flawed run directly.

## 8. Inventory Architecture: From Source Identity to Report Version

```mermaid
flowchart TD
    M["Producer manifests / expected order keys"] --> R["Immutable raw orders"]
    R --> T["Transform runs: build, as-of, source batch"]
    S["Shipments: 0..N per order"] --> T
    T --> P["Published rows and row-level findings"]
    P --> A["Reconciled affected source keys/runs"]
    P --> L["Report input lineage by exact run"]
    L --> C["Report artifact versions and metric semantics"]
    C --> V["Content audit: incorrect / correct / unassessed"]
    V --> D["Correction manifest and approval"]
    C --> X["Distribution attempts and recipients"]
    X --> D
    D --> Y["Regenerate, revalidate, reissue and verify"]
```

A lineage dashboard alone outputs only **"what might be exposed."** Deciding **which artifacts need content remediation** requires checking:

1. Did that artifact version genuinely **read the defective run**?
2. Does the report metric logic **use the corrupted field or aggregation**?
3. Does the output file/report contain a **verified numeric mismatch**?
4. Is the artifact **SENT/PUBLISHED/MATERIALIZED/DRAFT**, and where do copies reside?
5. Has **consumer-side correction or cache invalidation** taken place?

### 8.1. Auditing Both Inventories

- **Data inventory:** expected source identities, raw captures, transform runs, published versions, and column/field-level findings.
- **Report inventory:** artifact/version, metric semantics, explicit input run IDs, output checksums, publication/delivery records, and owners.

Do not scope affected reports by searching filenames for `daily_revenue`: filenames change, dashboards hold cached extracts, and feature tables carry unrelated names. Rely on **versioned lineage and calculation audits**.

## 9. PostgreSQL: Schema for Reproducing Scope Measurement

The SQL below runs sequentially in a **PostgreSQL test sandbox**. It constructs **synthetic data**, not a production incident. References like `restricted:...` are illustrative strings, **not signed object-store proofs**.

### 9.1. Manifest and Source Identity Frame

```sql
CREATE TABLE dq_scope_batches (
    batch_id             TEXT PRIMARY KEY,
    source_day           DATE NOT NULL,
    manifest_version     TEXT NOT NULL,
    manifest_state       TEXT NOT NULL
        CHECK (manifest_state IN (
            'DRAFT','FINALIZED','REVOKED'
        )),
    declared_source_n    INTEGER NOT NULL
        CHECK (declared_source_n >= 0),
    source_manifest_ref  TEXT NOT NULL
);

CREATE TABLE dq_scope_expected_orders (
    batch_id           TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    expected_ref       TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    )
);

CREATE TABLE dq_scope_raw_orders (
    batch_id           TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    customer_id        TEXT NOT NULL,
    currency           TEXT NOT NULL,
    amount_cents       BIGINT NOT NULL,
    raw_evidence_ref   TEXT NOT NULL,
    PRIMARY KEY (
        batch_id,order_id,source_version_id
    ),
    CHECK (currency='USD'),
    CHECK (amount_cents>=0)
);
```

Keep `dq_scope_expected_orders` separate from `dq_scope_raw_orders` so expected identities survive even when raw loses an entire partition. Do not put an FK from raw to expected IDs, because you must also detect **unexpected arrivals** and source version mismatches. `CHECK(amount_cents>=0)` verifies a fixture constraint, **not ledger accuracy**.

### 9.2. Shipments, Run Registry, and Published Emissions

```sql
CREATE TABLE dq_scope_shipments (
    batch_id           TEXT NOT NULL,
    shipment_id        TEXT NOT NULL,
    order_id           TEXT NOT NULL,
    source_version_id  TEXT NOT NULL,
    PRIMARY KEY (batch_id,shipment_id),
    FOREIGN KEY (
        batch_id,order_id,source_version_id
    ) REFERENCES dq_scope_raw_orders(
        batch_id,order_id,source_version_id
    )
);

CREATE TABLE dq_scope_runs (
    run_id              TEXT PRIMARY KEY,
    batch_id            TEXT NOT NULL
        REFERENCES dq_scope_batches(batch_id),
    transform_build     TEXT NOT NULL,
    source_snapshot_ref TEXT NOT NULL,
    evaluation_as_of    TIMESTAMPTZ NOT NULL,
    published_at        TIMESTAMPTZ NOT NULL,
    run_state           TEXT NOT NULL
        CHECK (run_state IN (
            'STAGED','PUBLISHED','RETRACTED'
        ))
);

CREATE TABLE dq_scope_published_rows (
    emission_id         TEXT PRIMARY KEY,
    run_id              TEXT NOT NULL
        REFERENCES dq_scope_runs(run_id),
    order_id            TEXT NOT NULL,
    source_version_id   TEXT NOT NULL,
    customer_id         TEXT NOT NULL,
    currency            TEXT NOT NULL,
    amount_cents        BIGINT NOT NULL,
    shipment_id         TEXT,
    source_evidence_ref TEXT NOT NULL
);
```

`dq_scope_published_rows` **intentionally omits `UNIQUE(run_id, order_id, source_version_id)`** so learners can observe duplicate emissions produced by the buggy build. Production should store staging attempts separately while enforcing logical uniqueness and conflict detection/atomic commit on the **final sink**; never treat this fixture DDL as a safe publication design.

### 9.3. Report Artifact Catalog and Input Lineage

```sql
CREATE TABLE dq_scope_report_artifacts (
    report_id          TEXT PRIMARY KEY,
    report_family      TEXT NOT NULL,
    artifact_version   TEXT NOT NULL,
    report_name        TEXT NOT NULL,
    publication_state  TEXT NOT NULL
        CHECK (publication_state IN (
            'DRAFT','SENT','PUBLISHED','MATERIALIZED'
        )),
    metric_kind        TEXT NOT NULL
        CHECK (metric_kind IN (
            'REVENUE_USD_CENTS',
            'DISTINCT_ORDER_COUNT','UNASSESSED'
        )),
    observed_metric_value NUMERIC,
    content_audit_state TEXT NOT NULL
        CHECK (content_audit_state IN (
            'AUDITED','UNASSESSED'
        )),
    generated_at       TIMESTAMPTZ NOT NULL,
    artifact_ref       TEXT NOT NULL,
    UNIQUE (report_family,artifact_version),
    CHECK (
        (
            content_audit_state='AUDITED'
            AND metric_kind<>'UNASSESSED'
            AND observed_metric_value IS NOT NULL
        )
        OR (
            content_audit_state='UNASSESSED'
            AND metric_kind='UNASSESSED'
            AND observed_metric_value IS NULL
        )
    )
);

CREATE TABLE dq_scope_report_inputs (
    report_id TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    run_id TEXT NOT NULL
        REFERENCES dq_scope_runs(run_id),
    PRIMARY KEY (report_id,run_id)
);
```

Every report artifact must **reference the exact input runs/versions it read**, rather than linking to "latest revenue" which changes post-incident. Production additionally tracks **report query builds/versions, timezones/calendars, filters, metric columns, output checksums/digests, cache refs**, and catalog completeness evidence.

### 9.4. Delivery Table Preserving Retries

```sql
CREATE TABLE dq_scope_deliveries (
    delivery_attempt_id  TEXT PRIMARY KEY,
    report_id            TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    recipient_id         TEXT NOT NULL,
    delivered_at         TIMESTAMPTZ NOT NULL,
    delivery_status      TEXT NOT NULL
        CHECK (delivery_status IN (
            'SUCCEEDED','FAILED','UNKNOWN'
        )),
    receipt_ref          TEXT NOT NULL
);
```

`delivery_status='SUCCEEDED'` records **transport delivery acknowledgement** under the fixture contract, not opens, reads, or approvals. Preserving every `delivery_attempt_id` separates **five attempts** from **four distinct report–recipient pairs**; never purge retries before auditing.

## 10. PostgreSQL: Seeding Authoritative Fixture Inputs

### 10.1. Three Manifests of 4 Orders/Day

```sql
INSERT INTO dq_scope_batches (
    batch_id,source_day,manifest_version,
    manifest_state,declared_source_n,source_manifest_ref
) VALUES
(
    'B-20261207',DATE '2026-12-07','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261207/v1'
),
(
    'B-20261208',DATE '2026-12-08','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261208/v1'
),
(
    'B-20261209',DATE '2026-12-09','orders-v1',
    'FINALIZED',4,'restricted:manifest/B-20261209/v1'
);

INSERT INTO dq_scope_expected_orders (
    batch_id,order_id,source_version_id,expected_ref
)
SELECT
    b.batch_id,
    'O-' || TO_CHAR(b.source_day,'YYYYMMDD')
        || '-' || LPAD(i::text,2,'0'),
    'V1',
    'restricted:expected/' || b.batch_id
        || '/order-' || LPAD(i::text,2,'0')
FROM dq_scope_batches AS b
CROSS JOIN generate_series(1,4) AS g(i);
```

This assumes producer manifests are **FINALIZED** for illustration. Production must verify manifest authority and raw object versions; writing the string `'FINALIZED'` into a column does not itself manufacture trustworthiness.

### 10.2. Raw Orders Containing All 12 Expected Identities

```sql
INSERT INTO dq_scope_raw_orders (
    batch_id,order_id,source_version_id,
    customer_id,currency,amount_cents,raw_evidence_ref
)
SELECT
    e.batch_id,e.order_id,e.source_version_id,
    'C-' || RIGHT(e.order_id,2),
    'USD',
    RIGHT(e.order_id,2)::integer * 10000,
    'restricted:raw/' || e.batch_id
        || '/' || e.order_id || '/V1'
FROM dq_scope_expected_orders AS e;
```

Daily raw amounts are **10,000, 20,000, 30,000, and 40,000 cents**, totaling **100,000 cents** per batch. `customer_id` repeats across days in this example; hence **12 distinct order versions do not imply 12 unique customer IDs**.

### 10.3. Three Base Shipments Plus Two Extra Shipments

```sql
-- Source orders 01/02/03 each have one shipment per day;
-- order 04 has zero shipments.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
)
SELECT
    o.batch_id,
    'S-' || o.batch_id || '-'
        || RIGHT(o.order_id,2) || '-A',
    o.order_id,o.source_version_id
FROM dq_scope_raw_orders AS o
WHERE RIGHT(o.order_id,2)::integer <= 3;

-- On Dec 08, order 02 receives a second shipment.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES (
    'B-20261208','S-B-20261208-02-B',
    'O-20261208-02','V1'
);

-- On Dec 09, order 03 receives a second shipment.
INSERT INTO dq_scope_shipments (
    batch_id,shipment_id,order_id,source_version_id
) VALUES (
    'B-20261209','S-B-20261209-03-B',
    'O-20261209-03','V1'
);
```

**Expected:**

| Batch | Orders | Shipment Rows | `LEFT JOIN` Rows |
| --- | ---: | ---: | ---: |
| B-20261207 | 4 | 3 | 4 |
| B-20261208 | 4 | 4 | **5** |
| B-20261209 | 4 | 4 | **5** |

Order 04 has no shipment, so `LEFT JOIN` emits **one row with NULL shipment**; an order with two shipments emits **two joined rows**. The multiplication occurs at the **join grain**, not because shipment records themselves were wrong.

## 11. PostgreSQL: Creating the Three Runs and Defective Outputs

### 11.1. Recording Runs Before Classifying

```sql
INSERT INTO dq_scope_runs (
    run_id,batch_id,transform_build,
    source_snapshot_ref,evaluation_as_of,
    published_at,run_state
)
SELECT
    'RUN-' || TO_CHAR(b.source_day,'DD'),
    b.batch_id,
    CASE
        WHEN b.source_day=DATE '2026-12-07'
            THEN 'revenue-v1'
        ELSE 'revenue-v2'
    END,
    'restricted:raw-snapshot/' || b.batch_id,
    ((b.source_day + 1)::timestamp
        AT TIME ZONE 'UTC') + INTERVAL '1 hour',
    ((b.source_day + 1)::timestamp
        AT TIME ZONE 'UTC') + INTERVAL '1 hour 20 minutes',
    'PUBLISHED'
FROM dq_scope_batches AS b;
```

**Limitation:** Build names are fixture metadata and do not prove causation purely via timestamps. Real incidents require deployed artifact/config traces and controlled reproduction.

### 11.2. Valid Build on Dec 07, Buggy Build on Dec 08–09

```sql
-- Healthy run v1: strictly one output row per source order.
INSERT INTO dq_scope_published_rows (
    emission_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'E-RUN-07-' || o.order_id,
    'RUN-07',o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    NULL,o.raw_evidence_ref
FROM dq_scope_raw_orders AS o
WHERE o.batch_id='B-20261207';

-- Intentional ANTI-PATTERN on the two v2 days:
-- inserts each LEFT JOIN row into an order-grain target.
INSERT INTO dq_scope_published_rows (
    emission_id,run_id,order_id,source_version_id,
    customer_id,currency,amount_cents,
    shipment_id,source_evidence_ref
)
SELECT
    'E-' || r.run_id || '-' || o.order_id
        || '-' || COALESCE(s.shipment_id,'NO-SHIPMENT'),
    r.run_id,
    o.order_id,o.source_version_id,
    o.customer_id,o.currency,o.amount_cents,
    s.shipment_id,o.raw_evidence_ref
FROM dq_scope_runs AS r
JOIN dq_scope_raw_orders AS o
  ON o.batch_id=r.batch_id
LEFT JOIN dq_scope_shipments AS s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
WHERE r.transform_build='revenue-v2';
```

**Expected:** `4 + 5 + 5 = 14` published emissions, **12 distinct order keys**, and two duplicated order groups. **Never use this v2 `INSERT` pattern in production**; it intentionally introduces a bug to teach scope estimation.

### 11.3. Summary per Run

```sql
SELECT
    r.run_id,r.transform_build,
    COUNT(p.emission_id) AS published_row_n,
    COUNT(DISTINCT (
        p.order_id,p.source_version_id
    )) AS distinct_order_n,
    COALESCE(
        SUM(p.amount_cents),0
    ) AS published_amount_cents
FROM dq_scope_runs AS r
LEFT JOIN dq_scope_published_rows AS p
  ON p.run_id=r.run_id
GROUP BY r.run_id,r.transform_build
ORDER BY r.run_id;
```

**Expected:**

```text
RUN-07  revenue-v1  4 rows  4 orders  100000 cents
RUN-08  revenue-v2  5 rows  4 orders  120000 cents
RUN-09  revenue-v2  5 rows  4 orders  130000 cents
```

### 11.4. Why Not Fix This with `MAX(amount)` or `SUM(DISTINCT amount)`?

Even when an order has two shipments, its amount must appear once per **order key**. Taking `MAX(amount_cents)` per key without verifying both emissions share **identical source version and content** masks conflicts; taking `SUM(DISTINCT amount_cents)` across a run drops legitimate separate orders sharing the same dollar value. Always **reconcile `(order_key, version)` and per-key amounts**, log findings, and fix the transform to emit proper order grain.

## 12. PostgreSQL: Seeding Report Inventory, Lineage, and Delivery Copies

### 12.1. Seven Artifacts (Audited vs. Unassessed)

```sql
INSERT INTO dq_scope_report_artifacts (
    report_id,report_family,artifact_version,report_name,
    publication_state,metric_kind,observed_metric_value,
    content_audit_state,generated_at,artifact_ref
) VALUES
(
    'RPT-D07','DAILY-07','v1','Daily revenue 07',
    'SENT','REVENUE_USD_CENTS',100000,'AUDITED',
    TIMESTAMPTZ '2026-12-08 02:00:00+00',
    'restricted:reports/RPT-D07/v1'
),
(
    'RPT-D08','DAILY-08','v1','Daily revenue 08',
    'SENT','REVENUE_USD_CENTS',120000,'AUDITED',
    TIMESTAMPTZ '2026-12-09 02:00:00+00',
    'restricted:reports/RPT-D08/v1'
),
(
    'RPT-D09','DAILY-09','v1','Daily revenue 09',
    'DRAFT','REVENUE_USD_CENTS',130000,'AUDITED',
    TIMESTAMPTZ '2026-12-10 02:00:00+00',
    'restricted:reports/RPT-D09/v1'
),
(
    'RPT-WEEK','WEEK-07-09','v1','Weekly revenue 07-09',
    'SENT','REVENUE_USD_CENTS',350000,'AUDITED',
    TIMESTAMPTZ '2026-12-10 03:00:00+00',
    'restricted:reports/RPT-WEEK/v1'
),
(
    'RPT-COUNT08','COUNTS-08','v1',
    'Distinct orders 08',
    'SENT','DISTINCT_ORDER_COUNT',4,'AUDITED',
    TIMESTAMPTZ '2026-12-09 02:10:00+00',
    'restricted:reports/RPT-COUNT08/v1'
),
(
    'RPT-SALES08','SALES-08','v1',
    'Sales operations workspace',
    'PUBLISHED','UNASSESSED',NULL,'UNASSESSED',
    TIMESTAMPTZ '2026-12-09 02:20:00+00',
    'restricted:reports/RPT-SALES08/v1'
),
(
    'RPT-FEATURE09','FEATURE-09','v1',
    'Forecast features materialization',
    'MATERIALIZED','UNASSESSED',NULL,'UNASSESSED',
    TIMESTAMPTZ '2026-12-10 03:05:00+00',
    'restricted:reports/RPT-FEATURE09/v1'
);
```

**AUDITED in the fixture** means expected metric semantics and recorded values exist for **SQL simulation**; it does not replace verifying **actual report file bytes and signatures**. Both unassessed artifacts store `NULL` to avoid displaying `0` as a verified value.

### 12.2. Linking Exact Input Runs to Each Report

```sql
INSERT INTO dq_scope_report_inputs (
    report_id,run_id
) VALUES
('RPT-D07','RUN-07'),
('RPT-D08','RUN-08'),
('RPT-D09','RUN-09'),
('RPT-WEEK','RUN-07'),
('RPT-WEEK','RUN-08'),
('RPT-WEEK','RUN-09'),
('RPT-COUNT08','RUN-08'),
('RPT-SALES08','RUN-08'),
('RPT-FEATURE09','RUN-09');
```

This records **report → exact run lineage**, not generic table names. `RPT-WEEK` consumes **three input runs**, so repairing daily runs still demands **regenerating the weekly artifact** whenever materialized copies do not auto-refresh.

### 12.3. Deliveries of the Two Sent Defective Reports

```sql
INSERT INTO dq_scope_deliveries (
    delivery_attempt_id,report_id,recipient_id,
    delivered_at,delivery_status,receipt_ref
) VALUES
(
    'DEL-D08-FIN-1','RPT-D08','FINANCE',
    TIMESTAMPTZ '2026-12-09 02:15:00+00',
    'SUCCEEDED','restricted:delivery/DEL-D08-FIN-1'
),
(
    'DEL-D08-SAL-1','RPT-D08','SALES',
    TIMESTAMPTZ '2026-12-09 02:16:00+00',
    'SUCCEEDED','restricted:delivery/DEL-D08-SAL-1'
),
(
    'DEL-WK-FIN-1','RPT-WEEK','FINANCE',
    TIMESTAMPTZ '2026-12-10 03:15:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-FIN-1'
),
(
    'DEL-WK-EXE-1','RPT-WEEK','EXECUTIVE',
    TIMESTAMPTZ '2026-12-10 03:16:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-EXE-1'
),
(
    'DEL-WK-FIN-2','RPT-WEEK','FINANCE',
    TIMESTAMPTZ '2026-12-10 03:18:00+00',
    'SUCCEEDED','restricted:delivery/DEL-WK-FIN-2'
);
```

**Fixture log scope:** `dq_scope_deliveries` contains **delivery events modeled strictly for the two confirmed-wrong reports**. Omitting rows for `RPT-D07` or `RPT-COUNT08` **does not imply those SENT reports were never delivered**; this is a **partial selected log**, not a complete delivery audit trail. In production, verify log coverage across APIs, mail, workspaces, exports, and downstream copies.

### 12.4. Same Metric Issue, Different States Yield Different Actions

```text
RPT-D08:   AUDITED WRONG + SENT
  -> regenerate v2, approve, reissue/notify recipients

RPT-D09:   AUDITED WRONG + DRAFT
  -> regenerate/approve before first distribution

RPT-WEEK:  AUDITED WRONG + SENT
  -> regenerate from corrected runs, reissue/notify

RPT-COUNT08: AUDITED CORRECT for DISTINCT_ORDER_COUNT
  -> no metric correction based on this finding

RPT-SALES08 / RPT-FEATURE09: UNASSESSED
  -> investigate metric semantics and actual artifacts
```

## 13. PostgreSQL: Verifying Source Population and Published Emissions

### 13.1. Declared Manifest Counts Must Match Identity Lists

```sql
SELECT
    b.batch_id,
    b.manifest_state,
    b.declared_source_n,
    COUNT(e.order_id) AS listed_expected_order_n,
    b.declared_source_n=COUNT(e.order_id)
        AS declared_matches_identity_list
FROM dq_scope_batches AS b
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=b.batch_id
GROUP BY
    b.batch_id,b.manifest_state,b.declared_source_n
ORDER BY b.batch_id;
```

**Expected:** all three batches show `declared=4` and `listed=4`. With real sources, verify manifest **authority and integrity** too; two wrong numbers can still match each other.

### 13.2. Expected → Raw: Missing Source Records?

```sql
SELECT
    e.batch_id,e.order_id,e.source_version_id
FROM dq_scope_expected_orders AS e
LEFT JOIN dq_scope_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE o.order_id IS NULL
ORDER BY e.batch_id,e.order_id;
```

**Expected:** 0 rows. If raw missed `O-20261208-02` while an unexpected order arrived instead, pure row counts would hide it, whereas an **identity anti-join** catches it.

### 13.3. Raw → Expected: Arrivals Outside the Expected Source Set?

```sql
SELECT
    o.batch_id,o.order_id,o.source_version_id
FROM dq_scope_raw_orders AS o
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=o.batch_id
 AND e.order_id=o.order_id
 AND e.source_version_id=o.source_version_id
WHERE e.order_id IS NULL
ORDER BY o.batch_id,o.order_id;
```

**Expected:** 0 rows. Since the fixture builds raw cleanly, the defect **did not originate in the source identity frame**. Note this alone does not prove business monetary amounts are valid without an authoritative external ledger.

### 13.4. Published → Expected: Output IDs Outside the Manifest?

```sql
SELECT
    p.run_id,p.order_id,p.source_version_id,
    COUNT(*) AS emission_n
FROM dq_scope_published_rows AS p
JOIN dq_scope_runs AS r
  ON r.run_id=p.run_id
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE e.order_id IS NULL
GROUP BY
    p.run_id,p.order_id,p.source_version_id
ORDER BY p.run_id,p.order_id;
```

**Expected:** 0 rows. An unexpected ID is distinct from a duplicate expected key; investigate provenance and version mismatch separately.

### 13.5. Expected → Published: Missing Keys Despite Matching Row Counts?

```sql
SELECT
    r.run_id,e.order_id,e.source_version_id
FROM dq_scope_runs AS r
JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
LEFT JOIN dq_scope_published_rows AS p
  ON p.run_id=r.run_id
 AND p.order_id=e.order_id
 AND p.source_version_id=e.source_version_id
WHERE p.emission_id IS NULL
ORDER BY r.run_id,e.order_id;
```

**Expected:** 0 rows. Where **a missing order offsets a duplicated output**, combine this anti-join with multiplicity checks.

## 14. PostgreSQL: Computing Data Repair Scope at the Proper Grain

### 14.1. Identifying Duplicated Logical Order Keys

```sql
CREATE VIEW dq_scope_published_order_rollup AS
SELECT
    p.run_id,p.order_id,p.source_version_id,
    COUNT(*) AS emission_n,
    SUM(p.amount_cents)::numeric AS published_cents,
    COUNT(DISTINCT p.currency) AS currencies_n,
    COUNT(DISTINCT p.customer_id) AS customers_n,
    COUNT(DISTINCT p.source_evidence_ref)
        AS evidence_refs_n,
    MIN(p.currency) AS one_currency,
    MIN(p.customer_id) AS one_customer_id,
    MIN(p.source_evidence_ref) AS one_source_ref
FROM dq_scope_published_rows AS p
GROUP BY
    p.run_id,p.order_id,p.source_version_id;
```

This view **retains `emission_n`** and aggregates distinct version/content counts so duplicated keys are never collapsed into PASS. `MIN(...)` serves strictly for **equality checking once variant count equals 1**, never for arbitrarily picking among conflicting emissions.

### 14.2. Building the Full Expected → Actual Order Audit View

```sql
CREATE VIEW dq_scope_order_audit AS
SELECT
    r.run_id,r.batch_id,r.transform_build,
    e.order_id,e.source_version_id,
    s.customer_id AS expected_customer,
    s.currency AS expected_currency,
    s.amount_cents AS expected_cents,
    a.emission_n,
    a.published_cents,
    a.published_cents-s.amount_cents AS delta_cents,
    CASE
        WHEN s.order_id IS NULL
            THEN 'MISSING_RAW_SOURCE'
        WHEN a.order_id IS NULL
            THEN 'MISSING_PUBLISHED_ORDER'
        WHEN a.emission_n>1
            THEN 'DUPLICATED_PUBLISHED_KEY'
        WHEN a.currencies_n<>1
          OR a.one_currency IS DISTINCT FROM s.currency
            THEN 'CURRENCY_CONFLICT'
        WHEN a.customers_n<>1
          OR a.one_customer_id
             IS DISTINCT FROM s.customer_id
            THEN 'CUSTOMER_MAPPING_CONFLICT'
        WHEN a.evidence_refs_n<>1
          OR a.one_source_ref
             IS DISTINCT FROM s.raw_evidence_ref
            THEN 'SOURCE_PROVENANCE_CONFLICT'
        WHEN a.published_cents
             IS DISTINCT FROM s.amount_cents
            THEN 'AMOUNT_MISMATCH'
        ELSE 'MATCH_METADATA_ONLY'
    END AS primary_audit_state
FROM dq_scope_runs AS r
JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
LEFT JOIN dq_scope_raw_orders AS s
  ON s.batch_id=e.batch_id
 AND s.order_id=e.order_id
 AND s.source_version_id=e.source_version_id
LEFT JOIN dq_scope_published_order_rollup AS a
  ON a.run_id=r.run_id
 AND a.order_id=e.order_id
 AND a.source_version_id=e.source_version_id;
```

A record can be simultaneously **duplicated** and **amount-mismatched**, so `primary_audit_state` provides only a **primary triage category**, not the complete findings list. Production should retain separate per-rule findings plus **source receipt, schema version, time window, and evidence verification**.

### 14.3. Order Keys Requiring Remediation and Their Deltas

```sql
SELECT
    run_id,order_id,source_version_id,
    emission_n,expected_cents,published_cents,
    delta_cents,primary_audit_state
FROM dq_scope_order_audit
WHERE primary_audit_state<>'MATCH_METADATA_ONLY'
ORDER BY run_id,order_id;
```

**Expected:** strictly two rows:

| Run | Order | Emissions | Expected Cents | Published Cents | Delta Cents |
| --- | --- | ---: | ---: | ---: | ---: |
| RUN-08 | O-20261208-02 | 2 | 20,000 | 40,000 | **+20,000** |
| RUN-09 | O-20261209-03 | 2 | 30,000 | 60,000 | **+30,000** |

### 14.4. Summarizing by Run with Exact Denominators

```sql
WITH by_run AS (
    SELECT
        run_id,
        COUNT(*) AS expected_order_keys,
        COUNT(*) FILTER (
            WHERE primary_audit_state
                <> 'MATCH_METADATA_ONLY'
        ) AS affected_order_keys,
        COUNT(*) FILTER (
            WHERE emission_n>1
        ) AS duplicate_groups,
        COALESCE(
            SUM(emission_n-1) FILTER (
                WHERE emission_n>1
            ),0
        ) AS extra_emission_rows,
        SUM(expected_cents)::numeric
            AS source_cents,
        SUM(published_cents)::numeric
            AS published_cents
    FROM dq_scope_order_audit
    GROUP BY run_id
)
SELECT
    *,
    published_cents-source_cents
        AS reported_delta_cents
FROM by_run
ORDER BY run_id;
```

**Expected:**

| Run | Expected Keys | Affected Keys | Duplicate Groups | Extra Rows | Source Cents | Target Cents | Delta |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| RUN-07 | 4 | 0 | 0 | 0 | 100,000 | 100,000 | 0 |
| RUN-08 | 4 | 1 | 1 | 1 | 100,000 | 120,000 | +20,000 |
| RUN-09 | 4 | 1 | 1 | 1 | 100,000 | 130,000 | +30,000 |

**Never use output `COUNT(*)` to estimate affected source orders**: 5 output rows may stem from **one** duplicated logical order. Where actual values are null/unknown, mark aggregates **incomplete** rather than coercing missing amounts to zero with `COALESCE`.

### 14.5. Confirmed Technical Scope Does Not Equal Cash Loss

Within the scope of 12 source order versions:

```text
Affected distinct source order keys:    2 / 12 = 16.67%
Affected published runs:               2 / 3 = 66.67%
Extra published row fraction:          2 / 14 = 14.29%
Underlying reported amount deviation: 50000 / 300000 = 16.67%
```

Each ratio uses a **different denominator**; never call 66.67% affected runs "66.67% of customers affected." **Never** equate a $500 reported overstatement with $500 in collected cash, refunds, or financial loss absent payment, ledger, or decision evidence.

## 15. PostgreSQL: Auditing Every Report from Source, Not Just Lineage

### 15.1. Which Runs Did Each Report Consume?

```sql
SELECT
    a.report_id,a.report_family,
    a.publication_state,a.content_audit_state,
    ARRAY_AGG(i.run_id ORDER BY i.run_id)
        AS exact_input_runs,
    BOOL_OR(r.transform_build='revenue-v2')
        AS has_new_build_dependency
FROM dq_scope_report_artifacts AS a
JOIN dq_scope_report_inputs AS i
  ON i.report_id=a.report_id
JOIN dq_scope_runs AS r
  ON r.run_id=i.run_id
GROUP BY
    a.report_id,a.report_family,
    a.publication_state,a.content_audit_state
ORDER BY a.report_id;
```

**Expected:** six artifacts depend on at least one `revenue-v2` run; `RPT-D07` depends solely on `v1`. Among those six:

- Three report artifacts are **confirmed content-incorrect**.
- `RPT-COUNT08` has a **verified correct distinct count** for the audited metric.
- Two artifacts remain **unaudited**, and must neither be tagged wrong nor cleared.

This proves **lineage to a buggy build identifies the audit candidate set**, not automatically the set confirmed requiring edits.

### 15.2. Preventing One Source Batch from Being Linked Twice Without Rules

If a report references **two replays of the same source batch** while the report contract counts each batch **once**, summing across input runs inflates totals twice. Detect with:

```sql
SELECT
    i.report_id,r.batch_id,
    COUNT(*) AS run_versions_for_same_batch,
    ARRAY_AGG(i.run_id ORDER BY i.run_id) AS runs
FROM dq_scope_report_inputs AS i
JOIN dq_scope_runs AS r ON r.run_id=i.run_id
GROUP BY i.report_id,r.batch_id
HAVING COUNT(*)>1;
```

**Fixture expectation:** 0 rows. If rows appear, verify whether the report treats **distinct runs as distinct periods** or must select **one approved final run per batch**. Never lexically pick `MAX(run_id)` as latest.

### 15.3. Computing Expected vs. Target Metrics Across Exact Input Runs

```sql
CREATE VIEW dq_scope_report_metric_audit AS
WITH source_input AS (
    SELECT DISTINCT
        i.report_id,
        r.batch_id,
        o.order_id,o.source_version_id,
        o.amount_cents
    FROM dq_scope_report_inputs AS i
    JOIN dq_scope_runs AS r
      ON r.run_id=i.run_id
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
),
source_by_report AS (
    SELECT
        report_id,
        COUNT(*) AS source_order_n,
        SUM(amount_cents)::numeric AS source_cents
    FROM source_input
    GROUP BY report_id
),
published_input AS (
    SELECT
        i.report_id,
        r.batch_id,
        p.run_id,
        p.emission_id,
        p.order_id,p.source_version_id,
        p.amount_cents
    FROM dq_scope_report_inputs AS i
    JOIN dq_scope_runs AS r
      ON r.run_id=i.run_id
    JOIN dq_scope_published_rows AS p
      ON p.run_id=r.run_id
),
published_by_report AS (
    SELECT
        report_id,
        COUNT(*) AS published_row_n,
        COUNT(DISTINCT (
            batch_id,order_id,source_version_id
        )) AS published_distinct_order_n,
        SUM(amount_cents)::numeric AS published_cents
    FROM published_input
    GROUP BY report_id
),
metric_comparisons AS (
    SELECT
        a.report_id,
        a.report_family,
        a.artifact_version,
        a.publication_state,
        a.content_audit_state,
        a.metric_kind,
        a.observed_metric_value,
        s.source_order_n,
        s.source_cents,
        p.published_row_n,
        p.published_distinct_order_n,
        p.published_cents,
        CASE a.metric_kind
            WHEN 'REVENUE_USD_CENTS'
                THEN s.source_cents
            WHEN 'DISTINCT_ORDER_COUNT'
                THEN s.source_order_n::numeric
            ELSE NULL
        END AS expected_metric_value,
        CASE a.metric_kind
            WHEN 'REVENUE_USD_CENTS'
                THEN p.published_cents
            WHEN 'DISTINCT_ORDER_COUNT'
                THEN p.published_distinct_order_n::numeric
            ELSE NULL
        END AS computed_published_metric_value
    FROM dq_scope_report_artifacts AS a
    LEFT JOIN source_by_report AS s
      ON s.report_id=a.report_id
    LEFT JOIN published_by_report AS p
      ON p.report_id=a.report_id
)
SELECT
    c.*,
    c.observed_metric_value-c.expected_metric_value
        AS reported_delta_vs_source,
    CASE
        WHEN c.content_audit_state='UNASSESSED'
            THEN 'UNASSESSED_POTENTIALLY_EXPOSED'
        WHEN c.expected_metric_value IS NULL
          OR c.computed_published_metric_value IS NULL
            THEN 'INDETERMINATE_INPUT_METRIC'
        WHEN c.observed_metric_value
             IS DISTINCT FROM c.expected_metric_value
            THEN 'CONFIRMED_INCORRECT'
        ELSE 'VERIFIED_CORRECT_FOR_AUDITED_METRICS'
    END AS report_audit_state,
    CASE
        WHEN c.content_audit_state='UNASSESSED'
            THEN NULL
        ELSE c.observed_metric_value
             IS NOT DISTINCT FROM
             c.computed_published_metric_value
    END AS observed_matches_computed_target
FROM metric_comparisons AS c;
```

**Explanation:**

- **Expected metric** is computed directly from **raw source orders** across the declared input runs, never using buggy outputs as the oracle.
- **Computed published metric** is computed from published emissions over the same input runs.
- **Observed metric** is the value **recorded inside the artifact** in this synthetic fixture.
- Whenever observed disagrees with expected under an authoritative contract ⇒ **`CONFIRMED_INCORRECT`**. `observed_matches_computed_target` additionally checks whether the report reflects the published table or carries an independent query defect.
- When `UNASSESSED` lacks verified metric semantics ⇒ keep **`NULL`/`UNASSESSED`**, never converting unknown to **correct = 0**.

**Important scope note:** With multiple currencies, revisions, or filtered reports, `SUM(raw amount)` cannot act directly as a universal oracle; apply the exact **report contract: filters, exchange rates, statuses, date groupings, units, and versions**. This fixture simplifies to single-currency USD, disjoint days, and one approved run per batch.

### 15.4. Expected Audit Results per Artifact

```sql
SELECT
    report_id,publication_state,metric_kind,
    observed_metric_value,expected_metric_value,
    computed_published_metric_value,
    reported_delta_vs_source,
    report_audit_state
FROM dq_scope_report_metric_audit
ORDER BY report_id;
```

| Report | Expected Metric | Observed Metric | Delta | Audit State |
| --- | ---: | ---: | ---: | --- |
| RPT-D07 | 100,000 cents | 100,000 cents | 0 | `VERIFIED_CORRECT` |
| RPT-D08 | 100,000 cents | **120,000 cents** | **+20,000** | `CONFIRMED_INCORRECT` |
| RPT-D09 | 100,000 cents | **130,000 cents** | **+30,000** | `CONFIRMED_INCORRECT` |
| RPT-WEEK | 300,000 cents | **350,000 cents** | **+50,000** | `CONFIRMED_INCORRECT` |
| RPT-COUNT08 | 4 orders | 4 orders | 0 | `VERIFIED_CORRECT` |
| RPT-SALES08 | Not yet audited | NULL | NULL | `UNASSESSED` |
| RPT-FEATURE09 | Not yet audited | NULL | NULL | `UNASSESSED` |

Status labels in the table are abbreviated; SQL returns full strings `VERIFIED_CORRECT_FOR_AUDITED_METRICS` and `UNASSESSED_POTENTIALLY_EXPOSED`. Never add `4 orders` to USD cents.

### 15.5. Accurate Report Despite Defective Upstream Dependency

`RPT-COUNT08` computes `COUNT(DISTINCT order_id, version)` (equivalent here to `COUNT(DISTINCT (batch, order_id, version))`). Since duplicate emissions preserved **4 distinct keys**, the reported count **remains accurate at 4**. Claiming "every artifact reading RUN-08 needs fixing" is false. Conversely, **one accurate metric does not certify the whole workbook**; document audit coverage per metric/page rather than stamping the whole artifact clean.

## 16. PostgreSQL: Full Inventory Classification and Conditional Bounds

### 16.1. Counting Artifacts by Evidence Status

```sql
SELECT
    report_audit_state,
    COUNT(*) AS artifact_n
FROM dq_scope_report_metric_audit
GROUP BY report_audit_state
ORDER BY report_audit_state;
```

**Expected:**

```text
CONFIRMED_INCORRECT                    3
UNASSESSED_POTENTIALLY_EXPOSED       2
VERIFIED_CORRECT_FOR_AUDITED_METRICS 2
```

### 16.2. Among the Three Bad Reports, Which Were Sent?

```sql
SELECT
    publication_state,
    COUNT(*) AS confirmed_incorrect_report_n,
    ARRAY_AGG(
        report_id ORDER BY report_id
    ) AS artifacts
FROM dq_scope_report_metric_audit
WHERE report_audit_state='CONFIRMED_INCORRECT'
GROUP BY publication_state
ORDER BY publication_state;
```

**Expected:** `SENT=2` (`RPT-D08`, `RPT-WEEK`), `DRAFT=1` (`RPT-D09`). A broken `DRAFT` **requires rebuilding prior to release**, not sending a spurious retraction to people who never received it.

### 16.3. Lower/Upper Bounds Within the Known Catalog

```sql
SELECT
    COUNT(*) AS catalog_artifact_n,
    COUNT(*) FILTER (
        WHERE report_audit_state='CONFIRMED_INCORRECT'
    ) AS confirmed_correction_needed_n,
    COUNT(*) FILTER (
        WHERE report_audit_state=
            'UNASSESSED_POTENTIALLY_EXPOSED'
    ) AS requires_audit_n,
    COUNT(*) FILTER (
        WHERE report_audit_state=
            'VERIFIED_CORRECT_FOR_AUDITED_METRICS'
    ) AS confirmed_metric_correct_n,
    COUNT(*) FILTER (
        WHERE report_audit_state='CONFIRMED_INCORRECT'
           OR report_audit_state=
              'UNASSESSED_POTENTIALLY_EXPOSED'
    ) AS potential_max_in_list_n
FROM dq_scope_report_metric_audit;
```

**Expected:** catalog=7, confirmed correction needed=3, requires audit=2, verified correct=2, **conditional potential maximum=5**.

Bound derivation:

\[
3 \leq N_{\mathrm{incorrect\ in\ catalog}}
\leq 3+2=5
\]

**Holds only if** the catalog truly contains all seven artifacts, the two verified-correct reports audited all relevant metrics, and the two remaining rows account for every unassessed asset **within that catalog**. It is **not** a company-wide upper bound if external exports, emails, caches, or unregistered reports exist.

### 16.4. Audit Coverage Must Use the Catalog Denominator

```sql
SELECT
    COUNT(*) AS catalog_n,
    COUNT(*) FILTER (
        WHERE content_audit_state='AUDITED'
    ) AS audited_n,
    ROUND(
        100.0 * COUNT(*) FILTER (
            WHERE content_audit_state='AUDITED'
        ) / NULLIF(COUNT(*),0),2
    ) AS audit_coverage_pct
FROM dq_scope_report_artifacts;
```

**Expected:** `5/7 = 71.43%`. While 3 out of 5 audited artifacts failed, **`3/5 = 60%`** reflects only the **fixture's audited subset**, not an unbiased random estimate across production if the two unaudited assets differ systematically in type or risk.

### 16.5. SQL Listing Potential Artifacts Requiring Audit

```sql
SELECT
    report_id,report_family,publication_state,
    metric_kind,report_audit_state
FROM dq_scope_report_metric_audit
WHERE report_audit_state=
    'UNASSESSED_POTENTIALLY_EXPOSED'
ORDER BY report_id;
```

**Expected:** `RPT-SALES08` (`PUBLISHED`) and `RPT-FEATURE09` (`MATERIALIZED`). Both read defective runs; inspect artifact-level semantics, caches, and consumer accesses—**do not lump them straight into "confirmed reports needing content correction."**

## 17. PostgreSQL: Measuring Distribution Exposure Without Multiplying Retries

### 17.1. Delivery Events for Confirmed-Incorrect Reports

```sql
SELECT
    d.report_id,d.recipient_id,
    COUNT(*) AS attempts,
    COUNT(*) FILTER (
        WHERE d.delivery_status='SUCCEEDED'
    ) AS succeeded_attempts,
    ARRAY_AGG(
        d.delivery_attempt_id ORDER BY d.delivered_at
    ) AS attempt_ids
FROM dq_scope_deliveries AS d
JOIN dq_scope_report_metric_audit AS a
  ON a.report_id=d.report_id
WHERE a.report_audit_state='CONFIRMED_INCORRECT'
GROUP BY d.report_id,d.recipient_id
ORDER BY d.report_id,d.recipient_id;
```

**Expected:** four report–recipient pairs: `D08/FINANCE` (1), `D08/SALES` (1), `WEEK/EXECUTIVE` (1), `WEEK/FINANCE` (**2 attempts**, one retry).

### 17.2. Separating Five Attempts from Four Reissue Obligations

```sql
WITH affected_successes AS (
    SELECT
        d.report_id,d.recipient_id,
        d.delivery_attempt_id
    FROM dq_scope_deliveries AS d
    JOIN dq_scope_report_metric_audit AS a
      ON a.report_id=d.report_id
    WHERE a.report_audit_state='CONFIRMED_INCORRECT'
      AND d.delivery_status='SUCCEEDED'
)
SELECT
    COUNT(*) AS succeeded_delivery_attempt_n,
    COUNT(DISTINCT (
        report_id,recipient_id
    )) AS distinct_report_recipient_pair_n,
    COUNT(DISTINCT recipient_id)
        AS distinct_recipient_identity_n,
    COUNT(DISTINCT report_id)
        AS distinct_delivered_incorrect_report_n
FROM affected_successes;
```

**Expected:** **5 attempts, 4 report–recipient pairs, 3 recipients, 2 incorrect reports delivered**. Reissuing corrections must address **at least** those four observed obligations per policy. Never claim complete distribution audit coverage if delivery logs have gaps.

### 17.3. Never Confuse Delivered with Opened or Acted Upon

```text
SUCCEEDED delivery attempt:
  accepted by configured transport/recipient endpoint

Report-recipient pair:
  one distinct targeted recipient of an artifact version

Read/open event:
  NOT provided in this fixture

Confirmed business decision:
  NOT provided in this fixture

Financial/customer harm:
  NOT ESTABLISHED by delivery metadata
```

If a `recipient_id` represents a **mailing list** or shared workspace, one `recipient_id` does not map 1:1 to one person; obtain authorized membership lists or runtime access logs before estimating human exposure. Furthermore, a successful retry of the same artifact never increases the number of distinct content versions needing repair.

### 17.4. Never Generate Reissue Tasks from the Delivery Attempts Table

Wrong:

```sql
-- ANTI-PATTERN: sending one corrected report per old
-- delivery attempt -> sends to FINANCE twice.
SELECT report_id,recipient_id
FROM dq_scope_deliveries
WHERE report_id='RPT-WEEK';
```

Instead, after compiling an **authorized recipient list** across channels, construct **distinct corrected-report-version → recipient obligations** keyed by an **idempotency key** per obligation. Transport may retry safely if needed, yet **never enqueue two business notification tasks** for the same recipient and version when policy expects once-only delivery.

## 18. Decision Matrix: Fix Now, Audit First, or Leave Untouched?

### 18.1. Matrix by Content Audit and Distribution State

| Audit State | Distribution State | Recommended Action | What Not to Do |
| --- | --- | --- | --- |
| `CONFIRMED_INCORRECT` | `SENT` | **Regenerate → review/approve → reissue** replacement and notify | Never patch only warehouse and forget emails/exports |
| `CONFIRMED_INCORRECT` | `DRAFT` | **Rebuild before send**; lock bad draft/version | Never issue retraction notices when nothing shipped |
| `CONFIRMED_INCORRECT` | `PUBLISHED` | Hide/mark invalid and replace with new version per policy | Never silently overwrite copies already accessed |
| `CONFIRMED_INCORRECT` | `MATERIALIZED` | Recompute materialization and run downstream checks | Never assume refreshes happen automatically |
| `VERIFIED_CORRECT` | Any | Leave audited metric unchanged; attach evidence/scope | Never rebuild needlessly solely from lineage links |
| `UNASSESSED` | `PUBLISHED`/`MATERIALIZED` | **Audit first**; contain based on business criticality | Never declare safe or defective prematurely |
| `UNASSESSED` | `SENT` | Discover copies/downloads/receipts and audit urgently | Never equate delivery with proof of wrong content |
| `UNKNOWN NOT INVENTORIED` | Unknown | Catalog discovery and telemetry gap assessment | Never default unknown count to zero |

### 18.2. Prioritizing by Business Risk Rather Than Raw Dollar Sums

A $300 `DRAFT` error never sent can wait until before its scheduled release; a $200 `SENT` error already feeding finance sign-offs deserves **higher urgency**. Meanwhile, an unaudited materialized feature feeding automated real-time decisions may demand immediate containment even before confirming which fields broke.

Decision dimensions:

- **Confirmed metric incorrectness:** do we have file/version-specific discrepancy proof?
- **Distribution/exposure:** sent, published, cached, exported, or read?
- **Business criticality:** financial control, compliance audit, customer impact, or exploratory BI?
- **Deadline/irreversibility:** pending signatures, settlement cutoffs, or ML retraining windows?
- **Recompute cost:** are source snapshots/versions retained, and how many jobs rerun?
- **Dependency fan-out:** how many downstream consumers and multi-hop links exist?
- **Containment options:** revoke, invalidate caches, or fall back temporarily to last-known-good?
- **Evidence completeness:** do source truth and metric definitions exist to verify?

**Incident severity** and **remediation execution order** need not match identically: an unaudited asset feeding critical real-time decisions may jump ahead of a confirmed-wrong yet un-sent or non-critical report.

### 18.3. Dependency Graph for Scheduling Recovery

```mermaid
flowchart TD
    A["Fix join grain + verified source snapshots"] --> B["Corrected RUN-08@v3"]
    A --> C["Corrected RUN-09@v3"]
    B --> D["RPT-D08@v2 corrected"]
    C --> E["RPT-D09@v2 corrected"]
    B --> F["RPT-WEEK@v2 corrected"]
    C --> F
    G["RUN-07 good verified"] --> F
    D --> H["Resend/notify FINANCE + SALES"]
    F --> I["Resend/notify FINANCE + EXECUTIVE"]
    E --> J["Approve draft before first send"]
    B --> K["Audit RPT-SALES08"]
    C --> L["Audit RPT-FEATURE09"]
```

Whenever a weekly report persists a materialized snapshot, **fixing daily reports does not automatically update the weekly report**. Regenerate each dependent artifact via versioned lineage and re-verify its metrics.

## 19. PostgreSQL: Building a Correction Manifest Without Equating "Unassessed = Wrong"

### 19.1. Defining Tasks per Artifact Version

```sql
CREATE TABLE dq_scope_correction_tasks (
    task_id             TEXT PRIMARY KEY,
    report_id           TEXT NOT NULL
        REFERENCES dq_scope_report_artifacts(report_id),
    task_kind           TEXT NOT NULL
        CHECK (task_kind IN (
            'REBUILD_AND_REISSUE',
            'REBUILD_BEFORE_SEND',
            'AUDIT_DEPENDENCY'
        )),
    task_state          TEXT NOT NULL
        CHECK (task_state IN (
            'OPEN','IN_PROGRESS','REBUILT',
            'VERIFIED','APPROVED','CLOSED'
        )),
    priority_class      TEXT NOT NULL,
    owner_role          TEXT NOT NULL,
    correction_reason   TEXT NOT NULL,
    corrected_artifact_ref TEXT,
    created_at          TIMESTAMPTZ NOT NULL,
    UNIQUE(report_id,task_kind)
);
```

This table **does not itself dispatch notifications or rebuild reports**; it tracks remediation work in the sandbox. Production requires approvals, task state histories, and separate idempotency/recipient obligations.

### 19.2. Generating Tasks by State Rather Than `WHERE impacted = true`

```sql
INSERT INTO dq_scope_correction_tasks (
    task_id,report_id,task_kind,task_state,
    priority_class,owner_role,correction_reason,
    corrected_artifact_ref,created_at
)
SELECT
    'TASK-' || report_id,
    report_id,
    CASE
        WHEN report_audit_state='CONFIRMED_INCORRECT'
         AND publication_state='SENT'
            THEN 'REBUILD_AND_REISSUE'
        WHEN report_audit_state='CONFIRMED_INCORRECT'
            THEN 'REBUILD_BEFORE_SEND'
        ELSE 'AUDIT_DEPENDENCY'
    END AS task_kind,
    'OPEN',
    CASE
        WHEN publication_state='SENT'
            THEN 'HIGH'
        WHEN report_audit_state=
             'UNASSESSED_POTENTIALLY_EXPOSED'
            THEN 'REVIEW_BY_CRITICALITY'
        ELSE 'MEDIUM'
    END,
    CASE
        WHEN report_id='RPT-FEATURE09'
            THEN 'feature_platform_owner'
        WHEN report_id='RPT-SALES08'
            THEN 'sales_data_owner'
        ELSE 'revenue_reporting_owner'
    END,
    report_audit_state,
    NULL,
    TIMESTAMPTZ '2026-12-10 04:00:00+00'
FROM dq_scope_report_metric_audit
WHERE report_audit_state IN (
    'CONFIRMED_INCORRECT',
    'UNASSESSED_POTENTIALLY_EXPOSED'
);
```

**Expected:** **5 tasks**, yet **only three are confirmed to need content changes**. The two `AUDIT_DEPENDENCY` tasks require investigation first; if their metrics prove accurate, close them with audit evidence without regeneration. The task table tracks **remediation workload**, **never display "5 confirmed wrong reports."**

### 19.3. Summarizing Tasks by Kind

```sql
SELECT
    task_kind,
    COUNT(*) AS task_n,
    ARRAY_AGG(
        report_id ORDER BY report_id
    ) AS reports
FROM dq_scope_correction_tasks
GROUP BY task_kind
ORDER BY task_kind;
```

**Expected:**

| Task Kind | Count | Artifacts |
| --- | ---: | --- |
| `REBUILD_AND_REISSUE` | 2 | RPT-D08, RPT-WEEK |
| `REBUILD_BEFORE_SEND` | 1 | RPT-D09 |
| `AUDIT_DEPENDENCY` | 2 | RPT-FEATURE09, RPT-SALES08 |

### 19.4. Separating Data-Run Repair from Report Repair

The two broken runs `RUN-08` and `RUN-09` require **corrected output versions**, which does not map 1:1 to **two report tasks**. Model all layers explicitly:

```text
Data correction:
  corrected RUN-08 (source day 08)
  corrected RUN-09 (source day 09)

Report correction:
  RPT-D08 v2 from corrected RUN-08
  RPT-D09 v2 from corrected RUN-09
  RPT-WEEK v2 from RUN-07 + corrected RUN-08/09

Exposure/notification:
  distinct recipient obligations for SENT versions

Dependency audit:
  RPT-SALES08, RPT-FEATURE09
```

**Never rebuild every catalog report blindly**, since reports verified correct for their metrics may require no edit. If a clean report still refreshes due to downstream contract rules, document a **separate operational reason**.

## 20. Generating Order-Grain Corrected Output and Checking the Recovery Gate

### 20.1. Producing Candidate Output Without Shipment Multiplication

```sql
WITH shipments_by_order AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_scope_shipments
    GROUP BY batch_id,order_id,source_version_id
),
corrected_order_grain AS (
    SELECT
        r.run_id,r.batch_id,
        o.order_id,o.source_version_id,
        o.currency,o.amount_cents,
        COALESCE(s.shipment_n,0) AS shipment_n
    FROM dq_scope_runs AS r
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
    LEFT JOIN shipments_by_order AS s
      ON s.batch_id=o.batch_id
     AND s.order_id=o.order_id
     AND s.source_version_id=o.source_version_id
)
SELECT
    run_id,
    COUNT(*) AS candidate_order_rows,
    COUNT(DISTINCT (
        order_id,source_version_id
    )) AS candidate_distinct_orders,
    SUM(amount_cents)::numeric AS candidate_total_cents
FROM corrected_order_grain
GROUP BY run_id
ORDER BY run_id;
```

**Expected:** every run yields **4 rows, 4 distinct keys, 100,000 cents**. This is strictly a **candidate `SELECT`** and does not yet materialize `RUN-08@v3` or `RUN-09@v3`. Production must create **new immutable output versions** carrying complete schema/status/currency, event-time context, and owner approval.

### 20.2. Corrections Must Not Simply "Have the Right Sum"

A candidate could be wrong per order while summing to 100,000 if order A is **+10,000 cents** and order B is **−10,000 cents**. The recovery gate must verify all of:

1. Expected manifest identity set matches the corrected target identity set bidirectionally.
2. Each corrected order key emits **strictly one final record**.
3. **Per-key** source amount, currency, customer, status/version, and provenance match.
4. Required DQ checks, reference readiness, rules, and evidence are verified.
5. Dataset-level aggregates match under exact currency and accounting rules.
6. Final publication approval covers **that exact corrected run version**.

### 20.3. Corrected Reports Must Pin New Input Versions

```text
RPT-D08@v1 -> RUN-08 revenue-v2 (bad)
RPT-D08@v2 -> RUN-08@corrected-v3 (verified)

RPT-WEEK@v1 -> RUN-07 + RUN-08 + RUN-09 (bad)
RPT-WEEK@v2 -> RUN-07 + RUN-08@corrected-v3
                         + RUN-09@corrected-v3
```

Fixing the source mart without bumping the **report artifact version** leaves recipients holding stale **PDF/XLSX/email copies**. Conversely, sending one updated PDF without refreshing downstream feature stores leaves automated models reading bad data.

### 20.4. Never Overwrite Defective Runs or Erase History

Each correction case should track:

```json
{
  "correction_case_id": "CORR-20261210-01",
  "affected_run_refs": ["RUN-08", "RUN-09"],
  "corrected_run_refs": [
    "RUN-08@corrected-v3",
    "RUN-09@corrected-v3"
  ],
  "supersedes_report_versions": [
    "RPT-D08@v1",
    "RPT-D09@v1",
    "RPT-WEEK@v1"
  ],
  "required_gates": [
    "SOURCE_IDENTITY_COVERAGE",
    "ONE_ROW_PER_ORDER",
    "PER_ORDER_AMOUNT_FIDELITY",
    "DATASET_RECONCILIATION",
    "EVIDENCE_INTEGRITY",
    "APPROVED_PUBLICATION"
  ],
  "state": "PLANNED_NOT_EXECUTED"
}
```

This JSON represents a **planned fixture record**, not an executed or published output. `supersedes` preserves `v1` audit history while directing consumers to adopt the approved replacement and invalidate stale copies.

## 21. Bounds, Sampling Estimates, and Uncertainty When Catalogs Are Incomplete

### 21.1. Deterministic Bounds Within a Known Scope

Let:

\[
C=\text{confirmed incorrect artifacts},\quad
U=\text{unaudited artifacts in catalog},
\]
\[
V=\text{verified correct artifacts within metric scope}.
\]

In our fixture catalog:

\[
C=3,\quad U=2,\quad V=2,\quad C+U+V=7.
\]

Assuming the catalog is **complete** and the two verified artifacts cover full metric scope:

\[
3\le N_{\text{incorrect}} \le 5.
\]

**This is a logical bound**, not a probabilistic confidence interval. If 20 exports exist outside the catalog, `5` cannot serve as an upper bound. If an audited metric covered only one of ten sheets inside a workbook, the whole workbook cannot be certified clean.

### 21.2. Reporting All Three Statuses Simultaneously

```text
Confirmed required content corrections:       3
Known lineage-exposed artifacts to audit:     2
Potential inventory outside catalog:          UNKNOWN

Confirmed already-SENT wrong artifacts:       2
Distinct observed correction recipients:      3
Distinct observed report-recipient pairs:     4
Known transport retries included in attempts: 1
```

Saying `"5 reports must be fixed"` overstates confirmed evidence: **2 of those 5 are merely queued for audit**. Saying `"at most 5 across the company"` is equally false when catalog completeness is unverified.

### 21.3. Sampling Design When 100% Scanning Is Infeasible

When facing 100,000 report versions or exports, estimation via sampling requires:

- An authoritative **population frame** of artifact versions (not just files scraped from one convenient folder).
- Probability sampling with documented inclusion probabilities, random seed, strata, and sampling units.
- Stratification by **build, source day, report family, channel, and criticality** so high-risk items are never missed.
- Clear definition of **"incorrect"** under a versioned contract; never score "inaccessible file" as valid.
- Accounting for overlapping lineage rather than treating daily and weekly reports as independent observations of **unique source impact**.
- **Census inspection** for critical financial/control reports, reserving sampling for lower-risk long-tail outputs.

Arithmetic illustration: a catalog holds **500 report artifacts**; drawing **100 via simple random sampling without replacement** yields **12 confirmed incorrect**:

\[
\hat p=\frac{12}{100}=12\%,\quad
\widehat N_{\mathrm{incorrect}}=500\times0.12=60.
\]

Approximate standard error with finite-population correction:

\[
SE(\hat p)\approx
\sqrt{\frac{\hat p(1-\hat p)}{n}
\times\frac{N-n}{N-1}}
=\sqrt{\frac{0.12\times0.88}{100}
\times\frac{400}{499}}
\approx0.0291.
\]

An **approximate** \(\hat p \pm 1.96\,SE\) interval gives **6.3%–17.7%**, roughly **31–89 artifacts** out of 500. This is purely a **statistical illustration**, not a hard deterministic bound; small proportions, complex designs, clustering, or selection bias require tailored estimators. Never apply this to the 7-artifact fixture: all 7 are already enumerated directly, so deterministic bounds apply.

### 21.4. Sampling "Reports That Triggered Alerts" Misrepresents the Population

Sampling 100 reports **flagged for revenue spikes** and finding 12 defects yields `12%` strictly over **alert-selected reports**. Never multiply that by 500 total reports without proper probability sampling weights. Surviving folders past retention expiry also introduce survivorship/selection bias.

### 21.5. Never Use Statistical Estimates to Bypass Critical Gates

Even if an estimated defect rate is 1%, **one confirmed-incorrect settlement-critical report** can trigger policy blocking and mandatory notice. Sampling intervals aid **capacity planning and discovery**, **never substituting for verification of critical assets**.

## 22. Java 17+: Independent Scope and Report-Artifact Reconciler

The following program uses **pure JDK 17** without databases, brokers, or external libraries. It simulates the **exact 12 orders / 14 emissions / 7 artifacts / 5 delivery attempts** modeled in PostgreSQL. It **does not claim to have read live systems or real report files**: `AUDITED` represents synthetic metadata carrying declared observed values.

### 22.1. Invariants to Enforce

- Construct the **expected order key set independently** of outputs and confirm raw contains all expected keys.
- Retain **`List<PublishedRow>` per logical order key**; never overwrite duplicates while populating a `Map`.
- Compute unique underlying reported delta **from the run/record grain**, never summing daily and weekly report deltas together.
- For audited reports, compare **observed report metrics** against **source-derived expected metrics**; never let outputs validate themselves.
- Keep `UNASSESSED` reports with **null observed metric**, explicitly preserving unknown status.
- Separate **report content classification** from **distribution status** and distinct recipient obligations.
- Never infer cash loss from published-metric deltas or transport delivery attempts.

### 22.2. Complete Java 17 Program

```java
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class AffectedReportsScopeDemo {
    record SourceKey(
        String batchId,
        String orderId,
        String sourceVersion
    ) {}

    record RawOrder(
        SourceKey key,
        String currency,
        long amountCents
    ) {}

    record Shipment(
        String shipmentId,
        SourceKey order
    ) {}

    record Run(
        String runId,
        String batchId,
        String build
    ) {}

    record PublishedRow(
        String emissionId,
        String runId,
        SourceKey key,
        String currency,
        long amountCents,
        String shipmentId
    ) {}

    enum MetricKind {
        REVENUE_USD_CENTS,
        DISTINCT_ORDER_COUNT,
        UNASSESSED
    }

    record ReportArtifact(
        String reportId,
        String distributionState,
        MetricKind metric,
        Long observedValue,
        boolean audited
    ) {}

    record ReportInput(
        String reportId,
        String runId
    ) {}

    record DeliveryAttempt(
        String attemptId,
        String reportId,
        String recipientId,
        boolean succeeded
    ) {}

    record ReportRecipient(
        String reportId,
        String recipientId
    ) {}

    record RunAudit(
        String runId,
        int expectedOrderKeys,
        int publishedRows,
        int distinctPublishedKeys,
        int affectedOrderKeys,
        int extraPublishedRows,
        long sourceCents,
        long publishedCents
    ) {
        long deltaCents() {
            return Math.subtractExact(
                publishedCents,sourceCents
            );
        }
    }

    record ReportAudit(
        String reportId,
        String distributionState,
        MetricKind metric,
        Long expectedValue,
        Long observedValue,
        Long computedPublishedValue,
        String classification
    ) {}

    record DeliverySummary(
        int successfulAttempts,
        int distinctReportRecipientPairs,
        int distinctRecipients,
        int distinctIncorrectReportsDelivered
    ) {}

    static String batchId(int day) {
        return String.format("B-202612%02d",day);
    }

    static String runId(int day) {
        return String.format("RUN-%02d",day);
    }

    static SourceKey key(int day,int i) {
        return new SourceKey(
            batchId(day),
            String.format("O-202612%02d-%02d",day,i),
            "V1"
        );
    }

    static Map<String,Set<SourceKey>> manifest() {
        Map<String,Set<SourceKey>> result =
            new LinkedHashMap<>();
        for (int day=7;day<=9;day++) {
            Set<SourceKey> keys = new HashSet<>();
            for (int i=1;i<=4;i++) {
                keys.add(key(day,i));
            }
            result.put(batchId(day),Set.copyOf(keys));
        }
        return Map.copyOf(result);
    }

    static List<RawOrder> rawFixture() {
        List<RawOrder> result = new ArrayList<>();
        for (int day=7;day<=9;day++) {
            for (int i=1;i<=4;i++) {
                result.add(new RawOrder(
                    key(day,i),"USD",i*10000L
                ));
            }
        }
        return List.copyOf(result);
    }

    static List<Shipment> shipmentsFixture() {
        List<Shipment> result = new ArrayList<>();
        for (int day=7;day<=9;day++) {
            for (int i=1;i<=3;i++) {
                result.add(new Shipment(
                    "S-" + key(day,i).orderId() + "-A",
                    key(day,i)
                ));
            }
        }
        result.add(new Shipment(
            "S-O-20261208-02-B",key(8,2)
        ));
        result.add(new Shipment(
            "S-O-20261209-03-B",key(9,3)
        ));
        return List.copyOf(result);
    }

    static List<Run> runsFixture() {
        return List.of(
            new Run(runId(7),batchId(7),"revenue-v1"),
            new Run(runId(8),batchId(8),"revenue-v2"),
            new Run(runId(9),batchId(9),"revenue-v2")
        );
    }

    static List<PublishedRow> publishFixture(
        List<Run> runs,
        List<RawOrder> raw,
        List<Shipment> shipments
    ) {
        Map<SourceKey,List<Shipment>> byOrder =
            new HashMap<>();
        for (Shipment s : shipments) {
            byOrder.computeIfAbsent(
                s.order(),ignored -> new ArrayList<>()
            ).add(s);
        }

        List<PublishedRow> output = new ArrayList<>();
        for (Run run : runs) {
            for (RawOrder source : raw) {
                if (!source.key().batchId().equals(
                        run.batchId())) {
                    continue;
                }
                List<Shipment> children = byOrder
                    .getOrDefault(source.key(),List.of());

                if ("revenue-v1".equals(run.build())
                        || children.isEmpty()) {
                    // v1 keeps valid grain; v2 no-shipment
                    // LEFT JOIN produces one placeholder row.
                    output.add(new PublishedRow(
                        "E-" + run.runId() + "-"
                            + source.key().orderId()
                            + "-ONE",
                        run.runId(),source.key(),
                        source.currency(),
                        source.amountCents(),null
                    ));
                } else {
                    // INTENTIONALLY BUGGY: each shipment emits
                    // a copy of the order-grain amount.
                    for (Shipment child : children) {
                        output.add(new PublishedRow(
                            "E-" + run.runId() + "-"
                                + source.key().orderId()
                                + "-" + child.shipmentId(),
                            run.runId(),source.key(),
                            source.currency(),
                            source.amountCents(),
                            child.shipmentId()
                        ));
                    }
                }
            }
        }
        return List.copyOf(output);
    }

    static Map<SourceKey,RawOrder> indexedRaw(
        List<RawOrder> raw,
        Map<String,Set<SourceKey>> sourceManifest
    ) {
        Map<SourceKey,RawOrder> indexed =
            new HashMap<>();
        for (RawOrder order : raw) {
            if (order==null || order.key()==null
                    || indexed.putIfAbsent(
                        order.key(),order
                    )!=null
                    || !"USD".equals(order.currency())
                    || order.amountCents()<0) {
                throw new IllegalStateException(
                    "Invalid or duplicate raw source"
                );
            }
        }
        Set<SourceKey> expected = new HashSet<>();
        for (Set<SourceKey> keys :
                sourceManifest.values()) {
            expected.addAll(keys);
        }
        if (!expected.equals(indexed.keySet())) {
            throw new IllegalStateException(
                "SOURCE_IDENTITY_FRAME_MISMATCH"
            );
        }
        return indexed;
    }

    static Map<String,List<PublishedRow>> byRun(
        List<PublishedRow> emitted
    ) {
        Map<String,List<PublishedRow>> result =
            new HashMap<>();
        Set<String> emissionIds = new HashSet<>();
        for (PublishedRow p : emitted) {
            if (p==null
                    || !emissionIds.add(p.emissionId())
                    || !"USD".equals(p.currency())
                    || p.amountCents()<0) {
                throw new IllegalStateException(
                    "Invalid/duplicate emission identity"
                );
            }
            result.computeIfAbsent(
                p.runId(),ignored -> new ArrayList<>()
            ).add(p);
        }
        return result;
    }

    static RunAudit auditRun(
        Run run,
        Set<SourceKey> expected,
        Map<SourceKey,RawOrder> raw,
        List<PublishedRow> rows
    ) {
        Map<SourceKey,List<PublishedRow>> byKey =
            new HashMap<>();
        long publishedSum=0;
        for (PublishedRow p : rows) {
            byKey.computeIfAbsent(
                p.key(),ignored -> new ArrayList<>()
            ).add(p);
            publishedSum = Math.addExact(
                publishedSum,p.amountCents()
            );
        }
        int affected=0;
        int extraRows=0;
        long sourceSum=0;

        for (SourceKey sourceKey : expected) {
            RawOrder source = raw.get(sourceKey);
            if (source==null) {
                throw new IllegalStateException(
                    "Missing expected raw source"
                );
            }
            sourceSum = Math.addExact(
                sourceSum,source.amountCents()
            );
            List<PublishedRow> actual =
                byKey.getOrDefault(sourceKey,List.of());
            if (actual.size()>1) {
                extraRows += actual.size()-1;
            }
            boolean bad = actual.size()!=1;
            for (PublishedRow p : actual) {
                if (!Objects.equals(
                        p.currency(),source.currency()
                    )
                    || p.amountCents()!=source.amountCents()) {
                    bad=true;
                }
            }
            if (bad) affected++;
        }

        for (SourceKey outputKey : byKey.keySet()) {
            if (!expected.contains(outputKey)) {
                throw new IllegalStateException(
                    "UNEXPECTED_PUBLISHED_ORDER"
                );
            }
        }
        return new RunAudit(
            run.runId(),expected.size(),
            rows.size(),byKey.size(),
            affected,extraRows,sourceSum,publishedSum
        );
    }

    static List<ReportArtifact> reportsFixture() {
        return List.of(
            new ReportArtifact(
                "RPT-D07","SENT",
                MetricKind.REVENUE_USD_CENTS,100000L,true
            ),
            new ReportArtifact(
                "RPT-D08","SENT",
                MetricKind.REVENUE_USD_CENTS,120000L,true
            ),
            new ReportArtifact(
                "RPT-D09","DRAFT",
                MetricKind.REVENUE_USD_CENTS,130000L,true
            ),
            new ReportArtifact(
                "RPT-WEEK","SENT",
                MetricKind.REVENUE_USD_CENTS,350000L,true
            ),
            new ReportArtifact(
                "RPT-COUNT08","SENT",
                MetricKind.DISTINCT_ORDER_COUNT,4L,true
            ),
            new ReportArtifact(
                "RPT-SALES08","PUBLISHED",
                MetricKind.UNASSESSED,null,false
            ),
            new ReportArtifact(
                "RPT-FEATURE09","MATERIALIZED",
                MetricKind.UNASSESSED,null,false
            )
        );
    }

    static Map<String,List<String>> reportInputs() {
        return Map.of(
            "RPT-D07",List.of("RUN-07"),
            "RPT-D08",List.of("RUN-08"),
            "RPT-D09",List.of("RUN-09"),
            "RPT-WEEK",List.of(
                "RUN-07","RUN-08","RUN-09"
            ),
            "RPT-COUNT08",List.of("RUN-08"),
            "RPT-SALES08",List.of("RUN-08"),
            "RPT-FEATURE09",List.of("RUN-09")
        );
    }

    static ReportAudit auditReport(
        ReportArtifact a,
        Map<String,List<String>> lineage,
        Map<String,Run> runs,
        Map<SourceKey,RawOrder> raw,
        Map<String,List<PublishedRow>> published
    ) {
        List<String> inputRuns = lineage.get(a.reportId());
        if (inputRuns==null || inputRuns.isEmpty()) {
            throw new IllegalStateException(
                "REPORT_INPUT_LINEAGE_MISSING"
            );
        }

        Set<String> distinctInputBatches =
            new HashSet<>();
        Set<SourceKey> sourceKeys = new HashSet<>();
        Set<SourceKey> publishedKeys = new HashSet<>();
        long sourceSum=0;
        long publishedSum=0;

        for (String runId : inputRuns) {
            Run run = runs.get(runId);
            if (run==null
                    || !distinctInputBatches.add(
                        run.batchId()
                    )) {
                throw new IllegalStateException(
                    "MISSING_RUN_OR_DUPLICATE_INPUT_BATCH"
                );
            }
            for (RawOrder source : raw.values()) {
                if (source.key().batchId().equals(
                        run.batchId()
                    ) && sourceKeys.add(source.key())) {
                    sourceSum = Math.addExact(
                        sourceSum,source.amountCents()
                    );
                }
            }
            for (PublishedRow p :
                    published.getOrDefault(
                        runId,List.of()
                    )) {
                publishedSum = Math.addExact(
                    publishedSum,p.amountCents()
                );
                publishedKeys.add(p.key());
            }
        }

        if (!a.audited()) {
            if (a.observedValue()!=null
                    || a.metric()!=MetricKind.UNASSESSED) {
                throw new IllegalStateException(
                    "Invalid unassessed report metadata"
                );
            }
            return new ReportAudit(
                a.reportId(),a.distributionState(),
                a.metric(),null,null,null,
                "UNASSESSED_POTENTIALLY_EXPOSED"
            );
        }

        if (a.observedValue()==null
                || a.metric()==MetricKind.UNASSESSED) {
            throw new IllegalStateException(
                "Audited report lacks metric"
            );
        }
        long expected = a.metric()
            ==MetricKind.REVENUE_USD_CENTS
                ? sourceSum : sourceKeys.size();
        long computedPublished = a.metric()
            ==MetricKind.REVENUE_USD_CENTS
                ? publishedSum : publishedKeys.size();
        String status = a.observedValue()==expected
            ? "VERIFIED_CORRECT_FOR_AUDITED_METRICS"
            : "CONFIRMED_INCORRECT";

        return new ReportAudit(
            a.reportId(),a.distributionState(),
            a.metric(),expected,a.observedValue(),
            computedPublished,status
        );
    }

    static List<DeliveryAttempt> deliveriesFixture() {
        return List.of(
            new DeliveryAttempt(
                "DEL-D08-FIN-1","RPT-D08","FINANCE",true
            ),
            new DeliveryAttempt(
                "DEL-D08-SAL-1","RPT-D08","SALES",true
            ),
            new DeliveryAttempt(
                "DEL-WK-FIN-1","RPT-WEEK","FINANCE",true
            ),
            new DeliveryAttempt(
                "DEL-WK-EXE-1","RPT-WEEK","EXECUTIVE",true
            ),
            new DeliveryAttempt(
                "DEL-WK-FIN-2","RPT-WEEK","FINANCE",true
            )
        );
    }

    static DeliverySummary auditDeliveries(
        List<DeliveryAttempt> attempts,
        Map<String,ReportAudit> audits
    ) {
        Set<String> attemptIds = new HashSet<>();
        Set<ReportRecipient> uniquePairs = new HashSet<>();
        Set<String> uniqueRecipients = new HashSet<>();
        Set<String> incorrectReportsSent = new HashSet<>();
        int successes=0;

        for (DeliveryAttempt d : attempts) {
            if (!attemptIds.add(d.attemptId())) {
                throw new IllegalStateException(
                    "Duplicate delivery attempt id"
                );
            }
            ReportAudit audit = audits.get(d.reportId());
            if (audit==null || !d.succeeded()
                    || !audit.classification().equals(
                        "CONFIRMED_INCORRECT"
                    )) {
                continue;
            }
            successes++;
            uniquePairs.add(new ReportRecipient(
                d.reportId(),d.recipientId()
            ));
            uniqueRecipients.add(d.recipientId());
            incorrectReportsSent.add(d.reportId());
        }

        return new DeliverySummary(
            successes,uniquePairs.size(),
            uniqueRecipients.size(),
            incorrectReportsSent.size()
        );
    }

    static void assertFixture(
        Map<String,RunAudit> runAudits,
        Map<String,ReportAudit> reportAudits,
        DeliverySummary deliveries
    ) {
        RunAudit day7 = runAudits.get("RUN-07");
        RunAudit day8 = runAudits.get("RUN-08");
        RunAudit day9 = runAudits.get("RUN-09");
        if (day7.publishedRows()!=4
                || day7.affectedOrderKeys()!=0
                || day8.publishedRows()!=5
                || day8.affectedOrderKeys()!=1
                || day8.deltaCents()!=20000
                || day9.publishedRows()!=5
                || day9.affectedOrderKeys()!=1
                || day9.deltaCents()!=30000) {
            throw new AssertionError(
                "Run fixture/audit mismatch"
            );
        }

        int bad=0,correct=0,potential=0;
        for (ReportAudit a : reportAudits.values()) {
            switch (a.classification()) {
                case "CONFIRMED_INCORRECT" -> bad++;
                case "VERIFIED_CORRECT_FOR_AUDITED_METRICS"
                    -> correct++;
                case "UNASSESSED_POTENTIALLY_EXPOSED"
                    -> potential++;
                default -> throw new AssertionError(
                    "Unrecognized classification"
                );
            }
        }
        if (bad!=3 || correct!=2 || potential!=2
                || deliveries.successfulAttempts()!=5
                || deliveries.distinctReportRecipientPairs()!=4
                || deliveries.distinctRecipients()!=3
                || deliveries.distinctIncorrectReportsDelivered()!=2) {
            throw new AssertionError(
                "Report/delivery fixture mismatch"
            );
        }
    }

    public static void main(String[] args) {
        Map<String,Set<SourceKey>> expected = manifest();
        List<RawOrder> rawList = rawFixture();
        Map<SourceKey,RawOrder> raw =
            indexedRaw(rawList,expected);
        List<Run> runs = runsFixture();
        Map<String,Run> runsById = new HashMap<>();
        for (Run run : runs) {
            runsById.put(run.runId(),run);
        }
        List<PublishedRow> output = publishFixture(
            runs,rawList,shipmentsFixture()
        );
        Map<String,List<PublishedRow>> published =
            byRun(output);

        Map<String,RunAudit> runAudits =
            new LinkedHashMap<>();
        for (Run run : runs) {
            runAudits.put(run.runId(),auditRun(
                run,expected.get(run.batchId()),raw,
                published.getOrDefault(
                    run.runId(),List.of()
                )
            ));
        }

        Map<String,ReportAudit> reportAudits =
            new LinkedHashMap<>();
        for (ReportArtifact artifact : reportsFixture()) {
            reportAudits.put(artifact.reportId(),
                auditReport(
                    artifact,reportInputs(),
                    runsById,raw,published
                )
            );
        }
        DeliverySummary sent = auditDeliveries(
            deliveriesFixture(),reportAudits
        );
        assertFixture(runAudits,reportAudits,sent);

        long uniqueSourceDelta = 0;
        int affectedKeys = 0;
        for (RunAudit a : runAudits.values()) {
            uniqueSourceDelta = Math.addExact(
                uniqueSourceDelta,a.deltaCents()
            );
            affectedKeys += a.affectedOrderKeys();
            System.out.printf(
                "%s: published=%d affected=%d extra=%d "
                    + "source=%d target=%d delta=%d cents%n",
                a.runId(),a.publishedRows(),
                a.affectedOrderKeys(),
                a.extraPublishedRows(),
                a.sourceCents(),a.publishedCents(),
                a.deltaCents()
            );
        }
        System.out.println(
            "unique_affected_orders=" + affectedKeys
            + " unique_reported_overstatement_cents="
            + uniqueSourceDelta
        );
        reportAudits.values().stream()
            .sorted(
                Comparator.comparing(
                    ReportAudit::reportId
                )
            )
            .forEach(a -> System.out.println(
                a.reportId() + ": " + a.classification()
                    + " / " + a.distributionState()
            ));
        System.out.println(
            "delivery_attempts=" + sent.successfulAttempts()
            + " report_recipient_pairs="
            + sent.distinctReportRecipientPairs()
            + " distinct_recipients="
            + sent.distinctRecipients()
        );
    }
}
```

### 22.3. Expected Execution Output

```text
RUN-07: published=4 affected=0 extra=0 source=100000 target=100000 delta=0 cents
RUN-08: published=5 affected=1 extra=1 source=100000 target=120000 delta=20000 cents
RUN-09: published=5 affected=1 extra=1 source=100000 target=130000 delta=30000 cents
unique_affected_orders=2 unique_reported_overstatement_cents=50000
RPT-COUNT08: VERIFIED_CORRECT_FOR_AUDITED_METRICS / SENT
RPT-D07: VERIFIED_CORRECT_FOR_AUDITED_METRICS / SENT
RPT-D08: CONFIRMED_INCORRECT / SENT
RPT-D09: CONFIRMED_INCORRECT / DRAFT
RPT-FEATURE09: UNASSESSED_POTENTIALLY_EXPOSED / MATERIALIZED
RPT-SALES08: UNASSESSED_POTENTIALLY_EXPOSED / PUBLISHED
RPT-WEEK: CONFIRMED_INCORRECT / SENT
delivery_attempts=5 report_recipient_pairs=4 distinct_recipients=3
```

### 22.4. Why Does the Code Refuse to Sum Report Deltas?

`RunAudit.deltaCents()` aggregates discrepancies over **distinct processed runs within the exact source accounting scope**: `0 + 20,000 + 30,000 = 50,000 cents`. `ReportAudit` strictly classifies individual artifacts rather than summing `RPT-WEEK + RPT-D08 + RPT-D09` and double-counting the underlying defect.

### 22.5. Limitations of the Java Demo

| Limitation | What Production Must Add |
| --- | --- |
| Manifest and raw built in code | Producer attestation, immutable raw source snapshots, cryptographic digests |
| Build v2 simulated intentionally | Deployed artifact/run lineage and controlled RCA |
| No transactions or real sink | Durable emissions/attempts, idempotency, and content conflict handling |
| Report metric values hardcoded | Reading actual artifact bytes, metric semantics/versions, signatures, ACLs |
| Report audit checks one metric per artifact | Workbook pages, sheets, charts, filters, and hidden formulas |
| No other delivery logs | Email/workspace/dashboard/export/cache discovery and event coverage |
| Recipients modeled as service IDs | Mailing lists, human access/decision evidence |
| No multi-currency or returns | Accounting rules, FX rate snapshots, refunds/taxes/statuses |
| No survey sampling | Probabilistic frame, stratification, interval estimation |
| No live repair execution | New immutable run/report versions, gates, approvals, and notifications |

**Never drop Java demo numbers into a production audit sign-off as if they verified real infrastructure.** The demo proves a **reconciliation methodology on a fixture**. Only when authoritative manifests, raw captures, outputs, and artifact versions carry provenance do the numbers hold real audit weight.

## 23. Edge Cases That Easily Skew Scope Estimates

### 23.1. Missing Records and Duplicated Records Offset Row Counts

Suppose 100 orders are expected, yet 1 vanished and 1 appeared twice:

```text
expected distinct keys: 100
actual output rows:    100
actual distinct keys:   99
missing expected keys:   1
extra duplicate rows:    1
```

`COUNT(*) = 100` is a **false PASS** without an expected identity frame and bidirectional anti-joins. If your verified frame covers only **captured output**, never report it as total source population.

### 23.2. Multiple Versions Inside the Same Report Family

Suppose wrong `RPT-D08@v1` was SENT, fixed `RPT-D08@v2` was SENT, and `RPT-D08@v3` sits in DRAFT. Count separately:

- **Report families affected:** 1 (`DAILY-08` family).
- **Incorrect artifact versions observed:** 1 (`v1`).
- **Corrected versions:** 1 (`v2`) once verified.
- **Draft versions:** 1 (`v3`) if present.
- **Recipient obligations:** tied to the **corrected target artifact version**, never collapsing all versions into one delivery.

Report inventories must record immutable `(artifact_id, version, created_at, status, supersedes_ref)`. Keeping only `latest` erases who received the bad copy.

### 23.3. Multiple Legitimate Updates on the Same Source Key

Under CDC, order `O-01/V1` ($100) legitimately updates to `O-01/V2` ($90)—it is **not two business orders**. Separate:

```text
business identity        = order_id
source snapshot identity = order_id + source_version
CDC event identity       = source partition + offset/event_id
published logical entity = run_id + order_id
```

A report as of `V1` is right at `$100`, while a report as of `V2` is right at `$90` if policy honors corrections. **Never** compare `V2` output against `V1` source and flag a `$10` bug. On CDC tombstones/DELETEs, record absence may reflect the valid state of that snapshot rather than a completeness failure.

### 23.4. Late Events and Restatements

A Dec 08 source arrived late on Dec 10 after `D08 v1` shipped. When backfilling:

- If the contract treats pre-watermark reports as **provisional**, `v1` may remain valid for its published `as_of` even when `v2` updates post-arrival.
- If the contract mandates **FINAL by deadline**, late sources create a **timeliness breach** requiring restatement.
- Record **`observed_at / evaluation_as_of / source_event_at / watermark / version`**.
- Issuing `v2` never erases the earlier cutoff breach.

Do not label every inter-version change an error; **versioned report semantics** dictate whether repair and notifications are required.

### 23.5. Reports Carrying Multiple Metrics, Filters, Sheets, and Tables

`RPT-COUNT08` here proves only **`DISTINCT_ORDER_COUNT = 4`**. Another tab in the same workbook might hold revenue charts or different join formulas. Real audits track:

```text
artifact_version
sheet/page/dashboard_panel
metric_id + formula/query_version
input run/column lineage
filters/tenant/currency/calendar
observed_value + expected_value
audit_state + evidence_ref
```

Checking only one panel earns **`VERIFIED_CORRECT_FOR_AUDITED_METRICS`**, never **`ALL_METRICS_VERIFIED`**. Our fixture's upper bound of 5 **rests on the assumption** that the two verified-correct reports hold no unexamined erroneous metrics elsewhere.

### 23.6. Reports Extend Beyond PDFs and Emails

Materialized feature stores, cached public API responses, BI extracts, embedded spreadsheets, external file shares, and ML training datasets all constitute **derived artifacts** requiring evaluation. Track multi-hop lineage:

```text
raw order -> published revenue run -> daily report
                                  -> weekly report
                                  -> dashboard cached extract
                                  -> forecast training dataset
                                  -> downstream decision feature
```

Scanning only one report folder overlooks direct downstream consumers. **Never claim complete discovery** until registries, exports, distribution logs, and owners have all been reconciled.

### 23.7. Streams Without Pre-Closed Expected Counts

For streaming sources lacking a producer manifest, never invent `expected=100` to calculate affected scope. Rely instead on:

- Authoritative producer checkpoints and sequence/capture ledgers.
- Partition offsets and **broker semantics** (never equate offset deltas blindly with business row counts).
- Watermarks, late-arrival policies, and window completeness.
- End-to-end record identity/correlation tracing (`source → processing → sink`).
- Designed probability sampling where full observation is impossible.

Whenever completeness is unproven, report **`SOURCE_FRAME_UNKNOWN`**, list **observed confirmed-affected items**, and mark out-of-frame scope **`UNKNOWN`** rather than inventing upper bounds.

### 23.8. Root at Source vs. Transform Alters the Repair Plan

If raw amounts came corrupt from the producer, issue a **source-correction version** and scan all derived outputs. If raw was accurate and a transform join fanned out, keep raw intact and rebuild **derived outputs**—never force the producer team to "fix" accurate inputs. If the published run is right while a report query erred, fix report logic alone. **Establishing the earliest bad lineage node** determines rebuild cost and execution order.

## 24. Prioritizing Remediation by Business Criticality and Dependencies

### 24.1. A Defensible Prioritization Matrix

| Artifact / Task | State | Suggested Priority | Rationale |
| --- | --- | --- | --- |
| Corrected RUN-08/09 | Confirmed bad underlying output | **First blocker** | All rebuilt reports must read trusted data |
| RPT-D08 | Wrong, SENT | **High** | Confirmed deliveries exist in the fixture |
| RPT-WEEK | Wrong, SENT, multi-run inputs | **High** | Summary aggregates multiple dependencies/recipients |
| RPT-D09 | Wrong, DRAFT | **Before first send** | Prevents leakage without spurious retractions |
| RPT-SALES08 | PUBLISHED, unaudited | **Risk-based urgent audit** | Live workspace may already display wrong figures |
| RPT-FEATURE09 | MATERIALIZED, unaudited | **Risk-based urgent audit** | May already feed downstream models or decisions |
| RPT-D07 | Audited metric accurate | **No content repair** | No confirmed discrepancy in scope |
| RPT-COUNT08 | Audited count accurate | **No count correction** | Though non-count metrics remain unproven |

This ordering is **advisory**, not universal severity. If `RPT-FEATURE09` feeds automated monetary decisions right now, **containment may take higher priority** than reissuing an already-sent static report, per risk policy.

### 24.2. Separating Compute Cost from Communication Cost

- **Recompute cost:** number of runs, retained source snapshots, compute, pinned reference snapshots, and required gates.
- **Artifact production cost:** report templates/queries, PDF/XLSX/export builds, and approvals.
- **Distribution cost:** distinct recipient obligations per version, delivery channels, ACKs, and stale copies.
- **Downstream remediation cost:** cache purges, feature backfills, ML retraining, dashboards, and business decisions.
- **Governance cost:** audits/reviews, privacy/compliance checks, and historical snapshot preservation.

Counting just **3 bad artifacts** misses the work of **2 corrected data runs** and **2 unassessed dependencies**. Counting **5 tasks** misses recipients and caches. Report effort by **task class and dependency graph**, never as one fabricated engineering-hour number.

### 24.3. Never Fabricate Costs or ETAs Without Benchmarks

Never say "fixing 3 reports takes 3 hours" based purely on artifact counts. Duration depends on:

```text
raw snapshot available?
reference versions still retained?
build reproducible?
report generation automated or manual?
approval reviewers and schedules?
recipient channels reachable?
downstream caches/materializations auditable?
privacy restrictions?
```

When estimating, cite **measured throughput rates** from comparable tasks alongside assumptions, variables, and uncertainty intervals—never fake precision from initial counts.

## 25. Runbook: From Current-State Inventory to Verified Recovery

### Step 1 — Lock the "Observation Frame"

Document:

```text
incident_id
source/business scope + timezone/calendar
first confirmed bad / last known good
manifest and raw snapshot versions
deployed build/config/rule/reference versions
published run IDs/as-of/cutoff
report catalog snapshot time/completeness status
lineage collection time and coverage
access/distribution log coverage and retention
```

Whenever a catalog scan is partial, explicitly write **`INVENTORY_INCOMPLETE`** in the report rather than claiming upper bounds.

### Step 2 — Verify Technical Facts Before Counting Reports

1. Manifest expected → raw captured by matching `(source identity, version)`.
2. Published → source and source → published anti-joins.
3. Multiplicity per logical key and conflicting payload fingerprints.
4. Per-key amount/currency/field fidelity and unit-consistent totals.
5. Required DQ rule coverage and evidence readiness (never equate job `SUCCESS` with PASS).
6. Finalized list of confirmed affected source keys, bad runs, and source windows.

In the fixture: **2 affected order keys / 2 bad runs / 50,000 cents reported overstatement**, not "14 bad sources."

### Step 3 — Build the Report Lineage Inventory

- Key strictly by **artifact ID + immutable version**, never report family alone.
- Record exact input run IDs, source days, fields/metrics, and query/report builds.
- Trace direct inputs, cached sources, exported copies, and multi-hop descendants recursively.
- Cross-check reporting catalogs against schedulers, BI exports, emails, workspaces, and feature registries.
- Explicitly flag anything **not found or irretrievable**.

Never exclude artifacts just because they sit outside standard report folders; never mark newly discovered dependencies "broken" until content is audited.

### Step 4 — Evidence-Backed Content Audit

For each candidate artifact:

1. Verify content bytes/version/ACL and metric semantics.
2. Compute expected metrics from source of truth using exact currency, policy, and `as_of`.
3. Read observed metrics from the published artifact, not from a freshly rebuilt candidate.
4. Inspect report queries and field lineage to explain discrepancies.
5. Classify as `CONFIRMED_INCORRECT`, `VERIFIED_CORRECT_FOR_AUDITED_METRICS`, or `UNASSESSED`.
6. Attach reproducible evidence and reviewer sign-offs tied to that exact artifact version.

`RPT-SALES08` and `RPT-FEATURE09` must undergo this step **before entering the confirmed-correction list**.

### Step 5 — Map Distribution State per Artifact

```text
DRAFT         -> rebuild before send
SENT          -> recipients/receipt discovery + reissue
PUBLISHED     -> catalog/cache invalidation + versioned replacement
MATERIALIZED  -> recompute + downstream dependencies
UNAVAILABLE   -> evidence gap, cannot certify correction
```

Track **delivery attempts, distinct recipient pairs, and distinct recipient identities** separately. Never equate transport ACKs with reads. For mailing lists, retrieve authorized membership snapshots at delivery time.

### Step 6 — Contain Risk Without Erasing Trails

Enforce policy containment: mark defective runs/artifact versions **`INVALID/RETRACTED`**, block buggy builds from shipping further, keep original evidence under retention, and notify authorized stakeholders. If switching to last-known-good or provisional data, label freshness and caveats clearly. Never edit in place in ways that erase historical access evidence.

### Step 7 — Fix Data Runs Before Rebuilding Downstream Reports

Pin approved source snapshots, rules, references, and cutoffs; deploy corrected order-grain transforms; emit **new run versions**, validate identity, multiplicity, per-key amounts, schemas, and critical gates prior to release approval. Never call data "fixed" solely because code merged before a verified output version publishes.

### Step 8 — Idempotent Regeneration and Reissue

1. Regenerate `RPT-D08`, `RPT-D09`, and `RPT-WEEK` strictly from corrected inputs.
2. Verify per-report metrics, filters, workbook pages, checksums, and report versions.
3. Secure business owner sign-offs.
4. `RPT-D09`: replace the `DRAFT`; never send fake retraction notices to non-recipients.
5. `RPT-D08` / `RPT-WEEK`: reissue to **verified and newly discovered distinct recipients**.
6. Record notification receipts, invalidations, and ACKs; never resend `v2` twice just because `v1` had a delivery retry.
7. Complete audits on the two unassessed dependencies and act on findings.

### Step 9 — Verify End-to-End Recovery Through Final Consumers

An incident may declare **content remediated within scope X** only when:

- Corrected source/published runs are verified.
- All **confirmed incorrect report versions** have approved replacements or documented restrictions.
- Related distributions, caches, exports, and feature materializations are audited.
- Recipients/consumers received guidance retiring old versions, with receipts and exception owners logged.
- Remaining **unaudited** artifacts stay transparently tracked rather than hidden inside completed task counts.
- Historical bad versions, timeliness breaches, and exposure logs are retained per policy.
- Root-cause preventive tests and monitors have owners, separate from report cleanup tasks.

**Closing technical source fixes**, **closing report reissues**, and **closing business consumer impact** often happen at **three distinct milestones**.

## 26. Scope Reporting for Engineering and Business Stakeholders

### 26.1. Scope Report Template at Investigation Time

```json
{
  "incident_id": "INC-DQ-20261210-SCOPE",
  "data_product": "order_revenue_usd",
  "confirmed_source_scope": {
    "batches_audited": 3,
    "source_order_versions_audited": 12,
    "published_rows_observed": 14,
    "affected_order_versions": 2,
    "extra_published_rows": 2,
    "bad_run_ids": ["RUN-08", "RUN-09"],
    "source_currency": "USD",
    "source_total_cents": 300000,
    "published_total_cents": 350000,
    "unique_reported_overstatement_cents": 50000
  },
  "report_catalog_at_as_of": {
    "inventory_artifact_count": 7,
    "content_audited_count": 5,
    "confirmed_incorrect_count": 3,
    "verified_correct_for_audited_metric_count": 2,
    "unassessed_count": 2,
    "confirmed_incorrect_sent_count": 2,
    "confirmed_incorrect_draft_count": 1,
    "conditional_minimum_incorrect_count": 3,
    "conditional_maximum_in_catalog_count": 5,
    "outside_catalog_total": "UNKNOWN"
  },
  "delivery_audit_for_incorrect_reports": {
    "successful_delivery_attempts": 5,
    "distinct_report_recipient_pairs": 4,
    "distinct_recipient_identities": 3,
    "human_readers_or_decisions": "UNKNOWN"
  },
  "business_impact": {
    "reported_metric_discrepancy_usd_cents": 50000,
    "actual_cash_loss_usd_cents": "UNKNOWN",
    "confirmed_customer_double_charges": "UNKNOWN"
  },
  "correction_task_status": {
    "rebuild_and_reissue": 2,
    "rebuild_before_send": 1,
    "audit_dependency": 2,
    "corrected_runs_created": 0
  },
  "source_trust_state": "DEMO_NOT_EXTERNALLY_VERIFIED",
  "next_actions": [
    "BLOCK_OR_LABEL_AFFECTED_PUBLISHED_VERSIONS",
    "VERIFY_CATALOG_AND_DELIVERY_LOG_COVERAGE",
    "AUDIT_UNASSESSED_REPORT_ARTIFACTS",
    "REBUILD_AND_VALIDATE_CORRECTED_RUN_VERSIONS",
    "REISSUE_AND_CONFIRM_RELEVANT_DELIVERIES"
  ]
}
```

This JSON is a **simulated illustration**, not a live incident ticket or signed audit artifact. Figures apply strictly to the **specified fixture, inventory, and `as_of`**, not any concrete enterprise system.

### 26.2. Concise Executive Summary for Business Owners

> Across three audited data periods, two periods contain double-counted order revenue because outputs failed to preserve one row per order. Total published revenue across that scope is overstated by **$500 compared with the reconciled source**. We have confirmed **three report artifacts contain wrong figures**, of which **two were sent** and **one remains a draft**. Two additional dependent artifacts **have not yet been content-audited** and must not be assumed either defective or safe. Sent reports span **four distinct report–recipient pairs** in the sample log; human readership, downstream decisions, and cash impact remain **unverified**. Affected versions must be blocked per policy and replaced with audited approved revisions.

### 26.3. Misleading Statements to Avoid

| Misleading Statement | Flaw | Accurate Phrasing |
| --- | --- | --- |
| "Seven reports are broken." | Catalog size 7 ≠ all 7 wrong | 3 confirmed wrong, 2 verified for audited metrics, 2 unassessed |
| "Five reports require fixes." | 2 are audit tasks lacking findings | 3 confirmed content fixes; 2 awaiting audit |
| "We lost $1,000." | Double-counts daily + weekly deltas | Unique underlying reported delta $500; cash impact unknown |
| "Five customers received wrong numbers." | Reflects 5 delivery attempts with retry | 4 distinct report–recipient pairs, 3 recipient identities |
| "Three people read the wrong report." | Delivery is not readership | 3 recipient identities in transport log; human readers unknown |
| "Dec 07 needs fixing too." | `RPT-D07` verified accurate within metric scope | Do not force edits solely for sharing a data product |
| "Fixing the SQL finishes recovery." | Materialized/sent copies stay stale | Verify corrected runs, reports, distributions, and caches |
| "Definitely no other reports exist." | Assets outside catalog remain unexamined | Total outside catalog unknown |
| "Historical error was erased." | Replacements do not undo past exposure | `v1` marked invalid; `v2` supersedes with audit trail |
| "`RPT-COUNT08` is 100% safe." | Only one metric audited | Verified correct **for audited count metric** |

### 26.4. Tailoring Communication by Audience

- **Data engineers:** source/run/build IDs, affected logical keys, data corrections, per-key evidence, and test gates.
- **Data product owners:** exact report artifacts, distribution states, criticality, deadlines, and sign-offs.
- **Consumers:** deprecated artifact versions to stop using, replacement versions, cache/export checks, and owner contacts.
- **Security/compliance:** retention, privacy, disclosures, and legal evidence chains.
- **Finance/business stewards:** metric units, accounting definitions, confirmed vs. potential impacts, and explicit **unknowns**.

Never dump raw customer IDs or PII into public channels merely to prove two order keys; cite a **restricted evidence reference**.

## 27. Inventory Trust, Safety, and Security

### 27.1. When Catalogs Are Incomplete, Never Invent Upper Bounds

A catalog inventory often misses:

- Email attachments sent from personal inboxes or ad-hoc mailing lists.
- Dashboard extracts/snapshots saved under individual user accounts.
- Spreadsheets/exports copied outside the BI platform.
- Cached API responses and object-store snapshots.
- ML feature training datasets materialized on independent schedules.
- Older report versions purged per retention schedules.
- Lineage edges missed by SQL/metric parsers.

**To claim inventory completeness**, audit system scope, access permissions, query/lineage log coverage, time bounds, export paths, and obtain **owner sign-off** per policy. Otherwise report "known catalog as-of" and **`UNKNOWN` outside**.

### 27.2. Hashes and Audit Provenance

Every report artifact requires:

```text
artifact_id and immutable version
source lineage exact run references
output object version + checksum representation
expected digest from approved manifest
metric formula/query build and filters
generation/publish/distribution timestamps
ACL/sensitivity and retention
reviewer/approver and evidence reference
```

Hashing a defective file produced by a broken pipeline **does not validate business content**. Digests verify **byte integrity against a recorded version** given a trusted expected authority; content accuracy still rests on source reconciliation contracts.

### 27.3. Protecting PII and Recipient Data

Recipient identities, customer/order IDs, invoice amounts, and report payloads can all be sensitive. Public dashboards expose aggregates only:

```json
{
  "incident_id": "INC-DQ-20261210-SCOPE",
  "affected_order_key_count": 2,
  "confirmed_bad_report_count": 3,
  "unknown_report_count": 2,
  "distinct_delivery_obligation_count": 4,
  "evidence_ref": "restricted:incident-scope/20261210"
}
```

Restrict per-key and per-recipient details behind **RBAC/ABAC, audit logging, and data minimization**. Never place raw customer IDs or emails into metric labels or dump full report payloads into alerts.

### 27.4. Do Not Hoard Data Beyond Retention Limits Just for RCA

Replayability drops when raw captures, reports, receipts, or logs expire per retention policy. Document transparently:

```text
INVENTORY_PARTIAL_DUE_TO_RETENTION
ARTIFACT_EVIDENCE_EXPIRED
REPLAY_LIMITED
BUSINESS_IMPACT_UNVERIFIABLE_WITH_CURRENT_RECORDS
```

Never retain unauthorized copies to prove everything retrospectively; note evidence limits and use approved synthetic fixtures for ongoing regression tests. When honoring personal data erasure requests, cascade deletions across raw, reports, backups, DLQs, caches, and corrections per policy.

### 27.5. Separation of Duties for Tasks and Approvals

| Role | Typical Authority | Must Not Unilaterally Do |
| --- | --- | --- |
| Data engineering | Fix transforms, stage replays, generate corrected candidates | Declare business harm settled or self-approve release |
| Data steward | Verify source/metric contracts and affected scope | Alter authoritative source truth without authority |
| Reporting owner | Regenerate artifacts and review content | Delete history of sent versions |
| Product/release owner | Set containment, release, and communication policies | Waive critical DQ gates without audit trail |
| Consumer owner | Invalidate caches and acknowledge replacements | Modify producer source ledgers |
| Security/audit | Inspect sensitive evidence, custody, and retention | Certify financial numbers in place of business owners |

Exact separation of duties varies by organization, yet allowing **one actor to generate the source oracle, accept the diff, and approve release** undermines RCA credibility.

## 28. Scope Estimation Pitfalls and Remedies

| Pitfall | Consequence | Proper Fix |
| --- | --- | --- |
| Counting output rows as source counts | Duplicates mask missing keys | Manifest identities + bidirectional anti-joins |
| Counting shipments as orders | Fan-out inflates affected source counts | Enforce parent vs. child grain separation |
| One order with 2 findings counted twice | Double-counts affected entities | Count `DISTINCT` logical source keys |
| Summing daily + weekly report deltas | Recounts identical source facts | Report unique underlying source/run delta |
| Equating report count with customer count | Conflates disjoint populations | Label metrics and units explicitly |
| Treating catalog dependency as confirmed wrong | Inflates correction workload | Conduct metric-level artifact audits |
| Treating "no findings" as verified accurate | Unaudited items show zero findings too | Keep `UNASSESSED`/unknown explicit |
| Clean `RPT-COUNT` implies whole workbook clean | Misses unaudited charts/tabs | Record metric/page audit granularity |
| Pointing `RPT v1` lineage at `latest` | Erases exact historical source input | Pin exact run, version, and `as_of` |
| Tracking report family instead of version | Overlooks stale distributed copies | Track `(family, version)` identity |
| Letting retries double reissue obligations | Duplicate notifications sent | Deduplicate by distinct obligation + idempotency |
| Counting delivery attempts as human readers | Overstates human exposure | Gather open/read/decision evidence separately |
| Treating a mailing list as 1 person | Understates human recipients | Audit authorized membership/access logs |
| Counting SENT while omitting caches/API exports | Underestimates blast radius | Perform multi-channel discovery |
| Searching only report filenames | Misses features and materializations | Query versioned lineage graph |
| Absent from catalog ⇒ report doesn't exist | Incomplete inventory blindness | Track catalog coverage and `unknown` |
| Setting unassessed observed metrics to `0` | Turns unknown into verified/zero | Enforce `NULL` + explicit audit state |
| Calling `3–5` a company-wide upper bound | Ignores untracked external copies | State bounds strictly within verified catalog |
| Treating `3/5` as universal population rate | Audited sample is non-random | Use probability design or stratification |
| Sampling only alert-triggered reports | Selection bias | Use probability frame or caveat subset |
| Letting statistical thresholds bypass critical gates | Misses single critical settlement report | Perform 100% census on high-risk assets |
| Linking two runs of one batch in a single report | Double-counts replays | Enforce one approved final run per batch |
| Comparing against `v1` after valid source update | False-positive mismatches | Honor snapshot/version semantics |
| Treating every late-event restatement as a defect | Ignores provisional policies | Evaluate watermarks and finality contracts |
| Equating reported delta with cash loss | Unproven financial claim | Verify settlement, payments, and decisions |
| Code fix merged ⇒ reports are fixed | Static/cached copies remain broken | Issue new artifact versions and reissue |
| Overwriting `v1` when creating `v2` | Destroys exposure proof | Keep immutable versions + `supersedes` |
| Blindly blasting replacements to all consumers | Leaks or spams unaffected teams | Perform authorized recipient discovery |
| Falling back to target as oracle when raw unavailable | Circular validation | Preserve source authority or mark unknown |
| Using `SUM(DISTINCT amount)` to mask fan-out | Drops legitimate matching-price orders | Fix join grain and per-key fidelity |
| Matching aggregate totals ⇒ every order right | Offsetting `+`/`-` errors hide | Reconcile per-key amounts |
| Labeling every task simply `fixed` | Hides pending audits/reissues | Track versioned task lifecycle |
| Uniform alert severity for all reports | Ignores criticality differences | Prioritize by content, state, and exposure |
| Failing to record report query/metric versions | Semantics unreproducible later | Capture query/build metadata |
| Ignoring monitor heartbeat freshness | Stale green dashboards | Monitor collector liveness and unknowns |
| Exposing raw source IDs/PII in alerts | Privacy breach + high cardinality | Publish aggregates + restricted refs |
| Self-signing generated output hash as valid | Proves bytes, not business oracle | Require trusted manifest + semantic checks |
| Closing incident once total summary reconciles | Downstream caches/copies stay corrupt | Verify consumer recovery and ACKs |

## 29. Regression Test Matrix for Scope Estimation and Report Remediation

Every test should specify **grain, authoritative frame, expected/actual versions, units, evidence, and expected status**. This suite covers both data calculations and scope/uncertainty classification so reports never look clean while hiding blind spots.

| ID | Scenario / Mutation | Expected Outcome |
| --- | --- | --- |
| T01 | `RUN-07`: 4 source orders, build `v1` | Output 4 rows, 4 distinct keys, delta 0 |
| T02 | `RUN-08`: 4 source orders, build `v2`, order 02 has 2 shipments | Output 5 rows, 1 affected order, +20,000 cents |
| T03 | `RUN-09`: 4 source orders, build `v2`, order 03 has 2 shipments | Output 5 rows, 1 affected order, +30,000 cents |
| T04 | Three-run aggregate | 12 source orders, 14 output rows, 12 distinct keys |
| T05 | Directly affected keys across 3 runs | 2, not 14 |
| T06 | Extra emissions from fan-out | 2, not 4 |
| T07 | Reported source vs. target delta | +50,000 USD cents, $500 |
| T08 | Three-run relative delta | +16.67% against 300,000-cent source |
| T09 | One order gains two more shipments | Extra rows climb with join; unique source orders stay flat |
| T10 | Order with zero shipments | `LEFT JOIN` emits 1 placeholder row |
| T11 | Day 08 manifest declares 4 yet lists 3 | Manifest inventory FAIL |
| T12 | Raw misses order 02 and injects order 99 | Bidirectional source anti-joins FAIL even when counts match |
| T13 | Published misses order 01 and duplicates order 02 | Counts match, yet expected→target and multiplicity FAIL |
| T14 | Duplicate delivery attempts for a source ID | Does not inflate unique source entity count |
| T15 | Same-key deliveries with conflicting payloads | Content conflict raised, not silent dedup |
| T16 | Wrong yet positive source amount | Caught by authoritative ledger; schema `CHECK` alone insufficient |
| T17 | Target currency `EUR` vs. source `USD` | Currency fidelity FAIL; never sum mixed currencies |
| T18 | Target `source_version` mismatches manifest | Source/target version mismatch |
| T19 | Target has 4 rows, yet 1 key doubled and 1 dropped | Exact identity reconciliation FAIL |
| T20 | Aggregate matches while O01 +10k / O02 −10k | Per-key amount fidelity FAIL |
| T21 | Duplicated order with `amount=0` | Uniqueness FAIL despite zero monetary delta |
| T22 | Raw order 04 with zero shipments | Must not drop out of revenue total |
| T23 | Publication sink allows 1:n rows without uniqueness guard | Final sink gate FAIL |
| T24 | Using `SUM(DISTINCT amount)` with two equal-amount orders | Mutation catches dropped valid row |
| T25 | Deploy `v2` coincides with bad run dates | Time correlation insufficient as causal proof |
| T26 | Controlled `v2` replay reproduces 5 rows on pinned snapshot | Strengthens mechanism proof with build evidence |
| T27 | Build `v3` pre-aggregates shipments | 4 rows, 4 keys, 100k cents per run |
| T28 | Build `v3` matches total yet swaps per-key amounts | Correction gate stays FAIL |
| T29 | Source reference unavailable during rebuild | `REPLAY_LIMITED` / `INDETERMINATE`, never `APPROVED` |
| T30 | `RPT-D07` consumes `RUN-07` | Audited accurate; no content fix |
| T31 | `RPT-D08` consumes `RUN-08` | `CONFIRMED_INCORRECT` +20k cents |
| T32 | `RPT-D09` consumes `RUN-09` | `CONFIRMED_INCORRECT` +30k cents |
| T33 | `RPT-WEEK` consumes 07+08+09 | `CONFIRMED_INCORRECT` +50k cents |
| T34 | `RPT-COUNT08` uses distinct orders of `RUN-08` | `VERIFIED_CORRECT_FOR_AUDITED_METRICS` |
| T35 | `RPT-SALES08` depends on `RUN-08`, unaudited | `UNASSESSED`; never tagged wrong or clean |
| T36 | `RPT-FEATURE09` depends on `RUN-09`, unaudited | `UNASSESSED`; never tagged wrong or clean |
| T37 | Declared 7-artifact catalog | 3 wrong, 2 metric-correct, 2 unassessed |
| T38 | Counting families instead of versions | Versioned-identity test enforced |
| T39 | Approved correction `RPT-D08@v2` | `v1` kept invalid in history with `supersedes` ref |
| T40 | `RPT-D08 + RPT-D09 + RPT-WEEK` deltas | Reject labeling +100k cents as unique source impact |
| T41 | Distinct affected source keys across daily + weekly | 2, not 4 |
| T42 | `RPT-WEEK` blends one clean and two broken runs | Rebuild using exact corrected inputs/versions |
| T43 | Report lineage points to unpinned `latest` | Reproducibility/integrity FAIL |
| T44 | Report links two runs from same batch | Dedup / approved-final-run policy enforced |
| T45 | Report reads Dec 08 yet is labeled Dec 09 | Lineage/report scope mismatch |
| T46 | Report observed diverges from both published target and source | Content/metric logic audit triggered; never auto-PASS |
| T47 | Report observed matches source while target table is wrong | Verified accurate for audited metric; never auto-mark wrong |
| T48 | Report audits only count while hidden revenue chart stays unaudited | Partial coverage; never `ALL_METRICS_VERIFIED` |
| T49 | Unassessed report metric is `NULL` | Stays unknown; never converted to `0`/correct |
| T50 | Unassessed report assigned `observed=0` | Rejected by schema/contract check |
| T51 | `RPT-D08` (`SENT`) | `REBUILD_AND_REISSUE` |
| T52 | `RPT-WEEK` (`SENT`) | `REBUILD_AND_REISSUE` |
| T53 | `RPT-D09` (`DRAFT`) | `REBUILD_BEFORE_SEND` |
| T54 | `RPT-SALES08` (`PUBLISHED`, `UNASSESSED`) | `AUDIT_DEPENDENCY`, risk-based containment |
| T55 | `RPT-FEATURE09` (`MATERIALIZED`, `UNASSESSED`) | `AUDIT_DEPENDENCY`, downstream trace |
| T56 | `RPT-D07` verified accurate | Do not file content fix solely due to shared product |
| T57 | `RPT-COUNT08` verified count accurate | Do not file count fix from revenue error |
| T58 | Total correction task count | 5 tasks, yet only 3 confirmed wrong |
| T59 | Confirmed wrong vs. unassessed artifacts | `C=3, U=2, V=2` |
| T60 | Conditional bounds in complete catalog | `3 ≤ incorrect ≤ 5` |
| T61 | Undiscovered reports exist outside catalog | Refuse using 5 as global upper bound |
| T62 | Catalog audit coverage | `5/7 ≈ 71.43%` |
| T63 | Audited sample chosen due to alerts | Refuse blind catalog-wide extrapolation |
| T64 | Simple random 100/500 with 12 wrong | Point estimate 60, noting assumptions and uncertainty |
| T65 | Critical report excluded from sample | Require 100% census on high-risk assets |
| T66 | `RPT-D08` delivered to FINANCE/SALES | 2 distinct report–recipient pairs |
| T67 | `RPT-WEEK` delivered to FINANCE/EXECUTIVE | 2 distinct pairs |
| T68 | FINANCE resent identical `RPT-WEEK@v1` | Extra attempt; adds no distinct obligation |
| T69 | Five successful delivery attempts | 4 pairs, 3 recipient identities, 2 reports |
| T70 | Delivery succeeded with no open event | Human reader/decision count `UNKNOWN` |
| T71 | Recipient ID is a mailing list | Refuse treating as one human |
| T72 | Registered dependency with no access log | Potential/unknown; never confirmed unaffected |
| T73 | Delivered report remains in un-revoked cache | Business exposure task stays open |
| T74 | Broken `DRAFT` never sent | Rebuild before send; no fake reissue |
| T75 | Unaudited published artifact feeding critical consumer | Contain prior to knowing exact broken metric |
| T76 | Corrected source run without rebuilding weekly PDF | Report correction remains incomplete |
| T77 | Fixed daily reports while feature table unaudited | Downstream discovery stays open |
| T78 | Sender loops over delivery attempts to send `v2` | Idempotency test blocks duplicate notifications |
| T79 | Corrected run `v3` overwrites `v2` | Historical evidence preservation FAIL |
| T80 | New report `v2` lacks `supersedes` link to `v1` | Versioned supersedes requirement FAIL |
| T81 | Source version `V1` validly updated to `V2` | Compare within matching `as_of`; no false defect |
| T82 | Late data inside provisional report | Evaluate via watermark/finality policy; not automatic bug |
| T83 | Stream lacks authoritative expected count | `SOURCE_FRAME_UNKNOWN`; never fabricate 100% coverage |
| T84 | One source record holds three findings | Affected record count remains 1 |
| T85 | Workbook spans multiple sheets | Report metric/page scope, not whole-report PASS |
| T86 | Run carries unknown evidence/integrity | Refuse release-grade verification |
| T87 | Report bytes expired past retention | `REPLAY_LIMITED`; never claim exact content verified |
| T88 | Alert leaks raw customer PII or recipient emails | Privacy/security gate FAIL |
| T89 | Reported $500 delta labeled "$500 cash loss" | Incident narrative quality check FAIL |
| T90 | Reissue dispatched yet recipient never ACKed | `reissued != acknowledged`; owner follow-up required |

### 29.1. Three Mandatory Mutation Tests in CI

**Missing + duplicate mutation:** Drop one expected order and double another. Total output rows **stay identical**, yet `expected → actual` missing and emission multiplicity checks must FAIL.

**Per-key amount swap mutation:** Shift one order `+10,000 cents` and another `−10,000 cents`; aggregate totals **stay identical**, yet per-order fidelity checks must FAIL.

**Report double-counting mutation:** Hold `RPT-D08` delta 20k, `RPT-D09` delta 30k, and `RPT-WEEK` delta 50k. If the incident aggregator outputs `unique_source_delta_cents=100000`, the test must FAIL; expected value is **50,000 cents**.

### 29.2. Auditing the Scope Measurer Itself

A query filtering only `AUDITED` reports might falsely report "100% audited" if **`UNASSESSED` rows vanished in an inner join**. Anchor denominators on the full catalog and `LEFT JOIN` audit statuses—never start from the findings table. Likewise, detect missing catalog versions via scheduler/export logs or version inventories; where uncheckable, output **`CATALOG_COVERAGE_UNKNOWN`** instead of assuming zero missing reports.

## 30. Practice Exercises

### 30.1. Exercise A — Identifying the Right Entities to Count

1. An incident has 14 published rows, 12 distinct order versions, and 2 duplicated keys. Name the **three metrics** being measured and why they are non-interchangeable.
2. Each source day holds four orders of 10,000, 20,000, 30,000, and 40,000 cents. Compute the 3-day source total in USD cents and USD.
3. Day 08 doubled order 02, and Day 09 doubled order 03. Compute the unique reported overstatement over those two days and its percentage against the 3-day source total.
4. Compute the fraction of directly affected source order keys out of 12, and extra output rows out of 14. Why can neither be treated as the universal error rate?
5. One order carries three findings: uniqueness, amount, and consistency. How many affected orders and how many findings should be reported?
6. If one source order emits four output rows, how many duplicate logical groups and how many extra rows exist?
7. Why is `COUNT(DISTINCT order_id)` alone insufficient to confirm the target preserved one-row-per-order grain?
8. A weekly report links three input runs. What metadata distinguishes the **exact run used** from a **newer post-correction run**?

### 30.2. Exercise B — SQL Checks for Source and Data Scope

9. Write PostgreSQL listing expected source orders absent from raw by `(batch_id, order_id, source_version_id)`.
10. Write SQL finding published rows absent from the expected source manifest.
11. Write SQL listing duplicated published logical order keys per run alongside emission multiplicity.
12. Write SQL computing expected amount, published amount, and delta per run. State expected results.
13. Write SQL listing directly affected source order keys in `RUN-08`/`RUN-09` with their `delta_cents`.
14. Write SQL flagging any batch whose `declared_source_n` mismatches its count of listed expected IDs.
15. Someone proposes `SUM(DISTINCT amount_cents)` to fix fan-out. Provide a counterexample.
16. Write candidate SQL producing one row per order with `shipment_n` attached without multiplying amounts; how many rows per run are expected?
17. If `RUN-08` has 5 rows yet one different order dropped while another doubled, what checks catch it even when counts look close?
18. Explain why checking **per-key amounts** matters even when source and target aggregate totals match.

### 30.3. Exercise C — Classifying the Report Inventory

19. List all 7 report IDs, input runs, audit states, and publication states from the fixture.
20. Out of the 7 artifacts, how many are **confirmed incorrect**, **verified correct for audited metrics**, and **unassessed**?
21. How can `RPT-COUNT08` remain accurate even though it reads `RUN-08` which contains duplicate published rows?
22. Why must `RPT-SALES08` and `RPT-FEATURE09` not be labeled "confirmed needing content edits"?
23. Compute catalog audit coverage, stating numerator and denominator.
24. Write SQL listing `CONFIRMED_INCORRECT` reports along with actions driven by `publication_state`.
25. `RPT-D08` is off by +20,000 cents, `RPT-D09` by +30,000, and `RPT-WEEK` by +50,000. What is wrong with summing all three to +100,000?
26. Write SQL finding reports consuming `RUN-08` and separating dependency from confirmed incorrectness.
27. Assuming the 7-artifact catalog is complete and the two clean reports cover full metric scope, state bounds on broken reports. What changes if catalog completeness is unproven?
28. A three-sheet workbook checked only the count tab and saw exact matches. May the entire workbook be labeled "verified unaffected"?

### 30.4. Exercise D — Distribution, Uncertainty, and Estimation

29. The delivery log for the two defective reports shows 5 successful attempts. State counts of distinct report–recipient pairs, distinct recipient identities, and incorrect reports delivered.
30. `RPT-WEEK` went to FINANCE twice due to a retry. Must two corrected copies go to FINANCE? What conditions could change that?
31. What does a `SUCCEEDED` delivery record to EXECUTIVE prove, and what does it fail to prove?
32. Why are **three recipient identities** not equivalent to **three human decision-makers**?
33. A catalog holds 7 artifacts: 3 confirmed wrong, 2 unassessed. Can we report "at most 5 defective reports organization-wide"? Why or why not?
34. Given a 500-artifact catalog, a simple random sample of 100 reveals 12 defects. Compute the point estimate and name at least three conditions required for valid extrapolation.
35. Why does sampling solely alert-triggered reports fail to estimate the catalog-wide defect rate without adjustment?
36. If an old report's bytes expired past retention, how should conclusions and remediation plans be framed?

### 30.5. Exercise E — Remediation and Communication

37. Contrast **corrected data runs**, **corrected report artifact versions**, and **recipient delivery obligations** in the fixture.
38. `RPT-D09` is `DRAFT` and wrong; `RPT-D08` is `SENT` and wrong. How do actions differ?
39. A stakeholder says "we lost $1,000 adding daily and weekly reports together." Rewrite the conclusion faithfully to the evidence.
40. Draft a brief scope summary containing affected source keys/runs, reports to fix/audit, recipient observations, unknowns, owners, and closure verification checks.

## 31. Answers and Explanations

### 31.1. Answers A — Questions 1–8

1. **Published rows = 14** counts output emission rows; **distinct order versions = 12** counts business/source keys across audited runs; **duplicated logical keys = 2** counts keys whose multiplicity exceeds 1. Because one source key can yield multiple rows, the three figures occupy different units.
2. Daily sum `10,000 + 20,000 + 30,000 + 40,000 = 100,000` USD cents (**$1,000**). Three days equal `300,000` USD cents = **$3,000**. Do not mix with shipment row counts.
3. `RUN-08` overcounted **20,000 cents** and `RUN-09` overcounted **30,000 cents**, totaling **50,000 USD cents = $500**. Relative share against the 3-day source total is `50,000 / 300,000 × 100 ≈ 16.67%`.
4. Affected direct source keys rate = `2/12 ≈ 16.67%`; extra published rows rate = `2/14 ≈ 14.29%`. One measures **corrupted source keys**, the other **excess output rows**; never equate them.
5. **One affected order**, **three rule findings**. A single entity can breach uniqueness, amount fidelity, and consistency together; never expand 3 findings into 3 orders.
6. **One duplicate group**, **three extra output rows** since `COUNT(key)=4` yields `4 − 1 = 3` extras. Two groups of four rows each would make 2 groups and 6 extras.
7. `COUNT(DISTINCT order_id) = 4` still passes even when one order duplicates to produce 5 published rows. Use `GROUP BY logical_key HAVING COUNT(*) > 1`, bidirectional anti-joins, and per-key fidelity checks.
8. Record **artifact ID/version, exact input run IDs, source batches/versions, build/config, `generated_as_of`, report query/version, source snapshot, metric formula, and filters**—never `latest`. Issue new report versions linked via `supersedes`.

### 31.2. Answers B — Questions 9–18

9. Expected → raw anti-join:

```sql
SELECT
    e.batch_id,e.order_id,e.source_version_id
FROM dq_scope_expected_orders AS e
LEFT JOIN dq_scope_raw_orders AS o
  ON o.batch_id=e.batch_id
 AND o.order_id=e.order_id
 AND o.source_version_id=e.source_version_id
WHERE o.order_id IS NULL
ORDER BY e.batch_id,e.order_id;
```

**Expected:** zero rows in fixture. If any source ID vanishes, never replace the manifest denominator with output counts.

10. Published → expected anti-join:

```sql
SELECT DISTINCT
    p.run_id,p.order_id,p.source_version_id
FROM dq_scope_published_rows AS p
JOIN dq_scope_runs AS r ON r.run_id=p.run_id
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=r.batch_id
 AND e.order_id=p.order_id
 AND e.source_version_id=p.source_version_id
WHERE e.order_id IS NULL
ORDER BY p.run_id,p.order_id;
```

**Expected:** 0 rows. Unexpected keys sharing identical amounts are still **unexpected** and never cancel missing expected keys.

11. Query by logical grain rather than raw row totals:

```sql
SELECT
    run_id,order_id,source_version_id,
    COUNT(*) AS emission_count
FROM dq_scope_published_rows
GROUP BY run_id,order_id,source_version_id
HAVING COUNT(*)>1
ORDER BY run_id,order_id;
```

**Expected:** `RUN-08/O-20261208-02` and `RUN-09/O-20261209-03`, each with **2 emissions**.

12. Aggregate source and output **separately before joining**:

```sql
WITH expected AS (
    SELECT
        r.run_id,
        SUM(o.amount_cents)::numeric AS source_cents
    FROM dq_scope_runs AS r
    JOIN dq_scope_raw_orders AS o
      ON o.batch_id=r.batch_id
    GROUP BY r.run_id
),
actual AS (
    SELECT
        run_id,
        SUM(amount_cents)::numeric AS output_cents
    FROM dq_scope_published_rows
    GROUP BY run_id
)
SELECT
    e.run_id,e.source_cents,a.output_cents,
    a.output_cents-e.source_cents AS delta_cents
FROM expected AS e
JOIN actual AS a ON a.run_id=e.run_id
ORDER BY e.run_id;
```

**Expected:** `RUN-07`: `100000/100000/0`; `RUN-08`: `100000/120000/+20000`; `RUN-09`: `100000/130000/+30000`. If an actual run emits **zero rows**, this inner `JOIN` hides it; in production use **`LEFT JOIN expected → actual` and explicit `MISSING_RUN`** rather than reporting 0 or PASS.

13. Query the audit view:

```sql
SELECT
    run_id,order_id,source_version_id,
    expected_cents,published_cents,
    delta_cents,emission_n
FROM dq_scope_order_audit
WHERE run_id IN ('RUN-08','RUN-09')
  AND primary_audit_state<>'MATCH_METADATA_ONLY'
ORDER BY run_id,order_id;
```

**Expected:** two rows: `RUN-08/O-20261208-02` delta `+20,000`, `RUN-09/O-20261209-03` delta `+30,000`.

14. Manifest declared vs. listed:

```sql
SELECT
    b.batch_id,
    b.declared_source_n,
    COUNT(e.order_id) AS listed_order_n
FROM dq_scope_batches AS b
LEFT JOIN dq_scope_expected_orders AS e
  ON e.batch_id=b.batch_id
GROUP BY b.batch_id,b.declared_source_n
HAVING b.declared_source_n<>COUNT(e.order_id);
```

**Expected:** 0 rows. Still verify source manifest authority, since declared counts and lists can both err if generated from arrivals.

15. Two distinct orders both worth `10,000 cents` legitimately total `20,000`. `SUM(DISTINCT amount_cents)` yields `10,000`, dropping one valid transaction because **distinct operates on dollar value rather than order key**. Fix transform grain to one-row-per-order and check per-key fidelity.

16. Pre-aggregate shipments:

```sql
WITH s AS (
    SELECT
        batch_id,order_id,source_version_id,
        COUNT(*) AS shipment_n
    FROM dq_scope_shipments
    GROUP BY batch_id,order_id,source_version_id
)
SELECT
    r.run_id,o.order_id,o.source_version_id,
    o.amount_cents,
    COALESCE(s.shipment_n,0) AS shipment_n
FROM dq_scope_runs AS r
JOIN dq_scope_raw_orders AS o
  ON o.batch_id=r.batch_id
LEFT JOIN s
  ON s.batch_id=o.batch_id
 AND s.order_id=o.order_id
 AND s.source_version_id=o.source_version_id
ORDER BY r.run_id,o.order_id;
```

**Expected:** **4 rows per run**, **12 rows across the fixture**, and **100,000 cents** source total per run; shipment counts appear without multiplying amounts.

17. Check **expected source identity set → published logical set**, **published → expected**, and **group multiplicity**. If one drop offsets one duplicate, row counts stay flat while revealing **1 missing source key, 1 duplicate key group, and 1 extra emission** relative to the pinned source/version/cutoff.

18. Two orders off by `+10,000` and `−10,000` balance aggregate sums while leaving **per-key values wrong**. Aggregate dashboard checks are just one layer; always reconcile per-record amount, currency, customer, version, and expected key coverage.

### 31.3. Answers C — Questions 19–28

19. Catalog summary:

| Report | Input Runs | Audit | Publication |
| --- | --- | --- | --- |
| RPT-D07 | RUN-07 | `VERIFIED_CORRECT` | SENT |
| RPT-D08 | RUN-08 | `CONFIRMED_INCORRECT` | SENT |
| RPT-D09 | RUN-09 | `CONFIRMED_INCORRECT` | DRAFT |
| RPT-WEEK | RUN-07/08/09 | `CONFIRMED_INCORRECT` | SENT |
| RPT-COUNT08 | RUN-08 | `VERIFIED_CORRECT` **for distinct-count metric** | SENT |
| RPT-SALES08 | RUN-08 | `UNASSESSED` | PUBLISHED |
| RPT-FEATURE09 | RUN-09 | `UNASSESSED` | MATERIALIZED |

20. **3 confirmed incorrect**, **2 verified correct for audited metrics**, **2 unassessed potentially exposed**. Total 7 is catalog count, not confirmed wrong count.
21. `RUN-08` has 5 rows yet preserves **4 distinct order keys**. Since `RPT-COUNT08` computes `DISTINCT_ORDER_COUNT`, `4` matches the source even though revenue `SUM` over the same run is wrong. State the metric scope rather than grading the whole workbook.
22. Only **lineage to a bad run** exists so far, not audited observed values or metric semantics. Those artifacts might reference unaffected columns or apply filters; or they could be broken. Proper status is **`UNASSESSED_POTENTIALLY_EXPOSED`**.
23. 5 of 7 audited: `5/7 ≈ 71.43%`. Never cite `3/5` as a company-wide defect rate when the audited subset was not drawn randomly.
24. Corrective query:

```sql
SELECT
    report_id,publication_state,
    CASE publication_state
        WHEN 'SENT' THEN 'REBUILD_AND_REISSUE'
        WHEN 'DRAFT' THEN 'REBUILD_BEFORE_SEND'
        WHEN 'PUBLISHED' THEN 'REBUILD_AND_REPLACE'
        WHEN 'MATERIALIZED' THEN 'RECOMPUTE_AND_VERIFY'
    END AS corrective_action
FROM dq_scope_report_metric_audit
WHERE report_audit_state='CONFIRMED_INCORRECT'
ORDER BY report_id;
```

**Expected:** `RPT-D08`/`RPT-WEEK` → reissue; `RPT-D09` → rebuild before send. Actions are **policy recommendations**, not live dispatch commands.

25. `RPT-WEEK` **already subsumes** both daily deltas: `20,000 + 30,000 = 50,000 cents`. Adding weekly's 50,000 yields 100,000 cents by **counting identical underlying source facts twice**. Unique underlying report overstatement is strictly **50,000 cents = $500**; larger numbers apply only when explicitly measuring "sum of printed errors across copies," never cash loss.

26. Query report lineage:

```sql
SELECT
    a.report_id,a.publication_state,
    m.report_audit_state
FROM dq_scope_report_inputs AS i
JOIN dq_scope_report_artifacts AS a
  ON a.report_id=i.report_id
JOIN dq_scope_report_metric_audit AS m
  ON m.report_id=a.report_id
WHERE i.run_id='RUN-08'
ORDER BY a.report_id;
```

**Expected:** `RPT-D08` **wrong**, `RPT-WEEK` **wrong**, `RPT-COUNT08` **correct for audited metric**, `RPT-SALES08` **unassessed**. Shared lineage does not entail identical defects.

27. **`3 ≤ incorrect ≤ 5`** within the 7-artifact catalog assuming both clean reports audited full scope and the two unassessed ones represent all remaining unknown items. If untracked exports/caches exist outside the registry, **these seven rows provide no organization-wide upper bound**.
28. No. One accurate count sheet leaves revenue tabs, hidden formulas, charts, linked tables, and embedded extracts unchecked. Report **`VERIFIED_CORRECT_FOR_AUDITED_METRIC`**, keeping remaining sheets logged as **scope limitations** or separate audit tasks.

### 31.4. Answers D — Questions 29–36

29. **5 successful delivery attempts**, **4 distinct report–recipient pairs**, **3 distinct recipient identities** (`FINANCE`, `SALES`, `EXECUTIVE`), and **2 confirmed-incorrect report artifacts delivered** (`RPT-D08`, `RPT-WEEK`).
30. Under a policy of one corrected report per recipient, issue **one obligation to `FINANCE`**, never two just because `RPT-WEEK@v1` experienced a retry. Two deliveries would only apply if reaching **two distinct endpoints/channels/legal entities** with separate explicit obligations, not from raw attempt counts.
31. `SUCCEEDED` establishes transport acceptance/delivery per trusted log assumptions; **it does not prove EXECUTIVE opened, viewed, forwarded, approved, or acted on it**. That requires open/read/audit/decision evidence.
32. A recipient ID may represent a service account, mailing list, or shared folder; without membership mappings and per-user access logs, actual human readership and decisions stay **`UNKNOWN`**, never defaulting 3 recipients to 3 human decision-makers.
33. No. The upper bound of `5` is **strictly conditional on a complete known catalog**. Unregistered exports outside the catalog can push the true count past 5; perform discovery and label **`outside_inventory_unknown`**.
34. \(\hat p = 12/100 = 12\%\), \(\hat N = 500 \times 0.12 = 60\) artifacts (point estimate). Requires **a complete 500-artifact versioned frame, true simple random selection, consistent versioned audit contracts, zero nonresponse/retention bias, proper handling of sampling units/dependence**, plus reporting uncertainty rather than declaring exactly 60.
35. Alerted reports were **selected precisely due to anomalies**, not at random across the catalog. `12/100` describes only the alert-selected subsample; extrapolating to the catalog requires known inclusion probabilities/weighting or fresh probability sampling.
36. Record **`ARTIFACT_EVIDENCE_EXPIRED / REPLAY_LIMITED`**, retain valid metadata and source-lineage risk, and refuse to claim exact content verification. You may inspect surviving exports or regenerate under policy, **never** pretending a fresh rebuild guarantees identical bytes to the expired historical copy.

### 31.5. Answers E — Questions 37–40

37. **Corrected data runs:** two runs replacing `RUN-08`/`09 v2` with verified order-grain `v3`. **Corrected report artifacts:** `RPT-D08@v2`, `RPT-D09@v2`, `RPT-WEEK@v2` generated from exact corrected inputs and pinned report queries. **Delivery obligations:** four distinct corrected-artifact → recipient pairs observed on the two SENT artifacts, plus any additional recipients surfaced by discovery. All three operate at **distinct grains**.
38. `RPT-D09` (**DRAFT**): block send, rebuild `v2`, verify/approve before distribution, avoiding fake retractions. `RPT-D08` (**SENT**): preserve invalid `v1`, rebuild `v2`, verify/approve, reissue/notify verified recipients, handle stale caches, and log ACKs.
39. Rewrite: **"Across the three audited runs, published revenue was overstated by $500 in total against the matching USD-cents source scope. That same discrepancy appeared across daily and weekly reports, yet must not be double-counted as $1,000; no cash loss has been verified."**
40. Minimal scope report:

```text
Incident: INC-DQ-20261210-SCOPE
Data scope:
  3 source batches/run pairs audited
  12 expected source order versions; 14 published rows
  2 confirmed bad source keys in 2 bad runs
  underlying reported delta +50,000 USD cents

Artifact inventory (as-of fixture):
  7 catalog report versions
  3 confirmed incorrect
    RPT-D08 SENT; RPT-D09 DRAFT; RPT-WEEK SENT
  2 verified correct for audited metric scope
    RPT-D07; RPT-COUNT08
  2 unassessed potentially exposed
    RPT-SALES08; RPT-FEATURE09
  outside catalog: UNKNOWN

Observed distribution of confirmed wrong reports:
  5 successful delivery attempts
  4 distinct report-recipient pairs
  3 distinct recipient identities
  human readers/business decisions: UNKNOWN

Business/cash impact:
  reported metric discrepancy confirmed in fixture
  actual cash loss or double-charge: UNKNOWN

Action plan:
  fix RUN-08/09 as new approved versions
  rebuild & reissue RPT-D08/RPT-WEEK
  rebuild RPT-D09 before first send
  audit 2 unassessed dependencies
  verify caches/exports/recipients with owners

Required owners:
  data engineering, reporting owners,
  product/release owner, consumer owners,
  data steward, security/audit as appropriate

Closure evidence:
  corrected source-to-run key/amount checks
  approved artifact versions/supersedes links
  delivery/notification receipts
  known gaps and unresolved risk recorded
```

**Scope note on answer:** This report illustrates the fixture. Real systems demand verified object versions, sign-offs, full log coverage, retained evidence, and confirmed business impacts. **Never mark tasks "completed" while they exist solely as entries in a correction manifest.**

## 32. Implementation Checklist During a DATA_QUALITY Incident

### 32.1. Defining Population and Data Evidence

- [ ] Defined **source record grain** and **published logical row grain** explicitly.
- [ ] Secured authoritative producer/source manifests and expected keys/versions rather than treating outputs as oracles.
- [ ] Recorded source batch, tenant, namespace, partition/event window, and evaluation cutoff.
- [ ] Separated **source delivery attempts** from distinct source records.
- [ ] Cross-checked declared manifest counts against expected ID lists and independent authority/integrity.
- [ ] Reconciled **expected → raw** and **raw → expected** so missing and extra keys cannot cancel.
- [ ] Reconciled **expected → published** and **published → expected**, flagging unexpected source versions.
- [ ] Counted **published rows, distinct source keys, duplicate groups, and extra rows** separately.
- [ ] Counted each affected logical source key **once** regardless of how many rule findings it triggered.
- [ ] Verified **per-key amount, currency, customer, status, and lineage**, not just aggregate sums.
- [ ] Specified numeric units and accounting rules (USD cents, USD, taxes, refunds, recognition dates).
- [ ] Used `BIGINT`/`NUMERIC`/`BigDecimal` with explicit precision and overflow checks; never floats for money.
- [ ] Avoided masking fan-out or conflicting emissions via `SUM(DISTINCT amount)` or `SELECT DISTINCT`.
- [ ] Separated **confirmed bad data** from **missing/unready data** and **measurement failures**.
- [ ] Pinned rule, parser, reference, build versions, and source snapshots during reconciliation.

### 32.2. Scoping Runs, Reports, and Downstream Assets

- [ ] Established **last-known-good**, **first-confirmed-bad**, and **last-confirmed-bad** with evidence.
- [ ] Scanned all runs in the deployment/risk window via an authoritative run registry.
- [ ] Flagged **`scope unknown`** whenever the run registry has gaps instead of inventing bounds.
- [ ] Separated **executed and published** runs from merely scheduled/at-risk runs.
- [ ] Built the report inventory by **`(ID, version)`**, never filename or family alone.
- [ ] Traced direct and multi-hop lineage to **exact input run IDs**, never `latest`.
- [ ] Prevented one source batch from linking twice into a report without an approved replay rule.
- [ ] Audited all workbook sheets/pages/charts/hidden formulas/filters before claiming whole-artifact verification.
- [ ] Classified artifacts as **`CONFIRMED_INCORRECT`**, **`VERIFIED_CORRECT_FOR_AUDITED_METRICS`**, **`UNASSESSED`**, and **`UNKNOWN outside catalog`**.
- [ ] Reported **audit coverage across the full catalog**, not merely over the subset with findings.
- [ ] Refused to issue unnecessary content repairs for verified-accurate report metrics despite upstream issues.
- [ ] Investigated unassessed metric semantics and bytes prior to deciding whether repairs are needed.
- [ ] Inventoried exports, emails, BI extracts, caches, features, and ML training sets—not just PDFs.
- [ ] Recorded report catalog completeness and reviewer confirmation of discovery scope.

### 32.3. Quantifying and Reporting Uncertainty

- [ ] Paired every number with **grain, unit, denominator, scope, `as_of`, method, and `evidence_ref`**.
- [ ] Computed source-key impact, bad run count, extra rows, and monetary deltas separately.
- [ ] Refused to sum daily and weekly report deltas sharing identical underlying source facts.
- [ ] Reconciled multiple currencies per currency or against pinned approved FX snapshots.
- [ ] Reported relative delta as **N/A / undefined** per policy when `source_total == 0`—never divided by zero.
- [ ] Applied deterministic bounds (`confirmed ≤ possible ≤ confirmed + unassessed`) **only over complete known inventories**.
- [ ] Marked global upper bounds **`UNKNOWN`** whenever catalog completeness is unproven.
- [ ] Avoided extrapolating error rates from non-random audited or alert-selected reports.
- [ ] Documented frames, inclusion probabilities, strata, `n`, weights, nonresponse, and uncertainty whenever sampling.
- [ ] Executed 100% census reviews on critical settlement/compliance reports regardless of aggregate confidence intervals.
- [ ] Refused to claim cash or customer harm from report deltas without payment/settlement proof.
- [ ] Prioritized severity by business criticality, actual/potential exposure, duration/deadlines, and reversibility.

### 32.4. Distribution Status and Recipient Exposure

- [ ] Tracked **DRAFT, SENT, PUBLISHED, MATERIALIZED** states and versions per artifact.
- [ ] Separated delivery attempts, distinct artifact–recipient pairs, recipient identities, human readers, and decisions.
- [ ] Prevented transport retries from multiplying corrective notification obligations.
- [ ] Checked distribution log coverage; absent logs do not guarantee zero recipients.
- [ ] Avoided counting mailing lists or service accounts as single individuals.
- [ ] Identified owners and contact paths for caches, exports, and recipients needing invalidation/reissue.
- [ ] Rebuilt and approved unsent drafts silently prior to release without spurious retraction notices.
- [ ] Sent structured correction notices/reissues for sent errors per policy, logging receipts and retirement guidance.
- [ ] Labeled business harm **`CONFIRMED`** solely with decision, payment, or settlement evidence.
- [ ] Kept PII and unauthorized raw payloads out of notification channels.

### 32.5. Remediation Plan and Closed-Loop Verification

- [ ] Published data-run fixes as **new versions** while retaining bad runs/versions under audit policy.
- [ ] Preserved entity/order grain in transforms, pre-aggregating child tables prior to parent joins where needed.
- [ ] Enforced unique business keys/idempotency and same-key conflict checks on final sinks.
- [ ] Required corrected runs to pass source identity, per-key fidelity, aggregate, and critical rule/evidence gates.
- [ ] Linked replacement report versions to **exact approved corrected inputs** and recorded `supersedes`.
- [ ] Regenerated materialized weekly/summary reports whenever input runs changed rather than assuming auto-refresh.
- [ ] Audited corrected report content covering metric semantics, output integrity, and reviewer approvals.
- [ ] Resolved unassessed dependency tasks with concrete evidence instead of marking them content-corrected.
- [ ] Executed reissues idempotently per distinct approved recipient with delivery/ACK tracking.
- [ ] Reconciled or documented owner-approved exceptions for caches, materializations, and external copies.
- [ ] Retained history of defective inputs, incident timeline, SLO breaches, and superseded versions.
- [ ] Closed **technical source remediation**, **report distribution remediation**, and **business remediation** via separate tracks.
- [ ] Added regression tests covering missing + duplicate, fan-out, per-key amount swaps, and report double-counting.
- [ ] Configured monitoring for duplicate groups, extra rows, per-key metrics, catalog audit coverage, and stale evidence.
- [ ] Enforced privacy, retention, and deletion policies across raw captures, report bytes, delivery logs, backups, and DLQs.
- [ ] Structured the final report to keep **confirmed, verified accurate, potential, unknown, and unresolved items** crisp.

## 33. Key Takeaways

**Estimating data needing remediation** begins from **expected source identity and proper grain**, not output row counts or finding counts. **Estimating reports needing remediation** flows through **versioned input lineage and actual artifact content audits**, never marking every dependency confirmed defective. **Estimating distribution scope** counts **distinct artifact-version → recipient obligations** alongside retry traces, never confusing delivery attempts with human readership or downstream business decisions.

In this **DATA_QUALITY** module fixture, three runs contain **12 source orders yet 14 published rows**, two source keys directly duplicated, and **$500 in overstated revenue** against **$3,000** in reconciled sources. A 7-artifact report catalog yields **3 confirmed incorrect**, **2 verified correct for audited metrics**, and **2 unassessed**; two of the three defective reports were SENT via **5 successful delivery attempts spanning 4 distinct report–recipient pairs and 3 recipient identities**. That same $500 discrepancy reappeared in the weekly report, so it **must not be summed again** into $1,000 unique impact, and neither cash loss nor downstream decision harm has been proven yet.

A defensible remediation workflow moves cleanly along **source manifest and authoritative inputs → run-level/per-key reconciliation → time/version blast radius → artifact-level content audit → distribution-state correction manifest → new corrected runs and reports → recipient notice, retraction, and downstream cache refresh → verification, audit retention, and preventive regression controls**. **Precision about what has been verified, what still awaits audit, and what remains unknown matters infinitely more than a single inflated "total impacted reports" headline lacking denominators, semantics, or evidence.**
