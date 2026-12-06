# Alerting Based on Business Impact

One night, PostgreSQL CPU climbs to 88% for ten minutes, yet every customer order is accepted, paid, and confirmed on time. The system fires dozens of "High CPU" alerts, waking the on-call engineer for a scheduled nightly reporting rollup. Days later, CPU sits at 25% and APIs return HTTP 200, yet the **outbox stops publishing `OrderPlaced` events**: thousands of orders are saved in the database while fulfillment receives nothing. Zero alerts fire because every database graph looks "green".

These two incidents show the difference between **infrastructure-state alerting** and **business-impact-based alerting**. CPU, memory, connections, and locks are invaluable for diagnosis, yet the first question to answer is always: **What promised outcome are customers or business workflows failing to receive, for how long, and with what consequences?**

This lesson belongs to the **Observability and Operations** chapter of the **DATA_PERSISTENCE_FUNDAMENTALS** module. It connects Java persistence topics—transaction boundaries, JDBC pools, SQL, concurrency, consistency, caching, outbox, replication, backups, and error handling—to an alerting design that **catches data loss, duplicate writes, wrong results, and unacceptable delays**, enables clear operator action, and cuts noise that drives no decisions.

**Core principle:** Alerts should originate from **measurable business commitments**, tied to a defined failure state or risk, and then point to supporting technical diagnostic signals. A green dashboard or a green API SLO never proves absence of severe data inconsistencies.

## 1. Distinguishing Business Symptoms, Technical Causes, and Leading Indicators

Suppose a customer places an order and sees "Order placed successfully":

```mermaid
flowchart LR
    A[Customer submits checkout] --> B[Java API]
    B --> C[(Orders DB)]
    C --> D[Outbox relay]
    D --> E[(Message broker)]
    E --> F[Fulfillment / payment]
    F --> G[Business processing complete]
```

An incident can be observed at three levels:

| Signal level | Examples | Operational value |
| --- | --- | --- |
| **User / business symptom** | 8% of checkouts fail; accepted orders do not enter fulfillment within 15 minutes | Measures **impact**, sets priority, and evaluates SLOs |
| **Root cause or bottleneck** | Row lock waits, connection pool exhausted, outbox relay stopped | Guides investigation and remediation |
| **Leading indicator / system health** | Rising WAL archive lag, disk approaching full, backups nearing PITR window breach | Detects risk before it causes data loss or outage |

Infrastructure alerts should not be banned: **critically low disk space or broken WAL archiving** directly threatens durability before users notice errors. However, such alerts need an **expected impact model, remaining time to act, and clear runbooks**, rather than arbitrary static percentages.

### Three Questions Before Creating Any Alert

1. **What has happened or is about to happen to the business?** E.g., orders confirmed without durable records, corrupted balances, or missed sync deadlines.
2. **How strongly does this signal prove that impact?** A transaction hitting a deadlock does not mean the user failed if the app retried cleanly within the latency budget.
3. **What concrete action can the responder take?** If no immediate action exists and the alert merely repeats dashboard info, demote it to a metric, ticket, or periodic report.

## 2. Defining Business Outcomes at the Persistence Boundary

Every operation needs an explicit **outcome contract**: when it counts as accepted, succeeded, failed, in-flight, or unknown.

Example `POST /orders` creating an order:

| Status | Meaning | May return "success"? |
| --- | --- | --- |
| `REJECTED_VALIDATION` | Invalid input, rejected upfront | No; typically not a service reliability failure |
| `REJECTED_POLICY` | Valid rejection by permissions or business rule | No; not automatically counted as service failure |
| `ACCEPTED_PENDING` | Valid request durably saved for async processing | May return `202` if the API contract promises async execution |
| `COMMITTED` | Order and event emission intent committed per contract | Can confirm the order-creation step succeeded |
| `FAILED_INTERNAL` | System error prevented a valid request from completing | Failure counted toward the appropriate SLI |
| `UNKNOWN_OUTCOME` | Lost response during commit or provider call; execution uncertain | Must not be assumed rolled back or succeeded |
| `COMPLETED_DOWNSTREAM` | Payment/fulfillment finished within committed SLA | Completion of **a broader business journey** |

An HTTP 200 does not prove fulfillment received the event; an HTTP timeout does not prove the order failed to commit. Track both **synchronous boundary outcomes** and **downstream completion progress**.

One invariant outweighs HTTP status codes:

> Every valid order request with an accepted idempotency key must produce **at most one valid order**, and every durably confirmed request must remain discoverable and resumable after crashes.

If **two payment charges occur for one request**, even at a 0.01% overall failure rate, it can still be a high-severity incident. Never let high average success rates obscure rare invariant violations with severe consequences.

## 3. SLIs, SLOs, SLAs, and Error Budgets

An **SLI** (*Service Level Indicator*) is a concrete measurement of a service property, such as the ratio of valid checkouts succeeding or time until an order enters fulfillment.

An **SLO** (*Service Level Objective*) is the internal target over a defined window, such as "99.9% of valid checkouts complete within 2 seconds over 30 days."

An **SLA** (*Service Level Agreement*) is a formal service agreement potentially carrying contractual commitments and remedies; it is not automatically identical to internal SLO metrics.

The **Error budget** is the amount of failure permitted by the SLO within **the exact same denominator and window**.

For a 99.9% ratio SLO, the allowed failure ratio is:

\[
1 - 0.999 = 0.001 = 0.1\%
\]

Across 1,000,000 **eligible** checkouts in 30 days, the budget allows roughly **1,000 misses** per the SLI definition. If the SLO instead measures **time-based** availability over 30 days, that corresponds to roughly **43.2 minutes**. Do **not swap those definitions arbitrarily**: a 5-minute outage at peak traffic fails far more requests than 5 minutes overnight.

### Example of a Rigorously Defined SLI

```text
Name: checkout_valid_completion_ratio
Unit of observation: One valid checkout intent, identified by request_id
Denominator: All valid checkout intents received within the window
Numerator: Intents reaching COMMITTED within at most 2 seconds
Exclusions: Malformed requests and valid business-rule rejections
Non-exclusions: Database errors, pool timeouts, uncertain commits exceeding deadline
Window: 30-day rolling
Target: >= 99.9%
Owner: Order Platform Team
```

Specify the **unit of counting** and **when outcome is finalized**. Counting three HTTP retries as three new requests when the user sent one idempotency key corrupts the denominator; dropping timeouts because "no response was sent" artificially inflates SLIs.

If SLAs promise final completion minutes later, maintain a **workflow completion SLI** separate from the immediate API acknowledgment SLI.

## 4. Choosing SLIs Tied to Data Correctness

For persistence, measuring request success rate and latency alone falls short. You must also track **durable writes, accurate reads, absence of duplicates, and downstream delivery**.

| Business goal | Suggested SLI | Failure modes caught |
| --- | --- | --- |
| Order creation | Ratio of valid requests committing within deadline | DB timeouts, pool exhaustion, rollbacks |
| Accurate single billing | Duplicate charge violations per intent/order | Non-idempotent retries, duplicate consumer runs |
| Zero lost data | ACKed transactions missing after failures | Broken durability, recovery, or replication |
| Tenant isolation | Confirmed cross-tenant data leak incidents | Authorization, cache key, or RLS bugs |
| No negative inventory | Invariant violations at commit | Race conditions, lost updates, missing constraints |
| Downstream order delivery | Ratio of orders past deadline missing downstream task/ack | Outbox backlogs, broker/consumer lag |
| Fresh user reads | Ratio of read-your-writes misses on strict paths | Replica lag, stale caches |
| Recoverability on outage | Real restorable window vs. RPO; restore drill time vs. RTO | Missing WAL archives, broken backup chains |

Metrics like **zero data loss** or **zero data leaks** are difficult to observe continuously in real time. They require **layered verification**: database constraints, batch reconciliation, audits, restore drills, and immediate paging whenever verified evidence of a violation appears.

**Never report "0 data loss incidents" solely because no metric checks for data loss.** Document the coverage and freshness of your verification mechanisms.

## 5. Extending the Four Golden Signals to Business Persistence

The classic service signals are **latency, traffic, errors, and saturation**. Persistence systems must extend them with **correctness, durability, and consistency lag**.

```mermaid
flowchart TD
    A[Business journey] --> B[End-to-end SLIs]
    B --> C[Latency]
    B --> D[Errors / outcomes]
    B --> E[Correctness]
    B --> F[Durability & completion lag]
    C --> G[JDBC / DB / cache spans]
    D --> H[SQLSTATE / timeouts / pools]
    E --> I[Constraints / reconciliation]
    F --> J[Outbox / replication / backups]
    K[Traffic & saturation] --> G
    K --> H
```

| Category | Example metrics | Caveats |
| --- | --- | --- |
| Latency | End-to-end checkout p95/p99 | Never sum separate component percentiles to get total p99 |
| Traffic | Eligible checkouts/s, orders/s | Traffic drops can signal outages or normal schedules |
| Errors | Failed/internal/unknown outcomes; deadlocks past retry | Separate valid business rejections from service failures |
| Saturation | Pool pending, CPU, lock waits, WAL/disk, queue depth | Usually **causes or leading indicators**, not user outcomes |
| Correctness | Duplicate orders, negative stock, ledger mismatches | Rare events with severe impact |
| Durability | Restorable backup chain, WAL archive lag | Threatens recovery during failures |
| Consistency / completion | Pending order age, outbox age, read-model version lag | Must align with business journey deadlines |

**Good designs separate paging metrics from debugging metrics**, never routing every technical gauge directly to urgent pagers.

## 6. Mapping the Business Journey and Measurement Points

Example order workflow:

```mermaid
sequenceDiagram
    participant U as Customer
    participant API as Java Order API
    participant DB as PostgreSQL
    participant O as Outbox relay
    participant B as Broker
    participant W as Fulfillment
    U->>API: Checkout (request_id=R1)
    API->>DB: BEGIN; order + outbox; COMMIT
    DB-->>API: Commit acknowledged
    API-->>U: Order accepted
    O->>DB: Claim outbox event
    O->>B: Publish OrderPlaced(E1)
    B-->>O: Acknowledged
    B->>W: Deliver E1
    W->>W: Deduplicate + persist task
    W-->>B: Ack after commit
    Note over U,W: Each stage has its own deadline and milestone
```

For meaningful alerts, define explicit milestones:

- **Started:** server accepts `request_id` (not merely browser button click).
- **Persisted:** order and outbox commit atomically in one transaction.
- **Published:** broker acknowledges per delivery contract.
- **Accepted downstream:** fulfillment durably persists its task (not merely reading the network packet).
- **Completed:** final business state per domain definition.

Each stage can have its own SLO, yet **passing an earlier stage does not prove downstream stages succeeded**. If the API returns 201 in 50 ms while fulfillment receives nothing for 20 minutes, API SLOs stay green while customer experience fails.

### "Accepted" Must Not Be Equated with "Completed"

A `202 Accepted` endpoint honors its contract if it durably saves work for later execution. Alerts must separate:

1. **Acceptance failures:** failing to persist the processing intent.
2. **Completion misses:** accepted requests exceeding their processing deadline.
3. **Correctness failures:** double execution, wrong amounts, tenant leaks, or dropped events.

Counting completion misses must query accepted requests from a **durable store**, never relying solely on an in-memory counter wiped out by process crashes.

## 7. Handling Error Signals: Valid Outcomes vs. System Failures

Not every HTTP 4xx, constraint violation, or SQL exception indicates unreliability.

| Outcome | Count as service failure in standard checkout SLI? | Reason |
| --- | --- | --- |
| Malformed input properly rejected with 400 | Usually no | Caller violated input contract |
| Unauthorized user properly rejected with 403 | Usually no | Authorization works correctly |
| Out of stock, rejected per business rule | Usually no | Correct business decision |
| Database unavailable, valid request gets 503 | Yes | Service failed to execute |
| Connection pool timeout fails checkout | Yes | Infrastructure bottleneck broke journey |
| Deadlock retried successfully within deadline | Not necessarily | User still received valid timely result |
| Deadlock exhausts retries, valid request fails | Yes | Availability failure |
| SQLSTATE `23505` from retrying valid idempotency key | Often duplicate-safe replay | Check fingerprint and return stored outcome |
| One order created twice due to retry | **Severe correctness failure** | Even if both API calls returned 200 |
| Unknown commit outcome unresolved for minutes | Yes if past resolution deadline | Cannot assume rollback |

Error classification must match each endpoint's contract. A surge in valid out-of-stock rejections might be an **inventory/merchandising alert** for operations, not a "database outage" incident.

Never lump every `SQLException` into "DB error rate" and page on it, as many reflect validation or constraint enforcement working properly. Conversely, never swallow exceptions into `Optional.empty()` and hide real failures from monitoring.

## 8. Latency: End-to-End vs. Per-Stage Breakdown

A 2-second request may break down as:

```text
API parse/validate      10 ms
JDBC pool acquisition  700 ms
SQL execute/fetch       80 ms
DB transaction commit   20 ms
HTTP serialization       5 ms
Queueing / other      1185 ms
-----------------------------
Total                 2000 ms
```

This illustrates splitting **the same single request**; every segment must be instrumented at clear boundaries. Never add pool p95 + SQL p95 + HTTP p95 and call it end-to-end p95—percentiles do not sum linearly.

Track:

- End-to-end latency histograms per approved operation, including timeouts.
- Pool connection acquisition and hold times (e.g., HikariCP or your provider).
- SQL elapsed/fetch/commit times by operation without putting sensitive SQL data in labels.
- DB waits (locks, I/O, client, etc.), query plans, and SQL calls per request.
- Async queue age from commit/accept timestamp to downstream completion.

When p99 breaches SLO, alerting on **ratio of requests missing the deadline** often aligns better with error budgets than a raw p99 value, while p99 remains essential on dashboards and during root-cause triage.

### Caution at Low Traffic Volumes

If an endpoint receives only 5 requests in 5 minutes, one error produces a 20% error rate. That single error may warrant investigation, yet paging on a raw 1% threshold causes severe noise without accounting for **volume, business criticality, and statistical significance**. For ultra-critical low-volume paths, combine **synthetic probes, durable state checks, or absolute alerts on verified failures** rather than pure percentages.

## 9. Silent Failures: Wrong Data Behind HTTP 200

Business-impact alerting must catch failures invisible to latency and 5xx graphs:

- Two payments created for one business request (`double charge`).
- Account balances or inventory turning negative from lost updates.
- An event marked processed while the business side effect never committed.
- Cross-tenant data served via cache hit despite DB RLS.
- Projections holding stale revisions used to quote prices.
- Acknowledged orders vanishing after failover.

Useful metrics:

```text
duplicate_business_effects_total
inventory_negative_rows
ledger_reconciliation_mismatches
confirmed_orders_missing_outbox_event
orders_without_required_downstream_task
tenant_scope_violation_confirmed_total
```

These names are **illustrative**, not built-in PostgreSQL/Java metrics. They must be backed by concrete checks: unique keys, constraints, transaction logic, outbox/inbox reconciliation, scheduled invariant checks, and audits.

**Note:** a zero mismatch counter proves nothing if the reconciliation job itself stopped running. Always track **check freshness and coverage**, such as `reconciliation_last_success_timestamp_seconds` and checked record scope.

### When Should a Single Error Page Immediately?

When verified evidence confirms **sensitive data exposure, duplicate charges, lost acknowledged transactions, or broken financial invariants**, a single occurrence can justify immediate high-severity paging. Never wait for errors to exceed 1% because "sample size is too small". Minimize false positives by validating signals, deduplicating incidents, and providing safe investigation/remediation runbooks.

## 10. Monitoring Async Workflows: Backlog Alone Is Not Impact

Outboxes and consumers can build queues **without** breaching commitments as long as deadlines hold.

| Signal | Reflects | Limitation |
| --- | --- | --- |
| `outbox_pending_count` | Number of unpublished events | Traffic bursts legitimately grow queues temporarily |
| `oldest_outbox_age_seconds` | Age of oldest waiting event | Needs separation of normal backlog, retries, and poison pills |
| `consumer_lag` | Offset/queue lag at consumer | Does not directly equal business delay time |
| `orders_over_processing_deadline` | Orders missing downstream tasks past deadline | Directly measures customer-facing commitment breach |
| `event_publish_failure_rate` | Broker publishing errors | Retries may still succeed before deadline |
| `reconciliation_gap` | Source DB differs from projection/side effect | Correctness signal; requires trustworthy comparison points |

Suppose a flash sale generates 50,000 orders in 2 minutes. `outbox_pending_count` jumps from 0 to 8,000 and drains back to 0 within 90 seconds. If the SLO allows 5 minutes to reach fulfillment, paging on `queue > 5,000` is pure noise. Conversely, even 3 orders stuck in `PENDING_FULFILLMENT` for 30 minutes can be a real incident.

### Define Age from Durable Event Timestamps

To measure "accepted but not yet completed", rely on timestamps persisted atomically with the source record rather than an in-memory stopwatch:

```sql
-- PostgreSQL: example counting overdue orders unconfirmed by fulfillment.
-- Statuses and columns reflect an illustrative schema only.
SELECT COUNT(*) AS overdue_orders
FROM orders
WHERE status = 'ACCEPTED'
  AND accepted_at < CURRENT_TIMESTAMP - INTERVAL '5 minutes';
```

This SQL is valid only if `status='ACCEPTED'` strictly means "not yet processed downstream" and is updated durably from reliable acknowledgments. If state updates asynchronously or includes separate error statuses, include all **uncompleted** states so records are never missed.

Avoid scanning huge tables every few seconds for metrics if doing so burdens the DB; use targeted indexes, workflow-tracking tables, or controlled aggregation intervals.

## 11. Data Durability and Recoverability Require Proactive Alerts

A system can show zero API errors while silently losing its ability to meet RPO/RTO because WAL archiving halted or the latest backup cannot decrypt/restore.

| Risk | Signal | Consequence if unaddressed |
| --- | --- | --- |
| WAL archiver continuously failing | Archive failures rising, log coverage gaps | PITR may miss target if primary fails |
| Broken backup chain | Restore rehearsal or checksum fails | Backups exist but cannot recover data |
| Aging backups | Usable backup age exceeds policy | RPO or restorable window shrinks |
| Rising replica lag | Commit-to-visible lag; read-your-writes misses | Users fail to see their own writes |
| Disk / WAL nearing full | Time-to-full forecast, not just static % | New transactions blocked or errored |
| Connection leaks | Prolonged high pool pending/hold times | API timeouts despite low DB CPU |

**RPO** is acceptable data loss under recovery; **RTO** is service recovery time. A static `last_archived_time` does not prove archiving failed if no new WAL was generated. Combine **WAL generation rate, archive lag, error counts, and actual restorable window**.

Proactive alerts should express **time remaining before violating a commitment**. "Archive lag is 10 minutes and climbing toward our 15-minute RPO SLO; primary loss now risks exceeding allowed data loss" beats "`archive_command` failed once".

### Never Equate Backup Job Success with Restore Success

"Backup job exited 0" does not prove recoverability. Run periodic isolated restore drills verifying checksums, decryption keys, WAL continuity, and total restore time against RTO. When a drill fails, classify the alert as **loss of recoverability**, not a routine "cron job warning".

## 12. Defining Blast Radius, Severity, and Ownership

Every alert should clarify **who is impacted and how badly**:

| Example level | When applied | Response |
| --- | --- | --- |
| **SEV1 / critical** | Confirmed data loss of ACKed writes, wrong financial amounts, duplicate charges, data leaks, widespread transaction failure | Page on-call immediately, open incident, preserve evidence, contain side effects |
| **SEV2 / high** | Fast checkout SLO budget burn, overdue backlog impacting substantial orders | Page owning team, triage within active shift |
| **SEV3 / warning** | RPO risk approaching limit, overdue restore test, elevated latency without SLO breach | Ticket/notification during business hours; escalate if sustained |
| **Info** | Expected CPU rise during known batch, deadlocks recovered by retry, minor latency shifts | Dashboards/logs only, no paging |

Severity names and criteria above are **illustrative**, not a mandatory standard. An actual RPO exposure can warrant SEV1 before customers see errors; a data bug affecting one VIP tenant or high-value payment can outweigh thousands of low-value errors.

Alert routing metadata must include at least:

- **Service and journey:** e.g., `order-checkout`, `fulfillment-ack`, `payment-reconciliation`.
- **Impact:** affected request ratio, overdue order count, tenant tier, or customer segment.
- **Confidence level:** confirmed data corruption vs. leading indicator.
- **Owner:** primary owning team, backup owner, and escalation path.
- **Runbook / dashboard / trace:** direct investigation links and initial safe mitigation steps.

Never embed raw customer IDs, emails, order IDs, tokens, or sensitive payloads in alert labels or pager messages. Link to access-controlled audit systems for case-by-case inspection.

## 13. Error-Budget Burn Rate: Catching Rapid SLO Erosion

With a 30-day 99.9% SLO, the error budget is **0.1%**. If current failures run at **1.44%**, budget is burning faster than sustainable:

\[
\text{Burn rate}
=\frac{\text{Observed failure ratio}}{1-\text{SLO}}
=\frac{0.0144}{0.001}=14.4
\]

Burn rate is not directly a count of failed users; it is the **rate of budget consumption relative to target**. One hour at a 14.4× burn rate consumes roughly 14.4 hours' worth of 1× budget under the same rate/traffic assumptions—roughly **2% of a 30-day budget**, not 14.4% of the month's requests.

### Multi-Window Alerting Instead of Single Instantaneous Thresholds

A common pattern pairs:

- **Long window:** confirms sustained impact, filtering transient blips.
- **Short window:** confirms the issue **is still ongoing**, avoiding pages after incidents already resolved.
- **Burn-rate threshold:** scales urgency to budget depletion speed.

Illustrative multi-window table for a 99.9% rolling 30-day SLO:

| Tier | Burn rate | Both windows exceed | Meaning |
| --- | ---: | --- | --- |
| Fast burn | 14.4× | 1 hour and 5 minutes | Rapid budget exhaustion; page on-call |
| Medium burn | 6× | 6 hours and 30 minutes | Sustained degradation with cumulative impact |
| Slow burn | 1× or policy-defined threshold | 1–3 days or periodic review | Needs engineering cleanup, rarely wakes on-call |

These numbers are **design examples**, not universal rules across all tools and SLOs. Tune them to request volumes, severity, operational hours, and realistic response times.

### Key Limitations

1. Request-based burn rates **do not directly catch rare, high-severity correctness bugs**. One duplicate charge may demand an immediate page.
2. At low traffic, ratios swing wildly. Require minimum sample gates, absolute signals, or synthetic probes.
3. At huge traffic, tiny percentages represent many users; report absolute counts alongside ratios.
4. If metrics disappear because an exporter died, never let missing data default to a 0% error rate.
5. Without a **stable unit of observation**, burn rates lie: counting retries in the denominator or ignoring unknown commits distorts results.

## 14. PromQL Examples: Failure Ratio and Overdue Work Age

Suppose the system emits these illustrative metrics:

```text
business_checkout_slo_decisions_total{outcome="good"}
business_checkout_slo_decisions_total{outcome="bad"}
business_outbox_oldest_unpublished_age_seconds{service="orders"}
business_reconciliation_last_success_timestamp_seconds{job="ledger"}
```

Conventions:

- Each **eligible checkout intent** records one outcome once evaluated past deadline: `good` if met, `bad` if missed.
- Never include `order_id`, `request_id`, or per-event IDs as labels.
- `business_outbox_oldest_unpublished_age_seconds` measures from a durable persisted timestamp; when zero items are pending, the exporter emits `0`.
- `business_reconciliation_last_success_timestamp_seconds` holds the Unix timestamp of the last successful reconciliation run, not scrape time.

**PromQL for 1-hour failure ratio** (specific to this service's metric contract):

```promql
sum(increase(business_checkout_slo_decisions_total{outcome="bad"}[1h]))
/
clamp_min(
  sum(increase(business_checkout_slo_decisions_total[1h])),
  1
)
```

A value near `0.0144` corresponds to a `1.44%` failure ratio. `clamp_min(..., 1)` avoids division by zero when **window counts are 0**, yet **does not** prove "no traffic = healthy"; check no-data and low-traffic separately. If a series has never been initialized, PromQL may return **empty/no data** rather than 0—verify real exporter behavior.

Example **dual-window 14.4× burn-rate alert**:

```promql
(
  sum(increase(business_checkout_slo_decisions_total{outcome="bad"}[1h]))
  /
  clamp_min(sum(increase(business_checkout_slo_decisions_total[1h])), 1)
  > 0.0144
)
and
(
  sum(increase(business_checkout_slo_decisions_total{outcome="bad"}[5m]))
  /
  clamp_min(sum(increase(business_checkout_slo_decisions_total[5m])), 1)
  > 0.0144
)
```

In production, add minimum denominator checks and separate alerts for **critical single correctness errors**. Attach recording rules, owners, and routing; avoid lumping vastly different services or tenant tiers into one blind average.

**Outbox age alert:**

```promql
max by (service) (
  business_outbox_oldest_unpublished_age_seconds
) > 300
```

The 300-second threshold fits only if the workflow contract demands publishing within 5 minutes. If an exporter stops while the outbox is empty, the gauge disappears: monitor exporter/scrape health or last-updated timestamps separately.

**Reconciliation staleness alert (no run in 1 hour):**

```promql
time() - max by (job) (
  business_reconciliation_last_success_timestamp_seconds
) > 3600
```

This checks **evidence freshness**, not reconciliation results. Pair it with alerts on **actual mismatches** and completely missing series, since a vanished metric won't trigger the subtraction above. If reconciliation runs every two hours, a 1-hour threshold is misconfigured—align thresholds with job schedules and SLOs.

### Histogram Latency Alerts

If Micrometer/Prometheus exports `checkout_latency_seconds_bucket` with suitable labels, calculate p95:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(checkout_latency_seconds_bucket[5m])
  )
)
```

This works only when histogram buckets exist and align with your SLO. Never fake p95 by averaging per-pod p95 gauges. For an SLO like "95% of requests under 2 seconds", alerting on the **ratio exceeding deadline** ties into error-budget burn more accurately than a standalone p95 gauge.

## 15. Java/Micrometer: Recording Meaningful Outcome Metrics

A Java service can use Micrometer to emit metrics keyed by **bounded** operations and outcomes. This snippet shows instrumentation only, not durable business state storage:

```java
import io.micrometer.core.instrument.Counter;
import io.micrometer.core.instrument.MeterRegistry;
import io.micrometer.core.instrument.Timer;
import java.time.Duration;
import java.util.EnumMap;
import java.util.Objects;

public final class CheckoutTelemetry {
    public enum Outcome {
        GOOD, BAD, UNKNOWN
    }

    private final EnumMap<Outcome, Counter> counters =
            new EnumMap<>(Outcome.class);
    private final EnumMap<Outcome, Timer> timers =
            new EnumMap<>(Outcome.class);

    public CheckoutTelemetry(MeterRegistry registry) {
        Objects.requireNonNull(registry);
        for (Outcome outcome : Outcome.values()) {
            String label = outcome.name().toLowerCase(
                    java.util.Locale.ROOT);

            counters.put(outcome,
                    Counter.builder("business.checkout.slo.decisions")
                            .tag("outcome", label)
                            .description("SLO decisions by outcome")
                            .register(registry));

            timers.put(outcome,
                    Timer.builder("checkout.latency")
                            .tag("outcome", label)
                            .publishPercentileHistogram()
                            .register(registry));
        }
    }

    public void recordDecision(
            Outcome outcome, Duration elapsed) {
        Objects.requireNonNull(outcome);
        Objects.requireNonNull(elapsed);
        if (elapsed.isNegative()) {
            throw new IllegalArgumentException(
                    "elapsed must be non-negative");
        }
        counters.get(outcome).increment();
        timers.get(outcome).record(elapsed);
    }
}
```

**Metric naming note:** Micrometer code uses dotted names while Prometheus registries typically normalize to underscores with `_total` for counters and `_seconds` for timers; **verify actual exported names** before copying PromQL rules. This example includes `UNKNOWN` to illustrate uncertain outcomes, though SLI evaluation must resolve it into `good` or `bad` after deadline without **double-counting the same intent**.

**Critical limitations:**

1. **Do not call `recordDecision()` on every HTTP retry** if the SLI counts unique business intents: retries inflate the denominator. Determine a single outcome per `request_id` from durable state and emit aggregate metrics cleanly.
2. **In-memory counters are not business ledgers.** The DB can commit right before the process crashes before incrementing a counter, and counters reset on restarts. Correctness and accepted-vs.-completed checks must query reconciled DB/event/audit state.
3. Keep labels bounded: `outcome`, `service`, and `operation` from controlled vocabularies. Never use user IDs, order IDs, raw SQL, or dynamic paths as labels.
4. Measure durations using monotonic elapsed clocks (`System.nanoTime()` or framework timers), not two wall-clock timestamps vulnerable to NTP jumps.
5. Keep telemetry overhead bounded; a telemetry error must never cause duplicate transactions or fake success.

Spring Boot/Micrometer often auto-instruments HTTP, HikariCP, and JDBC—avoid duplicating those. **Business outcome metrics** still require deliberate design because HTTP 200 cannot tell whether downstream fulfillment ever received the order.

## 16. Post-Alert Triage: Java, Connection Pools, and PostgreSQL

When checkout SLI burn spikes, supporting dashboards should answer:

1. **API:** Which endpoint, tenant tier, or operation is failing, and was there a recent deployment?
2. **Pool:** Are `active/idle/pending`, acquire times, or connection hold times abnormal?
3. **DB:** Are wait events `Lock`, `IO`, `Client`, `LWLock`, or none? Did SQL call counts or row counts jump?
4. **Transactions:** Are long transactions or `idle in transaction` sessions holding locks?
5. **External dependencies:** Are brokers, payment providers, caches, or replicas lagging?
6. **Correctness:** Are there `UNKNOWN_OUTCOME` records, missing ACKed transactions, or overdue events?

A helpful **read-only** PostgreSQL triage query:

```sql
SELECT
    pid,
    application_name,
    state,
    wait_event_type,
    wait_event,
    NOW() - xact_start AS transaction_age,
    NOW() - query_start AS query_age,
    pg_blocking_pids(pid) AS blockers
FROM pg_stat_activity
WHERE datname = current_database()
  AND pid <> pg_backend_pid()
ORDER BY xact_start NULLS LAST
LIMIT 100;
```

**Avoid over-interpreting:**

- `state='active'` can still be **waiting** on a resource; it does not prove CPU consumption.
- `wait_event_type='Lock'` proves the backend was waiting on a lock at sample time, not that the whole outage is purely locks.
- `query_age` on an idle session reflects the last query rather than an active one; always check `state`.
- PostgreSQL cannot see Java threads **waiting in the HikariCP pool**, since SQL hasn't been sent yet.
- A deadlock resolved via retry may not fail the user; inspect final outcomes and deadlines.

When using `pg_stat_statements` (if enabled) to locate heavy queries, examine **calls, total time, row counts, buffers, and measurement window** rather than only highest mean time. Use `EXPLAIN` cautiously, because `EXPLAIN ANALYZE` executes the statement and can mutate state.

### Never Alert Solely on a Static Connection Count Threshold

Having 20/20 pool connections active is healthy under steady load with short holds and zero pending threads. Conversely, pending threads queuing past checkout deadlines signal real impact. High connection counts are a **diagnostic hint**; never raise pool size from 20 to 200 while the DB suffers hot-row locks or I/O saturation.

## 17. Dashboards, Traces, and Logs: Vertical Incident Investigation

Metrics show **how much and since when**; distributed traces show **where requests traveled**; logs/audits provide **concrete state and error evidence**.

```mermaid
flowchart TD
    A[Alert: orders overdue > 5 min] --> B[Dashboard: count + breakdown]
    B --> C[Trace: Order API → DB → outbox → broker]
    C --> D[Logs by correlation ID]
    D --> E[DB / event audit: authoritative state]
    E --> F[Runbook + safe mitigation]
```

Example trace spans:

```text
HTTP POST /orders                120 ms
  OrderService.validate           10 ms
  JDBC pool acquire                7 ms
  PostgreSQL transaction          75 ms
    INSERT order                  25 ms
    INSERT outbox                 10 ms
    COMMIT                        40 ms
  Serialize response              11 ms

Later (separate trace/worker as applicable):
  Outbox publish delay           600 s
  Broker consumer lag           300 s
```

Never sum these into one "HTTP latency": worker steps form an **async workflow** with separate timestamps, correlation, and SLOs.

### Correlation and Security

- Include `trace_id`, `correlation_id`, and `event_id` in **access-controlled** logs and traces.
- Keep span attributes bounded in cardinality and free of raw SQL parameters, JWTs, card numbers, passwords, or PII.
- Never use `event_id` as a Prometheus metric label: every distinct event creates a new time series, spiking storage and CPU.
- When trace sampling skips requests, **SLI metrics must still cover 100% of traffic** or use valid statistical estimation; never use sampled trace counts as the SLO denominator.
- If log/trace exporters fail, incidents must never silently turn into "zero errors"—monitor observability pipeline availability itself.

Missing traces from sampling must be treated as **an evidence limitation**, not proof a transaction succeeded.

## 18. Preventing Alert Fatigue: Grouping, Deduplication, and Noise Control

If one DB outage makes 30 checkout pods hit pool timeouts, do not fire 30 separate pages to 30 responders. Structure alerting to:

1. **Group by service, region, operation, and incident class**, never by instance ID or request ID.
2. **Deduplicate** symptoms sharing one confirmed root cause while retaining full blast-radius scope.
3. **Inhibit** downstream symptom alerts when a primary root alert already covers them—except **never suppress data-loss/correctness alerts**, which demand independent visibility.
4. Use confirmation windows and `for` clauses on fluctuating leading indicators.
5. Use **approved maintenance windows** for planned batches; never silence all business-impact alerts during routine maintenance.
6. Separate **immediate pages**, **business-hours tickets**, and **dashboard-only metrics**.
7. Review alert quality post-incident: time to detect, false positives, duplicate pages, and alerts lacking runbooks.

Overly broad silences hide data leaks, business failures, and broken backups. Every silence requires an **owner, reason, narrow scope, expiration time**, and escalation path if unexpected impact emerges.

### Do Not Build One Alert Per Metric

No responder can triage "CPU > 80%", "heap > 75%", "connections > 90%", "lock waits > 20", and "latency > 500ms" as five separate pages when all belong to one causal chain. Alert primarily on the **broken user/business journey**, attaching technical metrics for diagnosis.

Meanwhile, **pre-impact risks** like WAL archiving threatening RPO deserve standalone alerts even while checkout looks fine.

## 19. Runbooks: Every Alert Must Lead to Safe Decisions

Runbook template:

```text
Alert: OrdersNotHandedToFulfillmentWithin5m
Objective: >= 99.9% of ACCEPTED orders get a fulfillment task within <= 5 min
Scope: Order Platform / region / tenant tier
Symptom: Overdue orders rising; customers may already have received order ACK
Owner: Order Platform on-call
Escalation: Messaging team, Fulfillment team, Incident Commander
Dashboard: business order completion + outbox + broker lag
Do NOT do: re-send payment charges, purge pending outbox, restart blindly
```

Suggested triage workflow:

1. **Confirm impact:** how many orders are overdue, since when, which tenants/regions, and are there duplicates? Cross-check a sample against the durable DB.
2. **Protect correctness:** if duplicate side effects threaten, pause dangerous side-effect paths per runbook; never allow unbounded retries.
3. **Isolate the broken stage:** Did DB persist order + outbox? Is the relay running? Did the broker ACK? Is consumer lag growing? Did fulfillment persist tasks?
4. **Recover safely:** restart/redeploy the relay if needed, fix connectivity or quotas, scale workers gradually if safe; monitor backlogs, DB load, and duplicates.
5. **Reconcile:** compare accepted orders against real tasks, replay events using **stable `event_id`s**, relying on idempotent consumer inboxes. Query external payment providers on unknown outcomes before retrying charges.
6. **Close incident:** overdue counts drop, zero new duplicates, SLIs recover, backlogs drain cleanly, and remaining manual exceptions are tracked.
7. **Postmortem:** document root cause, impact window, affected orders/users, any lost/duplicate data, preventive fixes, and alert refinements.

**Alerts must never trigger dangerous "one-click auto-remediation".** Automatically running `TRUNCATE outbox_events` destroys event intent; blindly running `pg_terminate_backend` on every blocker rolls back critical business transactions. Any automation needs strict preconditions, blast-radius limits, and full observability.

## 20. Case Study: Green API While 420 Orders Sit Unprocessed

Hypothetical 15-minute snapshot:

```text
Checkout HTTP success rate:       99.98%
Checkout p95:                     90 ms
PostgreSQL CPU:                   30%
Outbox oldest unpublished age:    18 minutes
Outbox pending:                   1,800 events
Orders ACCEPTED overdue > 5 min:  420 orders
Broker publish errors:            rising due to expired credentials
Duplicate payment charges:        none detected, reconciliation running
```

**Business problem:** 420 accepted orders have not reached fulfillment on time despite fast API responses. The right alert is **completion deadline miss** (paired with outbox coverage alerts), not DB CPU.

**Investigation:** inspect producer/relay credentials, auth error logs, retry behavior, and broker ACLs; check outbox depth and compare order state against consumer records. Once credentials rotate, verify new connections, secret lifecycle, and reconnect logic; do not enlarge the JDBC pool since PostgreSQL is not the bottleneck.

**Recovery:** issue updated credentials via approved workflow, resume the relay with throttled throughput to avoid stampedes, and preserve existing `event_id`s on retry. Consumers enforce inbox/unique constraints so no event creates two fulfillment tasks. Verify backlog age and overdue orders drop to zero.

**Follow-up:** add an alert for "sustained relay auth failure threatening outbox deadline", while keeping the completion SLI as the primary impact signal. Credential errors serve as early warning, yet **ultimate impact** is measured in delayed customer orders.

## 21. Case Study: Should High CPU Page On-Call?

Suppose an approved schema backfill runs during a maintenance window:

```text
PostgreSQL CPU:              87% for 12 minutes
API checkout error rate:    unchanged
API checkout p95/p99:       within SLO
Connection pool pending:    low
Replication lag:            within budget
WAL archive / disk:         healthy headroom
Backfill progress:          advancing steadily
```

This reflects **high yet controlled resource utilization**. There is no need to page checkout on-call simply because CPU crossed 80%. Instead enforce **guardrails**:

- If API p99 breaches deadlines or error-budget burn climbs, throttle or pause the backfill.
- If WAL/disk approaches exhaustion or replication/archive lag threatens RPO, halt the job before risking data safety.
- If lock waits or connection hold times jump abnormally, shrink batch sizes/concurrency or pause workers.
- If data anomalies appear, act immediately without waiting for latency KPIs to trip.

A **leading indicator** like "disk will fill in 20 minutes at current write velocity" justifies paging ahead of user errors. The signal's value lies in **remaining reaction time and clear actionability**, not an arbitrary static percentage.

## 22. Testing the Alerting System Itself

Creating alert rules is not the finish line. Verify alerts detect faults accurately and route context to the right owners.

| Test scenario | What to verify |
| --- | --- |
| Checkout times out when DB drops | SLI records failure; not filtered out as user error |
| Request rejected due to valid out-of-stock rule | Does not burn service error budget |
| Outbox relay paused for 10 minutes | Overdue event/order age rises; alert reaches correct owner |
| Broker ACK lost and event redelivered | Redelivery does not trigger false duplicate business-effect alert |
| Counter resets on pod restart | `rate`/`increase` handles resets without negative artifacts |
| Metric exporter stops | Missing/stale telemetry alert fires rather than showing "0 errors" |
| Single failure on low-traffic critical path | Low-volume rule handles it without missing critical faults |
| Reconciliation catches duplicate charge | Correctness alert triggers even while HTTP success stays high |
| WAL archive misses one segment | Restore rehearsal/coverage flags unrecoverable target |
| Backfill spikes CPU while SLO holds | No alert storm; guardrails stay armed |
| Maintenance silence expires | Critical alerts re-arm promptly |
| Single root failure hits many pods | Pages group/deduplicate while keeping full blast-radius info |

### Safe Fault-Injection Drills

In a production-like test environment with DB and broker:

1. Create sample requests/records with stable business IDs.
2. Stop the relay or simulate broker auth failure to create outbox lag.
3. Confirm metrics and alerts transition after expected windows; measure **detect**, **notify**, and **acknowledge** times.
4. Restore the relay, verifying duplicate-safe replay and completion SLI recovery.
5. Confirm alerts auto-resolve once impact clears, with any exceptions tracked for reconciliation.

Never deliberately delete data or block production brokers just to test alerts without formal safety approvals. For data-loss alerts, use simulations or isolated labs without generating real customer side effects.

## 23. Common Mistakes in Persistence Alerting

| Mistake | Why it fails | Better design |
| --- | --- | --- |
| Paging on DB CPU > 80% unconditionally | High CPU does not equal user failure | Alert on SLIs; use CPU for diagnosis and guardrails |
| Watching only HTTP 200/500 | Misses overdue orders, duplicate charges, wrong data | Measure durable lifecycles and invariants |
| Treating outbox pending count as an SLO | Legitimate bursts expand queues temporarily | Alert on overdue age/completion delay vs. deadline |
| Counting all 4xx as infrastructure errors | Valid business rejections distort error budgets | Separate validation/policy rejections from failures |
| Counting each HTTP retry as a new checkout | Retry storms distort SLO denominators | Measure unique business intents via idempotency keys |
| Ignoring unknown commits in error math | Inflates apparent success rate | Track unknown outcomes with resolution deadlines |
| Paging only when error rate > 1% | Rare financial/data corruption is still critical | Trigger verified invariant alerts immediately |
| Reporting 0 mismatches when reconciliation stopped | "Unmeasured" mistaken for "correct" | Alert on check freshness and coverage too |
| Adding pool p95 + query p95 for API p95 | Percentiles are not additive | Trace and measure end-to-end per request |
| Putting order ID, user ID, or raw SQL in labels | Explodes cardinality and leaks PII | Use fixed labels; keep IDs in controlled audits/traces |
| Missing runbooks or owners | Responders waste time guessing | Attach impact, dashboards, safe actions, escalation |
| Auto-restarting or enlarging pools on every timeout | Can amplify locks and retry storms | Diagnose bottleneck and bound mitigations |
| Assuming resolved alert means clean data | Overdue or duplicate records may remain | Reconcile and verify downstream state |
| Broad silences during maintenance | Blinds data-loss and RPO alerts | Use narrow, timed silences keeping critical guardrails active |
| Checking only backup job exit status | Fails to prove restorability | Run PITR/RTO drills and validate archive chains |
| Alerting from single-service metrics only | Misses multi-service workflow breaks | Track end-to-end journeys with correlation |

## 24. Exercise: Designing Alerts for a Java Order System

A system flows `Order API → PostgreSQL → Outbox → Kafka → Payment/Fulfillment`, with targets:

```text
SLO A: 99.9% of valid checkout intents commit within 2 seconds (30 days).
SLO B: 99.5% of ACCEPTED orders get a fulfillment task within 5 minutes.
Invariant C: Each idempotency key creates at most one charge and one order.
Durability D: On primary failure, target RPO does not exceed 15 minutes.
```

Today's snapshot shows:

| Signal | State |
| --- | --- |
| Checkout p95 | 120 ms |
| Checkout success rate | 99.96% |
| PostgreSQL CPU | 28% |
| Connection pool pending | 0–2 |
| Kafka consumer lag | 25,000 messages |
| Orders overdue > 5 minutes | 780 |
| Outbox oldest pending | 19 minutes |
| Duplicate charge reconciliation | 1 confirmed case |
| WAL archive lag | 12 minutes and climbing |

**Questions:**

1. Which signals represent **active business impact**, which represent **leading risk indicators**, and which are purely diagnostic?
2. Since the checkout API still meets SLO A, should you close the incident? Why or why not?
3. Should a single confirmed duplicate charge page immediately, even at 1 in 100,000 transactions?
4. With WAL archive lag at 12 minutes vs. a 15-minute RPO, what else must you check to evaluate exposure if primary fails?
5. Against SLO A (99.9%), what burn rate corresponds to an observed 1.44% failure rate?
6. If Kafka lag hits 25,000 yet zero orders cross 5 minutes overdue, should that automatically page?
7. If the reconciliation job stops updating while the mismatch gauge stays at 0, can we declare zero data errors?
8. Outline a one-page runbook covering owner, dashboard, side-effect protections, and incident closure criteria.

### Solution Guide

- (1) **780 overdue orders** and **one confirmed duplicate charge** are active business/correctness impacts. Rising 12-minute WAL archive lag is a critical durability/RPO risk needing immediate attention. Consumer lag and outbox age guide diagnosis. Low CPU does not negate the incident.
- (2) **No.** SLO B and Invariant C are breached; SLO A covers only synchronous order creation.
- (3) Yes—high severity immediately, because duplicate charges break financial invariants. Verify and follow safe payment-remediation procedures.
- (4) Inspect **latest verified restorable position/time**, WAL generation, archive failures, storage capacity, and failover readiness; 12-minute lag does not guarantee exact 12-minute data loss, yet leaves almost no margin.
- (5) `14.4×`, since `0.0144 / 0.001 = 14.4`.
- (6) Not automatically. If workflows finish within deadlines, queues may drain safely; monitor drain time and capacity forecasts.
- (7) No. Inspect stale/missing metric alerts and last successful reconciliation timestamps first.
- (8) The runbook needs affected order counts, owner/escalation, safe **read-only** SQL queries, retry rules preserving `event_id` with consumer deduplication, provider lookups before re-charging, closure criteria, and post-incident reconciliation.

## 25. Operational Checklist for Business-Impact Alerting

1. **Business contracts:** Which outcomes are promised, and where are commit, ACK, and completion defined?
2. **SLIs/SLOs:** Are unit of observation, numerator/denominator, deadlines, exclusions, windows, and owners explicit?
3. **Correctness:** Are dedicated alerts defined for data loss, duplicates, cross-tenant leaks, and invariant breaches?
4. **Async workflows:** Are accepted-to-completed age, outbox age, consumer lag, and reconciliation measured?
5. **Durability:** Do alerts cover WAL/archive continuity, backup validity, latest restorable time, and RPO/RTO?
6. **Diagnostic context:** Are traces, pool metrics, DB waits, query patterns, and deploy markers linked?
7. **Error budgets:** Are burn-rate windows, low-traffic policies, and missing-metric safeguards configured?
8. **Cardinality & privacy:** Do labels stay strictly bounded while IDs/PII reside in restricted audits?
9. **Severity:** Are actual impact, risk level, and page/ticket/info routing defined?
10. **Routing:** Are owners, backups, escalations, runbooks, and dashboards verified accessible?
11. **Noise control:** Are grouping, deduplication, inhibition, and narrow timed maintenance silences in place?
12. **Safe remediation:** Do runbooks avoid destructive data actions, non-idempotent retries, and bloated transactions?
13. **Observation coverage:** Will broken exporters, scrape failures, or stalled reconciliation jobs be caught?
14. **Testing:** Have alerts been exercised against DB/broker failures, counter resets, low traffic, and data anomalies?
15. **Aftercare:** Do post-incident reviews reconcile data, evaluate missed/false alerts, and update runbooks?

**Conclusion:** Great persistence alerting starts not with **"Is CPU high?"**, but with **"What promised outcome are customers and business workflows failing—or about to fail—to receive?"** Define SLIs and SLOs around **commits, workflow completion, and data correctness**, apply error-budget burn rates to volume-sensitive failures, alert immediately on verified invariant breaches, and monitor recoverability long before API errors appear. Pair those with JDBC/PostgreSQL metrics, traces, logs, and tested runbooks to isolate root causes and recover **without introducing duplicate writes or losing committed data**. A worthy alert empowers responders to make accurate, timely, verifiable decisions.
