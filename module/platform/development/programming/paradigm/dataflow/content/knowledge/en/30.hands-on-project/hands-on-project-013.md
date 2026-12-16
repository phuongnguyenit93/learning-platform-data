# Completing Documentation on Assumptions, Limits, and Operations

## 1. Project Goal

A dataflow pipeline may work properly in development yet remain difficult to operate if the team has not agreed on what input data means, which branches are mandatory, how large queues may grow, which errors can be retried, when records must be quarantined, and who owns recovery when the pipeline falls behind.

In this project, you complete an **operations documentation suite** for a dataflow pipeline. The documentation must enable a new engineer to answer:

- What inputs does the pipeline accept and what outputs does it produce?
- Which assumptions underlie the graph design?
- What are the resource, concurrency, state, and throughput limits?
- What actions must be taken when a dependency slows down, checkpoints fail, or backlogs grow?
- How do we know whether the pipeline is healthy, nearing overload, or violating SLOs?
- What procedures govern deployments, rollbacks, and state restores?
- Which facts are measured vs. assumptions still requiring verification?

The final artifact is a structured document containing graph diagrams, limit tables, SLOs, runbooks, configuration examples, and a handover checklist. Numeric values in examples are **illustrative values for practice**; when applied to a real system, replace them with verified measurements, quotas, and approved decisions.

## 2. Sample Pipeline Context

Use an order-processing pipeline as a running example throughout:

```mermaid
flowchart TD
    S["Order source"] --> D["Decode and schema check"]
    D --> V["Validate order"]
    V -->|valid| F{"Fan-out"}
    V -->|invalid| Q["Quarantine / DLQ"]
    F --> I["Inventory lookup"]
    F --> P["Pricing lookup"]
    I --> J["Join by eventId"]
    P --> J
    J --> C["Calculate order total"]
    C --> K["Idempotent sink"]
    K --> A["Commit / acknowledgement"]
```

The pipeline receives order events, checks schema and required fields, and invokes two independent branches:

- **Inventory:** checks stock availability for items in the order.
- **Pricing:** retrieves prices and applicable rules for the order.

The join emits a result only when both valid branch responses exist for the same event. The calculation node then writes the result to the sink. Records failing schema or contract validation are routed to quarantine/DLQ for investigation.

This is an illustrative graph for completing documentation. Do not assume a real system uses Kafka, PostgreSQL, a specific cloud provider, or a specific framework. In real system docs, replace source, sink, runtime, and dependency names with verified components.

## 3. Deliverables

| Section | Questions to answer | Required evidence |
|---|---|---|
| System overview | What does the graph do, and where are its boundaries? | Diagrams, owners, dependencies |
| Assumptions | What conditions does the design depend on? | List of assumptions and verification methods |
| Data contract | What structure defines a valid event? | Schema, invariants, version policy |
| Execution semantics | How do joins, ordering, retries, and failures behave? | Explicitly documented rules |
| Limits | How does the system bound load and resources? | Configs, quotas, benchmarks |
| Observability | How is health observed? | Metrics, traces, logs, dashboards |
| SLO and alerts | When is the pipeline healthy or breaching? | SLOs, thresholds, burn windows |
| Runbooks | What steps apply during incidents? | Diagnostic and recovery steps |
| Deployment | How are deploys, rollbacks, and restores executed? | Procedures, stop conditions |
| Ownership | Who operates it and where do escalations go? | Confirmed teams/roles/contacts |
| Review | When must the doc be updated? | Version, review date, change triggers |

Never write "verified" if something was merely inferred from design. Every claim should be tagged as `MEASURED`, `CONFIGURED`, `ASSUMED`, `TARGET`, or `UNKNOWN`.

## 4. Distinguishing Assumptions, Configuration, Targets, and Measurements

This is the most important rule of the documentation suite. A number may be a configured limit, a design target, or a benchmark result; these categories are not interchangeable.

| Tag | Meaning | Example |
|---|---|---|
| `ASSUMED` | Design assumption lacking full proof | Source supports replay by offset |
| `CONFIGURED` | Currently configured value | Queue capacity = 10,000 records |
| `TARGET` | Target to achieve | p99 under 2 seconds |
| `MEASURED` | Measured under documented conditions | p99 = 1.4 seconds at 2,000 events/s |
| `UNKNOWN` | No reliable data yet | Restore time upon losing all workers |

Each major item should cite its source, verifier, and verification date. If an `ASSUMED` item affects durability, ordering, or correctness, schedule a verification task before production rollout.

Example tracking table:

| ID | Item | Tag | Verification method | Status |
|---|---|---|---|---|
| A-01 | Source supports offset replay | ASSUMED | Restart consumer from checkpoint | Unverified |
| A-02 | Sink supports idempotency key | ASSUMED | Test repeated writes with same eventId | Unverified |
| C-01 | Max in-flight = 4,096 | CONFIGURED | Inspect runtime config | Needs deployment reconciliation |
| T-01 | p99 under 2 seconds | TARGET | Load test on standard workload | Not yet measured |
| M-01 | p99 = 1.4 seconds at 2,000 events/s | MEASURED | Benchmark run ID and dashboard | Illustrative example |

## 5. System Overview and Responsibility Boundaries

The documentation must explicitly define where the system begins and ends.

### 5.1. Input Boundary

Document the source system and protocol; topic/stream/endpoint or logical source name; schema registry or schema definition origin; partitioning and consumer group scheme; source offset/ack semantics; retention and replay capability; and the team owning source availability.

### 5.2. Output Boundary

Document the sink system and protocol; what counts as a successful write; commit/ack semantics; idempotency key or deduplication policy; where failed records go and how they replay; and the owner when the sink rejects or slows down.

### 5.3. External Dependencies

For inventory, pricing, or other services, document endpoint/service identity, timeouts, quotas, authentication owner, health signals, and behavior on dependency errors. Never put secrets, tokens, or credentials into documentation.

### 5.4. Ownership

Distinguish owners of the pipeline, source, sink, and dependencies. An incident may originate in another service while symptoms appear inside the dataflow graph. Runbooks must state which team investigates each boundary.

## 6. Documenting Data and Delivery Assumptions

Baseline example for the order pipeline:

| Assumption | Choice in example | Impact if violated |
|---|---|---|
| Events have stable identity | Each event has a unique `eventId` | Cannot deduplicate/reconcile accurately |
| Orders have business key | Uses `orderId` | Cannot guarantee per-order ordering |
| Delivery | At-least-once | May receive duplicates |
| Replay | Source retains events long enough for replay | Cannot recover older backlogs |
| Event time | UTC timestamp | Misprocesses windows/late events |
| Schema | Has `schemaVersion` | Newer consumers may misread older payloads |
| Dependencies | Inventory and pricing have bounded timeouts | Joins may hold state unboundedly |
| Sink | Idempotent by `eventId` | Retries can cause duplicate side effects |

These are exercise assumptions, not guarantees of every runtime. In real deployments, verify every item against source/sink docs, contract tests, and recovery drills.

### 6.1. Delivery Semantics

The baseline selects **at-least-once delivery combined with an idempotent sink**. Events may be reprocessed after retries or restores. The sink must recognize duplicate `eventId`s and avoid creating duplicate side effects.

Never claim exactly-once solely because the runtime supports checkpoints. End-to-end exactly-once also depends on source offsets, operator state, sink transaction/commit protocols, and external side effects.

### 6.2. Ordering

In the example, ordering is required only within the same `orderId`, provided the source partitioner and operators preserve that order. Do not assume global ordering across all orders. When joins or async branches can complete out of order, correlate by key/event ID instead of arrival position.

### 6.3. Late and Duplicate Events

Define how duplicates are recognized via `eventId` or business key/version; whether late events are processed, quarantined, or dropped per event-time policy; that events missing timestamps are quarantined; and that replays preserve original event IDs and schema versions so sink idempotency works.

Never choose late-event windows or retention arbitrarily without knowing business requirements.

## 7. Data Contract and Invariants

Sample event:

```json
{
  "eventId": "evt-2026-000042",
  "schemaVersion": 2,
  "orderId": "ord-1042",
  "eventTime": "2026-12-06T10:15:30Z",
  "currency": "VND",
  "items": [
    {"productId": "sku-17", "quantity": 2},
    {"productId": "sku-29", "quantity": 1}
  ]
}
```

Contract must specify:

| Field | Required | Rules |
|---|---|---|
| `eventId` | Yes | Non-empty, stable across retries/replays |
| `schemaVersion` | Yes | Version supported by consumers |
| `orderId` | Yes | Business key, used for partitioning if ordering is needed |
| `eventTime` | Yes | ISO-8601 UTC, policy for invalid timestamps |
| `currency` | Yes | Currency code in supported allowlist |
| `items` | Yes | Contains at least one item |
| `productId` | Yes | Valid ID per product catalog |
| `quantity` | Yes | Positive integer within business limits |

### 7.1. Invariants

- For a given event cohort at a given cutoff time, every event resides in exactly one state: committed, rejected/quarantined, duplicate, or pending.
- A single `eventId` produces at most one committed business outcome.
- Monetary values use business-approved precision/rounding rules.
- Joins combine only results belonging to the same `eventId`.
- Sink writes include required schema versions and trace/correlation context.

A useful conservation equation for a cohort with mutually exclusive states:

\[
Received=Committed+Rejected+Duplicate+Pending
\]

Retry attempts must not count as new incoming events. Adjust the equation if the system performs intentional drops or partition replays; every term must have clear metrics and definitions.

### 7.2. Schema Evolution

Document the compatibility policy: whether new consumers read old schemas, whether new fields require defaults, which migrations apply to removed fields, and when to create a new topic/version. Test old/new schemas before rollout; never rely on a JSON parser ignoring unknown fields as proof of compatibility.

### 7.3. Data Classification

Tag fields as public, internal, sensitive, or personally identifiable per organizational policy. Logs should record only event IDs, versions, and approved summaries; redact sensitive payloads and never log credentials.

## 8. Graph Execution Semantics

Operations documentation must explain what happens when branches execute at different speeds.

### 8.1. Fan-Out

One event spawns work for inventory and pricing. Specify each branch's concurrency limit, timeout, retry budget, and metrics. One slow branch must not hold resources unboundedly.

### 8.2. Join

The baseline requires both inventory and pricing to succeed for the same `eventId` before computing the total. If either branch fails past its retry budget, the event is marked failed/quarantined per policy and no success output is written.

Join state needs a TTL greater than the maximum combined branch timeout, retry/backoff duration, and allowed arrival skew, plus a safety margin. Too short a TTL drops late results; too long a TTL inflates state and checkpoints.

### 8.3. Timeouts and Retries

Each dependency needs a per-attempt timeout; maximum attempts; exponential backoff with jitter; list of retryable transient errors; non-retryable permanent errors; per-event and per-service retry budgets; and where exhausted events are recorded.

Do not retry all exceptions. Validation errors, schema incompatibilities, or business rejections usually require quarantine rather than retries.

### 8.4. Cancellation

If one branch fails, the runtime may stop waiting for that event's outcome, yet cancellation does not necessarily abort requests already sent to external services. Documentation must distinguish cancelling a future, cancelling a network request, and rolling back side effects.

### 8.5. Ordering and State

If operators keep state by `orderId`, any change to partitioning, parallelism, or key serializers can affect state assignment and ordering. Specify migration conditions and restore/rebalance tests.

## 9. Resource and Capacity Limits

Every limit must specify its configured value, unit, scope, rationale, and verification method. The table below uses **illustrative** values, not defaults to copy blindly into production.

| Item | Illustrative value | Verification method |
|---|---:|---|
| Max payload | 256 KiB/event | Contract validation |
| Input target | 2,000 events/s sustained | Load test |
| Burst target | 5,000 events/s for 60 seconds | Spike test |
| Max in-flight | 4,096 events | Runtime gauge/config |
| Edge queue capacity | 10,000 records | Runtime config |
| Inventory concurrency | 64 requests | Connection/pool metrics |
| Pricing concurrency | 64 requests | Connection/pool metrics |
| Branch timeout | 500 ms/attempt | Config + traces |
| Retry attempts | 3 | Retry counters |
| Join state TTL | 10 minutes | State backend/config |
| Checkpoint interval | 30 seconds | Checkpoint metrics |
| Checkpoint timeout | 120 seconds | Runtime config |
| Worker memory | 8 GiB/container | Container limits |

### 9.1. Limits Must Have Units

Never write "max queue 10,000" without units. Is it records, bytes, requests, or batches? Likewise, is concurrency per worker, per process, or cluster-wide?

### 9.2. Configuration Does Not Equal Capacity

`CONFIGURED maxInFlight=4096` does not prove the system handles 4,096 events stably. Capacity must be measured under representative load with realistic state, checkpoints, and dependencies while meeting SLOs.

### 9.3. Worker Estimation

With average service time S seconds per event on one worker and arrival rate λ events/s, approximate required workers:

\[
Workers \geq \frac{\lambda \times S}{TargetUtilization}
\]

For example, λ = 2,000 events/s, S = 0.02 s, and target utilization 0.7:

\[
Workers \geq \frac{2,000 \times 0.02}{0.7}\approx58
\]

This is a rough estimate. Adjust for batching, I/O overlap, partition count, CPU quotas, skew, executor overhead, and true parallel worker concurrency.

### 9.4. Memory Budget

Rough estimate:

\[
Memory \approx State+InFlightPayloads+Queues+RuntimeOverhead
\]

In-flight payloads approximate `maxInFlight × averagePayloadSize`, yet object graphs, decoded representations, retry buffers, network buffers, and state backends can make actual memory usage much larger. Benchmark under peak payload and state sizes.

### 9.5. Queues and Overload Policy

Queues must be bounded. When full, the runtime must have documented behavior: pause source, reject admissions, spill to disk, or route to durable backlog. Never allow queues to grow unboundedly until OOM.

## 10. Sample Configuration and How to Annotate Configs

Illustrative configuration example:

```yaml
pipeline:
  name: order-enrichment
  delivery: at-least-once
  partition-key: orderId
  max-in-flight: 4096
  edge-queue-capacity: 10000

source:
  replay-enabled: true
  acknowledgement: checkpoint
  max-event-bytes: 262144

branches:
  inventory:
    timeout-ms: 500
    max-concurrency: 64
    max-attempts: 3
  pricing:
    timeout-ms: 500
    max-concurrency: 64
    max-attempts: 3

join:
  key: eventId
  require-all-branches: true
  state-ttl: 10m

checkpoint:
  interval: 30s
  timeout: 120s
  storage: durable-checkpoint-store

sink:
  idempotency-key: eventId
  commit-required: true
```

This is an example schema illustrating intent, not a drop-in configuration file for every framework. Each field in real deployment docs should indicate actual property names and defaults; configuration source; active values per environment; valid range and units; whether restarts/rolling deploys are needed; whether changes affect state compatibility; approving owner; and rollback instructions.

Never write secrets or credential values in config examples.

## 11. Observability: Metrics, Traces, and Logs

### 11.1. Essential Metrics

| Suggested metric | Type | Bounded labels |
|---|---|---|
| `dataflow_records_in_total` | Counter | pipeline, source |
| `dataflow_records_accepted_total` | Counter | pipeline, stage |
| `dataflow_records_completed_total` | Counter | pipeline, sink |
| `dataflow_records_rejected_total` | Counter | pipeline, reason |
| `dataflow_queue_depth` | Gauge | pipeline, edge |
| `dataflow_queue_capacity` | Gauge | pipeline, edge |
| `dataflow_consumer_lag` | Gauge | pipeline, partition |
| `dataflow_branch_duration_seconds` | Histogram | pipeline, branch |
| `dataflow_join_wait_seconds` | Histogram | pipeline |
| `dataflow_errors_total` | Counter | pipeline, stage, error_class |
| `dataflow_retries_total` | Counter | pipeline, dependency |
| `dataflow_checkpoint_duration_seconds` | Histogram | pipeline |
| `dataflow_checkpoint_last_completed_timestamp_seconds` | Gauge | pipeline |
| `dataflow_state_bytes` | Gauge | pipeline, operator |
| `dataflow_sink_commit_seconds` | Histogram | pipeline, sink |

Metric names are examples. Follow the target system's naming conventions. Never use `eventId`, `orderId`, raw keys, request IDs, or monotonically growing checkpoint IDs as metric labels.

### 11.2. Tracing

An event trace should have spans for decode/validate, inventory, pricing, join, calculation, and sink commit. Propagate trace context across async boundaries and worker handoffs. Record protected event IDs or correlation tokens per policy.

### 11.3. Structured Logging

Logs should include timestamp, severity, pipeline, graph version, stage, partition, worker, event correlation ID, attempt, outcome, and error class. Avoid logging full payloads if they contain sensitive data.

### 11.4. Dashboards

Minimum dashboards cover:

- **Overview:** input/completed rates, p95/p99, error ratio, backlog, checkpoint age.
- **Graph:** branch latencies, join wait, queues, backpressure, and stage status.
- **Partitions:** lag, load skew, state size, worker assignments.
- **Dependencies:** latency, timeouts, errors, quotas, and in-flight requests.
- **Resources:** CPU, memory, GC, disk, network, thread/connection pools.

## 12. SLOs and Alerts

SLOs must state measurement windows, workloads, latency boundaries, and which events are included.

Illustrative SLO examples:

| Indicator | Illustrative target | Boundary |
|---|---|---|
| Completion latency | p99 ≤ 2 seconds | Source accepted to sink commit |
| Successful completion | ≥ 99.9% | Unique valid accepted events over 30-day window; duplicate deliveries excluded from denominator, uncommitted events count as unsuccessful |
| Sustained throughput | 2,000 events/s | Agreed load profile |
| Checkpoint freshness | Completed checkpoint age ≤ 60 seconds | Runtime completed timestamp |
| Backlog recovery | Drains in ≤ 10 minutes | After load returns to normal |

Do not include invalid or quarantined events in the success denominator if the SLO defines coverage strictly over valid events; publish classification rules transparently.

### 12.1. Example Alerts

- p99 completion latency exceeds SLO for 5 consecutive minutes.
- Consumer lag rises steadily and oldest event age breaches threshold.
- Queue utilization exceeds 80% of capacity for 3 minutes.
- Checkpoint age exceeds 2x target interval.
- Error/retry ratio exceeds budget.
- One partition shows severe load/lag skew relative to median.
- Sink commit timeouts or dependency errors spike.

### 12.2. Alerts Must Be Actionable

Every alert needs a severity, owner, dashboard link, runbook link, sustained duration, and resolution criteria. An alert merely saying "high CPU" without diagnostic guidance creates noise.

### 12.3. Illustrative PromQL

Completed throughput:

```promql
sum by (pipeline) (
  rate(dataflow_records_completed_total[5m])
)
```

p99 branch latency:

```promql
histogram_quantile(
  0.99,
  sum by (le, pipeline, branch) (
    rate(dataflow_branch_duration_seconds_bucket[5m])
  )
)
```

Queue utilization when the runtime exports both depth and capacity:

```promql
max by (pipeline, edge) (dataflow_queue_depth)
/
clamp_min(max by (pipeline, edge) (dataflow_queue_capacity), 1)
```

Age of the most recently completed checkpoint:

```promql
time() - dataflow_checkpoint_last_completed_timestamp_seconds
```

Metrics and labels in queries must match actual instrumentation.

## 13. Routine Operations Runbook

### 13.1. Pre-Start Checklist

1. Confirm image/artifact and graph version match the release.
2. Validate config and schema compatibility.
3. Check source/sink/dependency health and quotas.
4. Verify checkpoint location, retention, and access permissions.
5. Check queues, worker capacity, and memory budgets.
6. Verify dashboards, alerts, and log pipelines are active.
7. Verify idempotency keys and sink commit behavior.

### 13.2. Readiness

Report ready only when sources are reachable, operators are initialized, mandatory dependencies pass health checks, sinks are ready, and the runtime can accept work within capacity limits. Liveness checks only whether the process is alive; never substitute liveness for readiness.

### 13.3. Graceful Shutdown

1. Stop accepting new inputs or pause sources.
2. Wait for in-flight events to finish within the drain deadline.
3. Flush/commit the sink per contract.
4. Trigger a final checkpoint if supported by the runtime and required by policy.
5. Confirm source positions and completed checkpoint.
6. Close executors, connections, and telemetry exporters.
7. Record unfinished events for replay.

If the drain deadline expires, follow the tested recovery procedure; never assume killing the process is equivalent to a graceful stop.

### 13.4. Routine Checks

Monitor completion rate, p99, lag, queue age, checkpoint age, retries, DLQ rate, dependency quotas, and state growth. Review daily/weekly trends to spot capacity drift.

## 14. Runbook: Growing Backlog and Backpressure

**Symptoms:** completed rate below input rate, rising queues/lag, rising p99, or paused sources.

**Diagnosis:**

1. Compare offered, accepted, and completed rates.
2. Identify branches/operators with high queue age.
3. Drill down by partition to spot skew/hot keys.
4. Inspect CPU, GC, executor queues, network, disk, and dependency latencies.
5. Check retry amplification and sink commit rates.

**Actions:**

- If a dependency is slow: apply configured concurrency/rate limits, curb retry storms, and contact the dependency owner.
- If partitions are skewed: identify hot keys and evaluate repartitioning compatible with ordering/state contracts.
- If the sink is slow: protect the sink with bounded in-flight work and verify commit rates/quotas.
- If the source keeps pushing past capacity: pause/throttle per policy, keeping backlogs in durable sources.

**Do not:** raise queues unboundedly or lift concurrency limits unconditionally. Increase capacity only after identifying the resource bottleneck and confirming downstream can absorb the load.

**Incident closure criteria:** backlog drains at the expected rate, p99 returns within SLO, queues fall below threshold, errors/retries stabilize, and zero events are lost.

## 15. Runbook: Branch Timeouts or Dependency Failures

**Symptoms:** inventory/pricing timeouts, rising retries, rising join wait, and falling output completions.

**Diagnosis:**

1. Identify the affected branch and dependency.
2. Inspect timeouts, p95/p99, connection pools, and quotas.
3. Classify transient errors, permanent errors, and business rejections.
4. Check retry budgets, backoffs, and events waiting at join.
5. Inspect state TTL and oldest pending event age.

**Actions:**

- Reduce concurrency or open circuit breakers per approved policy.
- Retry only transient errors within budget.
- Route events exhausting retry budgets to quarantine/DLQ with reason and correlation ID.
- Never substitute default prices/inventory on failed calls unless explicitly approved by business rules.
- When the dependency recovers, replay in a controlled manner and monitor idempotency.

**Incident closure criteria:** dependency stabilizes, join backlog clears, DLQ entries are categorized, and replayed events produce no duplicate side effects.

## 16. Runbook: Checkpoint Failures and Recovery

**Symptoms:** checkpoint aborts/timeouts, rising checkpoint age, or failed restores.

**Diagnosis:**

1. Check latest completed checkpoint, not merely trigger counts.
2. Compare synchronous, alignment, and asynchronous durations.
3. Inspect snapshot sizes, state growth, storage latency, and quotas.
4. Check task/partition failures, rebalances, GC, and networking.
5. Verify source positions, state backend, and sink commit protocol.

**Actions:**

- Never delete checkpoints or state files manually without understanding snapshot reference/retention semantics.
- If storage fails, restore storage access and verify permissions.
- If alignment is high, investigate upstream skew/backpressure; switch aligned/unaligned modes only after benchmarking.
- If state grows unexpectedly, check TTLs, timers, and key cardinality.
- Restore from a verified completed checkpoint in a recovery environment.

**Incident closure criteria:** checkpoints complete steadily, checkpoint age stays within SLO, restore tests pass, and source/sink states are consistent.

## 17. Runbook: Schema Errors, Poison Events, and DLQ

**Symptoms:** rising decode/validation errors, the same event retrying repeatedly, or sudden DLQ spikes.

**Diagnosis:**

1. Group errors by schema version, error class, and source.
2. Pull redacted samples and correlation IDs.
3. Inspect recent deployments/schema changes.
4. Determine whether errors are permanent or transient dependency issues.

**Actions:**

- Quarantine poison events with reason, schema version, and safe payload reference.
- Never infinitely retry records known to be invalid.
- Roll back consumers if a new schema is incompatible and state rollback is feasible.
- Fix producer/contract and replay DLQ in bounded batches.

**Incident closure criteria:** validation errors return to baseline, DLQ has an owner, and replay passes duplicate and business invariant checks.

## 18. Deployment, Rollback, and Schema Changes

### 18.1. Pre-Deploy

- Confirm graph/config versions;
- Review changelogs and migration notes;
- Verify schema backward/forward compatibility;
- Verify state serializers and restore compatibility;
- Run appropriate unit, contract, integration, load, and recovery tests;
- Confirm capacity/rollback artifacts;
- Record approvers and deployment window.

### 18.2. Canary / Rolling Rollout

Deploy to a subset of workers or one consumer group as runtime capabilities allow. Compare errors, lag, p99, checkpoints, state restores, and output correctness between canary and baseline. Expand rollout once guardrails hold.

### 18.3. Rollback

Rolling back code does not always roll back state. If the new version wrote state in an incompatible format, restore a compatible checkpoint or run a tested backward migration. Never delete newer state before confirming a valid recovery point.

### 18.4. Partitioning Changes

Changing keys or partition counts can alter ordering, keyed state assignment, and rebalancing. Create a migration plan, check savepoint/checkpoint compatibility, and test replay before production.

## 19. Security and Operational Permissions

Documentation must specify service identities and least-privilege permissions for sources, sinks, and checkpoint storage; secrets retrieved from a secret manager or protected environment; credential rotation procedures; access permissions for dashboards, traces, DLQs, and replay tools; data retention and redaction policies; audit logs for pause, replay, rollback, and config changes; and approval flows for actions with side effects.

Never place secrets, tokens, private keys, or real customer data in examples, logs, or docs.

## 20. Capacity and Recovery Testing

Operations documentation must point to concrete evidence backing limits and SLOs.

### 20.1. Test Matrix

| Scenario | Load/condition | Measurements |
|---|---|---|
| Baseline | Normal load | Throughput, p99, resources |
| Ramp | Stepwise rate increases | Capacity knee, queues |
| Burst | Bounded-duration spike | Backpressure, recovery |
| Hot key | One key gets majority of events | Partition skew, lag |
| Slow inventory | Increase dependency latency | Join wait, retries, timeouts |
| Sink degradation | Lower commit rate | Queues, in-flight, source pauses |
| Checkpoint under load | Checkpoint while traffic flows | Duration, size, p99 |
| Worker failure | Loss of one worker | Restore, replay, duplicates |
| Long soak | Sustained load | State growth, memory, compaction |

### 20.2. Pass Criteria

- Throughput meets target under defined workload;
- p95/p99 remain within SLO;
- Queues/lag do not grow unboundedly in steady state;
- Errors, retries, and DLQ stay within budget;
- Checkpoints complete and restores pass;
- No lost/duplicated side effects beyond the delivery contract;
- Backlogs drain within target recovery time.

### 20.3. Calculating Drain Time

If backlog is B records, completion capacity is C records/s, and live input is λ records/s, approximate drain time:

\[
T_{drain}\approx\frac{B}{C-\lambda}
\]

This requires C > λ and both rates measured at the same boundary. If C does not exceed λ, the backlog cannot drain while live input continues arriving.

## 21. Documentation Template for a Real Service

When applying this project to a real pipeline, use the template below as the handover framework. Replace every placeholder with verified facts:

```markdown
# <Pipeline name> — Operations Guide

## Document control
- Owner:
- Version / graph version:
- Last verified:
- Review due:
- Related dashboards / runbooks:

## Purpose and boundaries
- Business purpose:
- Source:
- Sink:
- External dependencies:
- Data flow diagram:

## Assumptions and contracts
- Delivery semantics:
- Event identity:
- Ordering / partition key:
- Schema compatibility:
- Late / duplicate event policy:
- Sink idempotency:
- Checkpoint / recovery assumptions:

## Limits and SLO
- Sustained / burst throughput:
- Payload / state / queue limits:
- Worker / concurrency limits:
- Latency and success SLO:
- RPO / RTO:
- Evidence and benchmark run:

## Failure and recovery
- Retryable / permanent errors:
- DLQ and replay:
- Checkpoint restore:
- Dependency outage:
- Sink outage:

## Operations
- Startup / readiness:
- Graceful shutdown:
- Dashboard / alerts:
- Runbooks / escalation:
- Deploy / rollback:

## Open questions
- Assumption:
- Risk if false:
- Owner:
- Validation method:
- Due date:
```

### 21.1. Never Leave Unowned Placeholders in Production Docs

Every placeholder requires an owner and a due date. If a value is unknown, write `UNKNOWN` and document how to measure it. Never replace `UNKNOWN` with a plausible-sounding number lacking evidence.

## 22. Documentation Maintenance Process

Operations docs are part of every system change:

- update the graph when adding/removing branches or operators;
- update contracts when changing schemas, event identity, or ordering;
- update limits when changing workers, quotas, queues, or state backends;
- update runbooks after incidents or recovery drills;
- update SLOs/alerts when business objectives change;
- review periodically and after changes affecting durability/correctness.

Tie documentation releases to graph/config versions. If the graph changes without updating the docs, on-call engineers may act on an outdated topology.

### 22.1. Review Checklist

- [ ] Every assumption has an owner and verification method.
- [ ] Every limit has units and a data source.
- [ ] Every SLO has a measurement boundary and time window.
- [ ] Every alert has a runbook and owner.
- [ ] Every recovery procedure has been rehearsed.
- [ ] Schema and state compatibility are documented.
- [ ] Examples contain no secrets or sensitive data.
- [ ] Graph/config versions match deployment.

## 23. Practice Exercises and Acceptance Criteria

**Exercise 1 — Delivery assumption.** The source delivers at-least-once, yet the doc states exactly-once. List the components that must be verified before updating the contract.

**Exercise 2 — Concurrency limits.** Inventory latency jumps from 100 ms to 1 second, and in-flight requests climb fast. Which limits and metrics must you inspect?

**Exercise 3 — Join state.** The pricing branch is typically slower than inventory. If join TTL is shorter than pricing's timeout + retry budget, what is the risk?

**Exercise 4 — Backlog.** Backlog is 120,000 events, completion capacity is 3,000 events/s, and live input is 2,000 events/s. Estimate drain time assuming steady rates.

**Exercise 5 — Checkpoints.** Checkpoints trigger reliably every 30 seconds, yet completed checkpoint age climbs to 4 minutes. Why does trigger interval not guarantee a fresh recovery point?

**Exercise 6 — Schema change.** Producers add a mandatory field that older consumers do not recognize. What rollout order should the docs mandate?

**Exercise 7 — SLO.** p99 is measured from HTTP request receipt, whereas sink commit occurs asynchronously afterward. Why does this SLO fail to capture end-to-end completion?

**Exercise 8 — Runbook.** A dependency times out and retries jump 10x. State the diagnostic sequence and actions to protect the pipeline.

**Exercise 9 — Rollback.** Previous code cannot read the new version's state format. What must be checked before rolling back?

**Exercise 10 — Document review.** Pick an assumption affecting correctness; specify the risk if false, owner, and a test that can verify it.

### Suggested Answers

- **Exercise 1:** Verify source offsets/acks, checkpoint consistent cuts, operator state, sink transactions/commits, and external side effects. At-least-once requires idempotency/dedup; claim exactly-once only when the entire protocol guarantees it.
- **Exercise 2:** Check per-branch max concurrency, connection pools, queue/in-flight bounds, dependency quotas, timeouts, p95/p99, retry amplification, and queue age. Never raise concurrency before confirming downstream capacity.
- **Exercise 3:** Join may evict state before pricing finishes; late arrivals fail to join and events may be quarantined/lose results. TTL must cover timeouts, retries/backoff, lateness, and a margin.
- **Exercise 4:** Net drain rate = 3,000 - 2,000 = 1,000 events/s. Time ≈ 120,000 / 1,000 = 120 seconds, assuming stable capacity and input.
- **Exercise 5:** Triggers may be aborting/declining or snapshots may be failing to complete. Measure timestamp of the latest completed checkpoint and failure/abort counts.
- **Exercise 6:** Design backward/forward schema compatibility, deploy consumers supporting the field first or use optional/default fields, then deploy producers; test rollback and legacy data.
- **Exercise 7:** It stops at request acceptance/enqueue; it omits queueing, branches, join, and sink commit. Measure from source accepted to sink commit/ack by matching event ID.
- **Exercise 8:** Isolate the dependency, inspect latency/quotas/connection pools, classify transient vs. permanent errors, enforce retry budgets/backoff, limit concurrency/circuit breakers, quarantine exhausted events, and watch backlog.
- **Exercise 9:** Check checkpoint/savepoint compatibility, serializer/schema versions, migration paths, source offsets, sink side effects, and recovery points. Restoring a compatible snapshot may be required rather than merely swapping binaries.
- **Exercise 10:** Record the assumption, risk, owner, validation method, and expected evidence; e.g., an idempotent sink assumption verified by replaying the same eventId and asserting a single side effect.

### Acceptance Criteria

- [ ] Graph diagram and descriptions of source/sink/dependency boundaries exist.
- [ ] Assumptions are classified and have verification methods.
- [ ] Data contract, ordering, delivery, and idempotency are clear.
- [ ] Limits include units, scope, and evidence.
- [ ] SLOs/alerts include measurement boundaries, owners, and runbooks.
- [ ] Procedures exist for start, readiness, shutdown, deploy, and rollback.
- [ ] Runbooks exist for backlog, dependency failure, checkpoint failure, and poison events.
- [ ] Recovery drills, capacity tests, and incident closure criteria are defined.
- [ ] Ownership, versioning, and review schedule are documented.
- [ ] No unowned placeholders remain in production documentation.

## 24. Summary

A dataflow pipeline may run correctly yet prove hard to operate if assumptions, delivery semantics, resource limits, and incident procedures are not captured in verifiable documentation. This project built an operations guide for a sample graph flowing from source through validation, inventory/pricing fan-out, join, and an idempotent sink.

In **DATAFLOW_PROGRAMMING**, treat assumptions, limits, and operations documentation as integral to graph design. Clearly distinguish what is measured, configured, targeted, and unknown; document contracts and failure semantics; bound queues and concurrency; link metrics to SLOs and runbooks; and test deployments, rollbacks, and restores. Replace every illustrative number with real-environment evidence before treating it as a production commitment.
