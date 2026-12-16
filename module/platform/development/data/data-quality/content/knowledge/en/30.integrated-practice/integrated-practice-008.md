# Validating Late-Arriving Data and Replay Idempotency

## Learning Objectives

In the **Integrated Practice** chapter of the **DATA_QUALITY** module, a transactional pipeline must do more than merely ingest valid rows. It must also ensure late-arriving events allocate to the **correct business window**, redeliveries or replays **never duplicate side effects**, and silently modified payloads sharing an existing ID **are never treated as harmless duplicates**. Even an already-published daily report may require a **correction revision** when historical events arrive later.

This practice covers **manifest and profiling → event vs arrival time attribution → late-arrival detection → logical-identity deduplication → idempotent materialization → reconciliation, versioned snapshot publication → monitoring and remediation**. Controls map directly onto all six `DATA_QUALITY` dimensions: **completeness, validity, accuracy, consistency, uniqueness, and timeliness**.

After completing this lesson, learners will be able to:

1. Distinguish **event time, received/ingestion time, processing time, window closure, watermark, allowed lateness, replay time, and publication time**.
2. Define **logical event grain**, idempotency keys, immutable payloads, source versions, and correction identities.
3. Classify **new events arriving post-closure**, **exact redeliveries**, and **matching `event_id` with conflicting payloads**.
4. Verify an **independent expected-ID manifest**, avoiding using `COUNT(actual)` as the denominator.
5. Reconcile the fixture of **8 logical events, 12 delivery attempts, 4 exact duplicates, and 3 late events** totaling **62,000 cents**, invariant under replay.
6. Separate **windows past closure**, **`FINAL` source snapshots**, and **windows with sufficient evidence for publication**.
7. Compute totals by UTC event day, issuing correction revisions rather than shifting transactions onto arrival dates.
8. Use **PostgreSQL** to create manifests, classify attempts, check payload identities, compute daily aggregates, enforce source gates, and execute idempotent transactions.
9. Use **Java 17** (`record`/`Instant`/`LocalDate`/`long` cents) to simulate processing, replays, conflicts, late events, and golden assertions.
10. Design **transactional inboxes, outboxes, ACK/checkpoints, quarantines, and replays** preventing duplicate external side effects.
11. Analyze faults caused by **bad `event_time`, timezones, short TTLs, concurrent consumers, dropped events, non-`FINAL` sources, altered payloads, and corrections**.
12. Build dashboard metrics, runbooks, exercises with answer keys, and a release checklist.

> **Principle:** **At-least-once delivery does not mandate at-least-once business effects.** Idempotency holds when reprocessing the same **logical event** leaves **business state and side effects unchanged**. Conflicting payloads must never be treated silently as duplicates, whereas legitimate corrections carry distinct identities/versions.

## 1. Business Contract and Data Grain

### 1.1. Four Independent Questions

| Question | Grain | Verification Method |
|---|---|---|
| Did the source emit everything? | Expected logical event IDs | Manifest anti-join / set equality |
| Did events arrive on time? | Logical event and event-time window | `event_at`, `received_at`, closure deadline |
| Were any side effects duplicated? | Durable event key and business effect | Transactional ledger, replay invariants |
| Are published numbers still accurate? | Event day and report revision | Reconciliation, versioned corrections, ACKs |

A **late arrival** can be a valid new event. A **duplicate delivery** may arrive on time or late without representing a new transaction. A **conflict** occurs when identical logical event keys carry differing payloads. A **correction** represents an authorized adjustment under a new version/ID, distinct from a conflict.

### 1.2. Time Reference Points

For example, a transaction occurring at 23:20 UTC on Nov 20 and ingested at 05:00 UTC on Nov 21:

~~~text
event_at                2026-11-20T23:20:00Z
received_at             2026-11-21T05:00:00Z
processing_at           2026-11-21T05:00:10Z
event_day_utc           2026-11-20
window_close_at         2026-11-21T02:00:00Z
ingestion_delay         5 hours 40 minutes
arrival_after_closure   true
~~~

The transaction still belongs to **Nov 20**. This lesson defines a **fixed closure deadline: 02:00 UTC the day after the event day**. Streaming-engine watermarks are related yet **not identical**: watermarks track estimated event-time progress across partitions, incorporating idleness, out-of-order tolerances, triggers, and allowed lateness.

### 1.3. Sample Data Contract

~~~text
data_product                payment_settlement_quality
tenant_id                   TENANT_DEMO
source_id                   PAYMENTS_V1
source_snapshot_id          PAY-S1
source_final                true for expected manifest snapshot
logical_event_key           (tenant_id,source_id,event_id)
event_type                  PAYMENT_SETTLED
payload_version             1
event_at                    UTC business time
received_at                 delivery attempt arrival UTC
amount_cents                integer >= 0
currency                    USD (synthetic only)
event_day_utc               UTC date derived from event_at
window_close_at             event_day + 1 day + 02:00 UTC
ingestion_sla               received_at - event_at <= 2 hours
effect_grain                at most one effect per logical event
replay_policy               same key+payload => no new effect
conflict_policy             same key+different payload => HOLD/QUARANTINE
correction_policy           distinct correction ID/target/revision
as_of                       2026-11-21T12:00:00Z
window_rule_version         LATE-WINDOW-V1
~~~

All values are synthetic, not real SLAs or financial records. Represent money as **integer cents** to prevent floating-point drift. With multiple currencies, never sum disparate currencies into one metric without an explicit conversion contract.

### 1.4. Event ID vs Delivery Attempt ID

- **`event_id`:** identifies an immutable event within a tenant/source scope, e.g., `EV002`.
- **`attempt_id`:** identifies one delivery attempt, e.g., `DL02` and `DL06` both carrying `EV002`.
- **Broker offset/tag:** transport coordinate; cannot substitute for event identity across backfills/republishes.
- **Payment/order ID:** one transaction can span settlement, refund, and correction as distinct events.
- **Payload signature:** surfaces inconsistencies, never replacing a stable `event_id` or serving as sole proof.
- **Report revision:** published aggregate version; never treated as input event identity.

The sample idempotency key is **`(tenant_id, source_id, event_id)`**. Whenever matching keys carry differing `amount`, `event_at`, `currency`, or `payload_version`, emit **`CONFLICT_SAME_EVENT_ID`** rather than updating old facts by latest arrival.

### 1.5. Maturity Is Distinct From Completeness

A **closed window** merely passed its closure timestamp — **it proves no guarantee against later arrivals**. A **`FINAL` source snapshot** freezes one extract and its manifest — **it does not guarantee zero correction events in subsequent snapshots**. **`CHECKER NOT_RUN`/`ERROR`** never equals zero defects. **Published reports** may receive subsequent correction revisions while retaining prior versions. Critical event alerts can still require escalation even while daily aggregates remain on `HOLD`.

## 2. Historical Fixture and Golden Arithmetic

### 2.1. Independent Expected Manifest of Eight Events

| Event | Event at UTC | First received UTC | USD | Event day |
|---|---|---|---:|---|
| EV001 | 19/11 09:00 | 19/11 09:10 | 100 | 19/11 |
| EV002 | 19/11 15:00 | 19/11 15:05 | 75 | 19/11 |
| EV003 | 20/11 08:00 | 20/11 08:03 | 125 | 20/11 |
| **EV004** | 19/11 23:30 | 20/11 06:00 | 50 | 19/11 |
| EV005 | 20/11 10:00 | 20/11 10:01 | 80 | 20/11 |
| **EV006** | 20/11 23:20 | 21/11 05:00 | 60 | 20/11 |
| **EV007** | 19/11 18:00 | 21/11 05:30 | 40 | 19/11 |
| EV008 | 21/11 07:00 | 21/11 07:10 | 90 | 21/11 |

Expected IDs **`EV001–EV008`**, total **620 USD = 62,000 cents**, logical count **8**. Under the late-after-close policy, **`EV004`, `EV006`, and `EV007`** arrive past their business day's 02:00 UTC closure deadline.

### 2.2. Twelve Delivery Attempts

| Attempt | Event | Received UTC | Interpretation |
|---|---|---|---|
| DL01 | EV001 | 19/11 09:10 | `FIRST` |
| DL02 | EV002 | 19/11 15:05 | `FIRST` |
| DL03 | EV003 | 20/11 08:03 | `FIRST` |
| DL04 | EV004 | 20/11 06:00 | `FIRST`, late-after-close |
| DL05 | EV005 | 20/11 10:01 | `FIRST` |
| **DL06** | EV002 | 20/11 22:00 | Exact redelivery |
| DL07 | EV006 | 21/11 05:00 | `FIRST`, late-after-close |
| DL08 | EV007 | 21/11 05:30 | `FIRST`, late-after-close |
| DL09 | EV008 | 21/11 07:10 | `FIRST`, Nov 21 window open |
| **DL10** | EV004 | 21/11 08:00 | Exact redelivery |
| **DL11** | EV006 | 21/11 09:00 | Exact redelivery |
| **DL12** | EV001 | 21/11 11:00 | Exact redelivery after 49h 50m |

Duplicates preserve **`event_at`, `amount`, `currency`, and `payload_version`**, varying only `attempt_id` and `received_at`. All 12 attempts arrive before **`as_of` Nov 21 12:00 UTC**. A short 24-hour dedup TTL would evict `EV001` before `DL12` arrives.

### 2.3. Oracle Counts and Totals

~~~text
delivery_attempts       12
logical_events           8
ACCEPT_FIRST             8
EXACT_REDELIVERY         4
identity_conflicts       0
accepted_amount          620 USD / 62000 cents
duplicate_attempt_amount 75 + 50 + 60 + 100 = 285 USD
naive_delivery_sum       905 USD
naive_inflation          285 USD
duplicate_attempt_rate   4/12 = 33.33%
late_unique_event_rate   3/8 = 37.50%
~~~

The denominator for **duplicate rate is delivery attempts**, whereas for **late unique rate it is logical events**. Never alter denominators while keeping identical metric names.

### 2.4. Aggregates by Event Day

| Event day UTC | Accepted events | Count | Amount | Late after close |
|---|---|---:|---:|---|
| 19/11 | EV001, EV002, EV004, EV007 | 4 | **265 USD** | EV004, EV007 |
| 20/11 | EV003, EV005, EV006 | 3 | **265 USD** | EV006 |
| 21/11 | EV008 | 1 | **90 USD** | None yet; window open |
| **Total** | **8** | **8** | **620 USD** | **3** |

Nov 19 and Nov 20 have passed closure as of `as_of`; Nov 21 has not yet closed. Never mark Nov 21 `FINAL`.

### 2.5. Snapshot Comparison Before/After Late Arrivals

By **Nov 20 23:59 UTC**, only `EV001–EV005` had arrived initially; pre-cutoff redeliveries deduplicated cleanly:

| Event day | Before (as-of Nov 20 23:59) | Reconciled S1 (as-of Nov 21 12:00) | Delta |
|---|---:|---:|---:|
| 19/11 | **225 USD** (EV001, EV002, EV004) | **265 USD** (adds EV007) | **+40** |
| 20/11 | **205 USD** (EV003, EV005) | **265 USD** (adds EV006) | **+60** |
| 21/11 | None yet | **90 USD** (EV008; provisional) | +90 |

Initial total **430 USD**, reconciled total **620 USD** — increasing by exactly **190 USD** across **3 newly arrived logical events** (`EV006`, `EV007`, `EV008`). The four duplicate redeliveries **added zero dollars** (`285 USD` skipped). `EV006` and `EV007` mandate **correction revisions** to closed periods; `EV008` sits inside an open window.

## 3. Integrated Control Rules

### 3.1. Classification Workflow Prior to Business Effects

~~~mermaid
flowchart TD
  A["Delivery attempt"] --> B{"Valid source, schema, event identity?"}
  B -->|No| X["INVALID / QUARANTINE"]
  B -->|Yes| C{"Key already in durable inbox?"}
  C -->|No| D["Atomic claim and exactly one business effect"]
  C -->|Yes| E{"Immutable payload identical?"}
  E -->|Yes| F["EXACT_REDELIVERY: audit only"]
  E -->|No| G["CONFLICT_SAME_EVENT_ID: HOLD"]
  D --> H{"Event-day window closed?"}
  H -->|Yes| I["Versioned correction/reconciliation"]
  H -->|No| J["Normal aggregate"]
  I --> K["Manifest, DQ and publication gates"]
  J --> K
~~~

### 3.2. Invariants to Protect

- **I1 Identity:** each logical event key admits **one immutable accepted payload**.
- **I2 Effect:** each logical `PAYMENT_SETTLED` event produces **at most one** mutation on business facts.
- **I3 Completeness:** accepted IDs match the source snapshot's expected manifest; missing/extra IDs surface explicitly.
- **I4 Allocation:** late-arriving events allocate to their **event day**, never shifting onto arrival day.
- **I5 Replay:** re-running a snapshot changes neither accepted IDs/counts/sums nor external side effects.
- **I6 Correction:** valid business adjustments carry a **new correction event ID/version**, never altering payloads under old event IDs.
- **I7 History:** preserve source events, policies, checkpoints, report revisions, and provenance.
- **I8 Maturity:** unfinalized windows, `ERROR`/`NOT_RUN` checkers, or `UNKNOWN` data never coerce to `PASS`.
- **I9 Recovery:** ACK brokers strictly post-commit; design crash, concurrency, outbox, and replay safety.
- **I10 Segregation:** never blend tenants, sources, currencies, or incompatible rule versions.

### 3.3. Distinguishing the Gates

| Gate | Evidence | Guarantees |
|---|---|---|
| **Identity gate** | Inbox, payload equality, conflict audit | Zero duplicate business effects or silent overwrites |
| **Population gate** | Expected IDs, accepted set, source `FINAL`, execution health | Snapshot complete enough to reconcile |
| **Publication gate** | Event-day maturity, corrections, approvals, downstream ACKs | Report revision holds trustworthy scope and status |

Upon seeing **`CONFLICT_SAME_EVENT_ID`**, the gate must **`HOLD`** even when accepted totals still equal 620 USD. `INSERT ... ON CONFLICT DO NOTHING` **alone** cannot detect payload mutation.

### 3.4. Watermarks Differ From Fixed Window Closures

Stream-engine watermarks reflect **event-time progression** across partitions subject to idleness, out-of-order skew, allowed lateness, and triggers. This fixture uses a **fixed daily UTC closure** for deterministic arithmetic rather than simulating streaming engine watermarks.

Production must establish: who certifies `event_at`, whether clock skew exists, whether consumers handle upserts/retractions, whether post-closure arrivals emit corrections, side outputs, or quarantines, which snapshots freeze, and how excluded late events are audited. **Dropping all late events** merely to silence alerts represents **valid data loss**, never improved quality.

## 4. PostgreSQL: Fixture Setup, Expected Manifest, and Intake Checks

SQL in Sections 4–9 runs on **PostgreSQL** within **a single session** using `TEMP` tables/views. They are **synthetic** and emit no payments, emails, or external alerts. Execute block by block to inspect outputs; `+00` indicates UTC.

### 4.1. Snapshot and Checker Execution Status

~~~sql
CREATE TEMP TABLE dq_late_snapshot (
    snapshot_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    source_final boolean NOT NULL,
    checks_completed boolean NOT NULL,
    expected_source_version integer NOT NULL,
    evaluated_as_of timestamptz NOT NULL
);

INSERT INTO dq_late_snapshot VALUES (
    'PAY-S1','TENANT_DEMO','PAYMENTS_V1',
    true,true,1,'2026-11-21 12:00:00+00'
);
~~~

**`source_final=true`** applies to extract `PAY-S1` and its manifest; it does not declare `event_day` Nov 21 closed or rule out future correction events in `PAY-S2`.

### 4.2. Independent Expected-ID Manifest

~~~sql
CREATE TEMP TABLE dq_late_expected (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    expected_event_at timestamptz NOT NULL,
    expected_amount_cents bigint NOT NULL,
    expected_currency text NOT NULL,
    expected_payload_version integer NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

INSERT INTO dq_late_expected VALUES
('TENANT_DEMO','PAYMENTS_V1','EV001',
 '2026-11-19 09:00:00+00',10000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV002',
 '2026-11-19 15:00:00+00',7500,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV003',
 '2026-11-20 08:00:00+00',12500,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV004',
 '2026-11-19 23:30:00+00',5000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV005',
 '2026-11-20 10:00:00+00',8000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV006',
 '2026-11-20 23:20:00+00',6000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV007',
 '2026-11-19 18:00:00+00',4000,'USD',1),
('TENANT_DEMO','PAYMENTS_V1','EV008',
 '2026-11-21 07:00:00+00',9000,'USD',1);
~~~

Expected rows are **authored independently before profiling** from the fixture's source contract, never via `SELECT DISTINCT` over delivery attempts. Production manifests require provenance/proofs/versions, expected partitions/counts, and finalization state — never assuming “the source only emitted whatever arrived”.

### 4.3. Twelve Delivery Attempts and Immutable Payloads

~~~sql
CREATE TEMP TABLE dq_late_attempts (
    attempt_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    received_at timestamptz NOT NULL,
    amount_cents bigint NOT NULL CHECK (amount_cents>=0),
    currency text NOT NULL,
    payload_version integer NOT NULL CHECK (payload_version>0)
);

INSERT INTO dq_late_attempts (
    attempt_id,tenant_id,source_id,event_id,
    event_at,received_at,amount_cents,currency,payload_version
)
SELECT
    v.attempt_id,
    'TENANT_DEMO',
    'PAYMENTS_V1',
    v.event_id,
    v.event_at::timestamptz,
    v.received_at::timestamptz,
    v.amount_cents::bigint,
    'USD',
    1
FROM (
    VALUES
    ('DL01','EV001','2026-11-19 09:00:00+00',
                       '2026-11-19 09:10:00+00',10000),
    ('DL02','EV002','2026-11-19 15:00:00+00',
                       '2026-11-19 15:05:00+00',7500),
    ('DL03','EV003','2026-11-20 08:00:00+00',
                       '2026-11-20 08:03:00+00',12500),
    ('DL04','EV004','2026-11-19 23:30:00+00',
                       '2026-11-20 06:00:00+00',5000),
    ('DL05','EV005','2026-11-20 10:00:00+00',
                       '2026-11-20 10:01:00+00',8000),
    ('DL06','EV002','2026-11-19 15:00:00+00',
                       '2026-11-20 22:00:00+00',7500),
    ('DL07','EV006','2026-11-20 23:20:00+00',
                       '2026-11-21 05:00:00+00',6000),
    ('DL08','EV007','2026-11-19 18:00:00+00',
                       '2026-11-21 05:30:00+00',4000),
    ('DL09','EV008','2026-11-21 07:00:00+00',
                       '2026-11-21 07:10:00+00',9000),
    ('DL10','EV004','2026-11-19 23:30:00+00',
                       '2026-11-21 08:00:00+00',5000),
    ('DL11','EV006','2026-11-20 23:20:00+00',
                       '2026-11-21 09:00:00+00',6000),
    ('DL12','EV001','2026-11-19 09:00:00+00',
                       '2026-11-21 11:00:00+00',10000)
) AS v(attempt_id,event_id,event_at,received_at,amount_cents);
~~~

Each row records **one delivery attempt**. Never put `UNIQUE(event_id)` on raw attempts, as doing so destroys redelivery visibility. Uniqueness of logical events belongs in the **inbox/business ledger**, while raw attempts preserve reliability and audit trails.

### 4.4. Pre-Deduplication Profiling

~~~sql
SELECT
    count(*) AS delivery_attempts,
    count(DISTINCT attempt_id) AS unique_attempt_ids,
    count(DISTINCT (tenant_id,source_id,event_id))
        AS distinct_logical_events,
    sum(amount_cents) AS naive_sum_cents,
    count(*) FILTER (
        WHERE received_at<event_at
    ) AS negative_ingestion_lag,
    count(*) FILTER (
        WHERE currency<>'USD' OR payload_version<>1
    ) AS incompatible_schema_rows
FROM dq_late_attempts;
~~~

Expected: **`delivery_attempts=12`, `unique_attempt_ids=12`, `distinct_logical_events=8`, `naive_sum_cents=90500`, `negative_ingestion_lag=0`, `incompatible_schema_rows=0`**. Negative lag stems from clock skew or broken timestamps; enforce validity/consistency checks rather than treating negative lag as ultra-fast on-time delivery.

### 4.5. Independent Expected Counts and Sums

~~~sql
SELECT
    count(*) AS expected_ids,
    sum(expected_amount_cents) AS expected_cents,
    count(DISTINCT expected_currency) AS currencies
FROM dq_late_expected;
~~~

Expected: **8 IDs, 62,000 cents, 1 currency**. Never use expected totals to overwrite actuals; use them strictly to **reconcile and block gates on divergence**.

### 4.6. Fixture Boundaries vs Real-World Contracts

This fixture uses one tenant/source, one currency, and one event type. Production requires **schema registries/versions, cryptographic verification, consent governance for PII, source-snapshot completeness, ordering policies, idempotency retention**, partition boundaries, and correction exchange contracts. Above all, **matching manifest counts never replace exact event-ID set equality**: dropping `EV003` and adding `EV999` keeps `COUNT=8` while corrupting identity.

## 5. PostgreSQL: Classifying First Arrivals, Exact Duplicates, and Conflicts

### 5.1. Identifying the First Arrival per Logical Event Key

Never pick “latest arrival” via `MAX(received_at)` because later redeliveries do not carry newer business updates. Order deterministically by **`received_at, attempt_id`** per source/tenant key.

~~~sql
CREATE TEMP VIEW dq_late_attempt_audit AS
WITH first_attempts AS (
    SELECT DISTINCT ON (tenant_id,source_id,event_id)
        tenant_id,source_id,event_id,
        attempt_id AS first_attempt_id,
        event_at AS first_event_at,
        received_at AS first_received_at,
        amount_cents AS first_amount_cents,
        currency AS first_currency,
        payload_version AS first_payload_version
    FROM dq_late_attempts
    ORDER BY
        tenant_id,source_id,event_id,
        received_at,attempt_id
)
SELECT
    a.*,
    f.first_attempt_id,
    f.first_received_at,
    CASE
        WHEN a.attempt_id=f.first_attempt_id
            THEN 'ACCEPT_FIRST'
        WHEN ROW(
            a.event_at,
            a.amount_cents,
            a.currency,
            a.payload_version
        ) IS NOT DISTINCT FROM ROW(
            f.first_event_at,
            f.first_amount_cents,
            f.first_currency,
            f.first_payload_version
        )
            THEN 'EXACT_REDELIVERY'
        ELSE 'CONFLICT_SAME_EVENT_ID'
    END AS verdict
FROM dq_late_attempts AS a
JOIN first_attempts AS f
  ON f.tenant_id=a.tenant_id
 AND f.source_id=a.source_id
 AND f.event_id=a.event_id;
~~~

**Payload equality** intentionally compares four columns here; production must compare the **entire versioned canonicalized business payload**, never amount alone. Exclude `received_at` and `attempt_id` from equality because valid redeliveries naturally differ on transport metadata. Handle schema evolution via compatibility checks and canonical payload fingerprints plus raw evidence.

### 5.2. Summarizing Verdicts and Monetary Totals

~~~sql
SELECT
    verdict,
    count(*) AS attempts,
    sum(amount_cents) AS attempted_cents
FROM dq_late_attempt_audit
GROUP BY verdict
ORDER BY verdict;
~~~

Expected:

~~~text
ACCEPT_FIRST          8   62000
EXACT_REDELIVERY      4   28500
CONFLICT_SAME_EVENT_ID 0   NULL (zero verdict rows)
~~~

With zero conflicts, `GROUP BY` omits the `CONFLICT` row. Production dashboards should `LEFT JOIN` a fixed verdict catalog so missing checker runs never masquerade as zero conflicts.

### 5.3. Tracing Individual Redeliveries

~~~sql
SELECT
    attempt_id,event_id,first_attempt_id,
    received_at,first_received_at,
    received_at-first_received_at
        AS time_since_first_delivery
FROM dq_late_attempt_audit
WHERE verdict='EXACT_REDELIVERY'
ORDER BY received_at,attempt_id;
~~~

Expected: `DL06→EV002`, `DL10→EV004`, `DL11→EV006`, `DL12→EV001`. The gap from `DL01` to `DL12` spans **49 hours 50 minutes**. A 24-hour dedup TTL **fails** here; size retention to the full replay/backfill horizon or maintain durable event-history ledgers.

### 5.4. Accepted Logical Event Set

~~~sql
CREATE TEMP VIEW dq_late_accepted AS
SELECT
    a.tenant_id,
    a.source_id,
    a.event_id,
    a.attempt_id AS accepted_attempt_id,
    a.event_at,
    a.received_at AS accepted_at,
    a.amount_cents,
    a.currency,
    a.payload_version,
    (a.event_at AT TIME ZONE 'UTC')::date
        AS event_day_utc,
    (
        (date_trunc(
            'day',a.event_at AT TIME ZONE 'UTC'
        ) AT TIME ZONE 'UTC')
        + interval '1 day 2 hours'
    ) AS window_close_at
FROM dq_late_attempt_audit AS a
WHERE a.verdict='ACCEPT_FIRST';
~~~

~~~sql
SELECT
    event_id,event_day_utc,
    accepted_at,window_close_at,
    accepted_at>window_close_at
        AS late_after_window_close,
    accepted_at-event_at AS ingestion_lag,
    amount_cents
FROM dq_late_accepted
ORDER BY event_id;
~~~

Expected: **`EV004`, `EV006`, and `EV007`** return **`late_after_window_close=true`**, while all others return false. These three also breach the 2-hour ingestion SLA, though those represent **two distinct rules**: arrival-after-window-close vs ingestion-lag-above-SLA. Never substitute one rule's outcome for the other across arbitrary data.

### 5.5. Event-Time Daily Aggregation

~~~sql
CREATE TEMP VIEW dq_late_daily_facts AS
SELECT
    event_day_utc,
    window_close_at,
    count(*) AS logical_events,
    sum(amount_cents) AS accepted_cents,
    count(*) FILTER (
        WHERE accepted_at>window_close_at
    ) AS late_after_close_count,
    count(*) FILTER (
        WHERE accepted_at-event_at
              > interval '2 hours'
    ) AS late_sla_count
FROM dq_late_accepted
GROUP BY event_day_utc,window_close_at;
~~~

~~~sql
SELECT
    f.event_day_utc,
    f.logical_events,
    f.accepted_cents,
    f.late_after_close_count,
    f.late_sla_count,
    CASE
        WHEN f.window_close_at>s.evaluated_as_of
            THEN 'PROVISIONAL_WINDOW_OPEN'
        ELSE 'CLOSED_RECONCILIATION_CANDIDATE'
    END AS window_state
FROM dq_late_daily_facts AS f
CROSS JOIN dq_late_snapshot AS s
WHERE s.snapshot_id='PAY-S1'
ORDER BY f.event_day_utc;
~~~

Expected:

~~~text
2026-11-19  4  26500  2  2  CLOSED_RECONCILIATION_CANDIDATE
2026-11-20  3  26500  1  1  CLOSED_RECONCILIATION_CANDIDATE
2026-11-21  1   9000  0  0  PROVISIONAL_WINDOW_OPEN
~~~

**`CLOSED_RECONCILIATION_CANDIDATE`** indicates the window passed closure for candidate revision review — **never automatic clearance of publication gates**. Late arrivals targeting a closed window must still be preserved and reconciled.

### 5.6. Rates Must Use Exact Denominators

~~~sql
SELECT
    count(*) AS accepted_logical_events,
    count(*) FILTER (
        WHERE accepted_at>window_close_at
    ) AS late_logical_events,
    round(
        count(*) FILTER (
            WHERE accepted_at>window_close_at
        )::numeric/nullif(count(*),0),
        4
    ) AS late_event_rate
FROM dq_late_accepted;
~~~

Expected: **8 accepted, 3 late, rate `0.3750`**. This reflects **manifest logical events within extract `PAY-S1`**, not a finalized rate for `event_day` Nov 21.

~~~sql
SELECT
    count(*) AS attempts,
    count(*) FILTER (
        WHERE verdict='EXACT_REDELIVERY'
    ) AS duplicate_attempts,
    round(
        count(*) FILTER (
            WHERE verdict='EXACT_REDELIVERY'
        )::numeric/nullif(count(*),0),
        4
    ) AS duplicate_attempt_rate
FROM dq_late_attempt_audit;
~~~

Expected: **12 attempts, 4 duplicates, rate `0.3333`**. Never compute `4/8` and call it duplicate-attempt rate.

## 6. PostgreSQL: Reconciling Before and After Late Arrivals

### 6.1. Preliminary Snapshot Prior to Nov 21

~~~sql
CREATE TEMP VIEW dq_late_checkpoint_old AS
SELECT
    event_day_utc,
    count(*) AS accepted_events,
    sum(amount_cents) AS amount_cents
FROM dq_late_accepted
WHERE accepted_at
      <= timestamptz '2026-11-20 23:59:00+00'
GROUP BY event_day_utc;
~~~

~~~sql
SELECT *
FROM dq_late_checkpoint_old
ORDER BY event_day_utc;
~~~

Expected: Nov 19 **3 events, 22,500 cents**; Nov 20 **2 events, 20,500 cents**; total **5 events / 43,000 cents**. `DL06` duplicates `EV002` and adds **zero** to the checkpoint total.

### 6.2. Diffing the Checkpoint Against Full Reconciliation

~~~sql
SELECT
    coalesce(o.event_day_utc,n.event_day_utc)
        AS event_day_utc,
    coalesce(o.accepted_events,0) AS old_events,
    coalesce(o.amount_cents,0) AS old_cents,
    n.logical_events AS reconciled_events,
    n.accepted_cents AS reconciled_cents,
    n.logical_events-coalesce(o.accepted_events,0)
        AS delta_events,
    n.accepted_cents-coalesce(o.amount_cents,0)
        AS delta_cents
FROM dq_late_checkpoint_old AS o
FULL JOIN dq_late_daily_facts AS n
  ON n.event_day_utc=o.event_day_utc
ORDER BY event_day_utc;
~~~

Expected:

~~~text
event_day   old_events old_cents new_events new_cents delta_events delta_cents
2026-11-19      3        22500       4       26500         1          4000
2026-11-20      2        20500       3       26500         1          6000
2026-11-21      0            0       1        9000         1          9000
~~~

Deltas **+4000, +6000, +9000 cents** come from first-time logical events `EV007`, `EV006`, `EV008`. **Never subtract duplicate amounts from these deltas**: duplicates never entered the accepted set.

### 6.3. Publication Revisions Are Immutable

Example persisting outcomes across two report revisions:

~~~text
REPORT-R1:
  as_of=2026-11-20T23:59:00Z
  2026-11-19=22500 cents (provisional/reconciled-to-date)
  2026-11-20=20500 cents (provisional)
  scope=only events received by checkpoint
  status=PROVISIONAL

REPORT-R2:
  as_of=2026-11-21T12:00:00Z
  2026-11-19=26500 cents (corrected closed window)
  2026-11-20=26500 cents (corrected closed window)
  2026-11-21=9000 cents (open; provisional)
  supersedes=REPORT-R1
  status=RECONCILED_WITH_OPEN_WINDOW_DISCLOSED
~~~

**Never label `R1` `FULL_MANIFEST_FINAL`** when only 5 of 8 `PAY-S1` logical events had arrived at that cutoff. In production, incomplete releases must clearly state `PROVISIONAL`/coverage metrics, followed by formal correction revisions tracking lineage and consumer ACKs.

## 7. PostgreSQL: Population Gate, Identity Conflicts, and Publication Eligibility

### 7.1. Reconciling Expected vs Accepted via `FULL OUTER JOIN`

~~~sql
CREATE TEMP VIEW dq_late_manifest_mismatches AS
SELECT
    coalesce(e.tenant_id,a.tenant_id) AS tenant_id,
    coalesce(e.source_id,a.source_id) AS source_id,
    coalesce(e.event_id,a.event_id) AS event_id,
    CASE
        WHEN e.event_id IS NULL
            THEN 'UNEXPECTED_EVENT_ID'
        WHEN a.event_id IS NULL
            THEN 'MISSING_EXPECTED_EVENT_ID'
        ELSE 'PAYLOAD_MISMATCH_WITH_SOURCE_MANIFEST'
    END AS reason_code
FROM dq_late_expected AS e
FULL JOIN dq_late_accepted AS a
  ON a.tenant_id=e.tenant_id
 AND a.source_id=e.source_id
 AND a.event_id=e.event_id
WHERE e.event_id IS NULL
   OR a.event_id IS NULL
   OR ROW(
       e.expected_event_at,
       e.expected_amount_cents,
       e.expected_currency,
       e.expected_payload_version
   ) IS DISTINCT FROM ROW(
       a.event_at,
       a.amount_cents,
       a.currency,
       a.payload_version
   );
~~~

~~~sql
SELECT *
FROM dq_late_manifest_mismatches
ORDER BY event_id;
~~~

Expected: **0 mismatch rows** on the clean fixture. This oracle outperforms row counting: **missing or extra IDs are caught even when row counts and monetary sums accidentally cancel out**. In production, expected payload details must come from an independent attestation; when manifests contain IDs only, separate **ID coverage** from **authoritative payload validation**.

### 7.2. Source Integrity and Identity Gate

~~~sql
CREATE TEMP VIEW dq_late_source_gate AS
SELECT
    s.snapshot_id,
    (SELECT count(*) FROM dq_late_expected)
        AS expected_logical_ids,
    (SELECT count(*) FROM dq_late_accepted)
        AS accepted_logical_ids,
    (SELECT count(*)
     FROM dq_late_attempt_audit
     WHERE verdict='EXACT_REDELIVERY')
        AS exact_duplicate_attempts,
    (SELECT count(*)
     FROM dq_late_attempt_audit
     WHERE verdict='CONFLICT_SAME_EVENT_ID')
        AS identity_conflicts,
    (SELECT count(*) FROM dq_late_manifest_mismatches)
        AS manifest_mismatches,
    CASE
        WHEN NOT s.checks_completed
            THEN 'HOLD_CHECK_NOT_RUN'
        WHEN NOT s.source_final
            THEN 'HOLD_SOURCE_NOT_FINAL'
        WHEN EXISTS (
            SELECT 1 FROM dq_late_attempts
            WHERE received_at>s.evaluated_as_of
        )
            THEN 'BLOCKED_AFTER_EVALUATION_CUTOFF'
        WHEN EXISTS (
            SELECT 1 FROM dq_late_attempts
            WHERE received_at<event_at
               OR amount_cents<0
               OR currency<>'USD'
               OR payload_version
                    <>s.expected_source_version
               OR tenant_id<>s.tenant_id
               OR source_id<>s.source_id
        )
            THEN 'BLOCKED_INVALID_SOURCE_RECORD'
        WHEN EXISTS (
            SELECT 1
            FROM dq_late_attempt_audit
            WHERE verdict='CONFLICT_SAME_EVENT_ID'
        )
            THEN 'HOLD_IDENTITY_CONFLICT'
        WHEN EXISTS (
            SELECT 1
            FROM dq_late_manifest_mismatches
        )
            THEN 'BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH'
        WHEN (SELECT count(*)
              FROM dq_late_accepted)
             <> (SELECT count(*)
                 FROM dq_late_expected)
            THEN 'BLOCKED_IDENTITY_COUNT'
        ELSE 'RECONCILED_SNAPSHOT'
    END AS gate_state
FROM dq_late_snapshot AS s
WHERE s.snapshot_id='PAY-S1';
~~~

~~~sql
SELECT *
FROM dq_late_source_gate;
~~~

Expected:

~~~text
snapshot PAY-S1
expected_logical_ids=8
accepted_logical_ids=8
exact_duplicate_attempts=4
identity_conflicts=0
manifest_mismatches=0
gate_state=RECONCILED_SNAPSHOT
~~~

**`RECONCILED_SNAPSHOT`** states only that the eight events in `PAY-S1` are complete and aligned; it neither declares all event-day windows `FINAL` nor authorizes downstream publication. Whenever the checker failed to run, never interpret 0 conflicts as “fully verified”.

### 7.3. Per-UTC-Window Gating

~~~sql
CREATE TEMP VIEW dq_late_window_gate AS
SELECT
    f.event_day_utc,
    f.logical_events,
    f.accepted_cents,
    f.late_after_close_count,
    f.window_close_at,
    s.evaluated_as_of,
    g.gate_state AS source_gate,
    CASE
        WHEN g.gate_state<>'RECONCILED_SNAPSHOT'
            THEN 'HOLD_SOURCE_OR_IDENTITY'
        WHEN f.window_close_at>s.evaluated_as_of
            THEN 'PROVISIONAL_WINDOW_OPEN'
        ELSE 'READY_FOR_VERSIONED_RECONCILIATION'
    END AS window_gate
FROM dq_late_daily_facts AS f
JOIN dq_late_snapshot AS s
  ON s.snapshot_id='PAY-S1'
JOIN dq_late_source_gate AS g
  ON g.snapshot_id=s.snapshot_id;
~~~

~~~sql
SELECT
    event_day_utc,logical_events,accepted_cents,
    late_after_close_count,window_gate
FROM dq_late_window_gate
ORDER BY event_day_utc;
~~~

Expected: **Nov 19 and Nov 20 return `READY_FOR_VERSIONED_RECONCILIATION`**, while **Nov 21 returns `PROVISIONAL_WINDOW_OPEN`**. Reconciliation readiness **does not automatically grant publication rights**; production gates also require approvals, checksums, reference health, dependencies, and consumer contracts.

### 7.4. Confidence Boundaries Across Gate States

| State | Permitted Action | Prohibited Action |
|---|---|---|
| **RECONCILED_SNAPSHOT** | Reproduce 8 IDs, 62,000 cents, audit trail | Claiming Nov 21 window is `FINAL` |
| **READY_FOR_VERSIONED_RECONCILIATION** | Prepare correction revision for closed windows | Deleting prior published revisions |
| **PROVISIONAL_WINDOW_OPEN** | Serve provisional figures tagged with coverage/as-of | Marking final / no-future-events |
| **HOLD_IDENTITY_CONFLICT** | Quarantine and investigate source payloads | Silently masking alerts with `ON CONFLICT DO NOTHING` |
| **HOLD_CHECK_NOT_RUN** | Rerun checker / investigate failed job | Interpreting zero error rows as `PASS` |
| **BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH** | Diff missing/extra/mutated items vs authority | Populating expected IDs from actuals to force `PASS` |

### 7.5. Boundary Conditions to Test

- Arrival **at exact `window_close_at`**: under `received_at > close_at`, exact equality is not late; switching to `>=` requires versioning rules and re-baselining.
- Future `event_at` relative to `received_at`: **clock skew/invalid timestamp**, never “super-early PASS”.
- Arrival post-closure present in finalized source manifest: still accepts into original event day, triggering a correction.
- Month/year/DST rollovers: convert to UTC and never adopt local business timezones unless explicitly mandated by contract.
- `FINAL` source yet checker `ERROR`: gate remains **`HOLD`**, never zero-defect `PASS`.
- Redeliveries exceeding state TTL: without durable ledgers, business effects double.

## 8. PostgreSQL: Durable-Style Inbox, Business Effects, and Outbox

**This section illustrates transactional writes via session `TEMP` tables.** In production, inbox, effect, and outbox tables must reside in **durable storage** sharing **the exact transaction boundary** with business effects. In-memory Maps or `TEMP` tables provide zero crash/restart durability.

### 8.1. Three Tables With Unique Constraints

~~~sql
CREATE TEMP TABLE dq_late_inbox (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_at timestamptz NOT NULL,
    amount_cents bigint NOT NULL,
    currency text NOT NULL,
    payload_version integer NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

CREATE TEMP TABLE dq_late_business_effects (
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    event_day_utc date NOT NULL,
    amount_cents bigint NOT NULL,
    currency text NOT NULL,
    PRIMARY KEY(tenant_id,source_id,event_id)
);

CREATE TEMP TABLE dq_late_outbox (
    message_id text PRIMARY KEY,
    tenant_id text NOT NULL,
    source_id text NOT NULL,
    event_id text NOT NULL,
    delivery_state text NOT NULL CHECK (
        delivery_state IN ('PENDING','SENT')
    )
);
~~~

Both **inbox key** and **business effect key** use `(tenant, source, event)`; outbox `message_id` concatenates those three here. Production requires unambiguous canonical encoding preventing delimiter collisions, message-ID versioning, retention, and retry idempotency.

### 8.2. Single-Execution Transactional Load

Execute only when `source_gate` is **`RECONCILED_SNAPSHOT`**; production adds locking/isolation strategies and late-window publication guards. One atomic transaction claims inbox keys, materializes business effects, and queues outbox intents together.

~~~sql
BEGIN;

-- Before claiming, compare incoming payload against existing durable inbox.
DO $$
BEGIN
    IF (SELECT gate_state FROM dq_late_source_gate)
       <> 'RECONCILED_SNAPSHOT'
    THEN
        RAISE EXCEPTION 'Source gate is not reconciled';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM dq_late_accepted AS a
        JOIN dq_late_inbox AS i
          ON i.tenant_id=a.tenant_id
         AND i.source_id=a.source_id
         AND i.event_id=a.event_id
        WHERE ROW(
            i.event_at,i.amount_cents,
            i.currency,i.payload_version
        ) IS DISTINCT FROM ROW(
            a.event_at,a.amount_cents,
            a.currency,a.payload_version
        )
    )
    THEN
        RAISE EXCEPTION 'Existing inbox payload conflict';
    END IF;
END $$;

WITH claimed AS (
    INSERT INTO dq_late_inbox (
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
    )
    SELECT
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
    FROM dq_late_accepted
    WHERE true
    ON CONFLICT (tenant_id,source_id,event_id)
    DO NOTHING
    RETURNING
        tenant_id,source_id,event_id,event_at,
        amount_cents,currency,payload_version
),
effected AS (
    INSERT INTO dq_late_business_effects (
        tenant_id,source_id,event_id,
        event_day_utc,amount_cents,currency
    )
    SELECT
        tenant_id,source_id,event_id,
        (event_at AT TIME ZONE 'UTC')::date,
        amount_cents,currency
    FROM claimed
    RETURNING tenant_id,source_id,event_id
),
emitted AS (
    INSERT INTO dq_late_outbox (
        message_id,tenant_id,source_id,event_id,
        delivery_state
    )
    SELECT
        concat_ws(
            '|',tenant_id,source_id,event_id
        ),
        tenant_id,source_id,event_id,'PENDING'
    FROM effected
    RETURNING message_id
)
SELECT
    (SELECT count(*) FROM claimed) AS newly_claimed,
    (SELECT count(*) FROM effected) AS new_business_effects,
    (SELECT count(*) FROM emitted) AS new_outbox_intents;

COMMIT;
~~~

First run expects **8 / 8 / 8**. Exactly eight business effects persist despite 12 raw attempts because only identity-verified, manifest-matched `dq_late_accepted` rows enter.

### 8.3. Re-Running the Full Transaction on Identical Input

**Re-execute the entire `BEGIN ... COMMIT` block from 8.2** without truncating inbox, effects, or outbox. Expect **`0 / 0 / 0`** across `newly_claimed`, `new_business_effects`, and `new_outbox_intents`. This tests **idempotent snapshot replay**, distinct from fabricating new arrivals.

~~~sql
SELECT
    (SELECT count(*) FROM dq_late_inbox)
        AS durable_key_claims,
    (SELECT count(*) FROM dq_late_business_effects)
        AS business_effects,
    (SELECT coalesce(sum(amount_cents),0)
     FROM dq_late_business_effects)
        AS business_sum_cents,
    (SELECT count(*) FROM dq_late_outbox)
        AS outbox_intents;
~~~

After **one or multiple replays**, totals remain **8, 8, 62,000, 8**. Jumping to 16 effects or 124,000 cents proves broken idempotency.

### 8.4. Reconciling Materialized Facts With Accepted Inputs

~~~sql
SELECT
    event_day_utc,
    count(*) AS effected_events,
    sum(amount_cents) AS effected_cents
FROM dq_late_business_effects
GROUP BY event_day_utc
ORDER BY event_day_utc;
~~~

Expected: Nov 19 **4 / 26,500**, Nov 20 **3 / 26,500**, Nov 21 **1 / 9,000**. Any divergence from `dq_late_daily_facts` flags transaction errors, stale snapshots, duplicate effects, or broken event-day allocation.

~~~sql
SELECT
    a.event_id,
    a.amount_cents AS input_cents,
    b.amount_cents AS materialized_cents
FROM dq_late_accepted AS a
FULL JOIN dq_late_business_effects AS b
  ON a.tenant_id=b.tenant_id
 AND a.source_id=b.source_id
 AND a.event_id=b.event_id
WHERE a.event_id IS NULL
   OR b.event_id IS NULL
   OR a.amount_cents IS DISTINCT FROM b.amount_cents
   OR a.event_day_utc IS DISTINCT FROM b.event_day_utc
   OR a.currency IS DISTINCT FROM b.currency;
~~~

Expected: **0 rows**. Matching counts/sums can mask offsetting dropped/extra events; **identity and payload parity** catches all drifts.

### 8.5. Why `ON CONFLICT DO NOTHING` Alone Is Insufficient

It guarantees only **not inserting a duplicate primary key**. It **never verifies** payload equality. If `EV003` arrives with `99,900` cents under the same key, `ON CONFLICT DO NOTHING` silently discards it as harmless. You must:

- Classify conflicts across **all attempts sharing a key**.
- Compare incoming **payloads against the persistent inbox ledger**, not merely against the first row in the current batch.
- Use proper transaction isolation / row locks under concurrent claims, retrying serialization conflicts instead of racing on `SELECT`.
- Refuse ACKs on conflict; quarantine and triage with full provenance.
- Maintain **immutable payload versioning**: legitimate upstream updates emit new correction events rather than overwriting existing keys.

The SQL in 8.2 assumes **a single sequential session** and does not prove safety under arbitrary concurrent interleavings without explicit locking and pre-commit gate visibility.

### 8.6. Outbox Persistence Does Not Automatically Make Remote Side Effects Exactly-Once

Outbox rows commit atomically alongside local effects. Yet a worker dispatching over the network and crashing **before marking `SENT`** resends upon restart. Therefore:

1. Attach a stable **idempotency key** to every outbox message.
2. Downstream consumers must maintain a **processed-message ledger** atomic with consumer side effects where supported.
3. Implement outbox retries with backoff, DLQs, timeout metrics, and dead-letter replay.
4. `SENT` records only publisher dispatch, never guaranteed consumer commit; track ACKs per protocol.
5. Never double-email, double-grant entitlements, or double-post accounting entries on outbox retries.

### 8.7. Crash and Recovery Matrix

| Failure Point | DB State | Required Recovery Behavior |
|---|---|---|
| Before processing event | No inbox or effect | Claim and materialize normally |
| Post-claim, pre-`COMMIT` | Full transaction rolls back | Retry claims and applies exactly one effect |
| Post-`COMMIT`, pre-broker ACK | Inbox/effect/outbox committed | Redelivery flags exact duplicate: **0 new effects** |
| Post-outbox send, pre-`SENT` mark | Consumer may already have received | Resend occurs; downstream deduplicates by message key |
| Concurrent consumers claim same key | Unique PK admits one claimant | Loser compares payloads/audits; creates zero new effects |
| Altered payload sharing key | Differs from existing inbox | Quarantine / `HOLD`; never overwrite silently |
| Valid correction under new `event_id` | Distinct new business event | Apply by event type/version/target without duplicating old event |

**Broker ACKs/checkpoints must follow the durable effect transaction commit.** Premature ACKs before commit risk permanent unrecoverable data loss on crash.

### 8.8. Distinguishing Three Tiers of Idempotency

- **Ingestion idempotency:** repeating delivery attempts never duplicates logical accepted events.
- **Business-effect idempotency:** one accepted event never duplicates amounts, privileges, or external mutations.
- **Publication idempotency:** resending one report revision never double-applies aggregates downstream; corrections cut a **new version** with clear delta or replacement contracts.

All three layers demand **matching identity and transaction models**; a staging PK alone does not protect external publications.

## 9. PostgreSQL: Golden Oracle and Fault Injection

### 9.1. Expected Results Decoupled From Actual Computation

Expected figures below are **hardcoded literals from the fixture**, never computed from actual queries to rubber-stamp themselves.

~~~sql
CREATE TEMP TABLE dq_late_gold_daily (
    event_day_utc date PRIMARY KEY,
    expected_events integer NOT NULL,
    expected_amount_cents bigint NOT NULL,
    expected_late_after_close integer NOT NULL
);

INSERT INTO dq_late_gold_daily VALUES
('2026-11-19',4,26500,2),
('2026-11-20',3,26500,1),
('2026-11-21',1, 9000,0);

CREATE TEMP VIEW dq_late_gold_mismatches AS
SELECT
    coalesce(g.event_day_utc,a.event_day_utc)
        AS event_day_utc,
    g.expected_events,a.logical_events AS actual_events,
    g.expected_amount_cents,a.accepted_cents,
    g.expected_late_after_close,a.late_after_close_count
FROM dq_late_gold_daily AS g
FULL JOIN dq_late_daily_facts AS a
  ON a.event_day_utc=g.event_day_utc
WHERE g.expected_events
      IS DISTINCT FROM a.logical_events
   OR g.expected_amount_cents
      IS DISTINCT FROM a.accepted_cents
   OR g.expected_late_after_close
      IS DISTINCT FROM a.late_after_close_count;
~~~

~~~sql
SELECT * FROM dq_late_gold_mismatches;
~~~

Expected: **0 mismatch rows**. Even 0 mismatches **proves neither upstream source accuracy nor independence** if gold values copied actual inputs; independent manifests, digests, and code reviews remain mandatory.

### 9.2. Consolidated Golden Assertion

~~~sql
SELECT
    CASE
        WHEN (SELECT count(*)
              FROM dq_late_attempts)=12
         AND (SELECT count(*)
              FROM dq_late_accepted)=8
         AND (SELECT count(*)
              FROM dq_late_attempt_audit
              WHERE verdict='EXACT_REDELIVERY')=4
         AND (SELECT count(*)
              FROM dq_late_attempt_audit
              WHERE verdict='CONFLICT_SAME_EVENT_ID')=0
         AND (SELECT sum(amount_cents)
              FROM dq_late_accepted)=62000
         AND (SELECT count(*)
              FROM dq_late_accepted
              WHERE accepted_at>window_close_at)=3
         AND (SELECT count(*)
              FROM dq_late_gold_mismatches)=0
         AND (SELECT gate_state
              FROM dq_late_source_gate)
             = 'RECONCILED_SNAPSHOT'
        THEN 'PASS_SYNTHETIC_IDEMPOTENCY_GOLDEN'
        ELSE 'FAIL_SYNTHETIC_IDEMPOTENCY_GOLDEN'
    END AS fixture_test_result;
~~~

Expected: **`PASS_SYNTHETIC_IDEMPOTENCY_GOLDEN`**. Never use this synthetic check as a production deployment approval.

### 9.3. Mutation A — Matching `event_id` With Altered Amount

Inside an isolated transaction, inject an extra attempt for `EV003` at Nov 21 11:30 carrying **99,900 cents** instead of **12,500**.

~~~sql
BEGIN;

INSERT INTO dq_late_attempts VALUES (
    'DL13','TENANT_DEMO','PAYMENTS_V1',
    'EV003','2026-11-20 08:00:00+00',
    '2026-11-21 11:30:00+00',
    99900,'USD',1
);

SELECT
    attempt_id,event_id,verdict
FROM dq_late_attempt_audit
WHERE attempt_id='DL13';

SELECT gate_state,identity_conflicts
FROM dq_late_source_gate;

SELECT count(*),sum(amount_cents)
FROM dq_late_accepted;

ROLLBACK;
~~~

Expected: `DL13` classifies **`CONFLICT_SAME_EVENT_ID`**, `identity_conflicts=1`, gate **`HOLD_IDENTITY_CONFLICT`**. Accepted set remains **8 / 62,000 cents** because `DL13` is rejected as a valid correction; **an intact sum never excuses ignoring a conflict**.

### 9.4. Mutation B — Turning an Exact Redelivery Into a Conflict

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET amount_cents=5001
WHERE attempt_id='DL10';

SELECT attempt_id,event_id,verdict
FROM dq_late_attempt_audit
WHERE attempt_id='DL10';

SELECT gate_state,identity_conflicts
FROM dq_late_source_gate;

ROLLBACK;
~~~

`DL10` shifts from `EXACT_REDELIVERY` to **`CONFLICT_SAME_EVENT_ID`**, forcing `HOLD`. Never mutate accepted `EV004` from 5,000 to 5,001 via last-arrival-wins.

### 9.5. Mutation C — Missing `EV007`

~~~sql
BEGIN;

DELETE FROM dq_late_attempts
WHERE attempt_id='DL08';

SELECT *
FROM dq_late_manifest_mismatches
ORDER BY event_id;

SELECT
    gate_state,accepted_logical_ids,
    manifest_mismatches
FROM dq_late_source_gate;

ROLLBACK;
~~~

Expected: `EV007` flags **`MISSING_EXPECTED_EVENT_ID`**, accepted drops to 7 / 58,000 cents (62,000 − 4,000), and gate locks at **`BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH`**. Without an independent manifest, silent data loss would drop late counts from 3 to 2 and look like “improved timeliness”.

### 9.6. Mutation D — Identical COUNT With Swapped Identity

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET event_id='EV999'
WHERE attempt_id='DL08';

SELECT
    reason_code,event_id
FROM dq_late_manifest_mismatches
ORDER BY event_id,reason_code;

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

`EV007` goes missing while `EV999` enters. **Accepted count stays 8 and total stays 62,000 cents**, yet the manifest anti-join exposes **2 mismatches** and blocks release. Never validate completeness using counts and sums alone.

### 9.7. Mutation E — Source Not Yet `FINAL`

~~~sql
BEGIN;

UPDATE dq_late_snapshot
SET source_final=false
WHERE snapshot_id='PAY-S1';

SELECT gate_state
FROM dq_late_source_gate;

SELECT event_day_utc,window_gate
FROM dq_late_window_gate
ORDER BY event_day_utc;

ROLLBACK;
~~~

Gate shifts to **`HOLD_SOURCE_NOT_FINAL`** and every window reports **`HOLD_SOURCE_OR_IDENTITY`** even though Nov 19 and Nov 20 already passed closure. Matching 8 observed records proves nothing while the source extract remains unfinalized.

### 9.8. Mutation F — Checker Never Ran

~~~sql
BEGIN;

UPDATE dq_late_snapshot
SET checks_completed=false
WHERE snapshot_id='PAY-S1';

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

Expected: **`HOLD_CHECK_NOT_RUN`**. Zero rows in a findings table when checkers didn't finish never means zero defects.

### 9.9. Mutation G — First Arrival Payload Diverges From Manifest

~~~sql
BEGIN;

UPDATE dq_late_attempts
SET amount_cents=12600
WHERE attempt_id='DL03';

SELECT
    event_id,reason_code
FROM dq_late_manifest_mismatches
WHERE event_id='EV003';

SELECT gate_state
FROM dq_late_source_gate;

ROLLBACK;
~~~

`EV003`'s single arrival gets accepted first at **12,600** instead of 12,500 with no second delivery to trigger a self-conflict. The **independent expected payload** still catches the divergence and forces **`BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH`**, demonstrating why both **authoritative manifest/oracles** and **duplicate-payload checks** are essential.

### 9.10. Mutation H — 24-Hour Deduplication TTL Too Short

~~~sql
SELECT
    attempt_id,event_id,
    received_at-first_received_at
        AS redelivery_gap
FROM dq_late_attempt_audit
WHERE verdict='EXACT_REDELIVERY'
  AND received_at-first_received_at
      > interval '24 hours'
ORDER BY attempt_id;
~~~

Expected: **`DL06`, `DL10`, and `DL12`** (3 attempts) arrive more than 24 hours after initial delivery. A 24-hour dedup cache misses them and risks re-processing; design durable inbox retention around the entire replay/backfill horizon.

### 9.11. Mutation I — Grouping Mistakenly by Arrival Date

~~~sql
SELECT
    (accepted_at AT TIME ZONE 'UTC')::date
        AS wrong_arrival_day,
    count(*) AS events,
    sum(amount_cents) AS amount_cents
FROM dq_late_accepted
GROUP BY (accepted_at AT TIME ZONE 'UTC')::date
ORDER BY wrong_arrival_day;
~~~

Produces **wrong allocations for an event-day report**:

~~~text
2026-11-19  2  17500
2026-11-20  3  25500
2026-11-21  3  19000
~~~

Total 62,000 cents matches while daily buckets diverge from **26,500 / 26,500 / 9,000** — a **temporal timeliness and accuracy** error rather than a deduplication bug.

### 9.12. Mutation J — Lost ACK and Replay

Simulates committing inbox/effects/outbox while dropping the broker ACK, causing redelivery of all 12 attempts:

- Re-run transaction **8.2** over the exact same snapshot.
- Expected: **`new_claims=0`, `new_effects=0`, `new_outbox=0`**.
- Totals hold steady at **8 effects, 62,000 cents, 8 outbox IDs**.
- Telemetry logs **delivery attempt observations**, leaving **business facts untouched**.

An in-memory `Set` lost on process restart would reprocess retries as fresh events — illustrating the difference between **in-memory Java simulations** and **durable database storage**.

### 9.13. Mutation K — Exact 02:00 UTC Boundary

An event arriving at **exact** 02:00 UTC the next day returns `late_after_close=false` under `accepted_at > close_at`, whereas **02:00:00.001 UTC** flips late. Changing `>` to `>=` requires bumping the rule version and backtesting rather than altering operators silently.

### 9.14. Mutation L — Out-of-Order Replay Sequence

Replays often arrive in an order different from original ingestion. When all deliveries sharing an `event_id` hold identical immutable payloads, **final inbox/effects must remain order-independent**. Whenever payloads differ under one key, **never let arrival order decide “first wins”** to turn a conflict into truth; hold on conflict and resolve via authoritative source revisions in a new run.

## 10. Java 17: Simulating Idempotency and Late Arrivals

The code uses **Java 17 standard libraries** with zero external build tools. Concatenate **10.1, 10.2, and 10.3** sequentially into **`LateArrivalIdempotencyInspector.java`** (first block opens the class, third closes it). Designed strictly to verify **golden invariants in one process** with **no durable DB or broker**; Java's in-memory “inbox” illustrates logic only and does not persist across restarts.

### 10.1. Event Key, Immutable Payload, Fixture, and Independent Manifest

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.Instant;
import java.time.LocalDate;
import java.time.ZoneOffset;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Set;
import java.util.TreeMap;

public final class LateArrivalIdempotencyInspector {

    record EventKey(
        String tenantId,String sourceId,String eventId
    ) {}

    record Payload(
        Instant eventAt,long amountCents,
        String currency,int payloadVersion
    ) {}

    record Delivery(
        String attemptId,EventKey key,
        Payload payload,Instant receivedAt
    ) {}

    enum Verdict {
        ACCEPT_FIRST,
        EXACT_REDELIVERY,
        CONFLICT_SAME_EVENT_ID
    }

    record Decision(
        String attemptId,String eventId,Verdict verdict
    ) {}

    record RunStats(
        int first,int duplicates,int conflicts
    ) {}

    static final String TENANT="TENANT_DEMO";
    static final String SOURCE="PAYMENTS_V1";

    static void check(boolean condition,String label) {
        if (!condition) {
            throw new AssertionError(label);
        }
    }

    static EventKey key(String id) {
        return new EventKey(TENANT,SOURCE,id);
    }

    static Payload payload(
        String eventAt,long cents) {
        return new Payload(
            Instant.parse(eventAt),cents,"USD",1);
    }

    static Delivery delivery(
        String attemptId,String eventId,
        String eventAt,String receivedAt,long cents) {
        return new Delivery(
            attemptId,key(eventId),
            payload(eventAt,cents),
            Instant.parse(receivedAt));
    }

    static List<Delivery> fixture() {
        return List.of(
            delivery(
                "DL01","EV001",
                "2026-11-19T09:00:00Z",
                "2026-11-19T09:10:00Z",10000),
            delivery(
                "DL02","EV002",
                "2026-11-19T15:00:00Z",
                "2026-11-19T15:05:00Z",7500),
            delivery(
                "DL03","EV003",
                "2026-11-20T08:00:00Z",
                "2026-11-20T08:03:00Z",12500),
            delivery(
                "DL04","EV004",
                "2026-11-19T23:30:00Z",
                "2026-11-20T06:00:00Z",5000),
            delivery(
                "DL05","EV005",
                "2026-11-20T10:00:00Z",
                "2026-11-20T10:01:00Z",8000),
            delivery(
                "DL06","EV002",
                "2026-11-19T15:00:00Z",
                "2026-11-20T22:00:00Z",7500),
            delivery(
                "DL07","EV006",
                "2026-11-20T23:20:00Z",
                "2026-11-21T05:00:00Z",6000),
            delivery(
                "DL08","EV007",
                "2026-11-19T18:00:00Z",
                "2026-11-21T05:30:00Z",4000),
            delivery(
                "DL09","EV008",
                "2026-11-21T07:00:00Z",
                "2026-11-21T07:10:00Z",9000),
            delivery(
                "DL10","EV004",
                "2026-11-19T23:30:00Z",
                "2026-11-21T08:00:00Z",5000),
            delivery(
                "DL11","EV006",
                "2026-11-20T23:20:00Z",
                "2026-11-21T09:00:00Z",6000),
            delivery(
                "DL12","EV001",
                "2026-11-19T09:00:00Z",
                "2026-11-21T11:00:00Z",10000)
        );
    }

    static Map<EventKey,Payload> expectedManifest() {
        // Independent literal truth: NEVER derive from fixture().
        return Map.ofEntries(
            Map.entry(key("EV001"),payload(
                "2026-11-19T09:00:00Z",10000)),
            Map.entry(key("EV002"),payload(
                "2026-11-19T15:00:00Z",7500)),
            Map.entry(key("EV003"),payload(
                "2026-11-20T08:00:00Z",12500)),
            Map.entry(key("EV004"),payload(
                "2026-11-19T23:30:00Z",5000)),
            Map.entry(key("EV005"),payload(
                "2026-11-20T10:00:00Z",8000)),
            Map.entry(key("EV006"),payload(
                "2026-11-20T23:20:00Z",6000)),
            Map.entry(key("EV007"),payload(
                "2026-11-19T18:00:00Z",4000)),
            Map.entry(key("EV008"),payload(
                "2026-11-21T07:00:00Z",9000))
        );
    }

    static LocalDate eventDay(Instant eventAt) {
        return eventAt.atZone(ZoneOffset.UTC).toLocalDate();
    }

    static Instant closeAt(Instant eventAt) {
        return eventDay(eventAt)
            .plusDays(1)
            .atStartOfDay(ZoneOffset.UTC)
            .plusHours(2)
            .toInstant();
    }

    static String amountUsd(long cents) {
        return BigDecimal.valueOf(cents,2)
            .toPlainString();
    }
~~~

### 10.2. Stateful Processor and Classification Outcomes

~~~java
    static final class Inspector {
        final Map<EventKey,Payload> inbox =
            new LinkedHashMap<>();

        final Map<EventKey,Instant> firstReceived =
            new HashMap<>();

        final Set<EventKey> businessEffectIds =
            new HashSet<>();

        final Set<String> outboxMessageIds =
            new HashSet<>();

        final Map<LocalDate,Long> dailyCents =
            new TreeMap<>();

        long acceptedCents=0L;
        int lateUniqueEvents=0;
        int cumulativeConflicts=0;
        int redeliveriesAfter24h=0;

        Decision accept(Delivery d) {
            Payload p=d.payload();

            check(p.amountCents()>=0,
                "Amount must be nonnegative");
            check(p.currency().equals("USD"),
                "Currency scope must be USD");
            check(p.payloadVersion()==1,
                "Expected payload version");
            check(!d.receivedAt().isBefore(p.eventAt()),
                "Negative ingestion lag");

            Payload previous=inbox.get(d.key());
            if (previous!=null) {
                if (previous.equals(p)) {
                    Instant first=firstReceived.get(d.key());
                    if (Duration.between(
                            first,d.receivedAt()
                        ).compareTo(Duration.ofHours(24))>0) {
                        redeliveriesAfter24h++;
                    }
                    return new Decision(
                        d.attemptId(),d.key().eventId(),
                        Verdict.EXACT_REDELIVERY);
                }

                cumulativeConflicts++;
                return new Decision(
                    d.attemptId(),d.key().eventId(),
                    Verdict.CONFLICT_SAME_EVENT_ID);
            }

            inbox.put(d.key(),p);
            firstReceived.put(d.key(),d.receivedAt());

            // In memory only; production must commit
            // inbox + effects + outbox atomically.
            check(businessEffectIds.add(d.key()),
                "Duplicate business effect key");

            String messageId=d.key().tenantId()+"|"
                +d.key().sourceId()+"|"+d.key().eventId();

            check(outboxMessageIds.add(messageId),
                "Duplicate outbox intent");

            acceptedCents=Math.addExact(
                acceptedCents,p.amountCents());

            dailyCents.merge(
                eventDay(p.eventAt()),p.amountCents(),
                Math::addExact);

            if (d.receivedAt().isAfter(closeAt(p.eventAt()))) {
                lateUniqueEvents++;
            }

            return new Decision(
                d.attemptId(),d.key().eventId(),
                Verdict.ACCEPT_FIRST);
        }

        RunStats run(List<Delivery> attempts) {
            List<Delivery> sorted=
                new ArrayList<>(attempts);

            sorted.sort(
                Comparator.comparing(Delivery::receivedAt)
                    .thenComparing(Delivery::attemptId));

            int first=0,duplicates=0,conflicts=0;

            for (Delivery d : sorted) {
                Decision result=accept(d);
                switch (result.verdict()) {
                    case ACCEPT_FIRST -> first++;
                    case EXACT_REDELIVERY -> duplicates++;
                    case CONFLICT_SAME_EVENT_ID -> conflicts++;
                }
            }
            return new RunStats(first,duplicates,conflicts);
        }

        String sourceGate(
                boolean sourceFinal,
                boolean checksCompleted,
                Map<EventKey,Payload> expected) {
            if (!checksCompleted) {
                return "HOLD_CHECK_NOT_RUN";
            }
            if (!sourceFinal) {
                return "HOLD_SOURCE_NOT_FINAL";
            }
            if (cumulativeConflicts>0) {
                return "HOLD_IDENTITY_CONFLICT";
            }
            if (!inbox.equals(expected)) {
                return "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH";
            }
            return "RECONCILED_SNAPSHOT";
        }

        long amountFor(String utcDay) {
            return dailyCents.getOrDefault(
                LocalDate.parse(utcDay),0L);
        }

        long naiveAttemptSum(List<Delivery> attempts) {
            long result=0L;
            for (Delivery d : attempts) {
                result=Math.addExact(
                    result,d.payload().amountCents());
            }
            return result;
        }

        long arrivalDayAmount(String utcDay) {
            LocalDate day=LocalDate.parse(utcDay);
            long result=0L;
            for (Map.Entry<EventKey,Instant> entry :
                    firstReceived.entrySet()) {
                if (eventDay(entry.getValue()).equals(day)) {
                    result=Math.addExact(
                        result,
                        inbox.get(entry.getKey()).amountCents());
                }
            }
            return result;
        }
    }
~~~

**Limitations:** Java's inbox, effect IDs, and outbox IDs reside purely in **process RAM** and vanish upon restart. This demonstrates core semantics/testing rather than production durability; transactional and concurrency guarantees belong in durable PostgreSQL layers (Section 8).

### 10.3. `main`: Golden Oracle, Checkpoint/Replay, and Fault Injection

~~~java
    public static void main(String[] args) {
        List<Delivery> input=fixture();
        Map<EventKey,Payload> manifest=expectedManifest();

        check(input.size()==12,"12 delivery attempts expected");
        check(manifest.size()==8,"8 expected logical events");

        Inspector full=new Inspector();
        RunStats firstRun=full.run(input);

        check(firstRun.first()==8,
            "Exactly 8 first accepted events");
        check(firstRun.duplicates()==4,
            "Exactly 4 exact redeliveries");
        check(firstRun.conflicts()==0,
            "Core fixture must have no conflicts");

        check(full.inbox.size()==8,
            "8 accepted logical keys");
        check(full.businessEffectIds.size()==8,
            "One effect per logical event");
        check(full.outboxMessageIds.size()==8,
            "One outbox intent per logical event");

        check(full.acceptedCents==62000L,
            "Accepted amount 62000 cents");
        check(full.naiveAttemptSum(input)==90500L,
            "Naive attempt sum 90500 cents");
        check(full.lateUniqueEvents==3,
            "Exactly 3 late-to-closed-window events");
        check(full.redeliveriesAfter24h==3,
            "Three redeliveries exceed 24-hour TTL");

        check(full.amountFor("2026-11-19")==26500L,
            "Nov 19 event-day amount");
        check(full.amountFor("2026-11-20")==26500L,
            "Nov 20 event-day amount");
        check(full.amountFor("2026-11-21")==9000L,
            "Nov 21 provisional event-day amount");

        check(full.arrivalDayAmount(
                "2026-11-19")==17500L
              && full.arrivalDayAmount(
                "2026-11-20")==25500L
              && full.arrivalDayAmount(
                "2026-11-21")==19000L,
            "Arrival-day totals differ from event-day");

        check(full.sourceGate(
                true,true,manifest
            ).equals("RECONCILED_SNAPSHOT"),
            "Complete clean source snapshot");
        check(full.sourceGate(
                false,true,manifest
            ).equals("HOLD_SOURCE_NOT_FINAL"),
            "Not-final source must HOLD");
        check(full.sourceGate(
                true,false,manifest
            ).equals("HOLD_CHECK_NOT_RUN"),
            "Checker not run must HOLD");

        // Replay identical 12 attempts into the SAME
        // in-memory ledger: must create 0 new effects.
        RunStats rerun=full.run(input);

        check(rerun.first()==0
              && rerun.duplicates()==12
              && rerun.conflicts()==0,
            "Whole-snapshot replay must be idempotent");

        check(full.inbox.size()==8
              && full.businessEffectIds.size()==8
              && full.outboxMessageIds.size()==8
              && full.acceptedCents==62000L,
            "Repeated processing cannot mutate effects");

        // Rebuild from a checkpoint cutoff, without
        // treating redeliveries as new business events.
        Instant checkpoint=Instant.parse(
            "2026-11-20T23:59:00Z");

        List<Delivery> early=input.stream()
            .filter(d -> !d.receivedAt().isAfter(checkpoint))
            .toList();

        List<Delivery> later=input.stream()
            .filter(d -> d.receivedAt().isAfter(checkpoint))
            .toList();

        Inspector checkpointed=new Inspector();
        RunStats before=checkpointed.run(early);

        check(before.first()==5
              && before.duplicates()==1
              && before.conflicts()==0,
            "Checkpoint has 5 first + 1 duplicate");
        check(checkpointed.acceptedCents==43000L,
            "Checkpoint amount must be 43000 cents");
        check(checkpointed.amountFor(
                "2026-11-19")==22500L,
            "Checkpoint Nov 19 before EV007");
        check(checkpointed.amountFor(
                "2026-11-20")==20500L,
            "Checkpoint Nov 20 before EV006");

        check(checkpointed.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Incomplete checkpoint cannot claim full manifest");

        RunStats after=checkpointed.run(later);

        check(after.first()==3
              && after.duplicates()==3
              && after.conflicts()==0,
            "Later part adds 3 logical events only");
        check(checkpointed.acceptedCents==62000L,
            "Reconciled amount is 62000 cents");

        check(checkpointed.amountFor(
                "2026-11-19")==26500L
              && checkpointed.amountFor(
                "2026-11-20")==26500L
              && checkpointed.amountFor(
                "2026-11-21")==9000L,
            "Late events must revise original event days");

        check(checkpointed.sourceGate(
                true,true,manifest
            ).equals("RECONCILED_SNAPSHOT"),
            "Full checkpoint catch-up reconciles manifest");

        // Same event key with changed amount: conflict,
        // NOT a valid correction and NOT a duplicate.
        Inspector conflicted=new Inspector();
        conflicted.run(input);

        Decision conflict=conflicted.accept(delivery(
            "DL13","EV003",
            "2026-11-20T08:00:00Z",
            "2026-11-21T11:30:00Z",
            99900
        ));

        check(conflict.verdict()
                ==Verdict.CONFLICT_SAME_EVENT_ID,
            "Changed payload under same ID must HOLD");
        check(conflicted.acceptedCents==62000L,
            "Conflict cannot change accepted amount");
        check(conflicted.sourceGate(
                true,true,manifest
            ).equals("HOLD_IDENTITY_CONFLICT"),
            "Conflict blocks reconciliation");

        // Missing EV007: source counts/amount go down,
        // but manifest exposes missing identity.
        List<Delivery> missing=input.stream()
            .filter(d -> !d.key().eventId().equals("EV007"))
            .toList();

        Inspector missingSource=new Inspector();
        missingSource.run(missing);

        check(missingSource.inbox.size()==7
              && missingSource.acceptedCents==58000L,
            "Missing EV007 means only 7 events");
        check(missingSource.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Missing logical event must be detected");

        // Same count and sum, but wrong identity EV999.
        List<Delivery> swapped=new ArrayList<>();
        for (Delivery d : input) {
            if (d.attemptId().equals("DL08")) {
                swapped.add(new Delivery(
                    d.attemptId(),key("EV999"),
                    d.payload(),d.receivedAt()));
            } else {
                swapped.add(d);
            }
        }

        Inspector wrongIdentity=new Inspector();
        wrongIdentity.run(swapped);

        check(wrongIdentity.inbox.size()==8
              && wrongIdentity.acceptedCents==62000L,
            "Wrong identity can preserve COUNT and SUM");
        check(wrongIdentity.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Manifest identity set must catch EV999");

        // First attempt changed, without a second
        // delivery: manifest payload oracle catches it.
        List<Delivery> changedFirst=new ArrayList<>();
        for (Delivery d : input) {
            if (d.attemptId().equals("DL03")) {
                changedFirst.add(new Delivery(
                    d.attemptId(),d.key(),
                    payload("2026-11-20T08:00:00Z",12600),
                    d.receivedAt()));
            } else {
                changedFirst.add(d);
            }
        }

        Inspector sourceMismatch=new Inspector();
        sourceMismatch.run(changedFirst);

        check(sourceMismatch.acceptedCents==62100L,
            "First payload mutation changes accepted sum");
        check(sourceMismatch.sourceGate(
                true,true,manifest
            ).equals(
                "BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH"),
            "Independent manifest protects first arrival");

        // Check fixed daily closure:
        Instant asOf=Instant.parse(
            "2026-11-21T12:00:00Z");

        check(closeAt(Instant.parse(
                "2026-11-19T12:00:00Z")).isBefore(asOf),
            "Nov 19 window closed");
        check(closeAt(Instant.parse(
                "2026-11-20T12:00:00Z")).isBefore(asOf),
            "Nov 20 window closed");
        check(closeAt(Instant.parse(
                "2026-11-21T07:00:00Z")).isAfter(asOf),
            "Nov 21 window still open");

        System.out.println(
            "ATTEMPTS=12 FIRST=8 DUPLICATES=4 CONFLICTS=0");
        System.out.println(
            "ACCEPTED_CENTS=62000 NAIVE_CENTS=90500");
        System.out.println(
            "LATE_UNIQUE=3 DUPLICATES_AFTER_24H=3");
        System.out.println(
            "EVENT_DAY_CENTS=26500,26500,9000");
        System.out.println(
            "ARRIVAL_DAY_CENTS=17500,25500,19000");
        System.out.println(
            "CHECKPOINT_CENTS=43000 RECONCILED_CENTS=62000");
        System.out.println(
            "REPLAY_NEW_FIRST=0 REPLAY_DUPLICATES=12");
        System.out.println(
            "MUTATIONS=CONFLICT_MISSING_SWAPPED_CHANGED_DETECTED");
        System.out.println("SOURCE_GATE=RECONCILED_SNAPSHOT");
        System.out.println("GOLDEN_IDEMPOTENCY=PASS");
    }
}
~~~

### 10.4. Expected Console Output

~~~text
ATTEMPTS=12 FIRST=8 DUPLICATES=4 CONFLICTS=0
ACCEPTED_CENTS=62000 NAIVE_CENTS=90500
LATE_UNIQUE=3 DUPLICATES_AFTER_24H=3
EVENT_DAY_CENTS=26500,26500,9000
ARRIVAL_DAY_CENTS=17500,25500,19000
CHECKPOINT_CENTS=43000 RECONCILED_CENTS=62000
REPLAY_NEW_FIRST=0 REPLAY_DUPLICATES=12
MUTATIONS=CONFLICT_MISSING_SWAPPED_CHANGED_DETECTED
SOURCE_GATE=RECONCILED_SNAPSHOT
GOLDEN_IDEMPOTENCY=PASS
~~~

This shows **expected output from the synthetic simulation**, carrying no claim of live execution or production resilience. Java's **in-memory `Map`** provides no concurrency locks, WAL, network, or crash recovery — those requirements belong to durable transaction stores and integration suites.

### 10.5. Additional Checks Required in Production

- Idempotency state survives **process restarts and DB failovers** rather than living in RAM Maps.
- Immutable payload checks apply field-by-field versioned canonical schemas and trusted source proofs rather than hashes alone.
- Concurrent worker claims use locks/unique constraints and deterministic conflict classification.
- Event-time watermarks and source partitions follow streaming engine semantics.
- Global replays/backfills bind snapshot IDs, idempotency keys, and checkpoint isolation.
- Outbox/consumer idempotency guards external side effects beyond DB boundaries.
- Source timestamps/labels pass clock-skew, timezone, correction, and retention controls.
- Production code adds full observability, security, access control, metrics, and resource bounds.

## 11. Distinguishing Business Corrections From Conflicting `event_id`s

### 11.1. Why Not Update `EV003` by Resending `EV003`?

`EV003` in `PAY-S1` was accepted at **12,500 cents** with `event_at` **Nov 20 08:00 UTC**. A subsequent `EV003` delivery carrying **99,900** or **12,000** cents under the identical `event_id` must trigger **`CONFLICT_SAME_EVENT_ID`**. The pipeline cannot guess whether the upstream meant a valid adjustment, hit a producer bug, replayed a mismatched schema, suffered an ID collision, or tampered with data.

Preserve the prior accepted payload, record conflict evidence under access control, `HOLD` publication, and escalate to the authoritative source.

### 11.2. Correction Events Carry Distinct Identity and Effective Dates

If the business confirms `EV003` must drop from **12,500 to 12,000 cents**, the proper protocol emits **`PAYMENT_ADJUSTMENT`** with **`event_id=EV009`**, **`target_event_id=EV003`**, **`adjustment_cents=-500`**, new source snapshot **`PAY-S2`**, and effective business day **`2026-11-20`**.

~~~text
correction_event_id    EV009
event_type             PAYMENT_ADJUSTMENT
target_event_id        EV003
source_snapshot_id     PAY-S2
adjustment_cents       -500
original_event_amount  12500
corrected_event_amount 12000
business_effective_day 2026-11-20
recorded_at            2026-11-22T09:00:00Z
approval_state         APPROVED (hypothetical)
idempotency_key        TENANT_DEMO|PAYMENTS_V1|EV009
supersedes_report      REPORT-R2
target_report_revision REPORT-R3
~~~

**Never mutate `EV003`'s immutable payload** inside `PAY-S1`. `EV009` gets its own identity and adjustment effect; redelivering `EV009` applies **`-500` once only**. Reversing a correction later emits a compensating event with lineage rather than deleting history.

### 11.3. SQL Illustrating Corrections Over a New Source Snapshot

Assuming source `PAY-S2` has **independently reconciled and obtained approval** (never implying auto-publication). The original eight `PAYMENT_SETTLED` events in `PAY-S1`'s manifest stay intact.

~~~sql
CREATE TEMP TABLE dq_late_corrections_demo (
    correction_event_id text PRIMARY KEY,
    source_snapshot_id text NOT NULL,
    target_event_id text NOT NULL,
    effective_event_day date NOT NULL,
    adjustment_cents bigint NOT NULL,
    approval_state text NOT NULL
);

INSERT INTO dq_late_corrections_demo VALUES (
    'EV009','PAY-S2','EV003','2026-11-20',
    -500,'APPROVED'
);
~~~

~~~sql
WITH original AS (
    SELECT
        event_day_utc,
        sum(amount_cents) AS original_cents
    FROM dq_late_business_effects
    GROUP BY event_day_utc
),
delta AS (
    SELECT
        effective_event_day AS event_day_utc,
        sum(adjustment_cents) AS delta_cents
    FROM dq_late_corrections_demo
    WHERE approval_state='APPROVED'
    GROUP BY effective_event_day
)
SELECT
    coalesce(o.event_day_utc,d.event_day_utc)
        AS event_day_utc,
    coalesce(o.original_cents,0) AS original_cents,
    coalesce(d.delta_cents,0) AS delta_cents,
    coalesce(o.original_cents,0)
      +coalesce(d.delta_cents,0) AS adjusted_cents
FROM original AS o
FULL JOIN delta AS d
  ON d.event_day_utc=o.event_day_utc
ORDER BY event_day_utc;
~~~

Expected after running Section 8: **Nov 19 = 26,500 cents**, **Nov 20 = 26,000 cents**, **Nov 21 = 9,000 cents**; hypothetical total **61,500 cents**. Nov 21 remains unfinalized at `PAY-S1`'s `as_of`. Never claim `PAY-S1` holds nine `PAYMENT_SETTLED` events: it still holds **eight**, while `PAY-S2` introduces **one distinct adjustment event**.

### 11.4. Never Double-Apply Replacements, Deltas, and Retractions

- **Replacement:** publish `26,000` for Nov 20 in `REPORT-R3`, explicitly superseding `REPORT-R2`.
- **Delta:** emit `-500` for Nov 20 under a unique correction ID consumed exactly once.
- **Retraction/upsert:** when sinks support sequence/version ordering, retract old values and apply replacements cleanly.

Never emit both a replacement **and** a delta as additive updates. Consumer contracts must state **message type, event day, report revision, `supersedes`, idempotency key, source snapshot, currency, effective time**, and out-of-order replay rules.

### 11.5. Point-in-Time Reproducibility

- **Nov 20 23:59:** 5 logical events arrived; preliminary checkpoint 43,000 cents.
- **Nov 21 12:00:** `PAY-S1` reconciled 8 events, 62,000 cents.
- **Nov 22 post-approval (hypothetical):** `PAY-S2` applies `-500`, adjusted total 61,500 cents.
- **Original `PAY-S1` `EV003` record:** remains 12,500 cents.

Answering historical audits requires pinning **source/report/rule versions + `as_of`**. Never mutate past report tables in place to erase what users previously read.

## 12. Production Pipeline Design and Runbooks

### 12.1. Boundaries Across Ingest, Classify, Commit, and Publish

~~~mermaid
flowchart LR
    A["Independent manifest + immutable events"] --> B["Parser and timestamp/schema validation"]
    B --> C["Canonical event key and payload"]
    C --> D["Durable inbox with conflict checks"]
    D --> E["One business effect per logical event"]
    E --> F["Event-day aggregates / corrections"]
    E --> G["Transactional outbox"]
    F --> H["DQ checks and versioned release gate"]
    G --> I["Idempotent downstream consumer"]
    H --> J["Approved report revision"]
~~~

DB transaction atomicity **does not extend automatically over external network calls**. End-to-end “exactly-once” holds meaning only within **explicit boundaries**; broker delivery, publisher retries, business DB effects, and downstream APIs each fail differently.

### 12.2. Minimum Evidence Schema

~~~text
tenant_id / source_id / source_snapshot_id
attempt_id / transport_partition / transport_offset
event_id / event_type / event_payload_version
event_at / received_at / processing_at / evaluated_at
event_day_utc / window_close_at / watermark_at
payload_digest / immutable_payload_ref
first_accepted_attempt_id / first_accepted_at
verdict / reason_code / checker_build / execution_status
inbox_transaction_id / effect_id / outbox_id
manifest_id / source_final / expected_id_set_digest
late_rule_id / late_rule_version / normalization_version
publication_revision / supersedes_revision
correction_event_id / target_event_id / effective_at
retry_count / dlq_ref / incident_ref / owner / status
~~~

**Payload digests supplement** rather than replacing schema/payload compatibility checks. Digests require canonicalization versions, algorithm versions, and access controls. Protect sensitive fields with secure pointers, pseudonymous IDs, encryption, least privilege, retention limits, and access audits instead of logging raw payloads.

### 12.3. Partitioning, Concurrency, and Ordering

- Partition by event identity or aggregate key per contract while enforcing **global uniqueness within tenant/source scope** even across partition reassignments during replays.
- When two workers claim an event concurrently, DB unique constraints block dual inserts, yet losing workers must still **compare payloads against the inbox** under proper locking/isolation to catch conflicts.
- Arrival order diverges from event-time order. Causal corrections require source sequence/logical versions; **last-received-wins is unsafe**.
- Idle partitions can stall streaming watermarks while late arrivals trigger retractions; test engine semantics explicitly.
- Size inbox/idempotency retention beyond the maximum replay/backfill horizon.
- Because outbox workers resend after crashes, downstream consumers require idempotency ledgers and response deduplication.

### 12.4. Sample Run Metrics Envelope

~~~text
source_snapshot=PAY-S1
expected_ids=8
accepted_ids=8
delivery_attempts=12
accepted_first=8
exact_redeliveries=4
identity_conflicts=0
late_after_close_unique=3
accepted_amount_cents=62000
source_gate=RECONCILED_SNAPSHOT
window_2026-11-19=READY_FOR_VERSIONED_RECONCILIATION
window_2026-11-20=READY_FOR_VERSIONED_RECONCILIATION
window_2026-11-21=PROVISIONAL_WINDOW_OPEN
outbox_intents=8
outbox_sent_acked=UNKNOWN_UNTIL_OBSERVED
publication=NOT_AUTOMATICALLY_AUTHORIZED
~~~

Never populate `outbox_sent_acked = 8` merely from 8 DB rows. Track actual publisher/destination ACKs per protocol while accounting for dropped ACKs causing duplicate retries.

### 12.5. Root-Cause Remediation Ownership

| Outcome / Fault | Action | Owner |
|---|---|---|
| **`MISSING_EXPECTED_EVENT_ID`** | Diff manifest, partitions, offsets; request source replay | Producer / pipeline owner |
| **`EXACT_REDELIVERY`** | Create zero effects; monitor retry storms | Transport / reliability owner |
| **`CONFLICT_SAME_EVENT_ID`** | Quarantine, verify payload/lineage, `HOLD` | Source owner + DQ incident |
| **`LATE_AFTER_CLOSE`** | Reconcile closed window; issue correction revision | Data product owner |
| **`INVALID_TIMESTAMP`** | Check source clock, timezone, parser; quarantine | Producer / schema owner |
| **`UNKNOWN_REFERENCE/NOT_RUN`** | `HOLD`, retry with backoff, inspect checker health | Checker / reference owner |
| **`OUTBOX_DELIVERY_FAILED`** | Safe retries, DLQ, verify destination ACK | Integration owner |
| **`DUPLICATED_BUSINESS_EFFECT`** | Halt publish; reconcile and compensate | Incident commander |
| **`CORRECTION_SEQUENCE_CONFLICT`** | Validate target, source version, approval | Business data owner |
| **`OPEN_WINDOW`** | Serve provisional tag; never mark final | Report owner |

### 12.6. Incident Runbook: Totals Inflated During Replay

**Symptom:** Daily amounts unexpectedly jump by 28,500 cents during a four-attempt replay while the manifest remains eight logical IDs.

1. Immediately **`HOLD` publication** and freeze source snapshots, inboxes, and consumer offsets.
2. Diff **`event_id` vs `attempt_id`**, inspect dedup TTLs and transaction/ACK gaps without deleting raw attempts.
3. Reconcile immutable source payloads against inbox ledgers and business effects.
4. Contrast 8 vs 12 counts and 62,000 vs 90,500 cents to pinpoint duplicated IDs.
5. Separate **exact duplicates** from **payload conflicts**; quarantine conflicts rather than auto-deduplicating.
6. Rebuild/reconcile daily facts from **accepted logical events** by `event_at`, issuing correction revisions and collecting consumer ACKs.
7. If external side effects ran twice, execute policy-approved compensating events under fresh IDs rather than ad-hoc reversals.
8. Add regression tests for crash-after-commit-pre-ACK, >TTL replays, concurrent claims, and altered payloads.
9. Record incident owner, impacted consumers, recovery timestamps, and evidence pointers.
10. Release only once source/identity/publication gates and approvals pass with full audit/communication.

### 12.7. Runbook: Event Arrives After Period Publication

**Symptom:** `EV007` (event day Nov 19) arrives on Nov 21, adding 4,000 cents to Nov 19.

1. Retain raw `event_at`, `accepted_at`, and source identity.
2. Validate against expected manifest or approved correction scope; never reject as duplicate merely because the date passed.
3. Run validity, conflict, and first-acceptance checks.
4. Update materialized event-day aggregates by **`event_at`**, not `received_at`.
5. Cut a **new report revision** carrying delta and `supersedes` pointers without mutating prior revision audits.
6. Reconcile downstream dashboards, warehouses, finance feeds, APIs, and caches under clear replacement/delta contracts plus ACKs.
7. Track **lateness age and correction frequency** against source SLAs.
8. If past allowed-lateness cutoffs, route to quarantine/side output per contract while **never claiming zero missing data** while events sit unprocessed.

### 12.8. When Is Changing the Closure Deadline Justified?

Moving closure from 02:00 to 04:00 UTC removes the `late-after-close` label from several events without changing actual `event_at` or `received_at`. That alters **the detection threshold**, not real ingestion latency. Require a new rule version, historical backtesting, stakeholder/SLO sign-off, and before/after reporting parity.

## 13. Monitoring Across All Six Data Quality Dimensions

| Dimension | Control Signal | Metric / Guard |
|---|---|---|
| **Completeness** | Expected logical IDs received per snapshot | matched expected IDs / expected IDs; missing/extra counts |
| **Validity** | Timestamps, currency, amounts, schemas, event types | invalid payload/attempt rate and raw reason codes |
| **Accuracy** | Amounts/`event_at` matching authoritative manifests | independent manifest/ledger payload parity |
| **Consistency** | Immutable payload per `event_id`; non-conflicting revisions/targets | conflict count, source revision consistency |
| **Uniqueness** | One accepted business effect per logical event | duplicate attempt count vs duplicate effect count |
| **Timeliness** | Lateness SLAs, window closure, correction aging | late-to-close rate, P95/P99 ingest lag, pending age |

**Never conflate raw attempt uniqueness with business-effect uniqueness.** Observing 12 attempts under at-least-once delivery is normal alongside 8 logical events and 8 business effects. **Never interpret falling late counts as improvement** if source coverage dropped or checkers stalled.

### 13.1. Metric Contract Specifying Numerators and Denominators

| Metric | Numerator / Denominator | Fixture Value |
|---|---|---:|
| **`SOURCE_COVERAGE`** | matched expected IDs / expected | 8/8 = 100% |
| **`DUPLICATE_ATTEMPT_RATE`** | exact redelivery attempts / all attempts | 4/12 ≈ 33.33% |
| **`LATE_UNIQUE_RATE`** | late first accepted events / accepted logical events | 3/8 = 37.5% |
| **`IDENTITY_CONFLICT_COUNT`** | conflicting attempts | 0 |
| **`INBOX_EFFECT_PARITY`** | inbox keys with exactly one effect / inbox keys | 8/8 |
| **`EFFECT_TOTAL_CENTS`** | sum of effects for `PAY-S1` USD scope | 62,000 |
| **`NAIVE_OVERCOUNT_CENTS`** | naive attempts sum − accepted effects | 28,500 |
| **`OPEN_WINDOW_COUNT`** | event days not yet past closure | 1 |
| **`CORRECTION_DELTA_CENTS`** | newly reconciled amount on closed windows | +10,000 (EV007 + EV006) |
| **`OUTBOX_PENDING`** | outbox intents not yet ACKed | Reflects actual ACK state; never assume 0 |
| **`NOT_RUN/ERROR_COUNT`** | missed checks / expected checks | 0 only after audit verifies checker execution |

**Caution:** **`+10,000 cents`** covers late additions into **two already-closed windows** since the initial checkpoint. `EV008` (**`+9,000 cents`**) belongs to an open window. Total growth from checkpoint to `PAY-S1` is **+19,000 cents**, of which only **10,000 cents** adjusts closed windows.

### 13.2. Priority Alerts

- Any event key presenting differing payloads or rising conflict counts.
- Missing/extra manifest IDs even when aggregate `COUNT`/`SUM` look unchanged.
- `source_final=false` coupled with any attempt to publish final outputs.
- `NOT_RUN`/`ERROR` checkers masquerading as zero defects.
- Replays beyond TTL inflating accepted/business effect counts.
- P95/P99 ingestion lag, late-after-close rates, or correction latencies breaching SLOs.
- Published reports altered in place without revision increments or approvals.
- Duplicate outbox messages, downstream DLQ spikes, or missing ACKs.
- Cross-currency, cross-tenant, or mismatched schema aggregations.
- Late arrivals silently dropped, degrading completeness.
- Watermarks stalled by idle partitions or source clock skew.
- Out-of-order adjustments targeting the same event/version.

### 13.3. Dashboards Must Maintain Three Separate Layers

**Data layer:** expected vs accepted IDs, invalid/conflicting attempts, event-time distributions, event-day totals, six-dimension DQ findings.

**Pipeline layer:** ingestion lag, duplicate attempts, inbox/effect parity, watermarks/cutoffs, retries, checker health, outbox backlogs.

**Business/release layer:** report revisions, correction deltas, impacted consumers, approvals, financial/auth blast radius, publication ACKs.

Showing “zero alerts” from an `OPEN` or `UNKNOWN` window misleads consumers into trusting incomplete outputs. Preserving explicit **`PROVISIONAL`/`HOLD`/`ERROR`** states is core to the product contract.

## 14. Practice Exercises

### Exercise 1 — Event Identity

In the fixture, `DL02` and `DL06` share `EV002`. How many **logical events** and **delivery attempts** do they create? Which composite key governs business idempotency?

### Exercise 2 — Attempt and Accepted Counts

Across the entire dataset, count total attempts, logical events, `ACCEPT_FIRST` rows, and exact redeliveries.

### Exercise 3 — Naive Revenue Overcount

Total accepted value is 620 USD. Four duplicate attempts carry 75, 50, 60, and 100 USD. Summing all attempts yields what total and what overcount inflation?

### Exercise 4 — Duplicate Rate

Compute the duplicate-attempt rate stating numerator and denominator. May `4/8` serve as that same metric?

### Exercise 5 — Late-to-Closed-Window

UTC windows close at 02:00 the day after the event day. Which events arrive late-to-closed-window and why?

### Exercise 6 — Ingestion SLA

Under an ingestion SLA of `received_at − event_at ≤ 2 hours`, which initial arrivals breach SLA? Does breaching ingestion SLA always imply late-after-window-close?

### Exercise 7 — Event Day Allocation

`EV006` occurs at Nov 20 23:20 and arrives Nov 21 05:00. Which event day receives it?

### Exercise 8 — Nov 19 Totals

Compute logical amount and unique count for Nov 19 from the manifest.

### Exercise 9 — Nov 20 Totals

Compute amount/count for Nov 20 and identify which event increased numbers after the checkpoint.

### Exercise 10 — Open Window

At `as_of` Nov 21 12:00, why must Nov 21's 90 USD never be released as `FINAL`?

### Exercise 11 — Checkpoint Prior to Late `EV006`/`EV007`

By Nov 20 23:59, how many first-accepted events and cents exist? Does `DL06` raise the figure?

### Exercise 12 — Reconciliation Deltas

Compute deltas for Nov 19, Nov 20, and Nov 21 from checkpoint to `PAY-S1` `as_of`. How much belongs to closed windows?

### Exercise 13 — `source_final` vs Window Closure

`PAY-S1` is finalized at 8 expected IDs while Nov 21 remains open. Do these two states contradict?

### Exercise 14 — Expected-ID Manifest

Why must expected sets never be generated via `SELECT DISTINCT event_id` over actual attempts?

### Exercise 15 — Missing Event

If `DL08` (`EV007`) fails to arrive, how do accepted amount and late counts shift? Which gate must block?

### Exercise 16 — Same `COUNT`, Swapped IDs

If `EV007` mutates into `EV999` with identical amount and timestamp, do accepted count and sum still match expectations? What check catches it?

### Exercise 17 — Matching ID, Altered Amount

`DL13` arrives as `EV003` carrying 99,900 cents instead of 12,500 cents. Is it an exact duplicate or valid correction? State the correct verdict and gate.

### Exercise 18 — Duplicate Redelivery vs Source Correction

An upstream wants to reduce `EV003` from 12,500 to 12,000 cents. May it resend `EV003` at 12,000 cents expecting last-arrival-wins?

### Exercise 19 — Correction Delta

Applying adjustment event `EV009` (`-500` cents) to Nov 20 produces what daily and hypothetical snapshot totals?

### Exercise 20 — Source Rule Maturity

If `source_final=false` while 8 accepted IDs match, may the source gate return `RECONCILED_SNAPSHOT`?

### Exercise 21 — Unexecuted Checker

If manifest or conflict classifiers haven't run, the violations table returns 0 rows. May the pipeline report `PASS`?

### Exercise 22 — Window Boundary

A Nov 19 event arrives at exact Nov 20 02:00:00 UTC. Under `received_at > window_close_at`, is it late? What about `02:00:00.001`?

### Exercise 23 — Ignoring Event Time

Grouping by `received_at` date instead of `event_at` date produces what totals for Nov 19, 20, and 21? Does the grand total shift?

### Exercise 24 — Payload Equality

Why must exact redeliveries compare `event_at`, `amount`, `currency`, `payload_version`, and immutable business columns while **excluding** `attempt_id` and `received_at`?

### Exercise 25 — Hash-Only Deduplication

Can an unversioned payload hash without schema/canonicalization tracking serve as sole proof of exact duplication?

### Exercise 26 — 24-Hour Dedup TTL

Which duplicate attempts arrive >24 hours after first receipt, risking reprocessing if inbox TTL expires early?

### Exercise 27 — Second Replay

After materializing 8 effects / 62,000 cents, replaying the identical snapshot against an intact durable inbox yields how many new claims/effects/outboxes?

### Exercise 28 — Pre-Commit Crash

A worker claims an event in a transaction and crashes before `COMMIT`. Upon retry, what happens, and why are pre-commit ACKs forbidden?

### Exercise 29 — Crash Post-Commit Pre-ACK

DB commits inbox/effect/outbox while the broker misses the ACK and redelivers. What must happen?

### Exercise 30 — Outbox Redelivery

Outbox message sends yet worker crashes prior to setting `SENT`. What prevents downstream consumers from double-granting or double-posting?

### Exercise 31 — Competing Consumers

Two workers race to claim `EV002`. Does a unique PK alone verify the losing worker's payload matched the winner's?

### Exercise 32 — Money Types

Why does the fixture use integer `long` cents instead of `double`? When mixing EUR/USD, may cents sum directly?

### Exercise 33 — At-Least-Once vs Exactly-Once

Explain how receiving 12 attempts still yields 8 business effects, and state the real scope boundaries of “exactly once”.

### Exercise 34 — Reproducing Point-in-Time History

How do you reproduce Nov 20's totals both before and after `EV006` arrived?

### Exercise 35 — Uniqueness vs Timeliness Metrics

Which dimensions/grains do `4 duplicates / 12 attempts` and `3 late / 8 events` belong to? Should they be added together?

### Exercise 36 — Six-Dimensional DQ

Name one check per dimension (completeness, validity, accuracy, consistency, uniqueness, timeliness) in `PAY-S1`.

### Exercise 37 — Invalid Timestamps

A delivery arrives with `received_at < event_at` due to clock skew or parser bugs. Should negative lag count as an ultra-fast `PASS`?

### Exercise 38 — Shifting Closure Windows

Changing closure from 02:00 to 04:00 UTC lowers late-after-close counts. Does that prove ingestion latency improved?

### Exercise 39 — Safe Correction Publication

Once Nov 19 published 22,500 cents and `EV007` arrives later, how must the correction publish so consumers avoid double-counting `EV007`?

### Exercise 40 — Production Capstone

Design `DATA_QUALITY` controls for billions of events spanning Kafka/Pulsar/CDC and lakes/warehouses with multi-day late arrivals, long backfills, multi-tenant/currency rules, outbox side effects, `UNKNOWN` references, lost partitions, and corrections. Detail contracts, SQL/Java pipelines, manifests, idempotency, immutable history, gates, alerting, rollbacks, and SLAs.

### Answers and Guidance

1. **2 delivery attempts yet 1 logical event `EV002`.** Business idempotency key is **`(tenant_id, source_id, event_id)`**; `attempt_id` audits individual deliveries.
2. **12 attempts, 8 logical events, 8 `ACCEPT_FIRST`, 4 `EXACT_REDELIVERY`.** Zero conflicts in the clean fixture.
3. Naive sum **620+75+50+60+100 = 905 USD**, inflation **285 USD = 28,500 cents**; true accepted business total stays **620 USD**.
4. Duplicate-attempt rate = **4/12 ≈ 33.33%**. Dividing `4/8 = 50%` measures duplicates per logical event, **violating the metric contract denominator**.
5. **`EV004`** (day 19, received Nov 20 06:00 > Nov 20 02:00), **`EV006`** (day 20, received Nov 21 05:00 > Nov 21 02:00), **`EV007`** (day 19, received Nov 21 05:30 > Nov 20 02:00).
6. **`EV004` lags 6h30m, `EV006` lags 5h40m, `EV007` lags 35h30m** past `event_at`. Here all three also fail closure, yet the two rules **are not mathematically equivalent**: near-boundary events or differing SLAs can fail one without failing the other.
7. **Nov 20 UTC event day.** Nov 21 belongs to ingestion arrival audit, never revenue allocation.
8. Nov 19 combines **`EV001` 100 + `EV002` 75 + `EV004` 50 + `EV007` 40 = 265 USD**, unique count **4**.
9. Nov 20 combines **`EV003` 125 + `EV005` 80 + `EV006` 60 = 265 USD**, unique count **3**. `EV006` arriving Nov 21 raised Nov 20 by **+60 USD**.
10. Nov 21 closes at **Nov 22 02:00 UTC**, after `evaluation_as_of` **Nov 21 12:00**. `EV008` (90 USD) stays **`PROVISIONAL`** since future Nov 21 events can still arrive.
11. **5 first events** (`EV001–EV005`) totaling **100+75+125+50+80 = 430 USD**. `DL06` duplicates `EV002`, adding **zero** events or cents.
12. Deltas: Nov 19 **+40 USD**, Nov 20 **+60 USD**, Nov 21 **+90 USD** (total +190). **+100 USD = 10,000 cents** adjusts closed windows; +90 USD enters the open window.
13. **No contradiction.** `PAY-S1 FINAL` certifies the 8-ID extract manifest was verified; Nov 21 stays `OPEN` per window-closure policy — two separate axes.
14. Deriving expected IDs from actuals **misses dropped events** and silent partitions, inflating coverage artificially. Manifests require independent origin/authority.
15. Accepted drops to **7 events / 580 USD**, late count drops to **2**. Gate locks at **`BLOCKED_MANIFEST_OR_PAYLOAD_MISMATCH`** rather than treating fewer late events as progress.
16. **Yes:** 8 accepted events and 620 USD look right while `EV007` vanished and `EV999` sneaked in. Compare **expected vs accepted keysets and field provenance**, not `COUNT`/`SUM` alone.
17. **No.** `DL13` emits **`CONFLICT_SAME_EVENT_ID`**, accepted stays **62,000 cents**, gate holds **`HOLD_IDENTITY_CONFLICT`**, and `DL13` quarantines.
18. **No.** Emit a distinct **`EV009 PAYMENT_ADJUSTMENT`** targeting `EV003` with delta `-500` cents in snapshot `PAY-S2` under approval/versioning; `EV003` stays immutable.
19. Post-correction: **Nov 19 = 265 USD**, **Nov 20 = 260 USD**, **Nov 21 = 90 USD**; total **615 USD = 61,500 cents** (Nov 21 remains provisional at `PAY-S1` `as_of`).
20. **No.** Gate stays **`HOLD_SOURCE_NOT_FINAL`** despite 8 observed IDs; finality requires trusted cutoff confirmation.
21. **No.** State is **`HOLD_CHECK_NOT_RUN` / `ERROR`**, never `PASS`; an expected check registry must expose skipped checks.
22. **Exact `02:00:00`** is on-time under `>`; **`02:00:00.001`** is late. The comparator forms part of the versioned rule contract.
23. Arrival-day grouping yields **Nov 19 = 175 USD, Nov 20 = 255 USD, Nov 21 = 190 USD** (grand total stays **620 USD**), corrupting true daily allocation 265/265/90.
24. `attempt_id`/`received_at` are **delivery metadata** expected to vary across retries. Immutable business fields include `event_at`, `amount`, `currency`, `version`, event type, and core domain attributes.
25. **No.** Raw hashes certify neither schema compatibility, collision freedom, nor source provenance; inspect canonical fields, source signatures, normalized payload versions, and secured digests.
26. **`DL06`** (`EV002` +30h55m), **`DL10`** (`EV004` +26h), **`DL12`** (`EV001` +49h50m). `DL11` is 4h. A 24h TTL risks forgetting three keys before replays arrive.
27. Replaying over durable inbox/effects yields **`0 newly_claimed`, `0 new_business_effects`, `0 new_outbox_intents`**; totals remain 8 effects / 62,000 cents.
28. An uncommitted transaction **rolls back**, allowing a clean retry to apply **one** valid effect. Pre-commit broker ACKs risk permanent data loss on crash.
29. Redelivery matching stored inbox payload classifies as exact duplicate with **zero incremental amounts/effects**, followed by broker ACK once durability confirms.
30. **Downstream consumer idempotency** keyed by stable `message_id` inside a processed-message ledger atomic with consumer effects; source-side outbox atomicity alone never prevents duplicate network deliveries.
31. **No.** Unique PK stops dual inserts without comparing payloads; losing workers must check full immutable payload equality against the durable inbox under proper locks/isolation and quarantine mismatches.
32. **Integer/`long` cents** prevent binary rounding drift via `Math.addExact` and `BigDecimal` formatting. Never sum USD+EUR raw cents; separate currencies or apply explicit versioned FX contracts.
33. At-least-once delivers 12 attempts while the business layer applies 8 unique logical keys once. “Exactly once” holds only **within the controlled effect/transaction scope**, never implying single broker transmission or network call.
34. Keep **`REPORT-R1` as-of Nov 20 23:59** (`event_day 20 = 205 USD`) and **`REPORT-R2` as-of Nov 21 12:00** (`event_day 20 = 265 USD`), pinned to snapshots, event IDs, policies, and revisions without overwriting `R1`.
35. **`4/12`** measures attempt-grain uniqueness/reliability; **`3/8`** measures logical-event timeliness. Never add ratios with differing denominators into one blended score.
36. **Completeness:** manifest ID parity; **Validity:** timestamps/amounts/currencies/schemas; **Accuracy:** authoritative manifest payload match; **Consistency:** immutable payload per key; **Uniqueness:** single business effect per logical key; **Timeliness:** `received − event`, late-after-close, correction lag.
37. **No.** `received_at < event_at` signals clock skew, timezone parsing errors, or invalid producer timestamps; flag **`INVALID_OR_SKEWED_TIMESTAMP`** before SLA evaluation instead of rewarding negative lag.
38. **No.** Moving closure shifts only the **`late-after-close` label**, leaving actual arrival lag unchanged; require rule versioning, backtests, and SLO sign-off.
39. Publish a **new `REPORT` revision** replacing Nov 19 (`225 → 265 USD`) OR an explicit `+40` correction under a **unique revision/event key** with `supersedes`/lineage and consumer ACKs — never emit both replacement and delta additively.
40. Architecture: immutable source snapshots; independent manifests per tenant/currency/window; scoped identity keys + versioned payload canonicalizers; schema/timestamp validation; first/duplicate/conflict routing; transactional inbox/effects/outbox; event-time aggregates with allowed-lateness/retraction/correction rules; `FINAL`/checker-inventory gates; provisional/`HOLD`/versioned reports + idempotent consumers; point-in-time `as_of` audits; drift monitors; long-horizon replay/backfill retention; IAM/encryption; six-dimension DQ metrics; chaos/mutation tests; incident runbooks; event-ID reconciliation and rollbacks.

## 15. Pre-Deployment Checklist

- [ ] Document **business goal**, consumers, financial stakes, and blast radius of double effects.
- [ ] Pin event grain, `event_id` scope, tenant/source/currency, and event type.
- [ ] Separate **`attempt_id`** from **logical `event_id`** and **report `revision_id`**.
- [ ] Define `event_at`/`received_at`/`processing_at`/`evaluation_as_of` with strict timezone contracts.
- [ ] Specify engine allowed lateness, window closures, and watermarks explicitly.
- [ ] Version **late-after-close** and **ingestion SLA** rules separately.
- [ ] Maintain **independent expected-ID manifests**, source inventories, and `FINAL` flags.
- [ ] Verify missing/extra ID parity rather than `COUNT`/`SUM` matches alone.
- [ ] Track transport duplicate attempts separately from logical event uniqueness.
- [ ] Catch **negative ingestion lag**, invalid event times, and future timestamps.
- [ ] Validate amounts, currencies, and schema versions without summing mixed units.
- [ ] Prohibit `NULL`, invalid rows, or `NOT_RUN`/`ERROR` checkers from reporting `PASS`.
- [ ] Enforce immutable event payloads with source versions and provenance.
- [ ] Version canonicalizers/payload digests rather than trusting unversioned hashes.
- [ ] Classify `ACCEPT_FIRST`, `EXACT_REDELIVERY`, and `CONFLICT_SAME_EVENT_ID`.
- [ ] Always **quarantine/`HOLD`** conflicting payloads sharing a single ID.
- [ ] Prohibit last-arrival-wins over immutable business events.
- [ ] Never use broker offsets or attempt tags as global idempotency keys.
- [ ] Never configure state TTLs shorter than the replay/backfill horizon without durable fallback.
- [ ] Back inboxes with durable uniqueness constraints and concurrent-claim protections.
- [ ] Commit inbox + business effect + outbox intent atomically in one transaction.
- [ ] Never ACK brokers prior to durable transaction commit.
- [ ] Test crash-before-commit and crash-after-commit-before-ACK recovery.
- [ ] Verify outbox retry safety and downstream idempotent consumption.
- [ ] Separate ingestion, business-effect, and publication idempotency tiers.
- [ ] Compute business aggregates strictly by **event day**, never arrival day.
- [ ] Verify fixture golden expectations: 8 logical IDs / 62,000 cents.
- [ ] Verify daily golden expectations: 26,500 / 26,500 / 9,000 cents.
- [ ] Verify expected 4 exact duplicates and 3 unique late events.
- [ ] Test pre-late-arrival partial checkpoint (43,000 cents).
- [ ] Test full-snapshot replay yields **0 new effects**.
- [ ] Test mutated payload under matching ID forces `HOLD`.
- [ ] Test dropped `EV007` triggers manifest mismatch.
- [ ] Test swapped `EV007 → EV999` catches mismatch despite identical count/sum.
- [ ] Test altered first arrival without duplicates still caught by manifest oracle.
- [ ] Verify 24h TTL inadequacy across `DL06`, `DL10`, and `DL12`.
- [ ] Test `>` vs `>=` at exact window closure boundary.
- [ ] Test timezone/day grouping and open-window provisional status.
- [ ] Test `source_final=false` and `checks_completed=false` (`HOLD`).
- [ ] Enforce metric contracts preserving exact numerators, denominators, and grains.
- [ ] Never label open windows `FINAL` without closure and proof.
- [ ] Define late-into-closed-window policy (side outputs vs corrections).
- [ ] Issue valid corrections under **new event IDs, targets, and delta/replacement semantics**.
- [ ] Keep corrections and report revisions immutable with `supersedes` and approvals.
- [ ] Never double-emit both replacements and additive deltas.
- [ ] Track consumer ACKs, idempotency keys, and replay reconciliation.
- [ ] Apply PII minimization, encrypted evidence vaults, and least privilege.
- [ ] Monitor metrics across all six `DATA_QUALITY` dimensions.
- [ ] Assign owners, SLAs, and runbooks for missing, conflicted, late, duplicated, and failed outbox events.
- [ ] Monitor idle partitions, latency percentiles, and correction aging.
- [ ] Document rollback/compensation procedures if external effects ever doubled.
- [ ] Enforce fail-closed source/checker/consumer gates prior to release.
- [ ] Never claim academic/production completion solely because synthetic golden assertions pass.

**Conclusion:** **Validating late-arriving data and replay idempotency** requires managing **event-time allocation, independent population manifests, stable logical identities, immutable payloads, transactional business effects, and versioned publication** simultaneously. Across the **8-event, 12-attempt** fixture, a sound pipeline accepts **62,000 cents** rather than the naive **90,500 cents**; **4 redeliveries trigger zero new effects**, while **3 late events** allocate cleanly to their true event days. Snapshot `PAY-S1` may contain all eight IDs while Nov 21 remains `OPEN`. Conflicting IDs must **`HOLD`**; valid adjustments require new IDs/revisions. PostgreSQL verifies manifests, transactions, and gates while Java 17 checks invariants; ultimately, **durable storage, release approvals, audits, consumer idempotency, and recovery runbooks** make idempotency an operational guarantee rather than a mere `COUNT DISTINCT`.
