# Managing Parameterized Rules and Reference Data

## 1. Why quality rules should not hardcode every constant in code

An order check like “non-negative amount” is fairly stable, yet many quality requirements depend on **source**, **region**, **effective time**, and **business catalogs**:

- `WEB` orders must reach the system within 10 minutes, whereas `PARTNER` gets 30 minutes.
- Order currency must belong to the **currencies permitted on the transaction date**, not merely any three uppercase letters.
- A region code may be valid in an earlier period and then superseded during organizational restructuring.
- Maximum alert amount thresholds may differ between retail and enterprise transactions.

Hardcoding `if (source.equals("WEB")) maxLag = 10` across multiple services forces code edits and redeployments whenever policy changes. Conversely, reading parameters from an unversioned file without controls can cause the same batch to yield different outcomes when re-run days later.

**Parameterized data quality rules** separate **validation logic** from **configuration values**. **Reference data** consists of governed lookup/mapping tables used to verify whether values are accepted or how they map. Together they support evaluating all six quality dimensions: completeness, validity, accuracy, consistency, uniqueness, and timeliness. In particular, parameters and catalog lookups directly support **validity**, **consistency**, and **timeliness**, while **accuracy** still requires real-world reconciliation evidence.

### Learning objectives

After this lesson, learners can:

1. Distinguish rule logic, parameters, reference data, reconciliation evidence, and quality gate thresholds.
2. Design source- and scope-based rules with typed parameters, units, precedence, effective dates, and versions.
3. Select the proper reference catalog version by **business effective time**, identifying missing codes, expired codes, and unready catalogs.
4. Implement rules in PostgreSQL and Java handling `PASS`, `FAIL`, `NOT_APPLICABLE`, and `NOT_EVALUATED`.
5. Measure coverage, track configuration/reference failures, control reprocessing, and update rules without corrupting history.

## 2. Four layers to manage independently

Business example: “Orders must use an allowed currency at placement time, have amounts within limits, and arrive on time by sales channel.”

| Component | Question | Example |
|---|---|---|
| **Rule logic** | How is data compared? | `0 <= total_amount <= max_amount`; `lag_seconds <= max_lag_seconds`; currency exists and is active. |
| **Rule parameters** | What are the comparison bounds and where do they apply? | `WEB.max_lag_seconds = 600`; `PARTNER.max_lag_seconds = 1800`. |
| **Reference data** | Which codes are valid; which catalog is authoritative? | Currencies, sales regions, order statuses with effective time intervals. |
| **Control policy** | How many defects are tolerated and what happens on breach? | Currency validity must reach 100% on finance datasets; block publish if catalog snapshot is missing. |

**Do not conflate three distinct conditions**: an amount within configured limits is not necessarily **accurate** against an invoice; a syntactically valid currency code may not belong to active catalog entries; a catalog **existing** does not guarantee it is **ready or complete** enough to verify transactions.

### Running data unit

Suppose `staging_orders` is a batch snapshot containing:

| Column | Meaning |
|---|---|
| `batch_id`, `ingest_row_id` | Ingestion batch and per-row technical key. |
| `source_system` | Channel/source: `WEB`, `POS`, `PARTNER`. |
| `order_id` | Source business order key. |
| `currency_code` | Order currency, e.g., `VND`. |
| `total_amount` | `numeric` amount; not assumed valid upfront. |
| `event_at` | Transaction occurrence time (`timestamptz`). |
| `source_updated_at` | Update timestamp in source system. |
| `ingested_at` | Pipeline ingestion timestamp. |

Example scope is **one row in a batch snapshot**. Duplicate order keys across two rows remain a defect requiring a dedicated uniqueness rule; for multi-version CDC, redefine keys and grain accordingly.

## 3. Designing typed, scoped, versioned parameters

Parameters are more than bare key–value pairs. For auditability and replay, each parameter set needs at least these attributes:

| Attribute | Meaning | Example |
|---|---|---|
| `rule_id` / `rule_version` | Which rule, which logic version? | `DQ-TIME-001 / 1.2.0`. |
| `parameter_name` / type | What data type is the value? | `max_lag_seconds: integer`. |
| `unit` | Measurement unit; must match logic. | `seconds`, never bare `"30"` ambiguous between minutes and seconds. |
| `scope` | Applicable source/product/region/record type. | `source=PARTNER`. |
| `effective_from` / `effective_to` | Policy effective interval. | Half-open interval `[from, to)`. |
| `priority` | Precedence among configuration levels. | Specific source + region overrides default. |
| `config_version` / checksum | Identifies exact approved configuration. | `dq-config-2026-12-10-v3`. |
| `owner` / approval state | Who owns changes and approved them? | Data owner + responsible engineer. |

Suppose timing and amount bounds are configured per source:

| source_system | max_lag_seconds | max_amount_vnd | Notes |
|---|---:|---:|---|
| `WEB` | 600 | 100,000,000 | Receive within 10 minutes. |
| `POS` | 900 | 100,000,000 | Receive within 15 minutes. |
| `PARTNER` | 1800 | 500,000,000 | Receive within 30 minutes. |

Thresholds and limits here are **training assumptions**. In production, clarify refunds or exceptions, whether taxes/fees are included, whether currencies convert, and how skewed source clocks are handled.

### Resolving parameters by scope

A rule may have configurations at multiple levels: **system default → region → source → source + region**. Lock down **one** precedence order and conflict rule. For instance, pick `source=WEB, region=SOUTH` over default `source=WEB` when both are active.

To avoid non-deterministic outcomes:

- Disallow two configurations with the **same priority, same scope, overlapping effective periods**, and different values.
- If mandatory configuration is missing, return `NOT_EVALUATED` and report **configuration coverage**; never silently substitute 0, 999999, or hidden defaults.
- Permit only valid bounds: `max_lag_seconds >= 0`, `max_amount_vnd >= 0`, effective intervals with `effective_to > effective_from`.
- Separate **published configuration values** from **approved active releases**; pipelines must never read draft configs.
- Avoid arbitrary SQL or Java snippets stored inside config strings for “dynamic rules”; prefer fixed typed operators and constrained parameters.

### Freezing configuration for a run

At pipeline start, **freeze a configuration snapshot** for `run_id`, together with `rule_set_version` and reference catalog version. A clean implementation is table `dq_run_rule_params`, one row per scope-resolved source:

```text
dq_run_rule_params(
    run_id, source_system, max_lag_seconds,
    max_amount_vnd, config_version
)
UNIQUE(run_id, source_system)
```

In this table, values are already resolved from scoped/effective-dated policies; the evaluation job does not re-guess precedence on every read. Store `resolved_from_scope` metadata if needed to explain which rule supplied a threshold.

## 4. What is reference data and how does it differ from transactional data?

**Reference data** is a standardized set of values shared across systems: currency codes, sales regions, status types, product catalogs, units of measure, country codes. It changes less frequently than transactional data, yet **is not immutable**.

| Aspect | Reference data | Transactional data |
|---|---|---|
| Value | `VND`, `USD`, order status catalog. | Order `O-1002` uses `VND`, total 1,250,000. |
| Question | Was `VND` permitted on that date? | Did the order declare valid currency and amount? |
| Governance | Version, owner, effective periods, catalog quality. | Record key, source, batch, lineage, transaction rules. |
| On change | A code is retired/renamed/remapped. | New orders arrive or old orders are updated. |

**Separate two distinct timestamps**:

1. **Business effective time** (`valid_from`, `valid_to`): when a reference value is valid for an event.
2. **System awareness/publish time** (`published_at`, `reference_version`): which catalog version the pipeline received.

For example, region code `R-OLD` was valid through June 30 and retired starting July 01. An order placed June 15 but re-ingested July 08 must be evaluated against **business date June 15**, while keeping the **catalog version** pinned for that run. If an organization needs “what did we know at a past point in time,” reference tables require recording-time history (bitemporal) in addition to business validity.

### Effective-dated reference tables

Suppose `ref_currency_validity` has structure:

```text
ref_currency_validity(
    reference_version,
    currency_code,
    valid_from,
    valid_to,
    is_enabled,
    owner
)
```

A catalog row applies when:

\[
\text{event\_at} \geq \text{valid\_from}
\quad\land\quad
(\text{valid\_to IS NULL}\;\lor\;\text{event\_at} < \text{valid\_to})
\]

Using **half-open** intervals `[valid_from, valid_to)` prevents consecutive periods from overlapping at boundaries. Align `timestamptz` or local date conventions across systems. Within a single `reference_version` and code, **two overlapping validity intervals** matching the same timestamp must be forbidden; fix the catalog before running checks.

A companion table, such as `dq_reference_release`, tracks `reference_version`, `published_at`, `approved_at`, `status`, `checksum`, expected row counts, and data source. **A code appearing in the table** does not prove **the full snapshot was completely released**. If a catalog loads partially, real codes will falsely fail validity.

## 5. Quality of the reference data itself

Reference data is not an unquestionable “source of truth” immune to checks. A currency table can miss rows, carry bad validity bounds, or contain overlapping entries. **Validate the catalog before using it to validate transactions**:

| Reference data check | Question | On failure |
|---|---|---|
| **Completeness / coverage** | Are all expected catalogs, row counts, and release versions present? | Mark `REF_UNAVAILABLE` or `NOT_EVALUATED` on dependent rules. |
| **Uniqueness** | Does any code have overlapping effective rows in the same version? | Block releasing the reference snapshot. |
| **Validity** | Are codes, types, effective intervals, and statuses valid? | Quarantine/fix reference data. |
| **Consistency** | Are country, region, and unit codes compatible with related mappings/catalogs? | Investigate mappings and normalization. |
| **Timeliness** | Was the reference version updated before deadline? | Alert on reference-feed freshness. |
| **Accuracy** | Do values match the catalog confirmed by the authoritative owner/agency? | Reconcile against approved governing source. |

**Do not mix two failure types**:

- Order code `XYZ` is absent from a **verified complete, approved snapshot** → `FAIL` on value validity.
- Catalog snapshot is still loading or version mismatches → dependent rules **cannot conclude**; return `NOT_EVALUATED`, record `REF_UNAVAILABLE`, and block quality certification if mandatory.

A code appearing “missing from catalog” during a partial load is a **false positive**. Conversely, evaluating historical replays with the latest catalog can falsely turn previously valid orders into “errors” even though data never changed.

## 6. PostgreSQL SQL: checking parameters, currency, and lag

The example below uses three tables:

1. `staging_orders`: orders for `:batch_id`.
2. `dq_run_rule_params`: resolved parameters, one row per `(run_id, source_system)`.
3. `ref_currency_validity`: currency catalog with `reference_version` and validity intervals.

The scheduler passes **typed bind parameters**: `:batch_id`, `:run_id`, `:reference_version`, and `:reference_ready` (Boolean). `reference_ready` is `TRUE` only after checking catalog release, uniqueness, completeness, and checksum. The example assumes VND orders compare against `max_amount_vnd`; non-VND orders are assessed separately by the currency rule and cannot compare against VND ceilings without controlled FX conversion.

```sql
WITH scoped AS (
    SELECT *
    FROM staging_orders
    WHERE batch_id = :batch_id
),
evaluated AS (
    SELECT
        s.batch_id,
        s.ingest_row_id,
        s.source_system,
        s.order_id,
        s.currency_code,
        p.config_version,
        CASE
            WHEN NOT :reference_ready THEN 'NOT_EVALUATED'
            WHEN s.currency_code IS NULL OR BTRIM(s.currency_code) = ''
                THEN 'FAIL'
            WHEN s.event_at IS NULL THEN 'NOT_EVALUATED'
            WHEN c.currency_code IS NOT NULL AND c.is_enabled
                THEN 'PASS'
            ELSE 'FAIL'
        END AS currency_status,
        CASE
            WHEN p.run_id IS NULL THEN 'NOT_EVALUATED'
            WHEN s.total_amount IS NULL THEN 'FAIL'
            WHEN s.currency_code <> 'VND'
                OR s.currency_code IS NULL THEN 'NOT_APPLICABLE'
            WHEN s.total_amount >= 0
                AND s.total_amount <= p.max_amount_vnd THEN 'PASS'
            ELSE 'FAIL'
        END AS amount_status,
        CASE
            WHEN p.run_id IS NULL THEN 'NOT_EVALUATED'
            WHEN s.source_updated_at IS NULL
                 OR s.ingested_at IS NULL THEN 'FAIL'
            WHEN s.ingested_at >= s.source_updated_at
             AND EXTRACT(EPOCH FROM
                 s.ingested_at - s.source_updated_at
             ) <= p.max_lag_seconds THEN 'PASS'
            ELSE 'FAIL'
        END AS timeliness_status
    FROM scoped AS s
    LEFT JOIN dq_run_rule_params AS p
      ON p.run_id = :run_id
     AND p.source_system = s.source_system
    LEFT JOIN ref_currency_validity AS c
      ON c.reference_version = :reference_version
     AND c.currency_code = s.currency_code
     AND s.event_at >= c.valid_from
     AND (c.valid_to IS NULL OR s.event_at < c.valid_to)
)
SELECT
    e.batch_id, e.ingest_row_id, e.source_system,
    e.order_id, e.config_version,
    x.rule_id, x.outcome
FROM evaluated AS e
CROSS JOIN LATERAL (
    VALUES
        ('DQ-CURRENCY-001', e.currency_status),
        ('DQ-AMOUNT-001', e.amount_status),
        ('DQ-TIME-001', e.timeliness_status)
) AS x(rule_id, outcome)
ORDER BY e.ingest_row_id, x.rule_id;
```

### Interpreting outcomes

- `currency_status = FAIL` when the code is missing, absent from the **verified complete and ready** catalog at transaction time, or disabled. This check does not prove the amount is accurate.
- `currency_status = NOT_EVALUATED` when the reference snapshot is unready or `event_at` is missing to pick effective time. A completeness rule on `event_at` must catch missing timestamps separately.
- `amount_status = NOT_APPLICABLE` for non-VND currencies here because `max_amount_vnd` cannot apply directly. If policy bans all non-VND currencies, define a **dedicated rule returning FAIL** rather than hiding errors under `NOT_APPLICABLE`.
- `timeliness_status = FAIL` when mandatory timestamps are missing, ingestion timestamp precedes source update, or lag exceeds parameter.
- If `dq_run_rule_params` lacks a row for the source, parameter-dependent rules return `NOT_EVALUATED`; alert on **missing configuration** and do not certify data.

**Mandatory constraint:** `dq_run_rule_params` and `ref_currency_validity` must guarantee **no row multiplication** on join. Beyond uniqueness on `(run_id, source_system)`, verify non-overlapping validity intervals per `(reference_version, currency_code)`. Using `LIMIT 1` to mask overlapping entries produces non-deterministic results and hides governance defects.

### 6.1. Checking missing parameters for active data sources

```sql
SELECT
    s.source_system,
    COUNT(*) AS affected_rows
FROM staging_orders AS s
LEFT JOIN dq_run_rule_params AS p
  ON p.run_id = :run_id
 AND p.source_system = s.source_system
WHERE s.batch_id = :batch_id
  AND p.run_id IS NULL
GROUP BY s.source_system
ORDER BY affected_rows DESC;
```

This returns unconfigured sources. If `source_system` is `NULL`, enforce a separate **source-completeness rule**; failing to find parameters does not by itself prove whether a source code is valid or invalid. Completely empty batches must be caught via schedules/manifests, since row-based queries cannot detect an absent batch.

### 6.2. Checking overlapping validity intervals in the catalog

Suppose `valid_to` permits `NULL` for open-ended codes. Before releasing a new `reference_version`, query for overlapping intervals:

```sql
SELECT
    a.currency_code,
    a.valid_from AS first_from,
    a.valid_to AS first_to,
    b.valid_from AS second_from,
    b.valid_to AS second_to
FROM ref_currency_validity AS a
JOIN ref_currency_validity AS b
  ON a.reference_version = b.reference_version
 AND a.currency_code = b.currency_code
 AND a.valid_from < b.valid_from
 AND a.valid_from < COALESCE(
     b.valid_to, 'infinity'::timestamptz)
 AND b.valid_from < COALESCE(
     a.valid_to, 'infinity'::timestamptz)
WHERE a.reference_version = :reference_version;
```

This detects pairs with **different `valid_from`** and overlapping ranges; also check **exact duplicate `valid_from`** via a uniqueness constraint such as `(reference_version, currency_code, valid_from)`. Furthermore, enforce `valid_to > valid_from` when `valid_to` is non-null, and non-null `valid_from`. Enforce these via schema constraints and pre-release checks.

## 7. Check statuses and evaluation coverage

Parameterized or reference-backed rules must distinguish data results from check readiness:

| Status | Meaning | Example |
|---|---|---|
| `PASS` | Rule applies and passes. | `VND` is active at `event_at`. |
| `FAIL` | Rule applies and fails. | Data uses an expired code within a valid snapshot. |
| `NOT_APPLICABLE` | Per contract, rule does not apply. | VND amount-ceiling rule on a USD order. |
| `NOT_EVALUATED` | Must check yet lacks reliable inputs/conditions. | Missing parameter row, incomplete catalog, or reference outage. |

Never treat `NOT_EVALUATED` as `PASS`. When measuring:

\[
\mathrm{FailureRate} =
100\times\frac{\text{FAIL count}}
{\text{PASS count + FAIL count}}
\]

\[
\mathrm{CheckCoverage} =
100\times\frac{\text{mandatory checks with PASS or FAIL}}
{\text{expected mandatory checks}}
\]

**Maintain an independent expected-checks list** to catch checks that **emitted no results at all**. Truly `NOT_APPLICABLE` checks drop from the applicable denominator, whereas `NOT_EVALUATED` reduces coverage. Also track **record error rate** (rows with at least one `FAIL` / total input rows); never sum check failures and treat them as defective-row count.

Beyond transactional metrics, monitor separately:

- **Parameter coverage:** percentage of source/region groups with valid configuration in the run.
- **Reference readiness:** catalog version approved, fully loaded, checksum verified, no overlapping intervals.
- **Reference lookup fail rate:** rows with unmatched codes when snapshot *is ready* / lookup-eligible rows.
- **Reference freshness:** catalog updated within SLA, including the catalog owner's latest changes.
- **Rule outcomes:** `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` counts by source, batch, and rule/version.

Include these in the pipeline dashboard keyed by `run_id`, `rule_set_version`, and `reference_version` to separate source defects from configuration defects.

## 8. Java 17: executing rules from an immutable configuration snapshot

In Java, never concatenate SQL strings or evaluate arbitrary config expressions. Convert verified configuration into strongly typed values: `Duration` for lag, `BigDecimal` for money, and `Instant` for timestamps. The example below illustrates the three checks from Section 6 on **one record**, where `params` and `currencies` are immutable snapshots pinned to one run.

```java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.util.List;
import java.util.Map;

public final class ParameterizedOrderRules {
    enum Status { PASS, FAIL, NOT_APPLICABLE, NOT_EVALUATED }

    record Params(Duration maxLag, BigDecimal maxAmountVnd) {
        Params {
            if (maxLag == null || maxLag.isNegative()
                    || maxAmountVnd == null
                    || maxAmountVnd.signum() < 0) {
                throw new IllegalArgumentException("Invalid parameters");
            }
        }
    }

    record CurrencyInterval(
        Instant from, Instant to, boolean enabled
    ) {
        boolean contains(Instant time) {
            return time != null && from != null
                && !time.isBefore(from)
                && (to == null || time.isBefore(to));
        }
    }

    record Order(
        String source, String currency, BigDecimal amount,
        Instant eventAt, Instant sourceUpdatedAt, Instant ingestedAt
    ) {}

    record Outcome(
        String ruleId, Status status, String reason
    ) {}

    public static List<Outcome> evaluate(
        Order order,
        Map<String, Params> paramsBySource,
        Map<String, List<CurrencyInterval>> currencyRef,
        boolean referenceReady
    ) {
        Params params = paramsBySource.get(order.source());

        Status currencyStatus;
        String currencyReason;
        if (!referenceReady) {
            currencyStatus = Status.NOT_EVALUATED;
            currencyReason = "REF_UNAVAILABLE";
        } else if (order.currency() == null || order.currency().isBlank()) {
            currencyStatus = Status.FAIL;
            currencyReason = "MISSING_CURRENCY";
        } else if (order.eventAt() == null) {
            currencyStatus = Status.NOT_EVALUATED;
            currencyReason = "MISSING_EVENT_TIME";
        } else {
            long matches = currencyRef.getOrDefault(
                order.currency(), List.of()
            ).stream().filter(x -> x.contains(order.eventAt())).count();
            if (matches == 0) {
                currencyStatus = Status.FAIL;
                currencyReason = "UNKNOWN_OR_EXPIRED_CURRENCY";
            } else if (matches > 1) {
                // Catalog defect; do not blame the order record.
                currencyStatus = Status.NOT_EVALUATED;
                currencyReason = "AMBIGUOUS_REFERENCE";
            } else {
                boolean enabled = currencyRef.get(order.currency()).stream()
                    .filter(x -> x.contains(order.eventAt()))
                    .findFirst().orElseThrow().enabled();
                currencyStatus = enabled ? Status.PASS : Status.FAIL;
                currencyReason = enabled ? "OK" : "DISABLED_CURRENCY";
            }
        }

        Status amountStatus;
        if (params == null) {
            amountStatus = Status.NOT_EVALUATED;
        } else if (order.amount() == null) {
            amountStatus = Status.FAIL;
        } else if (!"VND".equals(order.currency())) {
            amountStatus = Status.NOT_APPLICABLE;
        } else {
            amountStatus = order.amount().signum() >= 0
                && order.amount().compareTo(params.maxAmountVnd()) <= 0
                ? Status.PASS : Status.FAIL;
        }

        Status timeStatus;
        if (params == null) {
            timeStatus = Status.NOT_EVALUATED;
        } else if (order.sourceUpdatedAt() == null
                || order.ingestedAt() == null) {
            timeStatus = Status.FAIL;
        } else {
            Duration lag = Duration.between(
                order.sourceUpdatedAt(), order.ingestedAt());
            timeStatus = !lag.isNegative()
                && lag.compareTo(params.maxLag()) <= 0
                ? Status.PASS : Status.FAIL;
        }

        return List.of(
            new Outcome("DQ-CURRENCY-001",
                currencyStatus, currencyReason),
            new Outcome("DQ-AMOUNT-001", amountStatus,
                params == null ? "MISSING_PARAMETERS" : "EVALUATED"),
            new Outcome("DQ-TIME-001", timeStatus,
                params == null ? "MISSING_PARAMETERS" : "EVALUATED")
        );
    }
}
```

**Preconditions before use:** `paramsBySource` must come from the run's configuration table; `currencyRef` must contain **exactly one verified and approved `reference_version`**. Use `Map.copyOf(...)` and `List.copyOf(...)` to prevent mutation during processing. The snippet uses `BigDecimal` for money and `Duration` for lag; never use `double` for monetary bounds.

Notice the example deliberately avoids live network lookups per order. Direct remote calls tie outcomes to live service availability and mutable current state; always load a versioned snapshot first, verify checksum/completeness, and evaluate the dataset against that snapshot.

## 9. Changing parameters and catalogs without corrupting history

Changes can stem from new business policies, updated source SLAs, or reference catalog updates. Change management requires:

1. **Proposal:** data owner documents issue, target scope, old/new values, effective date, benefits, and expected impact.
2. **Type and conflict check:** parameters have proper units; no overlapping effective windows; catalog is valid, complete, and duplicate-free.
3. **Sample comparison:** run the new rule in observation mode (*shadow evaluation*) on samples or historical batches, comparing `PASS`/`FAIL`/`NOT_EVALUATED` before and after.
4. **Approval:** business and technical owners verify versions; high-impact changes require explicit sign-off.
5. **Immutable release:** attach `config_version` and `reference_version`, checksum, and effective timestamps; never edit released versions in place.
6. **Per-run binding:** persist exact snapshots and rule versions; attach `run_id` and `batch_id` to check evidence.
7. **Monitoring:** watch post-change failure counts, impact by source/product/region, and pipeline health.
8. **Rollback or revision:** if a config bug appears, release a corrective version and re-run under control while keeping audit trails of the old version.

**Reprocessing (replay) has two distinct modes:**

- **Reproduce:** reuse the exact raw data, rule version, config version, and reference version to recreate historical check results.
- **Re-evaluate:** intentionally apply a newer rule/config/reference version to historical data and record it as **a separate evaluation run**, stating why outcomes shifted.

Updating rules and overwriting old metrics without versions misleads trend dashboards into thinking “quality improved” or “suddenly degraded.” Preserving **numerators/denominators** and **applied versions** keeps comparisons accurate.

## 10. Quality gates, quarantine, and incident handling

A sound governance system distinguishes **violating source data** from **unready control mechanisms**:

| Situation | Rule status | Illustrative operational decision |
|---|---|---|
| Order uses currency missing from approved, complete, active catalog. | `FAIL` | Quarantine row, log `UNKNOWN_CURRENCY`, notify source owner. |
| Order has negative amount under positive-sales-only contract. | `FAIL` | Quarantine or exclude row from revenue aggregation. |
| Source lacks an SLA configuration. | `NOT_EVALUATED` | Alert `MISSING_PARAMETERS`; do not certify quality. |
| Currency catalog still loading or contains overlapping validity windows. | `NOT_EVALUATED` | Block reference publish, alert catalog owner, inspect pipeline. |
| VND-only rule encounters a USD order. | `NOT_APPLICABLE` | Run USD amount rule or handle per policy; do not auto-pass. |
| Data checks succeed yet published table lands late. | Row rules may `PASS`, publish freshness `FAIL`. | Alert on dataset-level publish SLA. |

Quarantine records should contain `run_id`, `batch_id`, `ingest_row_id`, `rule_id`, `rule_version`, `config_version`, `reference_version`, `reason_code`, evaluation timestamp, owner, and a pointer to the raw payload. For personal data, log only necessary attributes under access controls; avoid dumping full payloads into public notifications.

**Idempotency:** replaying the same batch must never double-count orders or revenue. Enforce business/event keys, explicit `run_id`, proper upsert/merge logic, and separate *final check outcome* from *retry attempts*. When rules failed due to broken reference data, reloading the catalog and re-evaluating must emit traceable results.

## 11. Practice exercise: same rule logic, different parameters and catalogs

Suppose a pipeline has approved configuration:

| Source | max_lag_seconds | max_amount_vnd |
|---|---:|---:|
| `WEB` | 600 | 100,000,000 |
| `PARTNER` | 1800 | 500,000,000 |

Reference snapshot `ref-v3`: `VND` and `USD` are valid across the entire exercise day; `XYZ` does not exist. The ceiling rule applies only to `VND` orders. All rows below have valid `event_at` unless noted. Assume all are regular sales orders with no refunds.

| Row | Source | Currency | Amount | Ingestion lag | Notable outcome |
|---|---|---|---:|---:|---|
| `r1` | `WEB` | `VND` | 50,000,000 | 8 min | All three rules `PASS`. |
| `r2` | `WEB` | `VND` | 120,000,000 | 12 min | Amount and timeliness `FAIL`. |
| `r3` | `PARTNER` | `XYZ` | 100,000,000 | 20 min | Currency `FAIL`; amount `NOT_APPLICABLE`; timeliness `PASS`. |
| `r4` | `PARTNER` | `USD` | 200 | 28 min | Currency `PASS`; amount `NOT_APPLICABLE`; timeliness `PASS`. |
| `r5` | `MOBILE` | `VND` | 10,000,000 | 3 min | Currency `PASS`; amount/time `NOT_EVALUATED` due to missing source config. |
| `r6` | `WEB` | `VND` | 10,000,000 | 1 min | Currency `NOT_EVALUATED` if `event_at` is missing; amount/time can `PASS`. |

**Exercises:**

1. List `PASS`, `FAIL`, `NOT_APPLICABLE`, `NOT_EVALUATED` for the three rules on each row with clear rationale. For `r3`, explain why currency `FAIL`s while the VND amount rule must not automatically `PASS`.
2. Compute **observed record error rate** across the six rows (based on `FAIL`) and **check failure rate** over checks reaching `PASS`/`FAIL`. Include denominators and coverage, noting `NOT_APPLICABLE` checks are not expected to evaluate.
3. Write a `LEFT JOIN` against parameters on `run_id`, `source_system`; find all sources with data lacking config, and state how to guarantee uniqueness of the parameter table.
4. Define two validity intervals for `VND`: `[2026-01-01, 2026-07-01)` and `[2026-07-01, NULL)`. Verify an order with `event_at = 2026-07-01 00:00:00 UTC` matches **one** interval. Try creating an overlapping interval and show the reference quality gate error.
5. Suppose the batch is replayed on a later date after raising `WEB`'s `max_lag_seconds` from 600 to 900. Compare **reproduce** vs. **re-evaluate** goals, and propose how to persist results without overwriting history.
6. Design separate alerts for `MISSING_PARAMETERS`, `REF_UNAVAILABLE`, `UNKNOWN_CURRENCY` rate, and empty batches. Identify the owner responsible for each.

### Suggested verification answers

Assuming `r6` lacks `event_at` as noted (only currency unevaluated) and `r5` lacks config (two parameter-dependent rules unrun): **rows with at least one `FAIL`** are `r2` and `r3`, i.e., **2/6 = 33.33%**. **Total `FAIL` checks** = 3: two on `r2`, one on `r3`.

There are `6 × 3 = 18` row–rule pairs; `NOT_APPLICABLE` accounts for two amount checks on `r3` and `r4`; `NOT_EVALUATED` accounts for three checks: two on `r5`, one on `r6`. Thus checks with `PASS`/`FAIL` total **18 − 2 − 3 = 13**, yielding **check failure rate = 3/13 ≈ 23.08%**. Expected applicable checks = `18 − 2 = 16`, so **check coverage = 13/16 = 81.25%**. These figures hold only if applicability is locked before evaluation and the reference snapshot is truly ready.

For `r5`, instead of defaulting to WEB config, confirm thresholds for MOBILE and release a new config snapshot. For `r6`, handle missing `event_at` per contract; never substitute current system time as transaction time. On replay, store the new run, rule/config/reference versions, and before/after values.

## 12. Production implementation checklist

1. **Rule definition:** validation logic independent of parameters; explicit dimension, grain, population, and applicability.
2. **Typed parameters:** values, units, scopes, precedence, effective intervals, validation, and versions.
3. **Governed catalogs:** owner, authoritative source, canonical codes, release/checksum, effective windows, and historical changes.
4. **Keys and uniqueness:** exactly one resolved config per run/scope, exactly one active reference entry at lookup time.
5. **Status handling:** distinguish data `FAIL` from `NOT_EVALUATED` (missing config/catalog) and `NOT_APPLICABLE` (contract).
6. **Complete, accurate measurement:** keep numerators/denominators, check coverage, reference readiness, reference freshness, and batch presence.
7. **Safe execution:** use bind parameters/strong types, never build SQL strings from arbitrary parameters; restrict config edit permissions.
8. **Reproducibility:** attach `run_id`, `rule_set_version`, `config_version`, `reference_version`, hashes, and evaluation timestamps.
9. **Testing and operations:** boundary cases, expired codes, overlaps, missing configs, failed reference feeds, quality gates, quarantine, and idempotent replay.

Managing **parameterized rules and reference data** well lets one core logic scale across multiple sources, products, and regions while keeping quality outcomes explainable and reproducible. Knowing **which parameter was selected, which catalog version applied, at what point in time, and why a record passed or failed** enables teams to govern pipelines consistently in SQL/Java instead of manually tweaking thresholds and losing history.
