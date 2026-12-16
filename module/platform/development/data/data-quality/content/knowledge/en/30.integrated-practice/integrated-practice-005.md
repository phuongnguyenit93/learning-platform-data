# Reconciling Orders, Payments, and Refunds

## Learning Objectives

After completing this integrated practice lesson, learners will be able to:

1. Identify the exact **grain** of orders, payment captures, refund requests, succeeded refunds, PSP/bank settlements, source events, and data deliveries.
2. Distinguish **authorized, captured, voided, refunded, and settled** states alongside order states; never treat a refund request or an uncaptured authorization as realized cash movement.
3. Establish **authoritative sources, as-of cutoffs, source snapshots, expected manifests, and event identities** so reconciliation remains reproducible under replays, duplicate deliveries, or future-effective events.
4. Formulate amount equations **order gross → captured → succeeded refunds → merchant net → fees → provider payout** separately by **minor units and currency**, without mixing currencies or applying arbitrary rounding.
5. Detect **capture shortfalls, over-refunds, orphan captures/refunds, refunds referencing the wrong capture, conflicting duplicate source events, currency mismatches, source gaps, and settlement variances**.
6. Author PostgreSQL combining **immutable raw deliveries, typed source manifests, set-based anti-joins, evidence-backed event deduplication, grain-isolated aggregations, full outer reconciliation, and DQ findings**.
7. Write an independent **Java 17** program over synthetic data reconciling by `(tenant, order_id, currency)`, verifying duplicate deliveries, guarding against arithmetic overflow, and emitting explainable quality states.
8. Apply all six dimensions — **completeness, validity, accuracy, consistency, uniqueness, and timeliness** — to a transactional pipeline beyond simple format validation.
9. Design **HARD/BUDGET/MONITOR** policies, quarantine, case handling, reconciliation evidence, pre-publication approvals, rollbacks, alerting, and discrepancy monitoring.
10. Self-verify using fixtures, mutation tests, SQL/Java exercises, business questions, and worked answer keys.

**Context:** This lesson belongs to the **Integrated Practice** chapter of **DATA_QUALITY**, where learners practice data profiling, rule/metric design, anomaly detection, defective-record handling, pipeline monitoring, and quality gating in **SQL/Java**. An order–payment–refund scenario introduces multi-source discrepancies that **remain invisible even when every individual table satisfies its schema**.

> **Core Principle:** A 100 USD order does **not** mean 100 USD was captured, nor does it mean the merchant received 100 USD. You must match **tenant, business identity, currency, time window, state, and version**; reconcile each source independently before aggregating at the exact target grain. Returning one SQL row per order still proves neither source-manifest completeness nor actual PSP/bank settlement confirmation.

**Fixture Boundaries:** All event IDs, cash flows, PSP feeds, snapshots, and timestamps in this lesson are **synthetic**, representing no real customer data. USD/VND figures illustrate minor units only; they perform no FX conversions and omit chargebacks/disputes, taxes, or multi-day delayed settlement schedules under specific PSP contracts. SQL/Java code serves educational practice; production release requires source authorities, payment-provider contracts, idempotent transactions, access controls, and formal financial controls.

## 1. Why Three-Source Reconciliation Is Harder Than Simple Addition

A single order may have **multiple captures** and **multiple refunds**. Joining all three tables directly produces:

```sql
-- ANTI-PATTERN: many-to-many fan-out for the same order.
SELECT
    o.order_id,
    SUM(c.amount_minor) AS captured,
    SUM(r.amount_minor) AS refunded
FROM orders AS o
LEFT JOIN captures AS c
  ON c.tenant_id=o.tenant_id
 AND c.order_id=o.order_id
LEFT JOIN refunds AS r
  ON r.tenant_id=o.tenant_id
 AND r.order_id=o.order_id
GROUP BY o.order_id;
```

If an order has **2 captures × 2 refunds**, the join creates **4 rows**. Every capture is counted twice; every refund is counted twice. Take order `A/O100` in our fixture:

| Grain | Events | Amount (USD minor units) |
| --- | --- | ---: |
| Order | `A/O100` | Gross **10,000** |
| Captures | `C100-1=6,000`, `C100-2=4,000` | **10,000** |
| Refunds | `R100-1=2,000`, `R100-2=1,000` | **3,000** |
| Merchant net | Captured − succeeded refunds | **7,000** |
| PSP fee | Provider report | **100** |
| Expected payout | Merchant net − fee | **6,900** |

A naive 2×2 join yields `SUM(capture)=20,000` and `SUM(refund)=6,000`; the resulting net 14,000 is double the true value even though every input row is valid. **Always aggregate independently at each grain** or apply set-based reconciliation prior to joining.

### 1.1. Grains to Document in the Data Contract

| Entity | Typical Source Key | Why Not Mix |
| --- | --- | --- |
| Order state | `(tenant_id, order_id, source_version)` | An order transitions across versions over time |
| Capture business event | `(tenant_id, capture_event_id)` | One order may have multiple captures |
| Capture delivery attempt | `delivery_id` | One event can be delivered multiple times |
| Refund business event | `(tenant_id, refund_event_id)` | One capture/order may have multiple refunds |
| Refund delivery attempt | `delivery_id` | Retries may resend the same refund event |
| Provider settlement line | `(provider, settlement_event_id)` | May carry separate fees, adjustments, or lag |
| Source manifest membership | `(run_id, stream, event_id)` | Declares **which events ought to exist** |
| Reconciliation output | `(run_id, tenant_id, order_id, currency)` | Each currency/order requires an independent verdict |
| DQ finding | `(run, rule, source event/key, version)` | Never multiply findings by retry count |

### 1.2. Separating Cash Flows from Transaction Lifecycle States

```mermaid
flowchart TD
  A["Order accepted — gross amount"] --> B["Payment authorization"]
  B --> C["One or more successful captures"]
  C --> D["One or more succeeded refunds"]
  C --> E["PSP fees / net payable"]
  D --> E
  E --> F["PSP settlement statement"]
  F --> G["Bank credit / payout confirmation"]
  H["Raw source events + independent manifest"] --> I["Event dedup + state/as-of checks"]
  C --> I
  D --> I
  F --> I
  I --> J["Reconcile by tenant/order/currency"]
  J --> K{"Critical DQ gate"}
  K -->|"Violation or unknown"| L["Hold + incident + evidence"]
  K -->|"Eligible"| M["Approval + versioned publication"]
```

**Authorization** merely reserves funds — it is **not a completed capture**; a `REQUESTED` refund is not a `SUCCEEDED` refund; a PSP statement does not automatically equal cash received in the bank due to settlement lags, chargebacks, billing currencies, reserves, fees, or payout batching. This lesson's contract **assumes** one provider settlement line per order evaluated at the same as-of cutoff; production requires provider-specific adapters.

## 2. Currency Units and Signs Must Be Right from the Start

### 2.1. Minor Units, Never Floating-Point

`amount_minor=10000, currency='USD'` represents **100.00 USD** when the contract defines exponent 2. `amount_minor=120000, currency='VND'` represents **120,000 VND** under exponent 0. Identical raw integers carry **completely different units and purchasing power**; you can never `SUM` USD and VND together.

```text
USD:
  amount_minor=10000; exponent=2 -> 100.00 USD

VND:
  amount_minor=120000; exponent=0 -> 120000 VND

NOT VALID:
  10000 USD minor + 120000 VND minor
  -> "130000 revenue"
```

In Java, use `long` or `BigDecimal` paired with **currency+scale**, overflow checks, and explicit rounding policy. In PostgreSQL, use `BIGINT/NUMERIC` per schema, enforce range checks, and convert currencies only when an authoritative FX contract/reference requires it. Never use `double` for money and treat approximate equality as exact.

### 2.2. Sign Conventions for Refunds, Fees, and Payouts

In this fixture, `capture.amount_minor` and `refund.amount_minor` are both **positive**, because transaction type determines cash direction:

\[
\begin{aligned}
C_o &= \sum \text{CAPTURED amount}_{o}\\
R_o &= \sum \text{SUCCEEDED refund amount}_{o}\\
N_o &= C_o-R_o\\
P_o^\text{expected} &= N_o - F_o\\
\Delta_o &= P_o^\text{reported}-P_o^\text{expected}
\end{aligned}
\]

Here \(F_o\) is the **same-currency fee** reported by the provider; \(\Delta_o\) is the variance, **not revenue**. If an upstream system emits negative refund amounts, normalize via a **versioned source contract**; never blindly negate an already negative amount into a double-negative.

### 2.3. Never “Fix” Over-Refunds by Clamping Net to Zero

If capture is 4,000 and succeeded refund is 4,500, the accurate arithmetic for observed events is `net=-500`. Applying `GREATEST(0, net)` inside the **core reconciliation ledger** conceals the 500 over-refund. A provider statement may report payout 0, yet the ledger must preserve **expected raw net=-500, provider payout=0, variance=+500** and check whether the source or PSP contract reflects another adjustment.

## 3. Time Windows and Sources of Truth

### 3.1. Three Timestamps to Retain

| Timestamp | Role |
| --- | --- |
| `effective_at` | Business timestamp when capture/refund/settlement takes effect |
| `received_at` | Ingestion timestamp when the delivery physically arrived |
| `evaluation_as_of` | Assessment cutoff timestamp tied to a pinned source snapshot |

For replayability, also capture `source_event_at`, `source_revision`, and `source_snapshot_version` if supplied by the provider. An event may be **late-arriving** (received after event time) or **future-effective** (effective after cutoff even though already received); the two cases behave differently.

### 3.2. Fixture Uses a Deterministic As-Of Cutoff

```text
run_id: RECON-20261210-1200
evaluation_as_of: 2026-12-10T12:00:00Z
source_snapshot_ref: synthetic:psp-order-snapshot-v1
policy_version: recon-demo-v1
currency handling: USD 2 decimals, VND 0 decimals
source manifest expected: 31 unique event identities
physical delivered source rows: 33 (2 identical retries)
```

Refund `R106-1` has already been received, yet `effective_at=2026-12-11T00:00:00Z` lies **after cutoff**. It stays in raw inventory and must **not** reduce payout on the December 10 snapshot. Re-evaluating on December 11 requires opening a new run/snapshot with refreshed sources rather than mutating historical decisions in place.

### 3.3. A “Correct” Outcome Demands Multiple Proofs

Before reconciling:

1. Freeze separate **source manifests** for orders, captures, refunds, and settlements.
2. Reconcile **expected↔observed** event identities; never derive expected sets from observed rows.
3. Distinguish **identical-payload** delivery retries from **reused event IDs carrying conflicting payloads**.
4. Select only source events whose state and effective timestamp are **eligible at as-of**.
5. Validate tenant/order/refund capture references, currency matching, and amount bounds.
6. Compute totals via **distinct event grain → order-grain aggregation**.
7. Cross-check provider payout/fee lines and source ledgers rather than total sums alone.
8. Bind outcomes to expected populations, policy/rule versions, and approval authority.

**Fewer output rows than input rows never proves completion**, because mislinked captures/refunds may have been silently dropped by joins. On error or missing evidence, emit `BLOCK`/`UNASSESSED`, never declaring exact PASS.

## 4. Eight-Order Fixture Across Two Tenants

### 4.1. Orders

| Tenant | Order | Currency | Gross minor | State at Snapshot | Expectation |
| --- | --- | --- | ---: | --- | --- |
| A | O100 | USD | 10,000 | PARTIALLY_REFUNDED | Fully captured, refunded 3,000 |
| A | O101 | USD | 6,000 | REFUNDED | Captured 6,000, fully refunded |
| A | O102 | VND | 120,000 | PARTIALLY_REFUNDED | Fully captured, refunded 40,000 |
| A | O103 | USD | 8,000 | PAID | Only 5,000 captured ⇒ shortfall 3,000 |
| A | O104 | USD | 5,000 | CANCELLED | Zero capture, zero refund |
| A | O105 | USD | 4,000 | PARTIALLY_REFUNDED | Captured 4,000, refunded 4,500 ⇒ over 500 |
| A | O106 | USD | 3,000 | PAID | Refund 500 effective next day |
| B | O100 | USD | 15,000 | PAID | **Different tenant** — do not merge with A/O100 |

Sharing `O100` across tenant A and tenant B is **intentional**: the true business key is `(tenant_id, order_id)`, not a globally unique `order_id`. Amounts are exact integer minor units, never converted values.

### 4.2. Captures: Multi-Capture Order, One Retry, and One Orphan

| Capture event | Tenant/order | Currency | Amount | Deliveries | Meaning |
| --- | --- | --- | ---: | ---: | --- |
| C100-1 | A/O100 | USD | 6,000 | **2** | Exact retry; count once as business event |
| C100-2 | A/O100 | USD | 4,000 | 1 | Second capture on same order |
| C101-1 | A/O101 | USD | 6,000 | 1 | Fully captured |
| C102-1 | A/O102 | VND | 120,000 | 1 | Fully captured |
| C103-1 | A/O103 | USD | 5,000 | 1 | Short 3,000 vs gross |
| C105-1 | A/O105 | USD | 4,000 | 1 | Has over-refund |
| C106-1 | A/O106 | USD | 3,000 | 1 | Future refund excluded |
| CB100-1 | B/O100 | USD | 15,000 | 1 | Same raw order ID as A/O100 |
| CX999-1 | **A/O999 missing** | USD | 900 | 1 | **Orphan capture** |

Total: **9 capture event IDs, 10 deliveries**, comprising **8 captures** attached to valid orders and **1 orphan**. Total valid-order captured USD is **43,000 minor units**; including the orphan would produce **43,900** — never silently fold 900 into order revenue.

### 4.3. Refunds: Partial, Full, Retried, and Future-Effective

| Refund event | Tenant/order | Capture reference | Currency | Amount | Deliveries | Effective At |
| --- | --- | --- | --- | ---: | ---: | --- |
| R100-1 | A/O100 | C100-1 | USD | 2,000 | 1 | ≤ as-of |
| R100-2 | A/O100 | C100-2 | USD | 1,000 | 1 | ≤ as-of |
| R101-1 | A/O101 | C101-1 | USD | 6,000 | 1 | ≤ as-of |
| R102-1 | A/O102 | C102-1 | VND | 20,000 | **2** | ≤ as-of |
| R102-2 | A/O102 | C102-1 | VND | 20,000 | 1 | ≤ as-of |
| R105-1 | A/O105 | C105-1 | USD | 4,500 | 1 | ≤ as-of, **over-refund** |
| R106-1 | A/O106 | C106-1 | USD | 500 | 1 | **2026-12-11 00:00 UTC** |

Total: **7 unique refund IDs, 8 deliveries**. At cutoff, only **6 unique succeeded refunds** are eligible financially, totaling USD **13,500** and VND **40,000** minor units. Redelivering `R102-1` creates no extra refund; `R106-1` is not deducted in this snapshot.

### 4.4. Provider Statements

The fixture assumes one settlement line per reconcilable order, all denominated in the order's **exact currency**. `Fee` is positive and deducted from payout:

| Tenant/order | Currency | PSP fee | PSP payout | Interpretation |
| --- | --- | ---: | ---: | --- |
| A/O100 | USD | 100 | 6,900 | 10,000 − 3,000 − 100 |
| A/O101 | USD | 0 | 0 | Fully refunded |
| A/O102 | VND | 800 | 79,200 | 120,000 − 40,000 − 800 |
| A/O103 | USD | 50 | 4,950 | Matches 5,000 capture, **yet short vs gross** |
| A/O105 | USD | 0 | **0** | Expected −500, variance +500 |
| A/O106 | USD | 30 | 2,970 | Future refund excluded |
| B/O100 | USD | 150 | 14,850 | Independent tenant |

CANCELLED `A/O104` has no settlement line; **this is permitted in the fixture** because zero cash moved and expected payout = 0. In production, merchant payouts often span batches and varied fee types rather than 1-to-1 per order, requiring dedicated grain adapters and cross-batch reconciliation.

### 4.5. Target Reconciliation Output

| Tenant/order | Gross | Captured | Succeeded refunds | Net | Fee | Expected payout | PSP reported | Variance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| A/O100 USD | 10,000 | 10,000 | 3,000 | 7,000 | 100 | 6,900 | 6,900 | 0 |
| A/O101 USD | 6,000 | 6,000 | 6,000 | 0 | 0 | 0 | 0 | 0 |
| A/O102 VND | 120,000 | 120,000 | 40,000 | 80,000 | 800 | 79,200 | 79,200 | 0 |
| A/O103 USD | 8,000 | **5,000** | 0 | 5,000 | 50 | 4,950 | 4,950 | 0 |
| A/O104 USD | 5,000 | 0 | 0 | 0 | 0 | 0 | 0 (no line) | 0 |
| A/O105 USD | 4,000 | 4,000 | **4,500** | **−500** | 0 | **−500** | **0** | **+500** |
| A/O106 USD | 3,000 | 3,000 | 0 | 3,000 | 30 | 2,970 | 2,970 | 0 |
| B/O100 USD | 15,000 | 15,000 | 0 | 15,000 | 150 | 14,850 | 14,850 | 0 |

**Three independent issues require reporting**: (1) `A/O103` capture shortfall of 3,000, (2) `A/O105` over-refund of 500 accompanied by settlement variance +500, and (3) `A/O999` orphan capture of 900. **Currency-level net totals** are computed only after grain reconciliation, and all three defects still trigger HARD gates even if aggregate cash flows happen to offset.

## 5. Classifying Authoritative Sources and Events

| Question | Assumed Authoritative Source | Never Infer From |
| --- | --- | --- |
| Order gross/status/version? | Order service snapshot/ledger | PSP payout |
| Did capture succeed? | PSP capture event/settlement reference | Authorization or scheduler row |
| Was refund executed? | PSP `SUCCEEDED` refund event | `REQUESTED` refund or support ticket |
| Which capture does refund hit? | Authoritative `capture_event_id` on refund event | Shared order ID alone |
| Fees and payout? | PSP settlement statement | Order gross or order UI |
| Did cash hit the bank? | Bank credit statement/ledger | PSP statement alone |
| Which inputs must exist? | Source producer manifest/IDs | Received inputs themselves |
| Is release permitted? | DQ gate + matching versioned approval | Query returning 8 rows |

A `refund_state='SUCCEEDED'` event may arrive across multiple deliveries; **business event identity** remains invariant under retry. PSP adjustments and chargebacks require separate event types rather than folding into `REFUND` or the fixture's simplified payout formula.

## 6. Designing the SQL Data Layer for Practice

The following PostgreSQL statements use dedicated `dq_ip_*` tables. Run them sequentially in a **sandbox environment**, never against live financial databases. This schema models a single pre-frozen run; production requires versioned ledgers, authentication/signatures, permissions, and detailed source contracts.

### 6.1. Run and Independent Manifest

```sql
CREATE TABLE dq_ip_runs (
    run_id               TEXT PRIMARY KEY,
    evaluation_as_of     TIMESTAMPTZ NOT NULL,
    source_snapshot_ref  TEXT NOT NULL,
    policy_version       TEXT NOT NULL,
    manifest_verified    BOOLEAN NOT NULL,
    source_finalized     BOOLEAN NOT NULL
);

INSERT INTO dq_ip_runs VALUES (
    'RECON-20261210-1200',
    TIMESTAMPTZ '2026-12-10 12:00:00+00',
    'synthetic:psp-order-snapshot-v1',
    'recon-demo-v1',
    TRUE,TRUE
);

CREATE TABLE dq_ip_expected_events (
    run_id          TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    stream_name     TEXT NOT NULL
        CHECK (stream_name IN (
            'ORDER','CAPTURE','REFUND','SETTLEMENT'
        )),
    tenant_id       TEXT NOT NULL,
    event_id        TEXT NOT NULL,
    manifest_ref    TEXT NOT NULL,
    PRIMARY KEY (
        run_id,stream_name,tenant_id,event_id
    )
);
```

**Important:** `manifest_verified=TRUE` is a **synthetic fixture assumption**, not cryptographic verification. For a production gate to hold weight, expected events must originate from an **authority independent** of observed deliveries; if the source manifest is absent, report `UNASSESSED` rather than setting `expected = observed`.

### 6.2. Order State Snapshot Table

```sql
CREATE TABLE dq_ip_orders (
    run_id          TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    source_event_id TEXT NOT NULL,
    tenant_id       TEXT NOT NULL,
    order_id        TEXT NOT NULL,
    currency        TEXT NOT NULL
        CHECK (currency IN ('USD','VND')),
    gross_minor     BIGINT NOT NULL
        CHECK (gross_minor>0),
    order_state     TEXT NOT NULL
        CHECK (order_state IN (
            'PAID','PARTIALLY_REFUNDED',
            'REFUNDED','CANCELLED'
        )),
    state_as_of     TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,tenant_id,order_id),
    UNIQUE (run_id,tenant_id,source_event_id)
);
```

The primary key `(run_id, tenant_id, order_id)` reflects **a selected snapshot state in this fixture**. Production systems must preserve immutable event histories, handle order-state revisions and tombstones, and avoid overwriting raw order history purely to maintain a one-row projection.

### 6.3. Capture Deliveries Preserving Redeliveries

```sql
CREATE TABLE dq_ip_capture_deliveries (
    run_id           TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    delivery_id      TEXT NOT NULL,
    capture_event_id TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    currency         TEXT NOT NULL,
    amount_minor     BIGINT NOT NULL,
    capture_state    TEXT NOT NULL,
    effective_at     TIMESTAMPTZ NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL,
    payload_sig      TEXT NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);
```

`capture_event_id` is **not** a unique key on deliveries: the provider may send **the same event twice**. Business-event uniqueness and payload consistency are verified in the **dedup audit view** before summing funds.

### 6.4. Refund Deliveries Linked to Capture Events

```sql
CREATE TABLE dq_ip_refund_deliveries (
    run_id           TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    delivery_id      TEXT NOT NULL,
    refund_event_id  TEXT NOT NULL,
    capture_event_id TEXT NOT NULL,
    tenant_id        TEXT NOT NULL,
    order_id         TEXT NOT NULL,
    currency         TEXT NOT NULL,
    amount_minor     BIGINT NOT NULL,
    refund_state     TEXT NOT NULL,
    effective_at     TIMESTAMPTZ NOT NULL,
    received_at      TIMESTAMPTZ NOT NULL,
    payload_sig      TEXT NOT NULL,
    PRIMARY KEY (run_id,delivery_id)
);
```

Refund and capture source IDs occupy **distinct namespaces**; distinguish them via `(run, tenant, stream, event_id)`. If `capture_event_id` points incorrectly, treat it as a **referential integrity** failure rather than silently rebinding to another capture on the same order.

### 6.5. Provider Settlement Lines

```sql
CREATE TABLE dq_ip_settlements (
    run_id              TEXT NOT NULL
        REFERENCES dq_ip_runs(run_id),
    settlement_event_id TEXT NOT NULL,
    tenant_id           TEXT NOT NULL,
    order_id            TEXT NOT NULL,
    currency            TEXT NOT NULL,
    fee_minor           BIGINT NOT NULL
        CHECK (fee_minor>=0),
    payout_minor        BIGINT NOT NULL,
    settlement_state    TEXT NOT NULL,
    effective_at        TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (run_id,tenant_id,settlement_event_id)
);
```

`payout_minor` permits 0 or negative figures in the fixture because **adjustments can exist** in provider feeds, though negative values are not automatically valid without provider contracts and bank ledgers. `fee_minor` is positive and subtracted from merchant net without double counting.

## 7. Loading Eight Orders and Capture Deliveries

### 7.1. Orders

```sql
INSERT INTO dq_ip_orders (
    run_id,source_event_id,
    tenant_id,order_id,currency,gross_minor,
    order_state,state_as_of
) VALUES
('RECON-20261210-1200','O-A100',
 'A','O100','USD',10000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A101',
 'A','O101','USD',6000,'REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A102',
 'A','O102','VND',120000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A103',
 'A','O103','USD',8000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A104',
 'A','O104','USD',5000,'CANCELLED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A105',
 'A','O105','USD',4000,'PARTIALLY_REFUNDED',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-A106',
 'A','O106','USD',3000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00'),
('RECON-20261210-1200','O-B100',
 'B','O100','USD',15000,'PAID',
 TIMESTAMPTZ '2026-12-10 10:00:00+00');
```

### 7.2. Captures and `C100-1` Retry

```sql
INSERT INTO dq_ip_capture_deliveries (
    run_id,delivery_id,capture_event_id,
    tenant_id,order_id,currency,amount_minor,
    capture_state,effective_at,received_at,payload_sig
) VALUES
('RECON-20261210-1200','CD-01','C100-1',
 'A','O100','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1001'),
('RECON-20261210-1200','CD-02','C100-1',
 'A','O100','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:00:00+00',
 TIMESTAMPTZ '2026-12-10 08:30:00+00','pc1001'),
('RECON-20261210-1200','CD-03','C100-2',
 'A','O100','USD',4000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:05:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1002'),
('RECON-20261210-1200','CD-04','C101-1',
 'A','O101','USD',6000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1011'),
('RECON-20261210-1200','CD-05','C102-1',
 'A','O102','VND',120000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1021'),
('RECON-20261210-1200','CD-06','C103-1',
 'A','O103','USD',5000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1031'),
('RECON-20261210-1200','CD-07','C105-1',
 'A','O105','USD',4000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1051'),
('RECON-20261210-1200','CD-08','C106-1',
 'A','O106','USD',3000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pc1061'),
('RECON-20261210-1200','CD-09','CB100-1',
 'B','O100','USD',15000,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pcb1001'),
('RECON-20261210-1200','CD-10','CX999-1',
 'A','O999','USD',900,'CAPTURED',
 TIMESTAMPTZ '2026-12-09 09:10:00+00',
 TIMESTAMPTZ '2026-12-10 08:00:00+00','pcx9991');
```

`CD-01` and `CD-02` share identical **capture_event_id, tenant, currency, amount, state, effective time, and payload signature**; only delivery identity and `received_at` differ. Therefore they represent **two deliveries of one business event**, not two separate charges. Conversely, if signatures or amounts diverge, flag **`EVENT_ID_CONTENT_CONFLICT`** instead of picking an arbitrary `ROW_NUMBER=1` row to publish.

## 8. Loading Refunds, Settlements, and Expected Source Manifest

### 8.1. Refunds with One Delivery Retry and One Future-Effective Event

```sql
INSERT INTO dq_ip_refund_deliveries (
    run_id,delivery_id,refund_event_id,
    capture_event_id,tenant_id,order_id,
    currency,amount_minor,refund_state,
    effective_at,received_at,payload_sig
) VALUES
('RECON-20261210-1200','RD-01','R100-1',
 'C100-1','A','O100','USD',2000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1001'),
('RECON-20261210-1200','RD-02','R100-2',
 'C100-2','A','O100','USD',1000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1002'),
('RECON-20261210-1200','RD-03','R101-1',
 'C101-1','A','O101','USD',6000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1011'),
('RECON-20261210-1200','RD-04','R102-1',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1021'),
('RECON-20261210-1200','RD-05','R102-1',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:00:00+00',
 TIMESTAMPTZ '2026-12-10 09:20:00+00','pr1021'),
('RECON-20261210-1200','RD-06','R102-2',
 'C102-1','A','O102','VND',20000,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:10:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1022'),
('RECON-20261210-1200','RD-07','R105-1',
 'C105-1','A','O105','USD',4500,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-09 10:10:00+00',
 TIMESTAMPTZ '2026-12-10 09:00:00+00','pr1051'),
('RECON-20261210-1200','RD-08','R106-1',
 'C106-1','A','O106','USD',500,'SUCCEEDED',
 TIMESTAMPTZ '2026-12-11 00:00:00+00',
 TIMESTAMPTZ '2026-12-10 11:00:00+00','pr1061');
```

Refund `R106-1` **arrived before cutoff yet takes effect after cutoff**. It belongs in the manifest and raw evidence, but not in the financial rollup as of `2026-12-10T12:00Z`. Do not call this “late arriving”: it is **future-effective**, distinct from late ingestion of an already-effective event.

### 8.2. Provider Settlement Lines

```sql
INSERT INTO dq_ip_settlements (
    run_id,settlement_event_id,tenant_id,order_id,
    currency,fee_minor,payout_minor,
    settlement_state,effective_at
) VALUES
('RECON-20261210-1200','S100','A','O100',
 'USD',100,6900,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S101','A','O101',
 'USD',0,0,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S102','A','O102',
 'VND',800,79200,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S103','A','O103',
 'USD',50,4950,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S105','A','O105',
 'USD',0,0,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','S106','A','O106',
 'USD',30,2970,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00'),
('RECON-20261210-1200','SB100','B','O100',
 'USD',150,14850,'SETTLED',
 TIMESTAMPTZ '2026-12-10 09:00:00+00');
```

### 8.3. Independent Manifest of 31 Business Source Events

In practice, **declare expected events from an independent specification**, **never** via `INSERT ... SELECT FROM observed`:

```sql
INSERT INTO dq_ip_expected_events (
    run_id,stream_name,tenant_id,event_id,manifest_ref
)
SELECT
    'RECON-20261210-1200',v.stream_name,
    v.tenant_id,v.event_id,'synthetic:manifest-v1'
FROM (VALUES
    ('ORDER','A','O-A100'),
    ('ORDER','A','O-A101'),
    ('ORDER','A','O-A102'),
    ('ORDER','A','O-A103'),
    ('ORDER','A','O-A104'),
    ('ORDER','A','O-A105'),
    ('ORDER','A','O-A106'),
    ('ORDER','B','O-B100'),
    ('CAPTURE','A','C100-1'),
    ('CAPTURE','A','C100-2'),
    ('CAPTURE','A','C101-1'),
    ('CAPTURE','A','C102-1'),
    ('CAPTURE','A','C103-1'),
    ('CAPTURE','A','C105-1'),
    ('CAPTURE','A','C106-1'),
    ('CAPTURE','B','CB100-1'),
    ('CAPTURE','A','CX999-1'),
    ('REFUND','A','R100-1'),
    ('REFUND','A','R100-2'),
    ('REFUND','A','R101-1'),
    ('REFUND','A','R102-1'),
    ('REFUND','A','R102-2'),
    ('REFUND','A','R105-1'),
    ('REFUND','A','R106-1'),
    ('SETTLEMENT','A','S100'),
    ('SETTLEMENT','A','S101'),
    ('SETTLEMENT','A','S102'),
    ('SETTLEMENT','A','S103'),
    ('SETTLEMENT','A','S105'),
    ('SETTLEMENT','A','S106'),
    ('SETTLEMENT','B','SB100')
) AS v(stream_name,tenant_id,event_id);
```

### 8.4. Initial Count Checks

```sql
SELECT 'ORDER' AS source,COUNT(*) AS physical_rows
FROM dq_ip_orders
UNION ALL
SELECT 'CAPTURE',COUNT(*) FROM dq_ip_capture_deliveries
UNION ALL
SELECT 'REFUND',COUNT(*) FROM dq_ip_refund_deliveries
UNION ALL
SELECT 'SETTLEMENT',COUNT(*) FROM dq_ip_settlements;
```

Expected: `ORDER=8, CAPTURE=10, REFUND=8, SETTLEMENT=7`, totaling **33 physical source rows/deliveries**. The manifest holds **8+9+7+7 = 31 unique source event identities**. The two extra physical rows are content-verified **exact retries**, **not new financial movements**.

## 9. Two-Way Manifest Reconciliation Prior to Computing Money

### 9.1. Unifying Observed Source Identities

```sql
CREATE VIEW dq_ip_observed_events AS
SELECT
    run_id,'ORDER'::TEXT AS stream_name,
    tenant_id,source_event_id AS event_id
FROM dq_ip_orders
UNION ALL
SELECT run_id,'CAPTURE'::TEXT,
       tenant_id,capture_event_id
FROM dq_ip_capture_deliveries
UNION ALL
SELECT run_id,'REFUND'::TEXT,
       tenant_id,refund_event_id
FROM dq_ip_refund_deliveries
UNION ALL
SELECT run_id,'SETTLEMENT'::TEXT,
       tenant_id,settlement_event_id
FROM dq_ip_settlements;
```

This is a **physical observation inventory** that preserves redeliveries. To check **manifest membership**, apply `SELECT DISTINCT` over `(run, stream, tenant, event)`; to detect duplicate payload conflicts, run the event audit in the next section. Both steps are **distinct** and equally mandatory.

### 9.2. Expected → Observed and Observed → Expected

```sql
-- Missing expected source identities:
WITH observed_keys AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    e.stream_name,e.tenant_id,e.event_id
FROM dq_ip_expected_events AS e
LEFT JOIN observed_keys AS o
  ON o.run_id=e.run_id
 AND o.stream_name=e.stream_name
 AND o.tenant_id=e.tenant_id
 AND o.event_id=e.event_id
WHERE e.run_id='RECON-20261210-1200'
  AND o.event_id IS NULL;
```

```sql
-- Unexpected observed source identities:
WITH observed_keys AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    o.stream_name,o.tenant_id,o.event_id
FROM observed_keys AS o
LEFT JOIN dq_ip_expected_events AS e
  ON e.run_id=o.run_id
 AND e.stream_name=o.stream_name
 AND e.tenant_id=o.tenant_id
 AND e.event_id=o.event_id
WHERE o.run_id='RECON-20261210-1200'
  AND e.event_id IS NULL;
```

**Expected:** both queries return **0 rows**. This proves **observed event identity sets match the synthetic manifest**; it does **not** prove order–capture relationships are valid. `CX999-1` appears in the manifest (the PSP genuinely emitted it), yet **order O999 does not exist**, leaving it an **orphan capture**. Source completeness and referential integrity are **two separate DQ dimensions**.

### 9.3. One Coverage Row per Run

```sql
CREATE VIEW dq_ip_source_coverage AS
WITH expected AS (
    SELECT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_expected_events
),
observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
),
frame AS (
    SELECT
        r.run_id,
        (SELECT COUNT(*) FROM expected e
         WHERE e.run_id=r.run_id) AS expected_event_n,
        (SELECT COUNT(*) FROM observed o
         WHERE o.run_id=r.run_id) AS observed_event_n,
        (SELECT COUNT(*) FROM expected e
         LEFT JOIN observed o
           ON o.run_id=e.run_id
          AND o.stream_name=e.stream_name
          AND o.tenant_id=e.tenant_id
          AND o.event_id=e.event_id
         WHERE e.run_id=r.run_id
           AND o.event_id IS NULL) AS missing_event_n,
        (SELECT COUNT(*) FROM observed o
         LEFT JOIN expected e
           ON e.run_id=o.run_id
          AND e.stream_name=o.stream_name
          AND e.tenant_id=o.tenant_id
          AND e.event_id=o.event_id
         WHERE o.run_id=r.run_id
           AND e.event_id IS NULL) AS unexpected_event_n
    FROM dq_ip_runs r
)
SELECT
    r.run_id,r.manifest_verified,r.source_finalized,
    f.expected_event_n,f.observed_event_n,
    f.missing_event_n,f.unexpected_event_n,
    CASE
        WHEN NOT r.manifest_verified
          OR NOT r.source_finalized
          OR f.expected_event_n=0
            THEN 'UNASSESSED_SOURCE_FRAME'
        WHEN f.missing_event_n>0
          OR f.unexpected_event_n>0
            THEN 'SOURCE_IDENTITY_MISMATCH'
        ELSE 'SOURCE_IDENTITY_SETS_MATCHED'
    END AS source_coverage_state
FROM dq_ip_runs AS r
JOIN frame AS f ON f.run_id=r.run_id;
```

**Expected:** `expected_event_n=31`, `observed_event_n=31`, `missing_event_n=0`, `unexpected_event_n=0`. Because the view is **anchored on `dq_ip_runs`**, an empty observation set still flags missing events rather than returning “zero errors”. Legitimate empty batches require an authoritative `declared_zero` manifest and a dedicated policy branch; **never** auto-PASS when `expected_event_n=0`.

## 10. Distinguishing Exact Retries from Conflicting Reused Event IDs

### 10.1. Capture Event Audit: Inspect Full Content, Not Just Counts

```sql
CREATE VIEW dq_ip_capture_event_audit AS
WITH within_run AS (
    SELECT d.*
    FROM dq_ip_capture_deliveries AS d
    JOIN dq_ip_runs AS r ON r.run_id=d.run_id
    WHERE d.received_at<=r.evaluation_as_of
),
grouped AS (
    SELECT
        run_id,tenant_id,capture_event_id,
        COUNT(*) AS delivery_n,
        COUNT(DISTINCT ROW(
            order_id,currency,amount_minor,capture_state,
            effective_at,payload_sig
        )) AS content_variant_n
    FROM within_run
    GROUP BY run_id,tenant_id,capture_event_id
),
ranked AS (
    SELECT d.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                run_id,tenant_id,capture_event_id
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM within_run AS d
)
SELECT
    d.run_id,d.tenant_id,d.capture_event_id,
    d.delivery_id AS representative_delivery_id,
    d.order_id,d.currency,d.amount_minor,
    d.capture_state,d.effective_at,d.received_at,
    d.payload_sig,
    g.delivery_n,g.content_variant_n
FROM ranked AS d
JOIN grouped AS g
  ON g.run_id=d.run_id
 AND g.tenant_id=d.tenant_id
 AND g.capture_event_id=d.capture_event_id
WHERE d.rn=1;
```

`ROW_NUMBER()=1` merely picks a **representative delivery** once `content_variant_n=1` is confirmed. If an event ID carries **two variants**, raise `EVENT_ID_CONTENT_CONFLICT` and **refuse** to elevate the first row as ledger truth. This stops an upstream retry from reusing an ID with a mutated amount.

### 10.2. Refund Event Audit: Capture Reference Is Part of Content Integrity

```sql
CREATE VIEW dq_ip_refund_event_audit AS
WITH within_run AS (
    SELECT d.*
    FROM dq_ip_refund_deliveries AS d
    JOIN dq_ip_runs AS r ON r.run_id=d.run_id
    WHERE d.received_at<=r.evaluation_as_of
),
grouped AS (
    SELECT
        run_id,tenant_id,refund_event_id,
        COUNT(*) AS delivery_n,
        COUNT(DISTINCT ROW(
            order_id,capture_event_id,currency,
            amount_minor,refund_state,effective_at,payload_sig
        )) AS content_variant_n
    FROM within_run
    GROUP BY run_id,tenant_id,refund_event_id
),
ranked AS (
    SELECT d.*,
        ROW_NUMBER() OVER (
            PARTITION BY
                run_id,tenant_id,refund_event_id
            ORDER BY received_at,delivery_id
        ) AS rn
    FROM within_run AS d
)
SELECT
    d.run_id,d.tenant_id,d.refund_event_id,
    d.delivery_id AS representative_delivery_id,
    d.capture_event_id,d.order_id,d.currency,
    d.amount_minor,d.refund_state,
    d.effective_at,d.received_at,d.payload_sig,
    g.delivery_n,g.content_variant_n
FROM ranked AS d
JOIN grouped AS g
  ON g.run_id=d.run_id
 AND g.tenant_id=d.tenant_id
 AND g.refund_event_id=d.refund_event_id
WHERE d.rn=1;
```

### 10.3. Inspecting Retries Across Both Streams

```sql
SELECT
    'CAPTURE' AS stream,
    tenant_id,capture_event_id AS event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE delivery_n>1 OR content_variant_n>1
UNION ALL
SELECT
    'REFUND',
    tenant_id,refund_event_id,
    delivery_n,content_variant_n
FROM dq_ip_refund_event_audit
WHERE delivery_n>1 OR content_variant_n>1
ORDER BY stream,event_id;
```

Expected:

| Stream | Event | Delivery count | Content variants | Verdict |
| --- | --- | ---: | ---: | --- |
| CAPTURE | C100-1 | 2 | 1 | Exact retry |
| REFUND | R102-1 | 2 | 1 | Exact retry |

**Retry counts do not equal duplicate payments.** Any `content_variant_n>1` must trigger a HARD finding even though SQL technically picks a `rn=1` row. For instance, altering `CD-02` to 6,100 while preserving event ID `C100-1` leaves no authoritative basis for choosing 6,000 over 6,100; a 1% error budget cannot wave away an identity conflict.

### 10.4. Avoid Deduplicating Over an Unscoped Key

Never write `PARTITION BY capture_event_id` if the provider guarantees uniqueness only **within a single tenant/merchant account**. Dropping `tenant_id` merges distinct merchants; omitting `run/source version` conflates snapshots. These examples key by `(run_id, tenant_id, event_id)`, while production may also require PSP account, gateway, capture type, and provider namespace.

## 11. Selecting Only Business Events Eligible at As-Of

### 11.1. Captures: Succeeded, Effective, Conflict-Free

```sql
CREATE VIEW dq_ip_capture_eligible AS
SELECT c.*
FROM dq_ip_capture_event_audit AS c
JOIN dq_ip_runs AS r ON r.run_id=c.run_id
WHERE c.content_variant_n=1
  AND c.capture_state='CAPTURED'
  AND c.amount_minor>0
  AND c.effective_at<=r.evaluation_as_of;
```

**Never** sum `capture_state='AUTHORIZED'`, `'PENDING'`, or `'FAILED'` into captured totals. Excluded events must still be **logged and classified** in audit rather than dropped from source denominators.

### 11.2. Refunds: Deduct Only Succeeded Refunds Active in Current Snapshot

```sql
CREATE VIEW dq_ip_refund_eligible AS
SELECT f.*
FROM dq_ip_refund_event_audit AS f
JOIN dq_ip_runs AS r ON r.run_id=f.run_id
WHERE f.content_variant_n=1
  AND f.refund_state='SUCCEEDED'
  AND f.amount_minor>0
  AND f.effective_at<=r.evaluation_as_of;
```

`R106-1` remains in `dq_ip_refund_event_audit` yet is **excluded** from `dq_ip_refund_eligible` because its effective timestamp follows as-of. `REQUESTED` or `REJECTED` refunds must likewise not reduce cash; source contracts must define exact terminal states.

### 11.3. Verifying Eligible Event Counts

```sql
SELECT 'capture_event' AS category,
       COUNT(*) AS eligible_n
FROM dq_ip_capture_eligible
UNION ALL
SELECT 'refund_event',COUNT(*)
FROM dq_ip_refund_eligible
UNION ALL
SELECT 'future_refund',COUNT(*)
FROM dq_ip_refund_event_audit AS f
JOIN dq_ip_runs AS r ON r.run_id=f.run_id
WHERE f.effective_at>r.evaluation_as_of;
```

Expected: `capture_event=9` (including orphan), `refund_event=6`, `future_refund=1`. Never equate `9 captures = 9 orders`; here **one order holds two captures, one CANCELLED order holds zero captures, and one capture is an orphan**.

### 11.4. Aligning Manifests with the As-Of Cutoff

The 31-event manifest in this fixture is a **snapshot inventory**, encompassing the future-effective refund event. Having **31/31 event membership** alongside **6/7 eligible refunds** is completely consistent. Production contracts must clearly separate **delivered by cutoff**, **effective as-of**, and **expected eventually**. The source views in Section 9 assume tables are pinned to **one immutable source snapshot**; if live tables still accept post-cutoff deliveries, enforce matching source-receive watermarks and manifest cutoffs rather than comparing a stale snapshot against a drifting table.

## 12. Validating Refund ↔ Capture Referential Integrity Before Deducting Funds

### 12.1. Joining on Capture Event ID, Tenant, Order, and Currency

```sql
CREATE VIEW dq_ip_refund_link_audit AS
SELECT
    r.run_id,r.tenant_id,r.order_id,r.currency,
    r.refund_event_id,r.capture_event_id,
    r.amount_minor AS refund_minor,
    c.amount_minor AS linked_capture_minor,
    CASE
        WHEN c.capture_event_id IS NULL
            THEN 'MISSING_CAPTURE_REFERENCE'
        WHEN c.content_variant_n<>1
            THEN 'CAPTURE_EVENT_CONTENT_CONFLICT'
        WHEN c.order_id<>r.order_id
            THEN 'REFUND_WRONG_ORDER'
        WHEN c.currency<>r.currency
            THEN 'REFUND_CURRENCY_MISMATCH'
        WHEN c.capture_state<>'CAPTURED'
            THEN 'LINKED_CAPTURE_NOT_CAPTURED'
        ELSE 'LINK_OK'
    END AS link_state
FROM dq_ip_refund_eligible AS r
LEFT JOIN dq_ip_capture_event_audit AS c
  ON c.run_id=r.run_id
 AND c.tenant_id=r.tenant_id
 AND c.capture_event_id=r.capture_event_id;
```

**Check ordering:** provider ID existence alone is insufficient; it must match tenant, order, currency, and `CAPTURED` status. If a refund points to a capture belonging to a different order, never “repair” it by matching solely on the refund's `order_id`.

### 12.2. Inspecting Linked Refunds

```sql
SELECT
    refund_event_id,tenant_id,order_id,
    capture_event_id,refund_minor,link_state
FROM dq_ip_refund_link_audit
ORDER BY tenant_id,order_id,refund_event_id;
```

In this fixture, **6/6 eligible refunds pass with `LINK_OK`**, yet that **does not certify valid refund amounts**: `R105-1` points validly to `C105-1` while refunding **4,500 > captured 4,000**. Link integrity and monetary bound checks must be **two distinct rules**.

### 12.3. Detecting Over-Refund at Capture Granularity

```sql
SELECT
    c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,
    c.amount_minor AS captured_minor,
    COALESCE(SUM(r.refund_minor),0) AS refunded_minor,
    COALESCE(SUM(r.refund_minor),0)
        - c.amount_minor AS over_refund_minor
FROM dq_ip_capture_eligible AS c
LEFT JOIN dq_ip_refund_link_audit AS r
  ON r.run_id=c.run_id
 AND r.tenant_id=c.tenant_id
 AND r.capture_event_id=c.capture_event_id
 AND r.link_state='LINK_OK'
GROUP BY
    c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,c.amount_minor
HAVING COALESCE(SUM(r.refund_minor),0)
       >c.amount_minor
ORDER BY c.tenant_id,c.order_id;
```

**Expected:** one capture `A/O105/C105-1`, captured 4,000, refunded 4,500, over-refund 500. When an order carries multiple captures, refund allocations must be verified both **per capture** and **at the order total**. Never reallocate a refund to a sibling capture without explicit authorization and source correction.

## 13. Detecting Orphan Captures and Currency Mismatches

### 13.1. Captures Reported by PSP Without a Matching Order

```sql
CREATE VIEW dq_ip_capture_identity_audit AS
SELECT
    c.run_id,c.tenant_id,c.order_id,c.currency,
    c.capture_event_id,c.amount_minor,
    CASE
        WHEN o.order_id IS NULL
            THEN 'ORPHAN_CAPTURE'
        WHEN o.currency<>c.currency
            THEN 'CAPTURE_CURRENCY_MISMATCH'
        WHEN o.order_state='CANCELLED'
            THEN 'CANCELLED_ORDER_CAPTURED'
        ELSE 'CAPTURE_LINK_OK'
    END AS capture_link_state
FROM dq_ip_capture_eligible AS c
LEFT JOIN dq_ip_orders AS o
  ON o.run_id=c.run_id
 AND o.tenant_id=c.tenant_id
 AND o.order_id=c.order_id;
```

```sql
SELECT
    tenant_id,order_id,capture_event_id,
    amount_minor,capture_link_state
FROM dq_ip_capture_identity_audit
WHERE capture_link_state<>'CAPTURE_LINK_OK';
```

**Expected:** exactly one row `A/O999/CX999-1`, amount 900 USD, state `ORPHAN_CAPTURE`. This represents **real financial movement requiring investigation**, never something to drop silently via an `INNER JOIN` with `orders`. Neither may it be guessed onto `A/O100` or `B/O100` based on approximate amounts.

### 13.2. Currency Checks Must Preceded Financial Aggregation

A capture sharing `(tenant, order)` while carrying `currency='VND'` against a USD order must go to **quarantine/review**, never summed into USD. Similarly, cross-currency settlements/refunds require explicit source currency conversion rates and rules when FX genuinely applies. This fixture omits FX, making **currency mismatch a HARD rule**, prohibiting cross-currency `SUM`.

### 13.3. Three Distinct Problems Inside One Batch

```text
SOURCE MANIFEST:
  31/31 event identities present.

DELIVERY UNIQUENESS:
  33 physical rows, 31 business IDs.
  Exact retries: C100-1, R102-1.
  Content conflicts: 0.

BUSINESS REFERENTIAL INTEGRITY:
  Orphan capture: CX999-1 -> A/O999 absent.
  Over-refund linked to a real capture: R105-1.
  Capture shortfall on A/O103.
```

Because these three groups have **different denominators and semantics**, never report “98% quality” by dividing 31/33 or 8/9. **Complete manifest event IDs** frequently coexist with **broken relationships, amounts, or lifecycles**.

## 14. Independent Aggregation Before Joining at Order Grain

### 14.1. Financial Rollup: One Row per `tenant/order/currency`

```sql
CREATE VIEW dq_ip_order_financials AS
WITH captures_by_order AS (
    SELECT
        c.run_id,c.tenant_id,c.order_id,c.currency,
        COUNT(*) AS capture_event_n,
        SUM(c.amount_minor::NUMERIC) AS captured_minor
    FROM dq_ip_capture_eligible AS c
    JOIN dq_ip_capture_identity_audit AS a
      ON a.run_id=c.run_id
     AND a.tenant_id=c.tenant_id
     AND a.capture_event_id=c.capture_event_id
    WHERE a.capture_link_state='CAPTURE_LINK_OK'
    GROUP BY c.run_id,c.tenant_id,c.order_id,c.currency
),
refunds_by_order AS (
    SELECT
        r.run_id,r.tenant_id,r.order_id,r.currency,
        COUNT(*) AS refund_event_n,
        SUM(r.refund_minor::NUMERIC) AS refunded_minor
    FROM dq_ip_refund_link_audit AS r
    JOIN dq_ip_orders AS o
      ON o.run_id=r.run_id
     AND o.tenant_id=r.tenant_id
     AND o.order_id=r.order_id
     AND o.currency=r.currency
    WHERE r.link_state='LINK_OK'
    GROUP BY r.run_id,r.tenant_id,r.order_id,r.currency
),
settlements_by_order AS (
    SELECT
        s.run_id,s.tenant_id,s.order_id,s.currency,
        COUNT(*) AS settlement_line_n,
        SUM(s.fee_minor::NUMERIC) AS fee_minor,
        SUM(s.payout_minor::NUMERIC) AS psp_payout_minor
    FROM dq_ip_settlements AS s
    JOIN dq_ip_runs AS x ON x.run_id=s.run_id
    WHERE s.settlement_state='SETTLED'
      AND s.effective_at<=x.evaluation_as_of
    GROUP BY s.run_id,s.tenant_id,s.order_id,s.currency
),
joined AS (
    SELECT
        o.run_id,o.tenant_id,o.order_id,o.currency,
        o.order_state,o.gross_minor::NUMERIC AS gross_minor,
        COALESCE(c.capture_event_n,0)
            AS capture_event_n,
        COALESCE(c.captured_minor,0::NUMERIC)
            AS captured_minor,
        COALESCE(r.refund_event_n,0)
            AS refund_event_n,
        COALESCE(r.refunded_minor,0::NUMERIC)
            AS refunded_minor,
        COALESCE(s.settlement_line_n,0)
            AS settlement_line_n,
        COALESCE(s.fee_minor,0::NUMERIC)
            AS fee_minor,
        COALESCE(s.psp_payout_minor,0::NUMERIC)
            AS psp_payout_minor
    FROM dq_ip_orders AS o
    LEFT JOIN captures_by_order AS c
      ON c.run_id=o.run_id
     AND c.tenant_id=o.tenant_id
     AND c.order_id=o.order_id
     AND c.currency=o.currency
    LEFT JOIN refunds_by_order AS r
      ON r.run_id=o.run_id
     AND r.tenant_id=o.tenant_id
     AND r.order_id=o.order_id
     AND r.currency=o.currency
    LEFT JOIN settlements_by_order AS s
      ON s.run_id=o.run_id
     AND s.tenant_id=o.tenant_id
     AND s.order_id=o.order_id
     AND s.currency=o.currency
)
SELECT
    j.*,
    j.captured_minor-j.refunded_minor AS net_minor,
    j.captured_minor-j.refunded_minor-j.fee_minor
        AS expected_payout_minor,
    j.psp_payout_minor-
        (j.captured_minor-j.refunded_minor-j.fee_minor)
        AS payout_variance_minor
FROM joined AS j;
```

Key design point: **captures, refunds, and settlements are aggregated independently** prior to joining onto orders; A/O100's two captures never multiply by its two refunds. `NUMERIC` prevents `SUM(BIGINT)` overflow on larger datasets; Java must also guard against overflow. `COALESCE=0` only handles **arithmetic display**; missing a required settlement line on an order expecting nonzero payout must emit a dedicated finding rather than interpreting a missing source as zero.

### 14.2. Reviewing Per-Order Numbers and Variances

```sql
SELECT
    tenant_id,order_id,currency,order_state,
    gross_minor,captured_minor,refunded_minor,
    net_minor,fee_minor,
    expected_payout_minor,psp_payout_minor,
    payout_variance_minor
FROM dq_ip_order_financials
WHERE run_id='RECON-20261210-1200'
ORDER BY tenant_id,order_id,currency;
```

**Expected:** exact **8 rows**, one per order per tenant. Figures match the table in Section 4.5: `A/O103` is short 3,000 in captures yet its PSP payout of 4,950 agrees with observed captures; `A/O105` holds net −500 and variance +500. **Zero PSP variance does not prove order gross was fully collected.**

### 14.3. Currency-Segmented Summaries Within Scope

```sql
SELECT
    currency,
    SUM(captured_minor) AS captured_minor,
    SUM(refunded_minor) AS refunded_minor,
    SUM(net_minor) AS merchant_net_minor,
    SUM(fee_minor) AS fee_minor,
    SUM(expected_payout_minor) AS expected_payout_minor,
    SUM(psp_payout_minor) AS psp_payout_minor,
    SUM(payout_variance_minor) AS payout_variance_minor
FROM dq_ip_order_financials
GROUP BY currency
ORDER BY currency;
```

Target totals:

| Currency | Capture | Refund | Net | Fee | Expected payout | PSP payout | Variance |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| USD (minor) | **43,000** | **13,500** | **29,500** | **330** | **29,170** | **29,670** | **+500** |
| VND (minor) | **120,000** | **40,000** | **80,000** | **800** | **79,200** | **79,200** | 0 |

`CX999-1` is excluded from valid-order financials, **yet stays mandatory in the findings ledger**. If raw USD captures total 43,900 while order financials show 43,000, the 900 orphan gap demands explanation rather than silent omission. Never combine both currency rows into one scalar sum.

## 15. Verifying Settlement Origin and Currency Integrity

### 15.1. Preventing Foreign or Mismatched Settlements from Attaching

```sql
CREATE VIEW dq_ip_settlement_identity_audit AS
SELECT
    s.run_id,s.tenant_id,s.order_id,s.currency,
    s.settlement_event_id,s.fee_minor,s.payout_minor,
    CASE
        WHEN o.order_id IS NULL
            THEN 'ORPHAN_SETTLEMENT'
        WHEN o.currency<>s.currency
            THEN 'SETTLEMENT_CURRENCY_MISMATCH'
        WHEN s.settlement_state<>'SETTLED'
            THEN 'SETTLEMENT_NOT_FINAL'
        ELSE 'SETTLEMENT_LINK_OK'
    END AS settlement_link_state
FROM dq_ip_settlements AS s
LEFT JOIN dq_ip_orders AS o
  ON o.run_id=s.run_id
 AND o.tenant_id=s.tenant_id
 AND o.order_id=s.order_id;
```

```sql
SELECT *
FROM dq_ip_settlement_identity_audit
WHERE settlement_link_state<>'SETTLEMENT_LINK_OK';
```

**Expected:** 0 rows. If a PSP statement references a nonexistent order or divergent currency, never merge it silently into a shared bucket. Cross-currency PSP settlements require a **separate FX contract/ledger**, not dropping currency filters.

### 15.2. Never Treat `settlement_line_n=0` as Always Invalid

Cancelled `A/O104` has zero captures/refunds/fees and 0 expected payout ⇒ lacking a settlement line is **valid in this fixture**. Conversely, if an order expects 4,950 payout yet lacks a settlement line, distinguish **unfinalized PSP settlement**, **provider reporting lag**, and **missing source** using published settlement manifests and cutoffs rather than treating missing lines as 0 payout.

```sql
SELECT
    tenant_id,order_id,currency,
    expected_payout_minor,settlement_line_n
FROM dq_ip_order_financials
WHERE settlement_line_n=0
  AND expected_payout_minor<>0;
```

Expected: **0 rows** in this fixture. In production, pair this rule with `settlement_due_at` and settlement completeness manifests; prior to due date, classify as `PENDING_SETTLEMENT` rather than HARD FAILing on temporary lag.

### 15.3. Defining Variances and Tolerances

`payout_variance_minor = PSP payout − (captured − succeeded refund − fee)`, scoped strictly by order/currency/snapshot. In critical financial flows, even a **1-minor-unit** discrepancy may warrant investigation depending on rounding contracts and currency exponents. Never apply a shared `ABS(variance)<=100` rule across USD and VND: 100 minor USD equals 1 USD, while 100 minor VND equals 100 VND. Any permitted tolerance must be keyed by **currency, merchant, provider, fee type, rounding method, and approved policy**.

## 16. Generating DQ Findings with Root-Cause Attribution and Deltas

### 16.1. Findings Record Inspection Results, Not “Fixed” Records

```sql
CREATE VIEW dq_ip_findings AS
SELECT
    run_id,
    'CAPTURE_SHORTFALL'::TEXT AS rule_id,
    tenant_id,order_id,currency,
    gross_minor-captured_minor AS delta_minor,
    'synthetic:orders-vs-captures'::TEXT
        AS evidence_ref
FROM dq_ip_order_financials
WHERE order_state<>'CANCELLED'
  AND captured_minor<gross_minor

UNION ALL
SELECT
    run_id,'OVER_REFUND',tenant_id,order_id,currency,
    refunded_minor-captured_minor,
    'synthetic:refunds-vs-captures'
FROM dq_ip_order_financials
WHERE refunded_minor>captured_minor

UNION ALL
SELECT
    run_id,'PSP_PAYOUT_VARIANCE',tenant_id,order_id,
    currency,payout_variance_minor,
    'synthetic:psp-vs-expected-payout'
FROM dq_ip_order_financials
WHERE payout_variance_minor<>0

UNION ALL
SELECT
    run_id,'ORPHAN_CAPTURE',
    tenant_id,order_id,currency,
    amount_minor::NUMERIC,
    'synthetic:missing-order-reference'
FROM dq_ip_capture_identity_audit
WHERE capture_link_state='ORPHAN_CAPTURE';
```

**Expected: 4 rule findings**, not 4 independent root causes. Two findings on `A/O105` (`OVER_REFUND` and `PSP_PAYOUT_VARIANCE`) may stem from the same faulty refund or an unmodeled PSP adjustment. Investigation must **correlate** findings with authoritative sources instead of adding 500 + 500 to report “1,000 lost”.

### 16.2. Inspecting Confirmed Findings

```sql
SELECT
    rule_id,tenant_id,order_id,currency,
    delta_minor,evidence_ref
FROM dq_ip_findings
ORDER BY tenant_id,order_id,rule_id;
```

| Rule | Tenant/order | Currency | Delta minor | Explanation |
| --- | --- | --- | ---: | --- |
| `CAPTURE_SHORTFALL` | A/O103 | USD | **+3,000** | Gross 8,000 vs captured 5,000 |
| `OVER_REFUND` | A/O105 | USD | **+500** | Succeeded refunds exceed captured |
| `PSP_PAYOUT_VARIANCE` | A/O105 | USD | **+500** | PSP 0 minus expected −500 |
| `ORPHAN_CAPTURE` | A/O999 | USD | **+900** | Capture lacks matching order |

**Never sum these four rows into “total error 4,900”**: they measure **fundamentally different discrepancies** that can overlap and span distinct lifecycle boundaries. DQ metrics must count rule findings and impacted logical keys at **defined grains**, never adding disparate `delta_minor` columns into a single financial figure.

### 16.3. Additional Mandatory Checks Beyond the Fixture's Four Findings

Specifically verify:

```sql
-- Duplicate event IDs whose content differs:
SELECT tenant_id,capture_event_id,content_variant_n
FROM dq_ip_capture_event_audit
WHERE content_variant_n>1;

SELECT tenant_id,refund_event_id,content_variant_n
FROM dq_ip_refund_event_audit
WHERE content_variant_n>1;

-- Invalid refund-to-capture link:
SELECT tenant_id,refund_event_id,link_state
FROM dq_ip_refund_link_audit
WHERE link_state<>'LINK_OK';

-- Settlement-to-order conflicts:
SELECT tenant_id,settlement_event_id,settlement_link_state
FROM dq_ip_settlement_identity_audit
WHERE settlement_link_state<>'SETTLEMENT_LINK_OK';
```

In this fixture, all four queries return **0 rows**. Production gates must record explicit **rule execution state and coverage** rather than interpreting `0 rows` as PASS when views never ran, inputs were empty, or manifests were incomplete. Invalid captures/refunds **excluded from the financial rollup** also require explicit findings rather than relying solely on the four illustrative UNION branches above.

### 16.4. Order-State Mismatches Must Not Be Inferred From Payout

In the fixture, `A/O103` carries `order_state='PAID'` while missing 3,000 in captures; per the demo contract, that triggers **`CAPTURE_SHORTFALL`**. In production platforms supporting **valid partial captures** or multi-shipment orders, compare against gross only when the contract requires full capture by cutoff. Likewise, `REFUNDED` requires matching completed refunds (`A/O101`), though order-service state labels may lag behind PSP feeds; rely on authoritative event ordering instead of flipping `order_state='REFUNDED'` solely because `net=0`.

## 17. All Six DATA_QUALITY Dimensions in One Integrated Exercise

| Dimension | Illustrative Rule | Evidence and Denominator |
| --- | --- | --- |
| **Completeness** | Expected↔observed source IDs; have due settlements arrived? | 31 manifest identities; missing/unexpected counts; due-by cutoff |
| **Validity** | Positive amounts, contract currencies, valid states, capture/refund types | Per-event validation; excluded invalid rows still generate findings |
| **Accuracy** | Captured vs order gross, refund vs captured balance, fees/payout vs PSP | Confirmed authoritative refs; delta minor/currency |
| **Consistency** | Tenant/order/currency/capture references and lifecycle states align | Exact per-key joins, cross-source agreement |
| **Uniqueness** | Each business event ID counted once; identical retries allowed | 33 physical deliveries vs 31 business IDs; variant checks |
| **Timeliness** | Include only events effective by as-of; detect late/missing settlements | `effective_at`, `received_at`, cutoff, source watermark |

### 17.1. Multiple Dimensions Can Fail Simultaneously on One Order

`A/O105` exhibits **refund over captured by 500** (an accuracy/integrity failure) alongside **PSP payout variance +500** (a consistency/reconciliation failure). Do not call this “losing 500 twice”; **link the evidence under one incident/root cause** while keeping **two rule findings** because checks sit at two separate boundaries.

### 17.2. Complete Source Coverage Does Not Guarantee Valid Business Data

A 31/31 manifest proves all identity keys arrived **relative to the synthetic manifest**; `CX999-1` remains an **orphan**. A `SUCCEEDED` refund with a valid signature can still over-refund. Never equate **COMPLETE = ACCURATE** or **UNIQUE = VALID**.

### 17.3. Timeliness Distinguishes “Not Yet Effective” From “Late Arriving”

`R106-1` arrived **before** as-of yet takes effect after as-of, so it stays out of cutoff financial totals. A refund **effective before cutoff yet received after** cutoff is *late arriving*, potentially requiring a restatement or new publication version. Watermarks alone do not verify source manifests; late events can alter historical captured/refunded totals and settlement variances.

## 18. Rule Catalog and Release Risk

### 18.1. Classification by Business Consequence

| Rule ID | Tier | Evaluation Unit | Fixture Expectation | Action |
| --- | --- | --- | --- | --- |
| `SOURCE_MANIFEST_COMPLETE` | HARD | Source event identities | 31/31, 0 missing/unexpected | Missing → UNASSESSED/HOLD |
| `CAPTURE_EVENT_CONTENT_UNIQUE` | HARD | Capture ID | 9 event IDs, 1 exact retry | Conflicting payload → BLOCK |
| `REFUND_EVENT_CONTENT_UNIQUE` | HARD | Refund ID | 7 event IDs, 1 exact retry | Conflicting payload → BLOCK |
| `ORDER_CAPTURE_BALANCE` | HARD per demo | Order/currency | A/O103 short 3,000 | BLOCK when due/full-capture contract applies |
| `REFUND_NOT_OVER_CAPTURE` | HARD | Capture/order/currency | A/O105 over 500 | BLOCK |
| `REFUND_REFERENCES_CAPTURE` | HARD | Refund event | 6/6 eligible links OK | Invalid/unknown → BLOCK/UNASSESSED |
| `NO_ORPHAN_CAPTURE` | HARD | Capture event | A/O999 amount 900 orphan | BLOCK |
| `CURRENCY_MATCH` | HARD | Cross-source key | Zero mismatches | Mismatch → BLOCK |
| `SETTLEMENT_VARIANCE_ZERO` | HARD per demo | Order/currency | A/O105 variance +500 | BLOCK; check provider fee/adjustment |
| `ORDER_STATUS_STATEFUL` | HARD or BUDGET by product | Order state | O104 cancelled=0; O101 refunded=0 net | Fail per policy |
| `FUTURE_EFFECTIVE_MONITOR` | MONITOR | Refund event | 1 future R106-1 | Monitor only; do not deduct early |
| `DUPLICATE_DELIVERY_MONITOR` | MONITOR | Delivery attempt | 2 exact retries | Monitor ingestion health |

**HARD never means “flag every raw discrepancy blindly without verification.”** Production systems handle installment plans, authorized partial captures, batch PSP settlements, FX conversions, reserves, and chargebacks. Policies require crisp **contracts and cutoffs**. This fixture **assumes full gross capture** on PAID/PARTIALLY_REFUNDED/REFUNDED orders by cutoff and one settlement line per order, hence A/O103 and A/O105 block.

### 18.2. Separating Confirmed FAIL From Unknown

```text
HARD_FAIL_CONFIRMED:
  a source-authoritative rule detects a violation
  -> BLOCK, even if other rules still unknown.

UNASSESSED_SOURCE:
  expected manifest / partition / event identity missing
  -> HOLD; cannot infer no errors.

UNASSESSED_RULE:
  rule ERROR/PENDING/NOT_RUN, incorrect scope/version
  -> HOLD unless known confirmed blocker already exists.

REVIEW_REQUIRED:
  all required checks finished and in policy
  -> business owner approval still separate.

PUBLISHED:
  authorization and versioned publication completed;
  not produced by this SQL/Java fixture.
```

A batch with a confirmed over-refund **must block** immediately even if PSP statements are still pending, while preserving the **unassessed** state so clearing one defect does not falsely flip unverified obligations to PASS.

### 18.3. Multiple Findings Do Not Imply Multiple Independent Incidents

`CAPTURE_SHORTFALL` on O103, `OVER_REFUND` + `PSP_VARIANCE` on O105, and `ORPHAN_CAPTURE` on O999 represent **4 rule findings across 3 impacted order keys**. Root-cause triage may uncover four or fewer distinct upstream faults. Never add all deltas into a single “financial loss”.

## 19. SQL: A Decision Envelope for the Run

### 19.1. Counting Integrity Checks Beyond the Four Findings

```sql
CREATE VIEW dq_ip_integrity_counters AS
WITH run_frame AS (
    SELECT run_id FROM dq_ip_runs
)
SELECT
    r.run_id,
    (SELECT COUNT(*) FROM dq_ip_findings f
     WHERE f.run_id=r.run_id) AS financial_finding_n,
    (SELECT COUNT(*)
     FROM dq_ip_capture_event_audit c
     WHERE c.run_id=r.run_id
       AND c.content_variant_n>1)
       AS capture_content_conflict_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_event_audit f
     WHERE f.run_id=r.run_id
       AND f.content_variant_n>1)
       AS refund_content_conflict_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_link_audit f
     WHERE f.run_id=r.run_id AND f.link_state<>'LINK_OK')
       AS invalid_refund_link_n,
    (SELECT COUNT(*)
     FROM dq_ip_capture_identity_audit c
     WHERE c.run_id=r.run_id
       AND c.capture_link_state IN (
           'CAPTURE_CURRENCY_MISMATCH',
           'CANCELLED_ORDER_CAPTURED'
       )) AS capture_other_invalid_n,
    (SELECT COUNT(*)
     FROM dq_ip_settlement_identity_audit s
     WHERE s.run_id=r.run_id
       AND s.settlement_link_state
           <>'SETTLEMENT_LINK_OK')
       AS settlement_identity_invalid_n,
    (SELECT COUNT(*)
     FROM dq_ip_refund_event_audit f
     JOIN dq_ip_runs x ON x.run_id=f.run_id
     WHERE f.run_id=r.run_id
       AND f.effective_at>x.evaluation_as_of)
       AS future_refund_n
FROM run_frame AS r;
```

**Expected:** `financial_finding_n=4`, all conflict/invalid link/currency/settlement identity counters equal **0**, and `future_refund_n=1`. These counters intentionally keep finance and source-integrity faults distinct; production should additionally track **rule result state, evaluated_count, expected_count, and evidence refs**, not raw counts alone.

### 19.2. Computing the Gate Recommendation with Explicit Flags

```sql
CREATE VIEW dq_ip_gate_preview AS
SELECT
    x.run_id,x.policy_version,x.source_snapshot_ref,
    s.expected_event_n,s.observed_event_n,
    s.missing_event_n,s.unexpected_event_n,
    s.source_coverage_state,
    i.financial_finding_n,
    i.capture_content_conflict_n,
    i.refund_content_conflict_n,
    i.invalid_refund_link_n,
    i.capture_other_invalid_n,
    i.settlement_identity_invalid_n,
    i.future_refund_n,
    (
        i.financial_finding_n
       +i.capture_content_conflict_n
       +i.refund_content_conflict_n
       +i.invalid_refund_link_n
       +i.capture_other_invalid_n
       +i.settlement_identity_invalid_n
    ) AS confirmed_rule_finding_n,
    CASE
        WHEN (
            i.financial_finding_n
           +i.capture_content_conflict_n
           +i.refund_content_conflict_n
           +i.invalid_refund_link_n
           +i.capture_other_invalid_n
           +i.settlement_identity_invalid_n
        )>0
            THEN 'BLOCK_CONFIRMED'
        WHEN s.source_coverage_state
             <>'SOURCE_IDENTITY_SETS_MATCHED'
            THEN 'UNASSESSED_SOURCE_SCOPE'
        ELSE 'REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS'
    END AS gate_recommendation
FROM dq_ip_runs AS x
JOIN dq_ip_source_coverage AS s
  ON s.run_id=x.run_id
JOIN dq_ip_integrity_counters AS i
  ON i.run_id=x.run_id;
```

### 19.3. Inspecting the Preview Result

```sql
SELECT
    run_id,expected_event_n,observed_event_n,
    missing_event_n,unexpected_event_n,
    financial_finding_n,future_refund_n,
    confirmed_rule_finding_n,gate_recommendation
FROM dq_ip_gate_preview;
```

Expected:

```text
run_id: RECON-20261210-1200
expected_event_n: 31
observed_event_n: 31
missing_event_n: 0
unexpected_event_n: 0
financial_finding_n: 4
future_refund_n: 1 (monitor-only)
confirmed_rule_finding_n: 4
gate_recommendation: BLOCK_CONFIRMED
approved: NO
published: NO
```

**Explicit limitation:** `dq_ip_gate_preview` illustrates **selected HARD checks** rather than capturing every obligation of a payment provider or data product. The `REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS` branch indicates only that **no errors appeared among executed checks**, **never** that all production rules passed. Real publication gates demand **independent expected rule manifests, evidence coverage, authoritative as-of snapshots, formal approvals, and transactional guards**. Never promote this preview view into an auto-publisher.

## 20. Scenarios Where Aggregate Sums Conceal Errors

### 20.1. The 900 Orphan and Capture Shortfall Do Not Offset

Order `A/O103` is short 3,000 in captures; `A/O999` has an unmatched 900 orphan. Comparing total captures directly to total gross displays a blended 2,100 variance instead of surfacing two distinct problems. Unmatched funds cannot be arbitrarily allocated across orders to force aggregate totals to balance.

### 20.2. Balanced Settlement Can Still Coexist with Broken Orders

`A/O103` receives exact PSP payout **4,950** for its 5,000 capture minus 50 fee, leaving settlement variance = 0. Yet order gross is 8,000, leaving a 3,000 capture shortfall. Hence two independent gates are required: order↔capture, and capture/refund/fee↔PSP payout.

### 20.3. Duplicate Deliveries Corrupt Revenue/Refunds Even When IDs Are Complete

Summing capture deliveries rather than distinct capture events inflates `A/O100` captured from 10,000 to **16,000**. Summing refund deliveries inflates `A/O102` refunded from 40,000 to **60,000 VND**, dropping net from 80,000 to **60,000**. Meanwhile manifest coverage remains 31/31 because duplicate event deliveries leave **distinct** set membership unchanged.

### 20.4. Applying Future Refunds Early Corrupts Historical Runs

Deducting `R106-1` prematurely lowers A/O106 net from **3,000** to **2,500 USD minor** and expected payout from 2,970 to 2,470, creating a **false +500 variance** against the PSP's 2,970 statement. Keeping `future_effective_refund=1` prevents pre-effective deductions.

### 20.5. Grouping by Order ID Without Tenant Creates False Collisions

`A/O100` nets 7,000 and `B/O100` nets 15,000; grouping globally by `order_id='O100'` merges them into 22,000 USD minor and produces nonsensical discrepancies. Grouping, sorting, and uniqueness require **tenant and source namespace**.

### 20.6. Never Sum Mixed Currencies

A dashboard summing `USD captured 43,000 + VND captured 120,000` into `163,000` without FX rate/timestamp/version produces meaningless numbers. Converted reporting requires recording **FX authority source, rate timestamp, rounding rule, per-transaction conversion grain, and original-currency amounts** without overwriting original currency columns.

## 21. Java 17: Writing an Independent Verification Oracle Alongside SQL

The `OrderPaymentRefundReconciliationDemo` program below uses **no database**, operating purely on synthetic data. It models the same **four streams, 31 expected event IDs, two retries, one future refund, and three problematic keys** so learners can cross-check PostgreSQL with an **independent implementation** rather than trusting one query.

### 21.1. Invariants Java Must Enforce

1. A delivery attempt (`delivery_id`) is distinct from a business event (`capture_event_id`/`refund_event_id`).
2. Multiple deliveries sharing an event ID must carry **identical payloads**; if they diverge, **never pick “latest” and sum**.
3. Event IDs live inside a namespace scoped by **stream and tenant**.
4. Refunds must reference a **valid capture event** and not be effective after `as_of`.
5. Orders are keyed by `tenant + order + currency`; never merge tenant A and B's O100.
6. All monetary additions/subtractions use `Math.addExact`/`Math.subtractExact`; turn overflows into DQ errors instead of silent wrap-around.
7. Orphan captures are preserved rather than silently lost on order join.
8. Per-currency totals stay **strictly separated**; never auto-convert USD ↔ VND.
9. “4 findings detected” does **not** mean 4 refunded transactions failed; rules operate at distinct grains.
10. The gate issues only a **recommendation**, performing no live payment, settlement, or publication.

### 21.2. Complete Java 17 Program — Data Model and Fixture

Combine Sections 21.2–21.5 sequentially into a single file `OrderPaymentRefundReconciliationDemo.java`; it requires JDK 17 only, with no PSP SDKs or network calls. This is an **educational simulation**, never meant for direct deployment onto production payment rails.

```java
import java.time.Instant;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.HashMap;
import java.util.HashSet;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import java.util.Objects;
import java.util.Set;

public class OrderPaymentRefundReconciliationDemo {
    static final Instant AS_OF =
        Instant.parse("2026-12-10T12:00:00Z");
    static final Instant CAPTURE_AT =
        Instant.parse("2026-12-09T09:00:00Z");
    static final Instant REFUND_AT =
        Instant.parse("2026-12-09T10:00:00Z");
    static final Instant RECEIVED_AT =
        Instant.parse("2026-12-10T09:00:00Z");
    static final Instant FUTURE_REFUND_AT =
        Instant.parse("2026-12-11T00:00:00Z");

    record OrderRef(String tenant,String order) {}
    record MoneyKey(
        String tenant,String order,String currency
    ) {}
    record EventKey(
        String stream,String tenant,String eventId
    ) {}
    record Order(
        String sourceEventId,
        String tenant,String order,String currency,
        long grossMinor,String orderState
    ) {}
    record CaptureDelivery(
        String deliveryId,String eventId,
        String tenant,String order,String currency,
        long amountMinor,String state,
        Instant effectiveAt,Instant receivedAt,
        String payloadSignature
    ) {}
    record RefundDelivery(
        String deliveryId,String eventId,
        String captureEventId,
        String tenant,String order,String currency,
        long amountMinor,String state,
        Instant effectiveAt,Instant receivedAt,
        String payloadSignature
    ) {}
    record Settlement(
        String eventId,String tenant,
        String order,String currency,
        long feeMinor,long payoutMinor,
        String state,Instant effectiveAt
    ) {}
    record Finding(
        String rule,String tenant,String order,
        String currency,long deltaMinor
    ) {}
    record ReconciledOrder(
        MoneyKey key,String orderState,long gross,
        long captured,long refunded,long net,
        long fee,long expectedPayout,long providerPayout,
        long variance
    ) {}
    record Summary(
        int expectedSourceEvents,int observedSourceEvents,
        int missingSourceEvents,int unexpectedSourceEvents,
        int physicalSourceRows,int captureBusinessEvents,
        int refundBusinessEvents,int eligibleRefunds,
        int futureRefunds,
        List<ReconciledOrder> orders,
        List<Finding> findings,String recommendation
    ) {}

    record CapturePayload(
        String order,String currency,long amount,
        String state,Instant effectiveAt,
        String payloadSignature
    ) {}
    record RefundPayload(
        String order,String captureEventId,
        String currency,long amount,String state,
        Instant effectiveAt,String payloadSignature
    ) {}

    static final class Ledger {
        long captured;
        long refunded;
        long fee;
        long providerPayout;
        int settlementLines;

        void addCapture(long amount) {
            captured=Math.addExact(captured,amount);
        }
        void addRefund(long amount) {
            refunded=Math.addExact(refunded,amount);
        }
        void addSettlement(long chargedFee,long payout) {
            fee=Math.addExact(fee,chargedFee);
            providerPayout=Math.addExact(
                providerPayout,payout
            );
            settlementLines++;
        }
    }

    static List<Order> fixtureOrders() {
        return List.of(
            new Order("O-A100","A","O100","USD",
                10000,"PARTIALLY_REFUNDED"),
            new Order("O-A101","A","O101","USD",
                6000,"REFUNDED"),
            new Order("O-A102","A","O102","VND",
                120000,"PARTIALLY_REFUNDED"),
            new Order("O-A103","A","O103","USD",
                8000,"PAID"),
            new Order("O-A104","A","O104","USD",
                5000,"CANCELLED"),
            new Order("O-A105","A","O105","USD",
                4000,"PARTIALLY_REFUNDED"),
            new Order("O-A106","A","O106","USD",
                3000,"PAID"),
            new Order("O-B100","B","O100","USD",
                15000,"PAID")
        );
    }

    static CaptureDelivery capture(
        String delivery,String event,String tenant,
        String order,String currency,long amount,
        String signature,Instant received
    ) {
        return new CaptureDelivery(
            delivery,event,tenant,order,currency,amount,
            "CAPTURED",CAPTURE_AT,received,signature
        );
    }

    static List<CaptureDelivery> fixtureCaptures() {
        return List.of(
            capture("CD-01","C100-1","A","O100","USD",
                6000,"pc1001",RECEIVED_AT),
            capture("CD-02","C100-1","A","O100","USD",
                6000,"pc1001",Instant.parse(
                    "2026-12-10T09:20:00Z"
                )),
            capture("CD-03","C100-2","A","O100","USD",
                4000,"pc1002",RECEIVED_AT),
            capture("CD-04","C101-1","A","O101","USD",
                6000,"pc1011",RECEIVED_AT),
            capture("CD-05","C102-1","A","O102","VND",
                120000,"pc1021",RECEIVED_AT),
            capture("CD-06","C103-1","A","O103","USD",
                5000,"pc1031",RECEIVED_AT),
            capture("CD-07","C105-1","A","O105","USD",
                4000,"pc1051",RECEIVED_AT),
            capture("CD-08","C106-1","A","O106","USD",
                3000,"pc1061",RECEIVED_AT),
            capture("CD-09","CB100-1","B","O100","USD",
                15000,"pcb1001",RECEIVED_AT),
            capture("CD-10","CX999-1","A","O999","USD",
                900,"pcx9991",RECEIVED_AT)
        );
    }

    static RefundDelivery refund(
        String delivery,String event,String linkedCapture,
        String tenant,String order,String currency,
        long amount,String signature,
        Instant effective
    ) {
        return new RefundDelivery(
            delivery,event,linkedCapture,
            tenant,order,currency,amount,"SUCCEEDED",
            effective,RECEIVED_AT,signature
        );
    }

    static List<RefundDelivery> fixtureRefunds() {
        return List.of(
            refund("RD-01","R100-1","C100-1",
                "A","O100","USD",2000,"pr1001",REFUND_AT),
            refund("RD-02","R100-2","C100-2",
                "A","O100","USD",1000,"pr1002",REFUND_AT),
            refund("RD-03","R101-1","C101-1",
                "A","O101","USD",6000,"pr1011",REFUND_AT),
            refund("RD-04","R102-1","C102-1",
                "A","O102","VND",20000,"pr1021",REFUND_AT),
            refund("RD-05","R102-1","C102-1",
                "A","O102","VND",20000,"pr1021",REFUND_AT),
            refund("RD-06","R102-2","C102-1",
                "A","O102","VND",20000,"pr1022",REFUND_AT),
            refund("RD-07","R105-1","C105-1",
                "A","O105","USD",4500,"pr1051",REFUND_AT),
            refund("RD-08","R106-1","C106-1",
                "A","O106","USD",500,"pr1061",
                FUTURE_REFUND_AT)
        );
    }

    static List<Settlement> fixtureSettlements() {
        Instant settlementAt=
            Instant.parse("2026-12-10T09:00:00Z");
        return List.of(
            new Settlement("S100","A","O100","USD",
                100,6900,"SETTLED",settlementAt),
            new Settlement("S101","A","O101","USD",
                0,0,"SETTLED",settlementAt),
            new Settlement("S102","A","O102","VND",
                800,79200,"SETTLED",settlementAt),
            new Settlement("S103","A","O103","USD",
                50,4950,"SETTLED",settlementAt),
            new Settlement("S105","A","O105","USD",
                0,0,"SETTLED",settlementAt),
            new Settlement("S106","A","O106","USD",
                30,2970,"SETTLED",settlementAt),
            new Settlement("SB100","B","O100","USD",
                150,14850,"SETTLED",settlementAt)
        );
    }

    // The expected list is authored separately from
    // observed collections; DO NOT derive it from them.
    static Set<EventKey> expectedManifest() {
        return Set.of(
            new EventKey("ORDER","A","O-A100"),
            new EventKey("ORDER","A","O-A101"),
            new EventKey("ORDER","A","O-A102"),
            new EventKey("ORDER","A","O-A103"),
            new EventKey("ORDER","A","O-A104"),
            new EventKey("ORDER","A","O-A105"),
            new EventKey("ORDER","A","O-A106"),
            new EventKey("ORDER","B","O-B100"),
            new EventKey("CAPTURE","A","C100-1"),
            new EventKey("CAPTURE","A","C100-2"),
            new EventKey("CAPTURE","A","C101-1"),
            new EventKey("CAPTURE","A","C102-1"),
            new EventKey("CAPTURE","A","C103-1"),
            new EventKey("CAPTURE","A","C105-1"),
            new EventKey("CAPTURE","A","C106-1"),
            new EventKey("CAPTURE","B","CB100-1"),
            new EventKey("CAPTURE","A","CX999-1"),
            new EventKey("REFUND","A","R100-1"),
            new EventKey("REFUND","A","R100-2"),
            new EventKey("REFUND","A","R101-1"),
            new EventKey("REFUND","A","R102-1"),
            new EventKey("REFUND","A","R102-2"),
            new EventKey("REFUND","A","R105-1"),
            new EventKey("REFUND","A","R106-1"),
            new EventKey("SETTLEMENT","A","S100"),
            new EventKey("SETTLEMENT","A","S101"),
            new EventKey("SETTLEMENT","A","S102"),
            new EventKey("SETTLEMENT","A","S103"),
            new EventKey("SETTLEMENT","A","S105"),
            new EventKey("SETTLEMENT","A","S106"),
            new EventKey("SETTLEMENT","B","SB100")
        );
    }

    static Set<EventKey> observedIdentities(
        List<Order> orders,
        List<CaptureDelivery> captures,
        List<RefundDelivery> refunds,
        List<Settlement> settlements
    ) {
        Set<EventKey> observed=new HashSet<>();
        for (Order o:orders) {
            observed.add(new EventKey(
                "ORDER",o.tenant(),o.sourceEventId()
            ));
        }
        for (CaptureDelivery c:captures) {
            observed.add(new EventKey(
                "CAPTURE",c.tenant(),c.eventId()
            ));
        }
        for (RefundDelivery r:refunds) {
            observed.add(new EventKey(
                "REFUND",r.tenant(),r.eventId()
            ));
        }
        for (Settlement s:settlements) {
            observed.add(new EventKey(
                "SETTLEMENT",s.tenant(),s.eventId()
            ));
        }
        return observed;
    }

    static void addFinding(
        List<Finding> findings,String rule,
        String tenant,String order,String currency,
        long delta
    ) {
        findings.add(new Finding(
            rule,tenant,order,currency,delta
        ));
    }

    static Map<EventKey,CaptureDelivery>
    uniqueCaptureEvents(
        List<CaptureDelivery> deliveries,
        Instant cutoff,List<Finding> findings
    ) {
        Map<EventKey,List<CaptureDelivery>> groups=
            new HashMap<>();
        for (CaptureDelivery c:deliveries) {
            if (c.receivedAt().isAfter(cutoff)) continue;
            EventKey id=new EventKey(
                "CAPTURE",c.tenant(),c.eventId()
            );
            groups.computeIfAbsent(
                id,k->new ArrayList<>()
            ).add(c);
        }

        Map<EventKey,CaptureDelivery> valid=new HashMap<>();
        for (var entry:groups.entrySet()) {
            List<CaptureDelivery> d=entry.getValue();
            Set<CapturePayload> variants=new HashSet<>();
            for (CaptureDelivery c:d) {
                variants.add(new CapturePayload(
                    c.order(),c.currency(),c.amountMinor(),
                    c.state(),c.effectiveAt(),
                    c.payloadSignature()
                ));
            }
            if (variants.size()>1) {
                CaptureDelivery first=d.get(0);
                addFinding(
                    findings,"CAPTURE_EVENT_CONTENT_CONFLICT",
                    first.tenant(),first.order(),
                    first.currency(),variants.size()
                );
                continue; // Withhold ambiguous event.
            }
            d.sort(
                Comparator.comparing(
                    CaptureDelivery::receivedAt
                ).thenComparing(
                    CaptureDelivery::deliveryId
                )
            );
            valid.put(entry.getKey(),d.get(0));
        }
        return valid;
    }

    static Map<EventKey,RefundDelivery>
    uniqueRefundEvents(
        List<RefundDelivery> deliveries,
        Instant cutoff,List<Finding> findings
    ) {
        Map<EventKey,List<RefundDelivery>> groups=
            new HashMap<>();
        for (RefundDelivery r:deliveries) {
            if (r.receivedAt().isAfter(cutoff)) continue;
            EventKey id=new EventKey(
                "REFUND",r.tenant(),r.eventId()
            );
            groups.computeIfAbsent(
                id,k->new ArrayList<>()
            ).add(r);
        }
        Map<EventKey,RefundDelivery> valid=new HashMap<>();
        for (var entry:groups.entrySet()) {
            List<RefundDelivery> d=entry.getValue();
            Set<RefundPayload> variants=new HashSet<>();
            for (RefundDelivery r:d) {
                variants.add(new RefundPayload(
                    r.order(),r.captureEventId(),r.currency(),
                    r.amountMinor(),r.state(),r.effectiveAt(),
                    r.payloadSignature()
                ));
            }
            if (variants.size()>1) {
                RefundDelivery first=d.get(0);
                addFinding(
                    findings,"REFUND_EVENT_CONTENT_CONFLICT",
                    first.tenant(),first.order(),
                    first.currency(),variants.size()
                );
                continue;
            }
            d.sort(
                Comparator.comparing(
                    RefundDelivery::receivedAt
                ).thenComparing(
                    RefundDelivery::deliveryId
                )
            );
            valid.put(entry.getKey(),d.get(0));
        }
        return valid;
    }

    static Summary reconcile(
        List<Order> orders,
        List<CaptureDelivery> captureDeliveries,
        List<RefundDelivery> refundDeliveries,
        List<Settlement> settlements,
        Set<EventKey> expected,Instant cutoff
    ) {
        List<Finding> findings=new ArrayList<>();
        Set<EventKey> observed=observedIdentities(
            orders,captureDeliveries,
            refundDeliveries,settlements
        );

        Set<EventKey> missing=new HashSet<>(expected);
        missing.removeAll(observed);
        Set<EventKey> unexpected=new HashSet<>(observed);
        unexpected.removeAll(expected);

        Map<OrderRef,Order> byOrder=new HashMap<>();
        Map<MoneyKey,Ledger> money=new LinkedHashMap<>();
        for (Order o:orders) {
            if (o.grossMinor()<=0) {
                addFinding(
                    findings,"INVALID_ORDER_AMOUNT",
                    o.tenant(),o.order(),o.currency(),
                    o.grossMinor()
                );
            }
            OrderRef ref=new OrderRef(
                o.tenant(),o.order()
            );
            if (byOrder.putIfAbsent(ref,o)!=null) {
                throw new IllegalStateException(
                    "Ambiguous order state: "+ref
                );
            }
            MoneyKey key=new MoneyKey(
                o.tenant(),o.order(),o.currency()
            );
            money.put(key,new Ledger());
        }

        Map<EventKey,CaptureDelivery> captures=
            uniqueCaptureEvents(
                captureDeliveries,cutoff,findings
            );
        Map<EventKey,RefundDelivery> refunds=
            uniqueRefundEvents(
                refundDeliveries,cutoff,findings
            );
        Map<EventKey,CaptureDelivery> eligibleCaptures=
            new HashMap<>();

        for (var entry:captures.entrySet()) {
            CaptureDelivery c=entry.getValue();
            if (!"CAPTURED".equals(c.state())
                || c.effectiveAt().isAfter(cutoff)) {
                continue; // Preserved as raw evidence.
            }
            if (c.amountMinor()<=0) {
                addFinding(
                    findings,"INVALID_CAPTURE_AMOUNT",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            Order o=byOrder.get(
                new OrderRef(c.tenant(),c.order())
            );
            if (o==null) {
                addFinding(
                    findings,"ORPHAN_CAPTURE",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            if (!o.currency().equals(c.currency())) {
                addFinding(
                    findings,"CAPTURE_CURRENCY_MISMATCH",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            if ("CANCELLED".equals(o.orderState())) {
                addFinding(
                    findings,"CANCELLED_ORDER_CAPTURED",
                    c.tenant(),c.order(),c.currency(),
                    c.amountMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                c.tenant(),c.order(),c.currency()
            )).addCapture(c.amountMinor());
            eligibleCaptures.put(entry.getKey(),c);
        }

        Map<EventKey,Long> refundsPerCapture=new HashMap<>();
        int eligibleRefundN=0;
        int futureRefundN=0;
        for (RefundDelivery r:refunds.values()) {
            if (!"SUCCEEDED".equals(r.state())) {
                continue; // E.g. REQUESTED is not cash refund.
            }
            if (r.effectiveAt().isAfter(cutoff)) {
                futureRefundN++;
                continue;
            }
            if (r.amountMinor()<=0) {
                addFinding(
                    findings,"INVALID_REFUND_AMOUNT",
                    r.tenant(),r.order(),r.currency(),
                    r.amountMinor()
                );
                continue;
            }
            eligibleRefundN++;
            EventKey captureId=new EventKey(
                "CAPTURE",r.tenant(),r.captureEventId()
            );
            CaptureDelivery c=eligibleCaptures.get(captureId);
            if (c==null
                || !c.order().equals(r.order())
                || !c.currency().equals(r.currency())) {
                addFinding(
                    findings,"INVALID_REFUND_CAPTURE_LINK",
                    r.tenant(),r.order(),r.currency(),
                    r.amountMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                r.tenant(),r.order(),r.currency()
            )).addRefund(r.amountMinor());
            refundsPerCapture.merge(
                captureId,r.amountMinor(),Math::addExact
            );
        }

        for (var entry:eligibleCaptures.entrySet()) {
            CaptureDelivery c=entry.getValue();
            long refunded=refundsPerCapture.getOrDefault(
                entry.getKey(),0L
            );
            if (refunded>c.amountMinor()) {
                addFinding(
                    findings,"OVER_REFUND",
                    c.tenant(),c.order(),c.currency(),
                    Math.subtractExact(
                        refunded,c.amountMinor()
                    )
                );
            }
        }

        Set<EventKey> settlementIds=new HashSet<>();
        for (Settlement s:settlements) {
            EventKey id=new EventKey(
                "SETTLEMENT",s.tenant(),s.eventId()
            );
            if (!settlementIds.add(id)) {
                addFinding(
                    findings,"DUPLICATE_SETTLEMENT_EVENT",
                    s.tenant(),s.order(),s.currency(),0
                );
                continue;
            }
            if (!"SETTLED".equals(s.state())
                || s.effectiveAt().isAfter(cutoff)) {
                continue;
            }
            if (s.feeMinor()<0) {
                addFinding(
                    findings,"INVALID_SETTLEMENT_FEE",
                    s.tenant(),s.order(),s.currency(),
                    s.feeMinor()
                );
                continue;
            }
            Order o=byOrder.get(new OrderRef(
                s.tenant(),s.order()
            ));
            if (o==null) {
                addFinding(
                    findings,"ORPHAN_SETTLEMENT",
                    s.tenant(),s.order(),s.currency(),
                    s.payoutMinor()
                );
                continue;
            }
            if (!o.currency().equals(s.currency())) {
                addFinding(
                    findings,"SETTLEMENT_CURRENCY_MISMATCH",
                    s.tenant(),s.order(),s.currency(),
                    s.payoutMinor()
                );
                continue;
            }
            money.get(new MoneyKey(
                s.tenant(),s.order(),s.currency()
            )).addSettlement(
                s.feeMinor(),s.payoutMinor()
            );
        }

        List<ReconciledOrder> output=new ArrayList<>();
        for (Order o:orders) {
            MoneyKey key=new MoneyKey(
                o.tenant(),o.order(),o.currency()
            );
            Ledger l=money.get(key);
            long net=Math.subtractExact(
                l.captured,l.refunded
            );
            long expectedPayout=Math.subtractExact(
                net,l.fee
            );
            long variance=Math.subtractExact(
                l.providerPayout,expectedPayout
            );

            if ("CANCELLED".equals(o.orderState())) {
                if (l.captured!=0 || l.refunded!=0) {
                    addFinding(
                        findings,"CANCELLED_ORDER_HAS_MONEY",
                        o.tenant(),o.order(),o.currency(),
                        l.captured
                    );
                }
            } else if (l.captured<o.grossMinor()) {
                addFinding(
                    findings,"CAPTURE_SHORTFALL",
                    o.tenant(),o.order(),o.currency(),
                    Math.subtractExact(
                        o.grossMinor(),l.captured
                    )
                );
            } else if (l.captured>o.grossMinor()) {
                addFinding(
                    findings,"CAPTURE_OVERRUN",
                    o.tenant(),o.order(),o.currency(),
                    Math.subtractExact(
                        l.captured,o.grossMinor()
                    )
                );
            }

            if (l.settlementLines==0
                && expectedPayout!=0) {
                addFinding(
                    findings,"MISSING_SETTLEMENT",
                    o.tenant(),o.order(),o.currency(),
                    expectedPayout
                );
            } else if (variance!=0) {
                addFinding(
                    findings,"PSP_PAYOUT_VARIANCE",
                    o.tenant(),o.order(),o.currency(),
                    variance
                );
            }
            output.add(new ReconciledOrder(
                key,o.orderState(),o.grossMinor(),
                l.captured,l.refunded,net,l.fee,
                expectedPayout,l.providerPayout,variance
            ));
        }

        output.sort(
            Comparator
                .comparing(
                    (ReconciledOrder x)->x.key().tenant()
                )
                .thenComparing(x->x.key().order())
                .thenComparing(x->x.key().currency())
        );
        findings.sort(
            Comparator.comparing(Finding::tenant)
                .thenComparing(Finding::order)
                .thenComparing(Finding::rule)
        );

        String gate=!findings.isEmpty()
            ? "BLOCK_CONFIRMED"
            : expected.isEmpty()
                || !missing.isEmpty()
                || !unexpected.isEmpty()
            ? "UNASSESSED_SOURCE_SCOPE"
            : "REVIEW_REQUIRED_SUBJECT_TO_MORE_CHECKS";

        int physical=orders.size()
            +captureDeliveries.size()
            +refundDeliveries.size()
            +settlements.size();
        return new Summary(
            expected.size(),observed.size(),
            missing.size(),unexpected.size(),physical,
            captures.size(),refunds.size(),
            eligibleRefundN,futureRefundN,
            List.copyOf(output),List.copyOf(findings),gate
        );
    }

    static ReconciledOrder row(
        Summary s,String tenant,String order,String currency
    ) {
        MoneyKey key=new MoneyKey(
            tenant,order,currency
        );
        return s.orders().stream()
            .filter(x->x.key().equals(key))
            .findFirst()
            .orElseThrow(
                ()->new AssertionError("Missing "+key)
            );
    }

    static long total(
        Summary s,String currency,String metric
    ) {
        long result=0;
        for (ReconciledOrder r:s.orders()) {
            if (!r.key().currency().equals(currency)) {
                continue;
            }
            long value=switch (metric) {
                case "capture" -> r.captured();
                case "refund" -> r.refunded();
                case "net" -> r.net();
                case "fee" -> r.fee();
                case "expectedPayout" -> r.expectedPayout();
                case "providerPayout" -> r.providerPayout();
                case "variance" -> r.variance();
                default -> throw new IllegalArgumentException(
                    "Unknown metric "+metric
                );
            };
            result=Math.addExact(result,value);
        }
        return result;
    }

    static void expect(
        String label,Object actual,Object expected
    ) {
        if (!Objects.equals(actual,expected)) {
            throw new AssertionError(
                label+": expected="+expected
                    +" actual="+actual
            );
        }
    }

    static void requireFinding(
        Summary s,String rule,String tenant,String order,
        long deltaMinor
    ) {
        boolean exists=s.findings().stream().anyMatch(
            f->f.rule().equals(rule)
                && f.tenant().equals(tenant)
                && f.order().equals(order)
                && f.deltaMinor()==deltaMinor
        );
        if (!exists) {
            throw new AssertionError(
                "Missing finding: "+rule+" "+
                    tenant+"/"+order+"="+deltaMinor
            );
        }
    }

    public static void main(String[] args) {
        List<Order> orders=fixtureOrders();
        List<CaptureDelivery> captures=fixtureCaptures();
        List<RefundDelivery> refunds=fixtureRefunds();
        List<Settlement> settlements=fixtureSettlements();
        Set<EventKey> manifest=expectedManifest();

        Summary result=reconcile(
            orders,captures,refunds,settlements,
            manifest,AS_OF
        );

        expect("manifest source events",
            result.expectedSourceEvents(),31);
        expect("observed event identities",
            result.observedSourceEvents(),31);
        expect("missing source events",
            result.missingSourceEvents(),0);
        expect("unexpected source events",
            result.unexpectedSourceEvents(),0);
        expect("physical source rows",result.physicalSourceRows(),33);
        expect("distinct capture business events",
            result.captureBusinessEvents(),9);
        expect("distinct refund business events",
            result.refundBusinessEvents(),7);
        expect("eligible refunds at cutoff",
            result.eligibleRefunds(),6);
        expect("future-effective refunds",
            result.futureRefunds(),1);
        expect("one financial row per order",
            result.orders().size(),8);
        expect("critical DQ findings",
            result.findings().size(),4);
        expect("gate",
            result.recommendation(),"BLOCK_CONFIRMED");

        // One order has two captures and two refunds.
        ReconciledOrder a100=row(
            result,"A","O100","USD"
        );
        expect("A/O100 captured",a100.captured(),10000L);
        expect("A/O100 refund",a100.refunded(),3000L);
        expect("A/O100 payout",a100.expectedPayout(),6900L);

        // Fully refunded order retains a zero net.
        ReconciledOrder a101=row(
            result,"A","O101","USD"
        );
        expect("A/O101 net",a101.net(),0L);

        // Exact retry must not increase VND refunds.
        ReconciledOrder a102=row(
            result,"A","O102","VND"
        );
        expect("A/O102 refund",a102.refunded(),40000L);
        expect("A/O102 net",a102.net(),80000L);

        // Gross mismatch and over-refund are independent.
        requireFinding(
            result,"CAPTURE_SHORTFALL","A","O103",3000
        );
        requireFinding(
            result,"OVER_REFUND","A","O105",500
        );
        requireFinding(
            result,"PSP_PAYOUT_VARIANCE","A","O105",500
        );
        requireFinding(
            result,"ORPHAN_CAPTURE","A","O999",900
        );

        ReconciledOrder a105=row(
            result,"A","O105","USD"
        );
        expect("A/O105 net",a105.net(),-500L);
        expect("A/O105 payout variance",
            a105.variance(),500L);
        ReconciledOrder a106=row(
            result,"A","O106","USD"
        );
        expect("Future refund not applied",
            a106.refunded(),0L);
        expect("A/O106 payout",a106.expectedPayout(),2970L);

        // Cross-tenant O100 is still a distinct order.
        ReconciledOrder b100=row(
            result,"B","O100","USD"
        );
        expect("B/O100 net",b100.net(),15000L);
        expect("B/O100 payout",b100.providerPayout(),14850L);

        expect("USD captured total",
            total(result,"USD","capture"),43000L);
        expect("USD refunds total",
            total(result,"USD","refund"),13500L);
        expect("USD merchant net total",
            total(result,"USD","net"),29500L);
        expect("USD fee total",
            total(result,"USD","fee"),330L);
        expect("USD expected payout total",
            total(result,"USD","expectedPayout"),29170L);
        expect("USD PSP payout total",
            total(result,"USD","providerPayout"),29670L);
        expect("USD variance",
            total(result,"USD","variance"),500L);
        expect("VND captured total",
            total(result,"VND","capture"),120000L);
        expect("VND refunded total",
            total(result,"VND","refund"),40000L);
        expect("VND expected payout total",
            total(result,"VND","expectedPayout"),79200L);
        expect("VND PSP payout total",
            total(result,"VND","providerPayout"),79200L);

        // Mutation A: an identical extra delivery does
        // NOT create an extra capture business event.
        List<CaptureDelivery> exactRetry=
            new ArrayList<>(captures);
        CaptureDelivery original=captures.get(0);
        exactRetry.add(new CaptureDelivery(
            "CD-11",original.eventId(),
            original.tenant(),original.order(),
            original.currency(),original.amountMinor(),
            original.state(),original.effectiveAt(),
            RECEIVED_AT,original.payloadSignature()
        ));
        Summary sameEvent=reconcile(
            orders,exactRetry,refunds,settlements,
            manifest,AS_OF
        );
        expect("extra exact retry does not change amount",
            total(sameEvent,"USD","capture"),43000L);
        expect("same four business findings",
            sameEvent.findings().size(),4);
        expect("physical delivery increased",
            sameEvent.physicalSourceRows(),34);

        // Mutation B: same event ID, DIFFERENT AMOUNT.
        // Must be quarantined; no arbitrary winner.
        List<CaptureDelivery> conflicting=
            new ArrayList<>(captures);
        conflicting.removeIf(
            c->c.deliveryId().equals("CD-02")
        );
        conflicting.add(new CaptureDelivery(
            "CD-02","C100-1","A","O100","USD",
            6100,"CAPTURED",CAPTURE_AT,
            RECEIVED_AT,"pc1001"
        ));
        Summary conflict=reconcile(
            orders,conflicting,refunds,settlements,
            manifest,AS_OF
        );
        boolean conflictFound=conflict.findings().stream()
            .anyMatch(
                f->f.rule().equals(
                    "CAPTURE_EVENT_CONTENT_CONFLICT"
                )
            );
        expect("conflicting retry detected",
            conflictFound,true);
        expect("conflicting event withheld",
            row(conflict,"A","O100","USD").captured(),4000L);

        // Mutation C: remove one expected REFUND event
        // from observations but NOT from source manifest.
        List<RefundDelivery> missingRefund=
            new ArrayList<>(refunds);
        missingRefund.removeIf(
            r->r.eventId().equals("R101-1")
        );
        Summary sourceGap=reconcile(
            orders,captures,missingRefund,settlements,
            manifest,AS_OF
        );
        expect("missing source event detected",
            sourceGap.missingSourceEvents(),1);

        // Mutation D: if cutoff changes, refund R106-1
        // becomes eligible, requiring a NEW snapshot and
        // PSP statement before a production conclusion.
        Summary nextCutoffPreview=reconcile(
            orders,captures,refunds,settlements,
            manifest,Instant.parse(
                "2026-12-11T12:00:00Z"
            )
        );
        expect("future event now eligible in preview",
            nextCutoffPreview.eligibleRefunds(),7);
        expect("new preview has zero future refunds",
            nextCutoffPreview.futureRefunds(),0);

        System.out.printf(
            "manifest=%d observed=%d physical=%d "
                +"captures=%d refunds=%d eligibleRefunds=%d%n",
            result.expectedSourceEvents(),
            result.observedSourceEvents(),
            result.physicalSourceRows(),
            result.captureBusinessEvents(),
            result.refundBusinessEvents(),
            result.eligibleRefunds()
        );
        for (ReconciledOrder r:result.orders()) {
            System.out.printf(
                "%s/%s %s capture=%d refund=%d "
                    +"net=%d expectedPayout=%d "
                    +"PSP=%d variance=%d%n",
                r.key().tenant(),r.key().order(),
                r.key().currency(),r.captured(),r.refunded(),
                r.net(),r.expectedPayout(),
                r.providerPayout(),r.variance()
            );
        }
        for (Finding f:result.findings()) {
            System.out.printf(
                "FINDING %s %s/%s %s delta=%d%n",
                f.rule(),f.tenant(),f.order(),
                f.currency(),f.deltaMinor()
            );
        }
        System.out.println(
            "GATE="+result.recommendation()
            +" — no payment or publication performed."
        );
    }
}
```

### 21.3. Expected Java Output and How to Interpret It

Program output (formatted concisely for readability):

```text
manifest=31 observed=31 physical=33
captures=9 refunds=7 eligibleRefunds=6

A/O100 USD capture=10000 refund=3000
  net=7000 expectedPayout=6900 PSP=6900 variance=0
A/O101 USD capture=6000 refund=6000
  net=0 expectedPayout=0 PSP=0 variance=0
A/O102 VND capture=120000 refund=40000
  net=80000 expectedPayout=79200 PSP=79200 variance=0
A/O103 USD capture=5000 refund=0
  net=5000 expectedPayout=4950 PSP=4950 variance=0
A/O104 USD capture=0 refund=0
  net=0 expectedPayout=0 PSP=0 variance=0
A/O105 USD capture=4000 refund=4500
  net=-500 expectedPayout=-500 PSP=0 variance=500
A/O106 USD capture=3000 refund=0
  net=3000 expectedPayout=2970 PSP=2970 variance=0
B/O100 USD capture=15000 refund=0
  net=15000 expectedPayout=14850 PSP=14850 variance=0

FINDING CAPTURE_SHORTFALL A/O103 USD delta=3000
FINDING OVER_REFUND A/O105 USD delta=500
FINDING PSP_PAYOUT_VARIANCE A/O105 USD delta=500
FINDING ORPHAN_CAPTURE A/O999 USD delta=900
GATE=BLOCK_CONFIRMED — no payment or publication performed.
```

**Note:** In actual execution, findings print sorted by `tenant→order→rule`, so the table above summarizes **identical figures** without guaranteeing exact log line order. The Java program employs a **separate manifest** yet still operates on synthetic lesson data with zero live production guarantees.

### 21.4. Four Mutation Tests Explaining Why Each Check Matters

| Mutation | Expected Outcome | Risk Prevented |
| --- | --- | --- |
| Add `CD-11` identical to `C100-1` | Physical rows = 34, USD captured remains 43,000 | Double capture from retries |
| Mutate `CD-02` C100-1 from 6,000→6,100 | `CAPTURE_EVENT_CONTENT_CONFLICT`; ambiguous amount withheld | “Pick latest row” corrupting money |
| Remove `R101-1` from observed while keeping manifest | `missingSourceEvents=1`; no exact PASS | Silent source data loss |
| Advance as-of to Dec 11 while reusing old statement | R106 becomes eligible (7/7); demands fresh snapshot/PSP statement | Mixing future financial state with stale provider data |

**Never treat the “next cutoff” mutation result as settlement truth.** It solely demonstrates why shifting a cutoff invalidates stale comparisons; production must cut a **new run/version** accompanied by refreshed source and PSP statements.

### 21.5. Limitations of the Java Program

- Reconciles over **one selected order state per key**, without performing live CDC/stateful latest-version selection.
- Aggregates by `(tenant, order, currency)` while keeping per-event evidence, yet omits provider payout batches, partial settlements/chargebacks, taxes, coupons, and FX conversions.
- `Settlement` in this fixture is one source row per order; production statements often contain multiple lines across varying clearing dates.
- Identifies source events by `(stream, tenant, eventId)`; real providers may scope by merchant account, environment, and event type/version.
- Uses `Math.addExact/subtractExact` for amounts; production must handle overflow in source totals, arbitrary precision, and currency exponent scaling.
- Performs no live webhook/signature cryptography; `payloadSignature` fields are **synthetic labels**, not real security digests.
- Lacks durable checkpoints, idempotent publishers, RBAC, secrets management, PII controls, or bank-statement verification.
- Omits **independent expected rule manifests and owner approvals**, making Java's REVIEW branch strictly a **preview** rather than proof of release clearance.
- No runtime QA testing occurred during lesson authoring; assertions express **theoretical fixture expectations**.

## 22. Payment Lifecycle: Real-World Cases Requiring Extension

### 22.1. Authorization ≠ Capture ≠ Settlement

A payment may traverse:

```text
Order created
  -> payment AUTHORIZED
  -> CAPTURED (partial or full)
  -> REFUND_REQUESTED
  -> REFUND_SUCCEEDED / REFUND_FAILED
  -> SETTLEMENT_PENDING
  -> SETTLED by provider
  -> BANK_PAYOUT_CONFIRMED
```

These state names are **illustrative**; PSPs vary in state machines, supporting multiple partial captures, authorization expiry, partial voids, per-shipment captures, chargebacks/disputes, and reversed refunds. Reconciliation must pin **source semantics**, never assuming identical API strings carry identical meaning across providers.

### 22.2. Valid Partial Capture vs Capture Shortfall

Order `A/O103` has gross 8,000 and captured 5,000; the fixture **assumes full collection by snapshot**, flagging `CAPTURE_SHORTFALL=3,000`. However, if only 5,000 has shipped on a split-fulfillment order:

```text
order gross: 8000
authorized capture budget: 8000
shipments fulfilled by as-of: 5000
legitimately captured: 5000
remaining authorized for unfulfilled shipment: 3000
```

then 3,000 is **expected outstanding**, not a defect. Production requires `capture_due_minor`, `fulfilled_minor`, `capture_deadline`, **business reason codes**, and authoritative shipment ledgers. Never force a single-shipment capture rule onto split-shipment orders.

### 22.3. Requested Refunds Are Not Yet Succeeded

An order carrying a 2,000 refund ticket does not prove the PSP returned 2,000. While a refund sits at `REQUESTED/PROCESSING`, track it as **pending refund liability/workflow** rather than subtracting from cash captured at as-of. Once the provider emits `SUCCEEDED`, cut a new run per effective timestamp and tie it back to PSP/bank ledgers.

### 22.4. Chargebacks and Disputes Are Distinct Movements

A chargeback can occur post-settlement with dedicated fees and timelines. Rules counting only refunds will diverge from PSP payout on disputed orders. Never mask this with wide tolerances; ingest a **dispute/chargeback ledger** with dedicated movement types and align statement reconciliation to the PSP contract.

### 22.5. Fees, Reserves, and Provider Adjustments

PSP payouts frequently batch multiple merchants/orders while netting fees, withheld reserves, reversals, payout wire fees, and FX. In production:

```text
gross successful captures
- successful refunds
- chargebacks / dispute debits (if contract)
- provider fees
- reserves / adjustments
= provider net payable for settlement batch
-> bank payout reconciliation by payout ID/date
```

Each adjustment requires its **own grain and source event ID**. Never apply the simplified `captured - refund - fee` equation when a PSP introduces movement categories omitted by this fixture; **extend contracts, schemas, and expected manifests first**.

### 22.6. Rounding, FX, and Currency Precision

USD typically uses cents while standard VND carries zero minor decimals. Multi-currency transactions involve:

- Order currency and gross in original billing currency.
- Capture currency and settled amount at the PSP.
- Refund currency, FX rate, and settled amount when refunded.
- Fee currency, rounding rule, and markup.
- Payout currency, bank FX rate, and credited bank cash.

Not every numeric difference signals fraud or bugs; valid FX spreads and timing exist per contract. Nevertheless, **`FX_UNKNOWN`/`ROUNDING_POLICY_UNKNOWN`** must emit **`UNASSESSED`** instead of summing incompatible currencies.

## 23. Ledger Sources, Accounting Dates, and Cutoff Periods

### 23.1. Four Distinct “Dates” Easily Confused

| Field | Example | Meaning |
| --- | --- | --- |
| `order_created_at` | Order placed | Sales / order recognition timestamp |
| `capture_effective_at` | PSP completes capture | Captured cash-flow timestamp |
| `refund_effective_at` | PSP completes refund | Effective refund cash-flow timestamp |
| `settlement_date` | PSP/bank clears and transfers | Ledger / payout period |

An order placed today may capture tomorrow; a refund on an old order may settle next month. Summing **orders created today** against **PSP payouts settled today** without mapping settlement periods flags huge false discrepancies caused by **timing differences**, not monetary errors. Define **cutoff/attribution policies** before writing SQL.

### 23.2. Payout-Batch Reconciliation May Require Bridge Tables

A PSP statement often bundles:

```text
payout_batch_id = BATCH-P1
  captures of orders X/Y/Z
  refunds of older orders A/B
  fees + chargebacks + reserves
  bank transfer with payout_reference T123
```

Here the reconciliation key ceases to be a plain `order_id`. You need:

```text
source capture/refund movement
  -> provider settlement movement ID
  -> payout batch ID / merchant account / currency
  -> bank statement line / transfer reference
```

Validate source movement IDs first, then reconcile along **movement → payout batch → bank**; never cross-join daily orders and refunds against statements.

### 23.3. Provider Finality vs Bank Confirmation

A PSP statement displaying `SETTLED` does not independently verify that cash landed on time in your bank account. Reconcile against an authoritative **bank statement or treasury ledger** via payout ID, clearing currency, bank fees, and due dates. This lesson checks **provider-reported payouts** only and must never be claimed as **completed bank reconciliation**.

### 23.4. Accounting Restatements Must Never Quietly Rewrite History

`R106-1` takes effect on Dec 11; snapshots on Dec 10 and Dec 11 legitimately report different nets/payouts per contract. Handle this via **versioned evaluations/reports** recording `as_of` and source snapshots plus consumer restatement notices when needed. Never silently overwrite yesterday's `expected_payout_minor` as though consumers always saw today's figures.

## 24. Quality Gates and Pre-Publication Approvals

### 24.1. Production Gates Need More Than the Four Known Findings

The reconciliation layer distinguishes at least three output classes:

```text
Known monetary/ref-integrity failures:
  CAPTURE_SHORTFALL, OVER_REFUND,
  PSP_PAYOUT_VARIANCE, ORPHAN_CAPTURE.

Coverage/verification:
  source manifests, rule obligations, evaluated counts,
  PSP/bank evidence, source signature/authority, late data.

Decisions:
  BLOCK_CONFIRMED / UNASSESSED / REVIEW_REQUIRED
  -> separate APPROVAL -> versioned PUBLISH.
```

Any **confirmed HARD failure** blocks immediately. Without confirmed failures yet lacking complete source coverage or critical rule execution, emit **`UNASSESSED`** — never equate 0 findings with PASS. Only when all required obligations finish cleanly per policy does the run enter **`REVIEW_REQUIRED`** for authorized sign-off.

### 24.2. Never Let a Percentage Threshold Waive Financial Integrity

An acceptable error budget for product-tag typos in analytics does not translate to payment ledgers: **over-refunds, double captures, missing order references, or currency mismatches** typically mandate **HARD** blocks under financial risk policy. Never downgrade a payment anomaly merely because “discrepancy < 1% of revenue”.

### 24.3. Decision Summary for the Fixture's 4 Findings

```text
evaluation_run: RECON-20261210-1200
source_identity_coverage: synthetic 31/31
capture_business_events: 9 (1 orphan)
refund_business_events: 7 (1 future effective)
eligible_refund_events: 6
critical findings: 4
impacted order keys: 3 (A/O103, A/O105, A/O999)
gate_recommendation: BLOCK_CONFIRMED
approval_state: NOT_REQUESTED
publication_state: NOT_PUBLISHED
next: resolve source/amount discrepancies with owners,
      correct by source event/version and rerun on
      a pinned new snapshot; seek approval if eligible.
```

**Never publish** `USD expected payout = 29,170` as certified settled revenue: it embeds a **−500 net from an over-refund** and ignores an external **900 orphan capture**. It is an **investigative computation**, not a finalized financial ledger.

### 24.4. Record Quarantine vs Full-Batch Block

For financial consumers, even one broken payment can mandate halting the entire batch when aggregates, cross-order dependencies, or statement periods cannot be cleanly isolated. If **partial publication** is permitted, you must:

- Identify a partition/key scope provably independent for reconciliation and uniqueness.
- Emit explicit manifests of included and excluded keys alongside consumer restrictions.
- Label outputs **`INCOMPLETE`** so consumers never treat partial payouts as period totals.
- Require owner approval, expiry, rollback paths, and downstream acknowledgement.
- Never omit `A/O999` from raw source logs and pretend zero orphans existed.

In this fixture, we **block the entire preview** so learners never accidentally publish unverified monetary totals.

### 24.5. Remediation Is Not Hand-Editing Curated Totals

When `A/O105` flags an over-refund, verify with the PSP whether 4,500 truly settled, whether the source misrecorded the amount, or whether an unmodeled prior-period adjustment applies. Legitimate paths include **provider correction events, refund reconciliation, chargeback ledger entries, or recovery workflows** per policy. Never manually overwrite `refund_minor=4000` in a curated table just to zero out the variance.

## 25. Structuring Findings, Incidents, and Ownership

### 25.1. Evidence Envelope per Finding

```text
incident_case_id / finding_id
evaluation_run_id and policy_version
tenant / merchant PSP account / order currency
rule_id / rule_version / severity
source event IDs + source object/version refs
raw delivery IDs (when duplicate/conflict)
expected source manifest refs + coverage
observed capture/refund/fee/payout values
expected amount/variance with sign and currency
capture/refund effective timestamps / as-of cutoff
data product, affected consumer scopes
DQ owner and business/source steward
status, remediation action, approval and close evidence
```

Never expose bank account numbers, emails, addresses, or payment tokens inside public metric labels or tickets. Store raw payloads and ledger snapshots in **restricted evidence vaults** governed by security policy.

### 25.2. Triage Ownership for Each Fixture Finding

| Finding | First Check | Required Owners |
| --- | --- | --- |
| `CAPTURE_SHORTFALL A/O103` | Fulfillment/capture schedule, PSP capture logs | Order owner + payments ops |
| `OVER_REFUND A/O105` | Refund state, linked capture, remaining refundable balance | Refund service + PSP reconciliation |
| `PSP_VARIANCE A/O105` | PSP statement, unmodeled fees/adjustments/chargebacks | Treasury/finance + PSP ops |
| `ORPHAN_CAPTURE A/O999` | Source order registry, tenant mapping, split/stale feeds | Ingestion/platform + order service |

Both findings on `O105` should **link under one incident** if sharing a single root cause while preserving individual rule evidence across both ledger boundaries. If a source defect spans multiple PSP batches, expand blast-radius analysis to previously published reports.

### 25.3. Verifiable Remediation Workflow

```mermaid
flowchart TD
    A["DQ finding created"] --> B["Pin source snapshot + secure evidence"]
    B --> C["Assign owner and impact tier"]
    C --> D["Verify source and provider ledger"]
    D --> E{"Data bug, rule bug, or timing?"}
    E -->|"Source data"| F["Provider/source correction version"]
    E -->|"Rule code"| G["New rule/evaluator version"]
    E -->|"Timing difference"| H["Due date / watermark / pending evidence"]
    F --> I["Replay / re-evaluate full expected scope"]
    G --> I
    H --> I
    I --> J{"All critical checks resolved?"}
    J -->|"No"| C
    J -->|"Yes"| K["Risk approval + new publication version"]
    K --> L["Downstream consumer verification"]
```

**Closing an incident** demands verifying the source fix, gate re-evaluation, new publication version, and consumer state — never close merely because an alert temporarily cleared.

## 26. Operational Monitoring and Quality Metrics

### 26.1. Separating Ingestion Telemetry from DQ Metrics

| Metric | Grain / Denominator | Meaning |
| --- | --- | --- |
| `recon_expected_event_id_n` | Run/stream/tenant | IDs declared in authoritative manifest |
| `recon_observed_unique_event_n` | Run/stream/tenant | Distinct business source IDs received |
| `recon_raw_delivery_n` | Stream/delivery | Physical deliveries including retries |
| `recon_exact_retry_n` | Source business event | Redeliveries with identical payloads |
| `recon_event_content_conflict_n` | Source event ID | One ID carrying multiple payload variants |
| `recon_source_missing_event_n` | Manifest expected IDs | Expected events not yet observed |
| `recon_unexpected_source_event_n` | Observed IDs | Events absent from expected manifest |
| `recon_capture_orphan_n` | Capture event | Captures lacking parent order |
| `recon_refund_bad_capture_ref_n` | Refund event | Refunds referencing missing/wrong capture |
| `recon_refund_over_capture_n` | Capture/order | Refunds exceeding captured balance |
| `recon_capture_shortfall_minor` | Order/currency | Gross due minus captured |
| `recon_psp_variance_minor` | Order/currency | PSP payout − expected payout |
| `recon_future_effective_refund_n` | Refund event | Observed yet effective post-cutoff |
| `recon_rule_evaluation_error_n` | Rule/run | Evaluator failures (not valid source data) |
| `recon_gate_blocked_n` | Data product/run | Blocked gates |
| `recon_gate_unassessed_n` | Data product/run | Runs lacking source/rule evidence |
| `recon_last_approved_age_seconds` | Published artifact | Age of latest approved publication |
| `recon_payout_lag_seconds` | PSP payout batch | Clearing/bank settlement lag |
| `recon_collector_heartbeat_age` | Monitoring collector | Detects dead/stalled telemetry collectors |
| `recon_remediation_age_seconds` | Incident/finding | Elapsed unresolved defect age |

**Never place raw order IDs, customer accounts, or PSP tokens inside public metric labels.** Grouping DQ metrics by tenant/currency/product can raise cardinality, so bound label sets and route row details to restricted evidence stores. Delivery retry rates are completely distinct from duplicate-payment rates; precise metric naming prevents executive misinterpretation.

### 26.2. Reporting Deliveries, Distinct Events, and Retries

```sql
WITH all_source AS (
    SELECT 'ORDER'::TEXT AS stream,COUNT(*) physical_rows,
           COUNT(DISTINCT (tenant_id,source_event_id))
               AS unique_event_n
    FROM dq_ip_orders
    UNION ALL
    SELECT 'CAPTURE',COUNT(*),
           COUNT(DISTINCT (tenant_id,capture_event_id))
    FROM dq_ip_capture_deliveries
    UNION ALL
    SELECT 'REFUND',COUNT(*),
           COUNT(DISTINCT (tenant_id,refund_event_id))
    FROM dq_ip_refund_deliveries
    UNION ALL
    SELECT 'SETTLEMENT',COUNT(*),
           COUNT(DISTINCT (tenant_id,settlement_event_id))
    FROM dq_ip_settlements
)
SELECT
    stream,physical_rows,unique_event_n,
    physical_rows-unique_event_n AS extra_deliveries
FROM all_source
ORDER BY stream;
```

Expected:

| Stream | Physical rows | Unique IDs | Extra deliveries |
| --- | ---: | ---: | ---: |
| CAPTURE | 10 | 9 | 1 |
| ORDER | 8 | 8 | 0 |
| REFUND | 8 | 7 | 1 |
| SETTLEMENT | 7 | 7 | 0 |

**Extra deliveries ≠ duplicate cash.** Only after verifying payload signatures, content variants, and source states can redeliveries be classified as exact retries versus integrity conflicts.

### 26.3. Multi-Dimensional Metrics Require Exact Denominators

```text
source event coverage:      31 observed / 31 expected
capture orphan share:       1 / 9 unique capture events
refund link-ok share:       6 / 6 eligible refund events
future-effective share:     1 / 7 unique refund events
reconciliation findings:    4 rule findings
impacted order identities:  3 keys incl orphan A/O999
financial source rows:      33 physical deliveries
order financial rows:        8 tenant/order/currency keys
```

**Never divide 4 findings by 8 orders and report “50% faulty orders”**: `O105` contributes two findings and `O999` is not in the orders table. Measuring *affected expected orders* counts `A/O103` and `A/O105` as **2/8 orders**, leaving orphan `A/O999` as **one external exception key**. Measuring *business keys touched by findings* reports **3 keys**; define each denominator unambiguously before publishing.

### 26.4. Detecting Stale Monitors

If `recon_event_content_conflict_n=0` while the collector halted and skipped the latest batch, zero proves nothing about uniqueness. Track **expected check schedules, collector heartbeats, source watermarks, last evaluated as-of, and required obligations**; whenever stale, dashboards must show `STALE/UNASSESSED`, never green.

### 26.5. Tying SLOs/SLAs to Business Risk

A financial data product may mandate **detecting variances within a tight window after provider statements finalize**, bounded recovery, traceable audit evidence, and zero reliance on unapproved outputs. SLOs require crisp **start/end boundaries**, separating source latency, validator latency, and approval latency. Never impose a blanket “15 minutes for everything” SLO when PSP/bank clearing settles daily with asymmetric obligations.

## 27. SQL/Java Performance and Correctness at Scale

### 27.1. Suggested Indexes for the PostgreSQL Lesson

```sql
-- Example indexes: choose after EXPLAIN/benchmark
-- on representative data and partition layout.
CREATE INDEX dq_ip_capture_event_lookup
ON dq_ip_capture_deliveries (
    run_id,tenant_id,capture_event_id,
    received_at,delivery_id
);

CREATE INDEX dq_ip_refund_event_lookup
ON dq_ip_refund_deliveries (
    run_id,tenant_id,refund_event_id,
    received_at,delivery_id
);

CREATE INDEX dq_ip_refund_capture_lookup
ON dq_ip_refund_deliveries (
    run_id,tenant_id,capture_event_id
);

CREATE INDEX dq_ip_settlement_order_lookup
ON dq_ip_settlements (
    run_id,tenant_id,order_id,currency
);
```

Do not assume these indexes optimize every workload. They incur **write overhead, storage footprint, and planner tradeoffs**; temporal/source partitioning and key skew can still spill `Sort`/`HashAggregate`/`WindowAgg` to disk. Always benchmark against frozen snapshots, identical rule semantics, and verified output equivalence.

### 27.2. Execution Plans Must Preserve Deduplication Logic

```sql
EXPLAIN (ANALYZE, BUFFERS)
SELECT
    tenant_id,order_id,currency,
    captured_minor,refunded_minor,payout_variance_minor
FROM dq_ip_order_financials
WHERE run_id='RECON-20261210-1200';
```

**This statement is for learners to inspect in a sandbox**, not a recorded benchmark. Timings on 33 rows do not extrapolate to 100M event deliveries. Record engine/version, input skew, concurrency, actual rows, partitions scanned, sort spills, temp I/O, CPU, memory, P95/P99 latencies, and diff exact outputs before/after any optimization.

### 27.3. Production Scaling Beyond In-Memory Java Lists

The demo Java code uses in-memory Maps/Lists for clarity; production pipelines typically need:

```text
stream source partitions with immutable offsets
  -> strict parse and amount/currency validity
  -> idempotent event-ID/content checks
  -> key-sharded capture/refund state
  -> expected-manifest and per-key reconciliation
  -> bounded secure evidence records
  -> checkpoint and versioned DQ gate
```

Avoid `O(N²)` pairwise scans across captures/refunds or unbounded `List`s on hot merchant accounts. Establish **state retention/windowing, repartitioning/fencing, and exact business keys** before micro-optimizing CPU.

### 27.4. Distributed “Local Pass” Never Equals Global Pass

If `A/O100` capture `C100-1` lands on partition 1, `C100-2` on partition 2, and refunds on partition 3, each worker sees an incomplete slice. Perform **global reconciliation keyed by `(tenant, order, currency)`** alongside global source manifests before releasing final numbers. Merging local `SUM`s without cross-partition event deduplication risks double counting retries or masking missing IDs.

### 27.5. Arithmetic Overflow and Underflow Are Technical Quality Faults

Java's `Math.addExact/subtractExact` throws `ArithmeticException` upon `long` overflow; PostgreSQL `SUM(BIGINT)` widens to `numeric`, whereas multiplication for budgets/FX requires precision checks. Production must catch overflows as **`EVALUATION_ERROR/UNASSESSED`** with evidence rather than wrapping negative and misreporting business over-refunds. Use `BigDecimal` with explicit currency scale and rounding when required.

## 28. Replays, CDC, and Auditable Remediation

### 28.1. Exact Retries and Replays Must Be Idempotent

PSP webhooks frequently retry before consumer acknowledgement. Financial effect idempotency keys should incorporate **provider account, tenant, event type, source event ID, and source version** as required. When identical IDs arrive with altered payloads, raise a **content conflict** rather than silencing anomalies via `ON CONFLICT DO NOTHING`. Track raw delivery counts separately from business effects.

### 28.2. Refunds May Legitimately Transition From REQUESTED to SUCCEEDED

In live feeds, one refund ID may exhibit a **state transition** from `REQUESTED` to `SUCCEEDED` across two distinct source versions. This is not necessarily a conflict if the provider **explicitly specifies revision semantics and authoritative ordering**:

```text
refund_event_id = R1
source_revision = 1, state=REQUESTED
source_revision = 2, state=SUCCEEDED
effective time and provider signature/version
```

This fixture treats deliveries sharing **the same event identity within one snapshot** as delivery attempts of **one immutable observation**. Extending to CDC revisions requires embedding `source_revision` into event identity or applying an approved state-selection rule; **never pick the row with latest `ingested_at`** as arbitrary source truth.

### 28.3. Late Events and Backfills

Suppose `R100-2` took effect on Dec 9 yet reached ingestion after the Dec 10 12:00 cutoff:

- Distinguish **known-at** from **effective-at** reports.
- Persist source version, arrival/processing timestamps, and backfill reason codes.
- Re-evaluate impacted orders and provider settlement windows.
- Issue **versioned restatements** and notify consumers of prior reports.
- Retain prior decision evidence and frozen snapshots for audit.

Never overwrite prior decisions; never drop late-arriving valid events permanently solely because they arrived past cutoff.

### 28.4. Corrections Require Both Source and Downstream Traceability

When fixing `A/O105`:

```text
source correction event/version or PSP statement adjustment
  -> immutable raw evidence
  -> new reconciliation evaluation run
  -> exact source manifest / rule coverage
  -> DQ decision and approval
  -> versioned ledger/report publication
  -> downstream cache/report/consumer reconciliation
```

Never mutate `dq_ip_findings` directly to `PASS` or adjust provider payouts without provider authority. If downstream dashboards keep serving stale outputs after a new version publishes, **the incident remains open**.

### 28.5. Security During Replay and Debugging

Raw refund/capture payloads often carry PII, bank account references, or sensitive payment metadata; keep raw object/byte references inside restricted access zones. Never inject raw payloads into metric labels, chat logs, or unprivileged test fixtures. This lesson's synthetic fixture uses dummy codes and performs no live PSP/bank API calls.

## 29. Runbook and Anti-Patterns to Avoid

### 29.1. Minimum Runbook When the Gate BLOCKs

1. **Lock scope**: pin run, source snapshot, manifest, as-of, tenant, currency, and affected PSP accounts.
2. **Preserve evidence**: raw delivery IDs, event IDs, source object/version refs, rule implementation version, restricted evidence pointers.
3. **Block bad release**: halt new artifacts, identify prior approved version/freshness; never promote unapproved previews.
4. **Classify root cause**: missing order state/source, PSP event conflict, capture shortfall, bad refund, statement fees/FX, late data, or rule bug.
5. **Cross-check authorities**: order ledger, PSP captures/refunds, independent manifest, PSP settlement, bank payout (when applicable).
6. **Fix at the right layer**: new source correction version, missing-event replay, rule version fix, or approved period/fee contract update.
7. **Idempotent replay**: prevent double capture/refund while keeping raw retry history; validate refreshed manifest.
8. **Re-evaluate full obligations**: manifests, content variants, links, currencies, amounts, cutoffs, and settlements.
9. **Request approval for new publication version**: document scope, risk, owner, expiry, consumer restrictions, and rollback plan.
10. **Verify downstream**: confirm dashboards, payouts, caches, exports, reports, consumer ACKs, and incident closure evidence.

### 29.2. Anti-Pattern Reference Table

| Anti-Pattern | Why It Fails | Remediation |
| --- | --- | --- |
| `SUM(capture)` after joining refunds | 2×2 fan-out multiplies money | Aggregate independently at event/order grain |
| Counting deliveries as business events | Retries double-count cash | Group by event ID + compare full payloads |
| Deduplicating `ROW_NUMBER=1` on conflicting payloads | Hides source corruption | WITHHOLD and quarantine |
| Deduplicating by `event_id` without tenant | Merges separate merchants | Scope by tenant/provider account |
| Using `order_id` as global PK | Collides A/O100 and B/O100 | Composite business key |
| Summing USD + VND | Unit mismatch | Currency-segmented totals |
| Storing money as `double` | Binary rounding/precision drift | Minor units via `NUMERIC`/`BigDecimal` |
| `INNER JOIN` dropping orphan captures | Silences real unlinked money | Anti-joins / identity audit |
| Deriving expected IDs from observed rows | Coverage reports fake “100%” | Independent producer manifest |
| Treating `0 fault rows` as PASS | Unexecuted rules look clean | Explicit rule coverage / `UNKNOWN` |
| Deducting `REQUESTED` refunds | Refunds haven't settled | Require `SUCCEEDED`/terminal state |
| Deducting future-effective refunds early | Corrupts historical net | Effective-as-of filtering |
| Mixing post-cutoff arrivals into frozen snapshots | Breaks reproducibility / look-ahead | Pin known-at source snapshots |
| Checking refund ≤ order gross only | Misses per-capture allocation overruns | Per-capture allocation checks |
| Rebinding bad capture links by `order_id` | Corrupts lineage | Enforce exact `capture_event_id` link |
| Clamping `GREATEST(net, 0)` early | Hides over-refunds | Preserve negative net and findings |
| Zero PSP variance ⇒ gross collected | Shortfalls can still exist | Separate order↔capture and PSP checks |
| PSP `SETTLED` ⇒ bank cash received | Distinct clearing boundaries | Separate bank-ledger confirmation |
| Treating missing settlement line as 0 payout | Hides due/lag/missing sources | Check settlement schedules + manifests |
| Folding fees into refunds | Loses movement semantics | Separate movement types/grains |
| Sharing numeric tolerances across USD/VND | Asymmetric unit scales | Per-currency rounding/tolerance policy |
| Labeling chargebacks as refunds | Misstates dispute liability | Dedicated dispute movement type |
| Adding finding deltas into total “loss” | Multi-rule double counting | Separate findings from financial totals |
| 31/31 manifest ⇒ valid business transactions | Orphans can still exist in manifest | Enforce link/amount/settlement gates |
| Overwriting raw rows on source fix | Destroys reproducibility | Immutable history + restatements |
| Quietly mutating published reports on late events | Consumers remain unaware | Versioned restatements |
| Treating `REVIEW_REQUIRED` preview as `PUBLISHED` | Bypasses authorization | Separate approval/publisher |
| Counting rule errors as 0 failed ⇒ PASS | Insufficient evidence | `UNASSESSED`/`HOLD` |
| Comparing row counts after query optimization | Could drop/swap IDs or amounts | Exact evidence and decision diffs |
| Emitting raw account/order IDs in metric labels | PII exposure / cardinality explosion | Low-cardinality aggregates + restricted refs |
| Re-running with stale unverified manifests | Scope drift | Pin run, snapshot, cutoff, authority |
| Non-idempotent replay | Duplicates captures/refunds/settlements | Event identity + fencing |

### 29.3. Batch Investigation Report Template

```text
Case: synthetic/RECON-20261210-1200
Manifest: 31/31 source events; 33 delivery rows.
Duplicate deliveries: 2 exact retries, 0 content conflicts.
As-of: 2026-12-10T12:00Z; future refunds: 1.
Order universe: 8 orders, two tenants and two currencies.
USD expected payout: 29170 minor; provider payout: 29670.
VND expected payout: 79200 minor; provider payout: 79200.
Findings: 4, affected business keys: 3.
Evidence refs: restricted; source/PSP authority synthetic.
Gate: BLOCK_CONFIRMED.
Approvals: NOT REQUESTED; new publication: NONE.
Resolution: verify O103, O105, O999 source records
  and PSP contract/settlement adjustments; correct
  through new source versions and reassess full scope.
```

**This is synthetic practice evidence**, not a completed bank reconciliation certificate; `PSP payout` does not replace bank-ledger verification.

## 30. Matrix of 90 Integrated Test Cases

Every test case pins **run/source snapshot/manifest, tenant, order/capture/refund identities, currency, effective/received timestamps, provider state, expected rule outcome, and evidence**. Hypothetical source edits must create a **new snapshot/test run**, never silently overwriting expected history.

| ID | Test Scenario | Expected Outcome |
| --- | --- | --- |
| T01 | Fixture contains 8 orders | `orders=8` in a single run |
| T02 | Tenants A and B both hold O100 | Two distinct business keys |
| T03 | `A/O100` gross 10000 USD minor | Matches order snapshot |
| T04 | `B/O100` gross 15000 USD minor | Never merged with A/O100 |
| T05 | `A/O102` currency VND | Never summed into USD |
| T06 | `A/O104` status CANCELLED | Captured 0 / refunded 0 |
| T07 | Fully refunded `A/O101` | Captured 6000, refunds 6000, net 0 |
| T08 | Physical capture deliveries | 10 |
| T09 | Unique capture business IDs | 9 |
| T10 | Capture C100-1 delivered twice | One business event, `content_variant=1` |
| T11 | Mutate C100-1 CD-02 amount to 6100 | `CAPTURE_EVENT_CONTENT_CONFLICT` |
| T12 | Capture event not in state CAPTURED | Excluded from captured sum |
| T13 | Negative capture amount | Validation finding, not silently summed |
| T14 | A/O100 two captures 6000+4000 | Captured 10000, no multiplication |
| T15 | B/O100 single capture 15000 | Isolated from tenant A |
| T16 | Capture CX999-1 amount 900 USD | `ORPHAN_CAPTURE` |
| T17 | Orphan event present in expected manifest | Source coverage still matches |
| T18 | Capture currency differs from order currency | `CAPTURE_CURRENCY_MISMATCH` |
| T19 | Capture submitted for cancelled order | `CANCELLED_ORDER_CAPTURED` |
| T20 | Captured exceeds gross without contract | `CAPTURE_OVERRUN` |
| T21 | Physical refund deliveries | 8 |
| T22 | Unique refund business IDs | 7 |
| T23 | Refund R102-1 delivered twice identically | Deduct 20000 once |
| T24 | R102-1 retry points to different capture ref | Event content conflict; withheld |
| T25 | Refund R100-1 2000 linked to C100-1 | `LINK_OK` |
| T26 | Refund R100-2 1000 linked to C100-2 | `LINK_OK` |
| T27 | Refund references nonexistent capture | `MISSING_CAPTURE_REFERENCE` |
| T28 | Refund links to capture on another order | `REFUND_WRONG_ORDER` |
| T29 | Refund currency differs from capture | `REFUND_CURRENCY_MISMATCH` |
| T30 | Refund links to uncaptured attempt | Excluded from valid refunds |
| T31 | Refund in state REQUESTED | Not deducted from merchant net |
| T32 | Refund in state FAILED/REJECTED | Not deducted; audit retained |
| T33 | R106-1 carries future effective timestamp | Excluded at Dec 10 cutoff |
| T34 | R106-1 received prior to cutoff | Does not imply already effective |
| T35 | Eligible unique refund events | 6 |
| T36 | Six eligible refunds hold valid links | 6/6 `LINK_OK` |
| T37 | R105-1 4500 > C105-1 4000 | `OVER_REFUND` delta 500 |
| T38 | Aggregate refund A/O102 | 40000 VND, not 60000 |
| T39 | Refund A/O100 | USD 3000 |
| T40 | Refund A/O101 | USD 6000 |
| T41 | Total eligible USD refunds | 13500 minor |
| T42 | Total eligible VND refunds | 40000 minor |
| T43 | A/O100 expected payout | USD 6900 minor |
| T44 | A/O102 expected payout | VND 79200 minor |
| T45 | A/O103 capture shortfall | USD 3000 minor |
| T46 | A/O103 PSP payout variance | Zero despite gross/capture mismatch |
| T47 | A/O105 net | −500 USD minor, unclamped |
| T48 | A/O105 PSP payout=0 | Expected −500 ⇒ variance +500 |
| T49 | A/O106 refund effective post-cutoff | Refund 0, expected payout 2970 on Dec 10 |
| T50 | A/O104 missing PSP settlement line | Zero expected permitted per fixture |
| T51 | Nonzero expected payout missing statement | PENDING/MISSING finding per due policy |
| T52 | Settlement on nonexistent order | `ORPHAN_SETTLEMENT` |
| T53 | Settlement currency differs from order | Never merged or implicit FX |
| T54 | Duplicate PSP fee/settlement line | Detect double fee / settlement identity |
| T55 | Total USD captured from valid orders | 43000 |
| T56 | Total raw USD captures incl. orphan | 43900 |
| T57 | USD merchant net | 29500 |
| T58 | USD PSP fees | 330 |
| T59 | USD expected payout | 29170 |
| T60 | USD reported PSP payout | 29670 |
| T61 | USD payout variance | +500 |
| T62 | VND capture/refund/net | 120000/40000/80000 |
| T63 | VND payout/fee | 79200/800 |
| T64 | Summing USD/VND minor units without FX | Reject meaningless aggregate |
| T65 | Naive join A/O100 2 captures × 2 refunds | 4 rows; double counting caught |
| T66 | Grouping only by order_id O100 | Cross-tenant merge caught |
| T67 | Expected source identity count | 31 |
| T68 | Physical source rows across streams | 33 |
| T69 | Fixture expected→observed anti-join | 0 missing |
| T70 | Fixture observed→expected anti-join | 0 unexpected |
| T71 | Missing source ID masked in physical count by retry | Anti-join detects missing event |
| T72 | Unknown source event outside manifest | Unexpected source event finding |
| T73 | Expected manifest built from actual | Coverage oracle invalid; test FAILs |
| T74 | Unverified/empty manifest outside contract | UNASSESSED, never PASS |
| T75 | Source event with conflicting payloads | Refuse arbitrary `rn=1` selection |
| T76 | Unexecuted rule emits zero failures | `UNASSESSED_REQUIRED_RULE` |
| T77 | Complete raw manifest yet orphan exists | BLOCK despite matched manifest |
| T78 | Fixture financial findings count | Exact 4 rule findings |
| T79 | Distinct impacted business keys | 3: A/O103, A/O105, A/O999 |
| T80 | Summing four deltas as financial loss | Wrong grain; prohibited |
| T81 | Fixture gate decision | `BLOCK_CONFIRMED` |
| T82 | Gate preview lacking approval | `NOT_PUBLISHED` |
| T83 | Advance R106 cutoff to Dec 11 | Requires new run/source evidence |
| T84 | Late refund effective before yet received after cutoff | Versioned restatement + consumer notice |
| T85 | Unmodeled chargebacks/adjustments | Extend ledger; cannot claim bank reconciled |
| T86 | Multiple PSP payout lines per order | Aggregate settlement grain without multiplying |
| T87 | Distributed local pass missing global key merge | Global audit mandatory |
| T88 | Java `long` sum overflow | `Math.addExact` throws; `EVALUATION_ERROR` |
| T89 | Metrics carrying raw payment account labels | Privacy/security breach |
| T90 | Report fixed while downstream cache serves stale version | Remediation pending; incident open |

### 30.1. Four Priority Mutation Tests

**Mutation A — real duplicate charge or mere retry?** Add a delivery for `C100-1` sharing identical event ID/payload: `raw deliveries` rises while `captured_minor` remains **unchanged**. Alter the retry amount to 6,100: triggers **content conflict**, refusing to choose either row.

**Mutation B — matching row count masking missing identity:** Remove one source refund ID from observed rows while adding a duplicate delivery of another refund. `COUNT(*)` may stay equal, yet expected→observed anti-joins must catch the **missing event**; never PASS.

**Mutation C — shifting time cutoff:** Apply R106 (effective Dec 11) inside the Dec 10 snapshot. Both Java and SQL must catch the eligibility shift and reject reusing the old PSP statement to validate the new payout.

**Mutation D — silently downgrading a critical rule:** Change `REFUND_NOT_OVER_CAPTURE` from HARD to MONITOR without approval. Summary dashboards show “fewer blockers”, yet **policy governance tests must FAIL**; lowering severity never fixes defective data.

### 30.2. Positive Tests Preventing an Always-BLOCK Engine

An engine hardcoded to return `BLOCK` for every batch would pass all negative tests while failing completely on clean batches. Maintain a positive fixture: orders, captures, refunds, and payouts with complete manifests, zero orphans/conflicts/over-refunds/variances, and valid approvals; expect **`REVIEW_REQUIRED`** from DQ, followed by **`PUBLISHED`** only via an authorized approval/publisher transaction. Never build positive tests by turning off required rules.

## 31. Practice Exercises

### 31.1. Part A — Sources, Grains, and Business Semantics

1. Contrast **order gross, authorized amount, captured amount, succeeded refund, merchant net, PSP fee, PSP payout, and bank credit**. Which ones are absent from the fixture?
2. Why is grouping solely by `order_id` wrong when tenants A and B both hold `O100`? What is the correct reconciliation key?
3. An order has two captures and two refunds. How many rows does a direct join generate, and what are two ways to avoid double counting?
4. Using `A/O100`, compute captured/refunded under the broken 2×2 join versus proper isolated aggregation; what is the net error?
5. Why do **9 capture event IDs and 10 delivery rows** not equal “10 distinct payments”? Which fields prove an exact retry?
6. Explain why a PSP manifest containing `CX999-1` achieves 31/31 source coverage yet still fails release qualification.
7. At cutoff Dec 10 12:00 UTC, `R106-1` has been received yet takes effect Dec 11. Is it future-effective or late-arriving? Should it be deducted yet?
8. Why does a `SETTLED` PSP statement with zero variance prove neither bank receipt nor full gross collection?

### 31.2. Part B — PostgreSQL and Event Integrity Checks

9. Count `physical rows` and `distinct business event IDs` across all four fixture streams; explain the 33 vs 31 gap.
10. Write SQL finding capture event IDs with more than one delivery alongside payload variant counts.
11. Write a SQL finding query detecting when one capture ID receives two deliveries carrying **different amounts** across different delivery IDs.
12. Write the expected→observed anti-join for `REFUND` and state the fixture output.
13. Write the observed→expected anti-join for `CAPTURE`; why does returning 0 rows not clear orphan O999?
14. Write SQL retrieving `CAPTURED`, content-consistent captures effective ≤ as-of, counting each event ID once.
15. Write SQL detecting refunds referencing missing, wrong-order, or mismatched-currency captures.
16. Write SQL computing order financials **without row multiplication**, and show how the orphan remains visible in findings.

### 31.3. Part C — Numerical Verification and Gating

17. Compute `A/O100` captured, succeeded refunds, merchant net, fee, and expected payout; show the naive join bug.
18. Compute fully refunded `A/O101`; distinguish `net=0` from “unpaid order”.
19. Compute `A/O102` VND given two 20,000 refund events and one retry; what are net and payout?
20. Why must `A/O103` still trigger a finding despite zero settlement variance? Calculate the shortfall.
21. Compute `A/O105` net, expected payout, and PSP variance; explain why negative net must never be clamped to 0.
22. Compute `A/O106` at Dec 10 as-of; what breaks if the Dec 11 refund is applied early?
23. Compute total USD captures, refunds, net, fees, expected payout, PSP payout, and variance; explain why the 900 orphan stays outside valid-order totals.
24. Compute total VND captures, refunds, net, fees, and payout; why must they never be summed with USD into a “global net”?

### 31.4. Part D — Java, Mutations, and Release Control

25. Explain how Java distinguishes `CaptureDelivery` from `EventKey`. Why can't `Set<EventKey>` replace payload integrity checks?
26. Adding an identical retry of `C100-1` raises physical rows to 34. Why doesn't USD captured change? Write the assertion.
27. Suppose a retry of `C100-1` alters amount from 6,000 to 6,100. Which row should Java pick? State the resulting status and required action.
28. Write pseudo-code validating that `R105-1` does not exceed its linked capture balance; why isn't checking `refund ≤ order gross` enough?
29. Why use `Math.addExact/subtractExact` for minor units, and how should an `ArithmeticException` be handled?
30. Removing `R101-1` from observations while leaving the expected manifest unchanged alters source coverage and the gate how?
31. Explain why a new run as of Dec 11 requires fresh source snapshots and PSP statements rather than merely changing `Instant cutoff` in Java.
32. If one source event ID transitions from `REQUESTED` v1 to `SUCCEEDED` v2, how do you distinguish legitimate revisions from conflicting duplicate deliveries?

### 31.5. Part E — Production Architecture, Monitoring, and Incident Response

33. When a PSP settles by payout batches rather than per order, describe the bridge keys needed to tie through to bank statements.
34. A report sums the fixture's four deltas to claim a “4,900 total financial error”. Why is this wrong, and how should it be presented instead?
35. Given 31 expected events and 31 observed distinct IDs where one ID carries two conflicting amounts, can full release PASS?
36. Under what alternative contract would `A/O103`'s **partial capture** be legitimate, and what authority is required?
37. When a refund took effect prior to cutoff yet arrived afterwards, describe known-at versus effective-at restatement.
38. Propose at least six DQ metrics, including one detecting a **stale monitoring collector** and one separating delivery retries from duplicate payments.
39. Draft a concise incident runbook for `A/O105` covering over-refund, PSP variance, evidence preservation, source fix, and consumer verification.
40. Author an **end-of-run reconciliation memo** for the fixture reporting source coverage, exact retries, future refunds, findings, USD/VND totals, gate, approval/publication state, and bank-check boundaries.

## 32. Answer Key and Explanations

### 32.1. Part A — Questions 1–8

1. **Order gross** is the order obligation per the order service; **authorized** is the provider hold (uncaptured); **captured** is funds collected; **succeeded refund** is funds returned; **merchant net** = captured − refund; **fee** is provider charge; **PSP payout** is provider-reported net payable = merchant net − fees in this fixture; **bank credit** comes from a separate bank statement. The fixture contains **no live authorization ledger or bank credit statement**, only orders, capture/refund events, and PSP statements.
2. `A/O100` (gross 10,000 USD) and `B/O100` (gross 15,000 USD) are **two distinct business entities**. The proper financial grain key is `(run_id, tenant_id, order_id, currency)`; event identities also incorporate `stream/provider account/event ID`. Grouping by `order_id` alone merges them into 25,000 or causes cross-tenant joins.
3. Joining 2 captures × 2 refunds directly yields **4 rows** for one order despite only two events per stream. Prevent this by **(i) aggregating captures and refunds independently before joining at order grain**, or **(ii) building validated event-grain materialized views reconciled with set-based/correlated aggregates**, always running retry/content integrity checks first.
4. `A/O100` real totals: captures 6,000+4,000 = 10,000; refunds 2,000+1,000 = 3,000; true net = 7,000. Naive 2×2 join yields captures 20,000, refunds 6,000, and net 14,000 — **inflating net by +7,000 USD minor** even with spotless input records.
5. `delivery_id` identifies a **message delivery attempt**, whereas `capture_event_id` identifies the **business capture event**. Both `C100-1` deliveries share tenant, order, currency, amount, state, `effective_at`, and payload signature; thus it is an **exact retry**, counted once per business identity. Any payload divergence is an **integrity conflict**, never resolved by picking one and discarding the other.
6. The PSP manifest lists `CX999-1` as emitted; ingestion received it, yielding 31/31 coverage. However, the order registry lacks `A/O999`, failing **referential integrity**. Source completeness verifies **arrival of expected inputs**, not **valid business linkages**. Hard finding `ORPHAN_CAPTURE` still blocks release.
7. `R106-1` is **future-effective**: received prior to cutoff, effective post-cutoff. Exclude it from Dec 10 financial totals while retaining it in raw manifests, event audits, and monitor counts. *Late arriving* refers to events effective before cutoff yet received afterwards, requiring different known-at/restatement policies.
8. A `SETTLED` PSP statement confirms only what the provider reported under snapshot/contract — **not** bank cash receipt. `A/O103`'s 4,950 PSP payout ties to its 5,000 capture minus 50 fee, yet gross is 8,000, leaving a 3,000 capture gap. Check order↔capture **and** capture/refund/fee↔PSP, plus PSP↔bank.

### 32.2. Part B — Questions 9–16

9. Physical rows: `ORDER=8, CAPTURE=10, REFUND=8, SETTLEMENT=7` ⇒ **33 total**. Unique IDs: 8, 9, 7, 7 ⇒ **31 total**. The two extra physical rows are exact redeliveries of **C100-1** and **R102-1**; compare payloads prior to deduplication while keeping raw evidence.
10. Query:

```sql
SELECT
    tenant_id,capture_event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE delivery_n>1
ORDER BY tenant_id,capture_event_id;
```

Expected: one row `A/C100-1, delivery_n=2, content_variant_n=1`. Any `content_variant_n>1` indicates an unsafe mismatch requiring `HOLD`/`BLOCK`.
11. Query after mutating `CD-02` amount to 6,100:

```sql
SELECT
    run_id,tenant_id,capture_event_id,
    delivery_n,content_variant_n
FROM dq_ip_capture_event_audit
WHERE content_variant_n>1;
```

Expected: `C100-1` reports two variants because `COUNT(DISTINCT ROW(order_id, currency, amount_minor, capture_state, effective_at, payload_sig))` catches the altered amount. **Never pick `ROW_NUMBER=1` as truth**; investigate ID reuse or upstream correction revisions.
12. Expected→observed over the refund stream:

```sql
WITH observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
)
SELECT
    e.tenant_id,e.event_id
FROM dq_ip_expected_events AS e
LEFT JOIN observed AS o
  ON o.run_id=e.run_id
 AND o.stream_name=e.stream_name
 AND o.tenant_id=e.tenant_id
 AND o.event_id=e.event_id
WHERE e.run_id='RECON-20261210-1200'
  AND e.stream_name='REFUND'
  AND o.event_id IS NULL;
```

Expected: **0 missing refunds** in source inventory. `R106-1` is both expected and observed even though **ineligible by effective timestamp**; source coverage and as-of eligibility are distinct checks.
13. Observed→expected over the capture stream:

```sql
WITH observed AS (
    SELECT DISTINCT
        run_id,stream_name,tenant_id,event_id
    FROM dq_ip_observed_events
    WHERE stream_name='CAPTURE'
)
SELECT o.tenant_id,o.event_id
FROM observed AS o
LEFT JOIN dq_ip_expected_events AS e
  ON e.run_id=o.run_id
 AND e.stream_name=o.stream_name
 AND e.tenant_id=o.tenant_id
 AND e.event_id=o.event_id
WHERE o.run_id='RECON-20261210-1200'
  AND e.event_id IS NULL;
```

Expected: **0 unexpected captures relative to the manifest**. `CX999-1` is expected per the **PSP manifest** yet **orphan relative to orders**; `dq_ip_capture_identity_audit` is required to expose the broken relationship.
14. SQL:

```sql
SELECT
    tenant_id,order_id,currency,
    capture_event_id,amount_minor
FROM dq_ip_capture_eligible
WHERE run_id='RECON-20261210-1200'
ORDER BY tenant_id,order_id,capture_event_id;
```

The view filters for `content_variant_n=1, capture_state='CAPTURED', amount_minor>0, effective_at<=as_of` and deduplicates at event grain. Output has **9 events**, one of which the identity audit flags as orphan; never cite 9 as “9 valid order payments”.
15. SQL:

```sql
SELECT
    tenant_id,order_id,currency,refund_event_id,
    capture_event_id,link_state
FROM dq_ip_refund_link_audit
WHERE link_state<>'LINK_OK'
ORDER BY tenant_id,order_id,refund_event_id;
```

Fixture returns **0 rows**; mutations emit `MISSING_CAPTURE_REFERENCE`, `REFUND_WRONG_ORDER`, or `REFUND_CURRENCY_MISMATCH`. Verify `refunded > captured` separately, since valid links still allow amount overruns (`R105-1`).
16. SQL using **deduplicated and validated sets**:

```sql
SELECT
    tenant_id,order_id,currency,
    captured_minor,refunded_minor,
    net_minor,fee_minor,
    expected_payout_minor,psp_payout_minor,
    payout_variance_minor
FROM dq_ip_order_financials
ORDER BY tenant_id,order_id,currency;

-- Must remain a separate source integrity check:
SELECT
    tenant_id,order_id,capture_event_id,amount_minor
FROM dq_ip_capture_identity_audit
WHERE capture_link_state='ORPHAN_CAPTURE';
```

The first query yields 8 non-multiplied order rows; the second catches orphan `A/O999` (900). **Never drop the second query** merely because the order summary shows all 8 rows.

### 32.3. Part C — Questions 17–24

17. `A/O100`: captures 6,000+4,000 = **10,000**, refunds 2,000+1,000 = **3,000**, net = **7,000**, fee = 100, expected payout = **6,900 USD minor**. Naive 2×2 join produces captured 20,000, refund 6,000, net 14,000 by doubling both sides.
18. `A/O101`: gross 6,000, captured 6,000, refunded 6,000, net 0, fee 0, PSP payout 0. Distinct from an **unpaid order** (0 capture): it holds complete **capture and refund business events** and provenance. Never equate `net=0` with “no money moved”.
19. `A/O102`: captured 120,000 VND, refunds **20,000+20,000 = 40,000** across R102-1 and R102-2, **ignoring** the R102-1 redelivery. Net = 80,000; fee = 800; expected/PSP payout = **79,200 VND**. Naively summing refund deliveries yields 60,000 and an erroneous 60,000 net.
20. `A/O103`: gross 8,000, captured 5,000 ⇒ `CAPTURE_SHORTFALL = 3,000 USD minor` per fixture contract. Fee 50, expected payout 4,950, PSP 4,950 ⇒ **variance 0**. Settlement parity and gross collection are independent rules, so capture shortfall still blocks.
21. `A/O105`: captured 4,000, succeeded refund 4,500 ⇒ net = **−500**, fee 0 ⇒ expected payout = **−500**; PSP reports 0 ⇒ variance **`0 − (−500) = +500`**. Clamping net to 0 hides **`OVER_REFUND`** and erases the divergence; keep negative net and variance intact to investigate the PSP ledger, refund source, or prior adjustments.
22. At Dec 10 12:00, `A/O106` captured 3,000, eligible refund 0, fee 30 ⇒ expected payout **2,970**. Deducting Dec 11's `R106-1` (500) early drops net to 2,500 and expected payout to 2,470, creating a **spurious +500 variance** against PSP's 2,970. Flag as future-effective and evaluate on a new snapshot once effective.
23. Across the **8 valid order keys**: USD captured **43,000**, succeeded refunds **13,500**, merchant net **29,500**, fees **330**, expected payout **29,170**, PSP payout **29,670**, variance **+500**. Orphan capture `CX999-1` (900 on missing `A/O999`) stays in findings, raising raw PSP USD captures to **43,900** while never silently attaching to valid orders.
24. VND: captured 120,000, refunds 40,000, net 80,000, fee 800, expected and PSP payout 79,200, variance 0 — all in **VND minor units**. USD minor units are cents while VND minor units are whole dong; adding integers directly mixes units. Any conversion requires an approved FX authority, rate timestamp, and rounding rule.

### 32.4. Part D — Questions 25–32

25. `CaptureDelivery` models a **single received webhook/delivery** (`deliveryId, receivedAt, eventId, payloadSignature`, etc.). `EventKey(stream, tenant, eventId)` identifies the **business event** for source inventory and deduplication. `Set<EventKey>` proves ID presence only, never comparing amounts/states/references: conflicting payloads sharing one ID collapse to one `EventKey`, requiring **`Set<CapturePayload>` / `Set<RefundPayload>`** for content integrity.
26. Adding identical `CD-11` raises **physical rows 33→34**, yet business group `(CAPTURE, A, C100-1)` retains one payload variant and adds once. Assert `total(sameEvent, "USD", "capture") == 43000L` and `sameEvent.physicalSourceRows() == 34`; findings stay at 4.
27. **Pick neither row as source truth.** `C100-1` holds variants 6,000 and 6,100; Java emits `CAPTURE_EVENT_CONTENT_CONFLICT` and **withholds the event** (summing neither). Demand provider/source revision resolution, PSP ledger verification, and an authoritative replay before release; `ROW_NUMBER=1` is merely technical.
28. Pseudo-code:

```java
// Starting from authorized, successfully captured events
// and validated succeeded refund-to-capture links.
Map<EventKey,Long> perCaptureRefunded = new HashMap<>();
for (RefundDelivery r : validSucceededRefunds) {
    EventKey id = new EventKey(
        "CAPTURE", r.tenant(), r.captureEventId()
    );
    perCaptureRefunded.merge(
        id, r.amountMinor(), Math::addExact
    );
}
for (var entry : eligibleCaptures.entrySet()) {
    long sum = perCaptureRefunded.getOrDefault(
        entry.getKey(), 0L
    );
    if (sum > entry.getValue().amountMinor()) {
        // Emit OVER_REFUND, preserve exact source event IDs.
    }
}
```

This is a **logic snippet** whose collections originate from the full program. Refunds can overrun a specific capture even when **total order refunds sit below total order captures**; PSP contracts enforce allocation per capture. Checking `refund ≤ order gross` alone misses misallocations.
29. `Math.addExact/subtractExact` halts on `long` overflow; unchecked addition wraps around to negative numbers, mimicking over-refunds or fake zero payouts. Trap overflows into **`EVALUATION_ERROR/UNASSESSED`** with evidence, check input bounds and currency exponents, and widen precision where required; **never** base financial decisions on wrapped integers.
30. Removing observed `R101-1` while keeping the manifest shifts **observed unique IDs 31→30** and sets `missingSourceEvents=1`. Because other HARD findings remain in the fixture, the **overall gate stays `BLOCK_CONFIRMED`** while flagging missing source data. Without confirmed blockers, missing source forces **`UNASSESSED_SOURCE_SCOPE`**, never PASS; priority rules do not erase secondary flags.
31. Advancing `as_of` to Dec 11 makes `R106-1` eligible (7/7 refunds), yet the stale PSP statement omits that refund. Cut a **new run, immutable source snapshot, period manifest, refreshed PSP settlement statement, provider watermark, policy version, and approval** rather than flipping `Instant` alone.
32. When a provider defines `refund_event_id=R1` transitioning v1 `REQUESTED` → v2 `SUCCEEDED`, that constitutes a **valid authoritative state transition**. Include `revision/version, effective_at, provider signature` in the schema/selection contract; deduplicate deliveries **within each immutable source event/revision**, rather than flagging revisions as payload conflicts or picking latest `ingested_at` unconditionally.

### 32.5. Part E — Questions 33–40

33. Introduce bridge tables mapping **capture/refund/fee/adjustment movement IDs** → **PSP settlement movement/statement line IDs** → **`payout_batch_id + merchant_account + currency`** → **bank transfer reference/statement line**. Reconcile expected vs actual movement sets, amounts, fees, reserves, reversals, FX, and clearing dates at each grain; never join arbitrarily by order date.
34. Summing shortfall 3,000 + over-refund 500 + PSP variance 500 + orphan 900 into “4,900” **mixes incompatible units**: deltas come from separate checks, PSP variance already reflects the over-refund on the same order, and the orphan sits outside orders. Report **4 rule findings across 3 impacted keys** with exact currencies and signs — never sum them into “total financial loss”.
35. **Must NOT PASS.** 31/31 manifest coverage does not verify payload consistency. Conflicting amounts under `C100-1` require **`EVENT_ID_CONTENT_CONFLICT`**, withholding the ambiguous value, `HOLD`/`BLOCK` under critical rules, and authoritative resolution. `ROW_NUMBER=1` never establishes truth.
36. Under a split-shipment partial-capture contract, **`capture_due_minor`** at as-of could be 5,000 on an 8,000 order. Require a shipment/fulfillment ledger, capture authorization contract, due dates, source event versions, and owner approval, shifting the rule to **captured ≥ due amount**; never rewrite policy merely to silence a bug.
37. If a refund was effective pre-cutoff yet received post-cutoff, historical *known-at reports* correctly omitted the unseen event, while *effective-at accounting reports* require **versioned restatement** once received. Log arrival times, versions, and reasons, re-evaluate on a new snapshot, publish a versioned restatement, and notify consumers — never quietly mutate history.
38. Choose `recon_expected_event_id_n`, `recon_observed_unique_event_n`, `recon_raw_delivery_n`, `recon_exact_retry_n` (**distinct from duplicate charges**), `recon_event_content_conflict_n`, `recon_capture_orphan_n`, `recon_refund_over_capture_n`, currency-scoped `recon_psp_variance_minor`, `recon_future_effective_refund_n`, and `recon_collector_heartbeat_age` (to catch **stale monitors**). Keep raw account/order IDs out of public metric labels.
39. Incident runbook:

```text
INCIDENT: synthetic/OVER-REFUND-A-O105
Run: RECON-20261210-1200
Tenant/order/currency: A/O105/USD
Capture event: C105-1, amount 4000 minor
Refund event: R105-1, SUCCEEDED, amount 4500 minor
Source link: R105-1 -> C105-1 valid
Over-refund: +500 minor
Expected merchant net: -500 minor
PSP fee: 0; payout reported: 0
PSP variance: +500 minor
Gate: BLOCK_CONFIRMED; publication: NOT_PUBLISHED
Owner: refund service + PSP payments/treasury + DQ owner
Evidence: restricted event/provider source refs
Action:
  verify provider refund and settlement/adjustments;
  determine source bug, legitimate correction or dispute;
  produce new authoritative event/version if corrected;
  replay/reconcile with manifest and rule coverage;
  seek approval for a new publication version;
  verify consumer caches/reports after remediation.
```

Never assume “4,500 is a typo; change to 4,000” if the PSP actually disbursed 4,500 — that may represent a real cash loss demanding financial recovery.
40. Sample memo:

```text
DATA_QUALITY / Integrated Order-Payment-Refund Reconciliation
Evaluation run: RECON-20261210-1200
As-of: 2026-12-10T12:00:00Z
Snapshot: synthetic:psp-order-snapshot-v1
Policy: recon-demo-v1

SOURCE COVERAGE (synthetic independent manifest):
  order source events:       8
  capture business events:   9
  refund business events:    7
  PSP settlement events:     7
  expected IDs: 31; observed distinct IDs: 31
  physical source rows: 33
  missing IDs: 0; unexpected IDs: 0
  exact delivery retries: 2 (C100-1, R102-1)
  conflicting same-ID contents: 0

ELIGIBILITY:
  captured business events: 9 incl 1 orphan
  eligible succeeded refund events: 6
  future-effective refund event: R106-1 (1)
  valid order-level financial rows: 8
  two tenant namespaces; USD and VND kept separate

USD MINOR UNITS — valid orders only:
  captured: 43000
  refunded: 13500
  merchant net: 29500
  PSP fees: 330
  expected payout: 29170
  PSP reported payout: 29670
  payout variance: +500
  orphan capture outside valid orders: +900

VND MINOR UNITS:
  captured: 120000
  refunded: 40000
  merchant net: 80000
  PSP fees: 800
  expected payout: 79200
  PSP reported payout: 79200
  variance: 0

CRITICAL FINDINGS: 4 rule findings / 3 impacted keys
  A/O103: CAPTURE_SHORTFALL +3000 USD minor
  A/O105: OVER_REFUND +500 USD minor
  A/O105: PSP_PAYOUT_VARIANCE +500 USD minor
  A/O999: ORPHAN_CAPTURE +900 USD minor
  (do NOT sum findings as a single financial loss)

DQ GATE RECOMMENDATION: BLOCK_CONFIRMED
APPROVAL: NOT REQUESTED
PUBLICATION: NONE
BANK CREDIT CONFIRMATION: NOT INCLUDED
PRODUCTION SOURCE AUTHORITY: NOT VERIFIED
RUNTIME SQL/Java BENCHMARK: NOT MEASURED

NEXT:
  assign data/PSP/treasury source owners;
  verify gross/capture/refund/statement source records;
  preserve evidence and exact manifest membership;
  correct with versioned source events;
  rerun full reconciliation on pinned new snapshot;
  obtain authorized approval and publish new version;
  verify downstream consumers/bank reconciliation.
```

This is a **synthetic practice report**, not a certified PSP/bank settlement sign-off. The `NOT VERIFIED/NOT MEASURED` entries state explicit remaining gaps, **never items to auto-assume as PASS**.

## 33. Implementation Checklist for Order–Capture–Refund–Settlement Reconciliation

### 33.1. Data Contract, Entities, and Identity

- [ ] Scope by merchant/tenant/provider account; never group globally on `order_id`.
- [ ] Separate **orders vs captures vs refunds vs delivery attempts vs provider settlements vs bank transfers**.
- [ ] Define business event ID, source revision, source event type, provider namespace, and retry semantics.
- [ ] Pin **authority**, provenance, object versions, and as-of snapshots across orders/captures/refunds/statements.
- [ ] Obtain consumer sign-off on **order status, gross due, partial capture, cancellation, and refund liability**.
- [ ] Persist and enforce currency codes and minor-unit exponents per contract, never inferring from display symbols.
- [ ] Establish **independent** scope-aligned source manifests per stream/partition/event identity.
- [ ] Emit `UNASSESSED` when source manifests are absent/unverified rather than copying expected IDs from captured rows.
- [ ] Ensure cutoff policies distinguish **delivered**, **effective**, and **eventually expected** source IDs.
- [ ] Keep transaction categories `AUTHORIZATION/CAPTURE/VOID/REFUND/CHARGEBACK/SETTLEMENT/ADJUSTMENT` separate.
- [ ] Define explicit version/ordering rules for CDC revisions; never pick truth by `received_at`.

### 33.2. Ingestion, Completeness, and Event Uniqueness

- [ ] Store raw deliveries immutably under retention/access control with both delivery ID and source event ID.
- [ ] Count delivery retries separately from duplicate business effects.
- [ ] Flag differing payloads under the same event ID as **content conflicts** instead of arbitrary row selection.
- [ ] Deduplicate exact retries **prior** to summation while retaining raw delivery evidence.
- [ ] Compute both expected→observed and observed→expected manifest anti-joins with explicit coverage states.
- [ ] Ensure parser errors or `INNER JOIN`s never silently drop expected event identities.
- [ ] Detect orphan captures even when present in the provider's manifest.
- [ ] Flag refunds pointing to missing/invalid captures rather than reassigning captures automatically.
- [ ] Verify payload signatures/hashes per provider/source contract beyond string tags.
- [ ] Enforce replay idempotency, fencing, and checkpoints so crash recovery never double-counts money.
- [ ] Report `UNKNOWN`/`UNASSESSED` explicitly on ingestion delays or missing partitions.
- [ ] Prohibit `COUNT(raw) == COUNT(expected)` from substituting for exact identity matching.

### 33.3. Amounts, Timestamps, and Financial Grain

- [ ] Compute amounts in `BIGINT`/`NUMERIC`/`BigDecimal` with currency scale, rounding contracts, and overflow checks.
- [ ] Prohibit `float`/`double` as financial ledger truth.
- [ ] Aggregate captures and refunds **independently** instead of joining 1:N:N before summing.
- [ ] Key every aggregation by `tenant/order/currency/source snapshot` (and PSP account when required).
- [ ] Never sum raw USD and VND amounts or run unverified FX conversions.
- [ ] Deduct refunds only when `SUCCEEDED` and effective ≤ as-of per policy.
- [ ] Exclude authorizations and `REQUESTED`/`FAILED` refunds from realized cash flows.
- [ ] Evaluate full vs partial capture due strictly per **business fulfillment contract**.
- [ ] Enforce `refund ≤ capture` at **per-capture allocation** as well as order level per PSP rules.
- [ ] Never clamp negative net / over-refunds to zero before anomaly detection.
- [ ] Model fees, reserves, chargebacks, and adjustments as distinct movement types/sources when present.
- [ ] Separate settlement due timestamps from reported payouts; never assume missing lines mean zero payout.
- [ ] Treat PSP settlement and bank credit as separate reconciliation boundaries when required.
- [ ] Verify order state machines against source revisions and snapshot cutoffs.
- [ ] Enforce known-at/effective-at/restatement policies on late events while excluding future-effective events early.

### 33.4. DQ Evidence and Release Gate

- [ ] Track `rule_id, version, scope, grain, expected_count, evaluated_count, failed_count, status, evidence_ref` per rule.
- [ ] Declare HARD obligations independently from whichever checks ran.
- [ ] Block publication on confirmed HARD financial failures regardless of small dollar share.
- [ ] Never misclassify missing sources, unexecuted rules, or evaluation errors as PASS.
- [ ] Model orphan captures/refunds, content conflicts, currency mismatches, and PSP variances as distinct finding types.
- [ ] Record exact **currency and signed delta** on every DQ finding.
- [ ] Never sum incompatible `delta_minor` fields across rule types into a bogus “financial loss”.
- [ ] Distinguish **4 findings, 3 impacted keys, and 8 expected orders** on dashboards.
- [ ] Never extrapolate 31/31 source coverage into referential, amount, or settlement accuracy PASS.
- [ ] Treat gate previews as recommendations; require scoped/versioned/expiring approvals from owners.
- [ ] Guard publisher transactions to ensure **source snapshot, policy, and approval** remain unchanged.
- [ ] Block publishing blocked or unassessed batches unless covered by a strictly scoped exception.
- [ ] Label any allowed partial preview `PARTIAL/NOT_VERIFIED` so consumer totals stay accurate.
- [ ] Record publication versions, rollbacks/retractions, and consumer acknowledgements.

### 33.5. Monitoring, Performance, Security, and Continuous Improvement

- [ ] Monitor source coverage, retry counts, content conflicts, orphan/reference faults, and refund overruns.
- [ ] Track payout variances **per currency**, never blending currencies in one counter.
- [ ] Monitor collector heartbeats and expected evaluation schedules so dead monitors never masquerade as 0 findings.
- [ ] Route alerts by product risk to on-call source, PSP, and finance owners.
- [ ] Maintain runbooks for over-refunds, capture shortfalls, orphans, missing settlements, and rule defects.
- [ ] Test temporal replays, backfills, and idempotency against duplicate/late PSP webhooks.
- [ ] Protect raw payment details/PII with restricted evidence refs, ACLs, retention, and erasure policies.
- [ ] Keep account numbers, payment tokens, and customer IDs out of logs and public metric labels.
- [ ] Maintain independent SQL/Java golden corpora covering positive/negative cases and exact output/finding diffs.
- [ ] Run mutation tests catching altered payloads under identical IDs, cross-tenant O100 collisions, currency mismatches, and future-effective refunds.
- [ ] Verify **one order with two captures and two refunds** avoids 2×2 multiplication.
- [ ] Verify missing expected IDs masked by duplicate deliveries in row counts are still caught.
- [ ] Benchmark with pinned snapshots, policies, throughput, heap, temp I/O, and P95 while confirming identical outputs before optimizing.
- [ ] Execute every source fix via a new version and re-review rather than editing curated numbers directly.
- [ ] Close incidents only after verifying sources, DQ gates, publications, and downstream consumers.

## 34. Key Takeaways

Order–payment–refund reconciliation is a **multi-grain, multi-time, multi-authority data quality problem**. The proper sequence is: **freeze source/manifest/as-of → verify event identities and retry payloads → filter eligible capture/refund states → validate tenant/order/currency/capture links → aggregate captures/refunds/fees/settlements independently → compute per-currency net and expected payout → surface gaps/duplication/variances → enforce DQ gate/approval → versioned publication and downstream verification**.

This **DATA_QUALITY** fixture spans **8 orders**, **10 capture deliveries yielding 9 capture events**, **8 refund deliveries yielding 7 refund events**, and **7 settlement lines** — **33 physical source rows representing 31 source event identities**. Although the synthetic manifest matches **31/31**, the batch harbors **one 900 orphan capture**, **one 3,000 capture shortfall**, **one 500 over-refund**, and **one +500 PSP payout variance**, alongside a future-effective 500 refund excluded early. This produces **4 rule findings across 3 affected business keys**, forcing the preview to **`BLOCK_CONFIRMED`** with zero approvals or publication.

Reconciled totals over valid orders come to **USD minor**: captured **43,000**, refunded **13,500**, merchant net **29,500**, fees **330**, expected payout **29,170**, PSP reported payout **29,670**, variance **+500**; and **VND minor**: captured **120,000**, refunded **40,000**, net **80,000**, fees **800**, expected and PSP payout both **79,200**. Never combine both currencies, and never sum cross-rule deltas as one financial loss. **PSP-reported payout does not prove bank receipt**, and zero settlement variance never guarantees full gross collection.

A trustworthy reconciliation pipeline does more than emit matching totals: it **proves complete source visibility, avoids multiplying business events, preserves defective records across joins, respects lifecycle states and cutoffs, traces variances back to authoritative evidence, supports UNKNOWN states, and gates publication behind controlled approvals**.
