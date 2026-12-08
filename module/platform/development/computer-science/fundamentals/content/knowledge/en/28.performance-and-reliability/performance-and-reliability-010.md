# Observability with Logs, Metrics, Traces, and Choosing the Right Evidence

When an application slows down, returns errors, or behaves erratically, the key question is not merely **“is something wrong?”** but **“what evidence pinpoints where, when, for whom, and why it is happening?”**.

Suppose users report that checkout occasionally takes over two seconds. Servers are up, average CPU is only 25%, and unit tests pass. Perhaps the program is waiting for database connections, hitting network congestion, contending on locks, waiting on slow external services, or hitting an unusual code path for specific requests. A single CPU percentage cannot answer that.

Three common observability signals help assemble the picture:

- **Logs:** record what happened at a point in time, along with context.
- **Metrics:** represent numeric quantities aggregated and tracked over time, such as error rate, latency, and resource utilization.
- **Traces (distributed execution traces):** link causally related processing steps of a request or workflow to reveal its path and time spent at each stage.

Each evidence type has strengths and limits. The core skill is **starting from the symptom to explain**, selecting signals capable of testing a hypothesis, and cross-checking evidence to move from observation to verifiable root cause.

This lesson belongs to computer science fundamentals because it connects program execution with **clocks and time**, **OS scheduling**, **networking**, **databases**, **data structures**, **statistical aggregation algorithms**, and **service reliability**.

## 1. What is system observability?

In a small program, a developer can set breakpoints, inspect variables, and read outputs. In a system serving many users, challenges multiply:

- Requests traverse multiple threads, processes, or hosts.
- Bugs occur intermittently and are hard to reproduce on a dev laptop.
- Systems include queues, caches, databases, and external services.
- Attaching debuggers or enabling verbose logging can alter performance.
- Symptoms often appear before we even know which questions to investigate.

**Observability** is the ability to infer internal system state and behavior from externally collected signals. Logs, metrics, and traces are primary data sources, yet observability also depends on defining what to measure, preserving context, organizing data, querying, and asking the right questions.

**Monitoring** is tracking selected signals, detecting abnormal conditions, and alerting when intervention is needed. Observability enables investigating unforeseen questions; monitoring typically focuses on predefined conditions and targets.

They complement each other: monitoring detects degradation; observability data explains degradation and validates fixes.

### 1.1. Questions first, tools second

| Investigation question | Typically useful evidence |
| --- | --- |
| Is the error rate rising? | Request and error count metrics |
| What failed on one specific request? | Logs with correlation IDs, traces |
| Which step slowed a request down? | Traces and span durations |
| How many DB connections are active? | Pool gauges and metrics |
| Which release introduced errors? | Version-tagged metrics, deployment logs |
| Why was a transaction rejected? | Contractual business-event logs |
| Which function burns CPU? | CPU profiler combined with metrics and traces |
| Are users meeting latency targets? | Latency metrics and SLI/SLO definitions |

Never expect a single telemetry type to answer every question.

## 2. Logs: evidence of discrete events

A **log** is a record of an event, typically containing a timestamp, severity level, event name, and contextual attributes.

Example structured log:

```json
{
  "timestamp": "2026-11-29T08:10:15.230Z",
  "level": "ERROR",
  "service": "order-api",
  "environment": "production",
  "event": "db_connection_acquire_failed",
  "trace_id": "c43d92477ac04ec6afaa3a17f46bbfc9",
  "span_id": "c1a13d6bde4982af",
  "route": "/orders",
  "db_pool": "primary",
  "wait_ms": 1000,
  "error_type": "PoolTimeoutError"
}
```

This is **illustrative data**, not a real production record. Its fields answer: what failed, which service, which environment, when, which request it belonged to, and how long it waited.

### 2.1. Plain text logs vs. structured logs

Unstructured log:

```text
Order failed at 08:10, database connection problem
```

Structured logs use stable fields for searching, grouping, and joining:

- `service`, `environment`, `version`: identify component and release.
- `event`: meaningful event name, e.g., `order_created`.
- `trace_id`, `span_id`, or `request_id`: link actions across steps.
- `duration_ms`, `status_code`, `error_type`: diagnostic facts.
- `timestamp`: timestamp with explicit timezone, typically UTC.

Human-readable messages remain helpful, yet structured fields make automated querying far more reliable than parsing free-form prose.

### 2.2. Choosing log levels

| Common level | When to use | Example |
| --- | --- | --- |
| DEBUG | Detailed reasoning needed during investigation | Which algorithmic branch was selected |
| INFO | Normal operational milestones worth recording | Starting or completing a job |
| WARN | Abnormal condition that can still recover | Queue depth crossing warning threshold |
| ERROR | Operation failed or breached contract | DB write failure |
| FATAL/CRITICAL | Process can no longer meet operating conditions | Failed to load mandatory config |

Level names and mappings vary by library. Avoid treating every 4xx response as a severe system error: invalid user input is often expected behavior.

### 2.3. Strengths and limits of logs

**Logs excel at event-level detail** such as exception types, task states, or why a branch rejected input. However:

- Logs exist only if code or infrastructure explicitly emitted them.
- Logs can be dropped if processes crash, write buffers overflow, or ingestion throttles.
- High log volume drives up storage and query costs.
- Clocks across hosts can skew; sorting purely by timestamp does not establish causal order.
- Logs can expose sensitive data if collected carelessly.
- Counting error log lines does not always equal failed requests: one request can emit multiple lines or none.

For reliable error rates, use **per-request metrics** rather than counting log lines.

## 3. Metrics: observing trends and blast radius

A **metric** is a numeric measurement sampled repeatedly, accompanied by timestamps and attributes (labels/dimensions). Metrics answer questions like: is the system slower than usual, how many requests fail, are resources exhausting, and how are trends shifting?

Example:

```text
http_requests_total{service="order-api",route="/orders",status_class="2xx"} 120034
http_requests_total{service="order-api",route="/orders",status_class="5xx"} 324
db_pool_connections_in_use{service="order-api",pool="primary"} 32
worker_queue_depth{service="order-api",queue="orders"} 117
```

Names and values are illustrative. Align naming and label conventions with your actual telemetry stack.

### 3.1. Counters, gauges, and histograms

| Type | Meaning | Example | How to read properly |
| --- | --- | --- | --- |
| **Counter** | Cumulative event count, typically monotonic between resets | Total HTTP requests, total errors | Inspect deltas or rate of increase over time |
| **Gauge** | Value that can rise or fall | Active connections, queue depth | Inspect current value and fluctuations |
| **Histogram** | Distribution of observed values | Response times, payload sizes | Inspect buckets, sums, sample counts, estimated percentiles |
| **Summary** | Statistical aggregation, possibly with client-side quantiles | Duration of an operation | Watch scope and cross-instance aggregation limits |

A **counter** resets to 0 on process restarts; never interpret that as real requests disappearing. Query engines calculate rates while handling counter resets per specific rules.

A **gauge** is a snapshot over time; sampling once per minute can completely miss a few-second spike.

A **histogram** groups observations into buckets. In Prometheus classic histograms, `_bucket` series are **cumulative counters** per `le` bound; never sum cumulative buckets directly as if they were disjoint intervals.

### 3.2. Error rate instead of raw error counts

Suppose over 5 minutes:

- Service A processes 10,000 requests with 50 errors.
- Service B processes 100 requests with 20 errors.

Error rates:

\[
\mathrm{ErrorRate}_A = \frac{50}{10\,000}=0.5\%
\]

\[
\mathrm{ErrorRate}_B = \frac{20}{100}=20\%.
\]

Service B has fewer absolute errors yet a **far larger blast radius**. When tracking reliability, contextualize error counts against total requests and request types.

With tiny request counts, percentages swing wildly. Reports should include the **denominator**, observation interval, and distinction between client input errors (e.g., 4xx) and system failures (typically 5xx, timeouts, or wrong business outputs).

### 3.3. Average latency is not enough

Suppose 99 requests take 50 ms and 1 request takes 5,000 ms. Average latency is:

\[
\frac{99\times50+5\,000}{100}=99.5\ \mathrm{ms}.
\]

A ~100 ms mean hides a 5-second request. Track **latency distributions** and suitable percentiles:

- `p50`: roughly half of observations do not exceed this value.
- `p95`: roughly 95% of observations do not exceed this value.
- `p99`: highlights requests in the distribution tail.

Exact percentile values depend on calculation algorithms and interpolation, especially on small samples. Histogram-derived percentiles are **approximations** influenced by bucket boundaries. Never average per-host `p95` values to estimate system-wide `p95`: aggregate distributions or buckets properly first.

### 3.4. Time-series query example

If a system exports a Prometheus classic histogram named `http_request_duration_seconds`, a sample query for p95 across all instances of a service is:

```promql
histogram_quantile(
  0.95,
  sum by (le) (
    rate(http_request_duration_seconds_bucket{
      service="order-api"
    }[5m])
  )
)
```

This query **only works properly** when the metric is a classic histogram with well-chosen buckets and compatible bucket layouts across instances. Native histograms or other tools use different syntax and aggregation rules. Moreover, a service-wide p95 does not show which specific request slowed down; pair it with traces or correlated logs.

## 4. Traces: following a request's journey

In multi-component systems, one request may pass through:

```mermaid
flowchart LR
    C["Client app"] --> G["Gateway"]
    G --> O["Order API"]
    O --> P["Pricing service"]
    O --> D[("Database")]
    O --> M["Message broker"]
    M --> W["Notification worker"]
```

When a user hits an error, knowing “Order API failed” is often too vague. You need to see whether it occurred while calculating prices, waiting on the DB, publishing a message, or elsewhere.

A **distributed trace** represents the execution of one workflow across participating components. Traces consist of **spans**, each describing an operation unit and its timing.

A span typically holds:

- Operation name, e.g., `HTTP POST /orders` or `DB INSERT orders`.
- Start time, end time, or duration.
- Attributes like service name, method, route, DB engine.
- Status and error details if applicable.
- `trace_id` linking all spans in the same trace.
- `span_id` identifying one span; parent/child relationships and sometimes span links express dependencies across steps.

### 4.1. An illustrative trace

```text
Trace: 7f3b... (total server time ~810 ms)

POST /orders                        ├────────────────────────────────────┤ 810 ms
  validate_request                 ├──┤                                    20 ms
  acquire_db_connection               ├──────────────────────────┤         620 ms
  INSERT orders                                                   ├──┤      35 ms
  send_event                                                       ├───┤    60 ms
  serialize_response                                                   ├─┤  15 ms
  overhead / uninstrumented gaps                                ...         60 ms
```

Measurements and positions in the diagram are **hypothetical** and simplified for illustration. The key takeaway: most observed latency lies in **waiting for a DB connection**, not executing the SQL statement.

Never assume all spans simply add up to total elapsed time: spans can be **nested** or **parallel**. Inspecting a trace reveals the **critical path**, the chain of activities governing completion time.

### 4.2. How traces differ from logs

- **Logs** record discrete events: “failed to acquire DB connection within timeout.”
- **Traces** show where connection acquisition sits inside the whole request and how much time it took.
- **Metrics** reveal whether that symptom repeats across thousands of requests or affects a tiny slice.

Traces give context for one execution path; metrics excel at trends and system-wide impact; logs supply exception details or business decisions.

### 4.3. Propagation: keeping shared context across services

When Order API calls Pricing Service without passing context, the two services generate disconnected traces. A common standard passes trace context via headers like `traceparent` per W3C Trace Context.

Distinguish:

- **Trace ID:** identifies the trace for a related workflow.
- **Span ID:** identifies a single operation inside that trace.
- **Request ID / correlation ID:** an application ID linking logs or business actions; helpful, yet **does not by itself construct a distributed trace hierarchy**.

Receiving services continue or link spans appropriately. Async tasks over queues can use span links when strict parent-child hierarchy does not fit.

### 4.4. Limitations of traces

- Uninstrumented steps leave “blind gaps” in traces.
- Missing context propagation fractures spans into separate traces.
- Sampling means not every request has a stored trace.
- Clock skew across machines makes ordering solely by absolute timestamps unreliable.
- One slow trace does not prove **all** requests are slow.
- Span duration is wall-clock elapsed time, **not CPU time**.
- Arbitrary attributes can accidentally leak sensitive metadata.

To establish a systemic cause, confirm repetition and cross-check with metrics, logs, or specialized diagnostics.

## 5. Evidence selection table: what to ask, what to measure

| Symptom or question | Starting signal | Supporting signal | Inference to avoid |
| --- | --- | --- | --- |
| p95 latency rises | Latency metric by route/version | Traces of slow requests | High CPU must be the cause |
| 5xx error rate rises | Request/error counters | Error logs, failed traces | All 4xx responses are system faults |
| Only one user hits an error | Logs by correlation ID | Trace and related state | One case reflects everyone |
| Service CPU climbs | CPU/quota metrics | CPU profiler, flame graph | Long trace span equals long CPU execution |
| DB slows down | Query, pool, connection metrics | DB trace spans, slow query log, query plan | All slowness lies inside SQL |
| Memory grows steadily | RSS, heap, GC metrics | Heap profile, GC logs | Request logs alone will find leaks |
| Queues back up | Queue depth, lag, throughput gauges | Enqueue/dequeue traces, worker error logs | Long queues always mean too few workers |
| Errors post-deployment | Version-grouped metrics | Deployment logs, traces, change history | The deployment is definitely the cause |
| Wrong transaction amounts | Controlled business logs/records | State tracing, reconciliation tests | Green dashboards prove data accuracy |
| Abnormal timeouts | Timeout counters, latency distribution | Critical-path traces, timeout logs | Adding retries will fix it |

**Principle:** metrics scope impact globally; traces locate slow stages along a path; logs explain discrete events and errors. For function-level CPU questions, a **profiler** provides more direct evidence than all three.

## 6. Case study: diagnosing a slow checkout API

Suppose `order-api` serves 100 requests/second. After a traffic spike, operators receive reports of slow order creation. All numbers below are **hypothetical examples**.

### Step 1 — Confirm symptoms via metrics

Before the traffic spike:

- p95 latency of `POST /orders`: ~180 ms.
- Timeout rate: 0.1%.
- Active DB pool connections: 10/32.
- Connection wait queue depth: near 0.

After the traffic spike:

- p95 latency: ~950 ms.
- Timeout rate: 3.5%.
- Active connections: 32/32.
- Requests waiting for connections: high.

**Supported conclusion:** latency and timeouts degraded alongside DB pool saturation. This is a **correlation worth investigating**, not yet definitive proof of root cause.

### Step 2 — Inspect a slow trace

One trace shows ~900 ms total elapsed time, broken down as:

| Stage | Observed elapsed |
| --- | ---: |
| Input validation | 15 ms |
| Waiting for DB pool connection | 680 ms |
| Executing DB query | 45 ms |
| Publishing event | 70 ms |
| Other stages / overhead | 90 ms |
| **Illustrative sequential total** | **900 ms** |

**Stronger hypothesis:** requests stall primarily **waiting for a DB connection**, not inside SQL execution. Optimizing a 5 ms CPU helper would barely help.

### Step 3 — Read logs matching the trace

```json
{
  "level": "WARN",
  "event": "db_pool_wait_exceeded",
  "service": "order-api",
  "trace_id": "7f3b8a1c4d5e6f7091a2b3c4d5e6f708",
  "pool": "primary",
  "wait_ms": 680,
  "in_use": 32,
  "pool_capacity": 32
}
```

Logs confirm long pool acquisition waits. Next question: **why are connections held so long, or why did concurrency surge?**

### Step 4 — Gather DB-tier evidence

Check:

- Connection hold duration inside the app.
- Long-running transactions, lock waits, and slow queries.
- Any code paths leaking connections without returning them to the pool.
- Concurrent request count and worker limits.
- Recent code or config changes around degradation onset.

Suppose traces and transaction metrics reveal connections are held while calling an external payment API. That pinpoints a resource-lifecycle bug: DB connections stay locked **during unrelated network waits**.

### Step 5 — Remediate and verify

A sound fix shrinks connection hold scope, ending the transaction before calling external services if **business consistency rules allow**. If multi-step atomicity is required, redesign the workflow reliably rather than arbitrarily splitting transactions and ignoring side effects.

Post-fix, verify under equivalent load:

- Did p95 latency drop?
- Did timeouts return to target?
- How did pool wait time and active connection count change?
- Did consistency errors, duplicate orders, or lost transactions appear?

This case illustrates the chain **metrics → traces → logs → specialized evidence → hypothesis test → re-measurement**. Good conclusions invite verification and falsification via data.

## 7. Designing logs useful for investigation

### 7.1. Semantic event logging

Event names should convey meaningful operations, e.g.:

- `order_validation_failed`
- `payment_authorization_timed_out`
- `db_connection_acquire_failed`
- `message_publish_retried`
- `migration_completed`

Avoid emitting thousands of “entered function A” lines without context. Logging at **business boundaries, I/O boundaries, error handlers, and major state transitions** is far more valuable.

### 7.2. Python example: structured logging and elapsed time

```python
import json
import logging
from time import perf_counter

logging.basicConfig(level=logging.INFO, format="%(message)s")
logger = logging.getLogger("order-api")


def find_order(repo, order_id: str, trace_id: str):
    started = perf_counter()

    try:
        order = repo.find_by_id(order_id)
        elapsed_ms = (perf_counter() - started) * 1000

        logger.info(json.dumps({
            "event": "order_lookup_completed",
            "trace_id": trace_id,
            "duration_ms": round(elapsed_ms, 2),
            "found": order is not None,
        }))

        return order
    except Exception as exc:
        elapsed_ms = (perf_counter() - started) * 1000

        logger.exception(json.dumps({
            "event": "order_lookup_failed",
            "trace_id": trace_id,
            "duration_ms": round(elapsed_ms, 2),
            "error_type": type(exc).__name__,
        }))
        raise
```

This assumes `repo.find_by_id` is synchronous. The code times **elapsed duration of the repository call**; do not claim it is CPU time or isolated DB server time. `logger.exception` logs stack traces on failure, so log pipelines must guard against sensitive data inside exception messages and tracebacks.

In production apps, extract `trace_id` from propagated trace context across services rather than inventing a fresh ID inside every function.

### 7.3. Excessive logging harms systems too

High-volume synchronous logging raises latency and I/O overhead. Logs containing request bodies, tokens, passwords, or PII create severe security risks. Standard safeguards:

- Never log passwords, access tokens, secret keys, payment card numbers, or sensitive payloads.
- Log only approved fields; mask or redact data where appropriate.
- Cap event payload sizes and log volume on hot paths.
- Enforce retention, access control, and deletion policies.
- Log errors at appropriate boundaries so the same exception is not logged redundantly at every layer.
- Apply sampling or rate limiting to noisy logs while preserving error signals and blast-radius accuracy.

## 8. Designing metrics: measuring accurately without label explosions

### 8.1. Consistent naming and units

Quantities need unambiguous meaning and consistent units. Examples:

| Metric | Type | Unit | Meaning |
| --- | --- | --- | --- |
| `http_requests_total` | Counter | requests | Requests received/completed per convention |
| `http_request_duration_seconds` | Histogram | seconds | HTTP latency distribution |
| `db_pool_connections_in_use` | Gauge | connections | Connections currently active |
| `queue_messages_pending` | Gauge | messages | Messages awaiting processing |
| `process_cpu_seconds_total` | Counter | CPU seconds | Cumulative process CPU time |
| `job_failures_total` | Counter | errors | Failed jobs per definition |

Document precisely when counts increment: “requests received” and “requests completed” diverge whenever requests are in flight or aborted.

### 8.2. Cardinality: time-series explosion

Every unique combination of label values spawns a distinct time series. Consider a metric with:

- 5 `service` values.
- 20 `route` values.
- 5 `status_class` values.

Max potential series:

\[
5\times20\times5=500\ \text{series}.
\]

Adding a `user_id` label with 100,000 values blows potential combinations up to 50 million. Even if not every tuple materializes, storage and query costs can explode.

**Avoid high-cardinality labels** like `user_id`, `order_id`, `request_id`, `trace_id`, raw URLs with IDs, or arbitrary error strings. Put fine-grained identifiers in logs or traces with proper security and sampling.

For URLs, normalize routes to `/orders/{id}` instead of `/orders/12345`.

### 8.3. Matching intervals and denominators

When comparing error rates, ensure numerator and denominator share the same:

- Time window.
- Environment and instance group.
- Success/failure definition.
- Traffic filtering rules where applicable.

If traffic is zero in a window, `error / total` is undefined (`0` denominator); never automatically treat zero traffic as 0% errors or 100% availability unless metric rules specify it.

### 8.4. Metrics do not carry root causes

Seeing `db_pool_connections_in_use = 32` shows the pool is exhausted at measurement time. It **does not prove** the DB is underpowered. Connections might be held too long, leaked, queried excessively, or hit by abnormal query plans. Gather corroborating evidence before changing configs.

## 9. Instrumenting traces effectively

### 9.1. Place spans at key boundaries

Useful span boundaries include:

- Inbound request handling (HTTP/RPC).
- DB queries and transactions.
- Outbound API or external service calls.
- Message publishing/consumption and background jobs.
- Significant cache operations.
- Complex business stages needing isolated timing.

Do not create spans for every addition or line of code. Excessive spans inflate overhead and clutter traces.

### 9.2. Conceptual example with OpenTelemetry

The snippet illustrates OpenTelemetry's Python-style API; actually exporting traces requires installing the SDK and configuring an exporter.

```python
from opentelemetry import trace

tracer = trace.get_tracer("order-api")


def place_order(order_input, repository):
    with tracer.start_as_current_span("place_order") as span:
        span.set_attribute("app.operation", "place_order")

        order = validate_and_prepare(order_input)

        with tracer.start_as_current_span("orders.save"):
            repository.save(order)

        span.set_attribute("app.result", "accepted")
        return order.id
```

Here, `orders.save` nests inside `place_order`. If the repository uses DB instrumentation, child DB spans nest underneath. Never attach order contents, PII, or tokens to span attributes merely for search convenience.

### 9.3. Do not confuse span duration with CPU time

A 500 ms `orders.save` span could be 490 ms waiting on DB and 10 ms CPU, or vice versa. Traces show **operation elapsed time**; pinpoint CPU vs. wait using child spans, logs, infrastructure metrics, or profilers.

Similarly, an HTTP client span includes network transit and remote server time; never infer remote server CPU usage from it.

### 9.4. Sampling: efficiency and trade-offs

Recording 100% of traces can be prohibitively expensive. Common approaches:

- **Head-based sampling:** decides near request start using fixed ratios or rules.
- **Tail-based sampling:** decides after trace completion, keeping error or slow traces preferentially.
- **Rule-based sampling:** prioritizes critical operations such as payments or rare errors.

A 1% sample means most requests **have no stored trace**. Head sampling can miss rare error traces. Tail sampling requires temporary buffering and raises collector cost. Never use **stored error traces** directly as the numerator for service-wide error rates without accounting for sampling design.

## 10. Connecting logs, metrics, and traces into an evidence chain

To speed up investigations, telemetry signals should share joinable context.

```mermaid
flowchart TD
    A["Metric: p95 latency rises on POST /orders"] --> B["Filter route, version, timestamp"]
    B --> C["Trace: slow request"]
    C --> D["Span: DB connection wait"]
    D --> E["Log with same trace_id: pool timeout / wait"]
    E --> F["DB & pool metrics: long-held transactions"]
    F --> G["Hypothesis and verification via controlled change"]
```

Common correlation fields:

| Field | Role | Where to place |
| --- | --- | --- |
| `service.name` | Identifies service | Metrics, logs, traces |
| `deployment.environment` | Distinguishes environment | Metrics, logs, traces |
| `service.version` | Links to release | Metrics (bounded versions), logs, traces |
| `http.route` | Groups by normalized route | Metrics, traces, logs |
| `trace_id` | Joins logs with traces | Logs and traces; avoid as metric label |
| `span_id` | Joins logs with specific span | Logs and traces |
| `error_type` | Groups error classes | Logs, traces; metrics if cardinality is bounded |
| `request_id` | Supports request lookup | Logs; optionally traces if appropriate |

Field names are illustrative conventions; if adopting a telemetry standard, follow that standard's semantic conventions.

An **exemplar** is a feature in some metrics backends that attaches a sample identifier like a trace ID to a metric point, letting engineers jump straight from a chart spike to a matching trace. Not all backends or pipelines support exemplars; verify setup before relying on them.

## 11. Observing reliability through SLIs, SLOs, and alerting

Collecting mountains of data does not automatically make services reliable. Define **expected quality from the user's viewpoint**.

- **SLI (Service Level Indicator):** quantitative measure of quality, e.g., share of successful or fast-enough requests.
- **SLO (Service Level Objective):** target threshold for an SLI over a time window.
- **SLA (Service Level Agreement):** formal agreement with customers, potentially carrying penalties; distinct from internal engineering targets.

### 11.1. Availability indicator example

Suppose a service defines a request as **good** when it returns a valid result on time; requests in scope are **eligible**.

\[
SLI_{\text{availability}}
=\frac{\text{good requests}}{\text{eligible requests}}.
\]

If a month sees 1,000,000 eligible requests and 999,200 are good:

\[
SLI=\frac{999\,200}{1\,000\,000}=99.92\%.
\]

If the SLO is 99.9% for that window, this example meets target. Classifying timeouts, 4xx errors, synthetic checks, and internal traffic must follow consistent rules; never define availability arbitrarily off a raw `errors_total` counter.

### 11.2. Error budget

With a 99.9% SLO across 1,000,000 eligible requests:

\[
\text{error budget}=1\,000\,000\times(1-0.999)=1\,000\ \text{bad requests}.
\]

If 800 bad requests occur, 200 remain in this request-based model. Error budgets guide risk and release velocity decisions, **not permission to deliberately cause errors** up to the budget.

### 11.3. Impact-based alerting

Alerts are most actionable when tied to user-visible symptoms:

- Rising failure or deadline-miss rates.
- Rapid SLO error-budget burn over a window.
- Degraded core processing capacity.
- Growing queues threatening deadlines.

90% CPU may merit observation without impacting users. Conversely, a saturated DB connection pool can stall requests while CPU looks idle.

A quality alert states clearly: **what is impacted**, **scope**, **duration**, **key evidence**, and links to useful dashboards, traces, or runbooks.

## 12. Strong vs. weak evidence and avoiding premature conclusions

### 12.1. Observation vs. causal hypothesis

Example:

- **Observation:** `POST /orders` p95 jumped from 180 to 950 ms.
- **Observation:** many slow traces show prolonged `db.pool.acquire` spans.
- **Observation:** pool shows 32/32 active connections and rising wait queues.
- **Hypothesis:** DB connections are held too long or pool capacity is insufficient for real load.
- **Verification:** measure hold times, long transactions, acquisition/release rates, and test a controlled fix.

Coincidence between a deployment and an incident **is a clue, not complete causal proof**. Traffic might have spiked simultaneously or a dependency might have degraded.

### 12.2. Evaluating evidence quality

Before trusting any number or trace, ask:

1. **Scope:** which routes, versions, environments, instances, and user cohorts do metrics cover?
2. **Time:** are timestamps, timezones, aggregation windows, and ingestion delays accurate?
3. **Definitions:** does the counter track received requests, completed requests, or retries? Are units ms or seconds?
4. **Sampling:** were traces/logs sampled or dropped? Is the sample representative?
5. **Completeness:** are spans missing due to broken propagation, counter resets, or exporter errors?
6. **Independence:** do independent signals corroborate the finding, or do multiple charts derive from the same flawed source?
7. **Reproducibility:** can the symptom be demonstrated on another request or a controlled run?

### 12.3. Never treat missing data as proof of zero errors

Zero `ERROR` logs does not prove zero failures. Code might not log the path, collectors might be down, or errors might manifest silently as corrupted business state.

Seeing no slow traces does not prove every request is fast: 1% sampling, dropped spans, or uninstrumented code can hide slowness.

An observability stack must monitor **telemetry pipeline health**: dropped records, exporter errors, ingestion lag, query availability, missing spans, and clock drift when critical.

## 13. Cost, security, and performance impact of telemetry

### 13.1. Telemetry is not free

Adding logs, metrics, and traces consumes:

- CPU, RAM, disk, and network bandwidth.
- Collector, storage, indexing, and query costs.
- Engineering effort maintaining configs, labels, and dashboards.
- Hot-path overhead, occasionally skewing the very timings being observed.

Choose **granularity**, **retention**, and **sampling policies** based on investigative value and service goals.

Aggregated metrics suit long-term trend storage. Detailed logs and traces can use shorter retention or selective sampling per compliance and operational needs.

### 13.2. Protecting sensitive data boundaries

Never place the following into logs, trace attributes, or metric labels without sound justification and proper protections:

- Passwords, access tokens, API keys, private keys.
- Payment card numbers, verification codes, sensitive account details.
- Request payloads containing personal data.
- Unnecessary IDs when correlation can happen securely via controlled internal records.

Do not treat traces as safer than logs: traces are also transmitted, stored, indexed, and queried. High-cardinality metric labels can even leak identities via monitoring dashboards.

Apply access controls, retention/deletion policies, data minimization, and redaction at capture time—not solely after export.

### 13.3. Prioritizing by investigative value

Start with a lean, high-signal baseline:

1. Per service: request counts, error counts, and latency distributions by normalized route.
2. Key dependencies: call counts, durations, errors, timeouts, and pool/queue state.
3. Structured error logs linked to request context.
4. Traces spanning primary cross-service paths and critical I/O.
5. Alerts tied to SLIs/SLOs and user impact.

Expand instrumentation where real investigations reveal blind spots.

## 14. Incident investigation workflow using all three signals

```mermaid
flowchart TD
    S["Symptom: user reports slowness/errors"] --> Q["Identify route, timeframe, scope"]
    Q --> M["Metrics: confirm severity and trend"]
    M --> H{"Relevant traces available?"}
    H -->|"Yes"| T["Traces: locate slow/failing stage"]
    H -->|"No"| L["Correlated logs and targeted metrics"]
    T --> L
    L --> V["Verify hypothesis via DB/profiler/queue/config"]
    V --> C{"Evidence strong enough?"}
    C -->|"No"| Q
    C -->|"Yes"| F["Make controlled change"]
    F --> R["Re-measure symptom and side effects"]
```

A practical workflow:

**Step 1 — State symptoms precisely.** “Production `POST /orders` p95 jumped from ~200 ms to 900 ms over 15 minutes” beats “the system is slow.”

**Step 2 — Quantify blast radius.** How many requests/users are impacted, errors vs. slowness, which regions, versions, routes, or times?

**Step 3 — Compare to baseline.** Check prior metrics under matching scope and load; note deployments or unusual events.

**Step 4 — Pick representative examples.** Compare slow traces against normal traces across spans and durations.

**Step 5 — Pull matching logs.** Query by `trace_id`, `request_id`, or controlled business event—never search by full personal payloads.

**Step 6 — Inspect the implicated dependency.** For CPU use a profiler; for DB inspect pools, queries, locks; for network inspect timeouts and downstream health; for queues check lag and throughput.

**Step 7 — Separate facts from hypotheses.** Document observations, hypotheses, verification tests, and evidence limits.

**Step 8 — Verify post-change.** Re-measure latency, errors, resources, business correctness, and system-wide effects rather than stopping once one chart dips.

## 15. Comparison scenarios: same symptom, different evidence

### 15.1. High CPU yet fast requests

Metrics show 85–95% CPU, while p95 latency stays below target and error rates stay flat. The system may simply be utilizing CPU efficiently for expected compute load. Check headroom for traffic growth and safety margins, without prematurely declaring an outage.

To see which functions consume CPU, run a **profiler**. Traces mostly reflect elapsed time and can point to suspect operations, yet cannot replace CPU sampling.

### 15.2. Low CPU yet very slow requests

Metrics show 12% CPU, p95 climbs to multiple seconds; traces show outbound service spans dominating total duration. Logs record timeouts and retries. Investigate **dependency latency, timeouts, backoff, connection limits, and retry policies**.

Optimizing a subtotal algorithm will not help here.

### 15.3. Many error logs yet low error-rate metrics

Perhaps one request logs the same exception across three layers, or a background job retries repeatedly, emitting dozens of log lines without corresponding HTTP errors. Align **counting units** before comparing sources.

### 15.4. P99 rises while p50 stays flat

A steady median indicates most requests remain fast, while a small subset hits lock contention, GC pauses, timeouts, or outlier data shapes. Inspect traces of **tail requests**, segment by route/version, and check background tasks.

### 15.5. Post-deploy errors in one version only

Metrics split by `service.version` show higher errors on the new release. Logs and traces pinpoint offending behavior. Still, verify request types and traffic volumes between versions—especially in canaries—before blaming the release unconditionally.

## 16. Common mistakes

| Mistake | Consequence | Correction |
| --- | --- | --- |
| Logging every line of code | High cost, noisy data | Log meaningful events, control log levels |
| Measuring only CPU and RAM | Blind to DB, network, queues, or locks | Measure latency and critical dependencies |
| Adding `user_id` to every metric | Massive cardinality explosion | Keep labels bounded; put fine IDs in protected logs/traces |
| Summing all spans for total latency | Double-counts nested/parallel spans | Analyze root-span elapsed time and critical path |
| Treating traces as 100% of traffic | Misses unsampled requests | Use metrics for system-wide ratios |
| Computing error rate from log line counts | One request can emit multiple logs | Use per-request counters with clear denominators |
| Averaging per-instance p95 values | Misrepresents aggregate distribution | Merge histograms/buckets properly, then compute quantiles |
| Reading counter metrics as gauges | Misleads across resets or climbs | Query rates over appropriate windows |
| Treating correlation as causation | Risks fixing the wrong thing | Gather corroborating evidence and run controlled tests |
| Monitoring only host uptime | Misses broken business transactions | Add user-journey SLIs |
| Logging raw bodies with sensitive data | Privacy and security breaches | Minimize collected data and enforce telemetry access control |
| Alerting on minor blips | False alarms, alert fatigue | Alert on user impact, grounded thresholds, and duration |
| Concluding “zero errors” from empty logs | Might be dropped or uninstrumented | Monitor telemetry pipelines and cross-check sources |

## 17. Practice exercises

### Exercise 1 — Choosing evidence types

An API's timeout rate climbs from 0.2% to 6% in 10 minutes. Name which evidence to inspect first to confirm blast radius, then how to pinpoint which stage stalled a specific failed request.

*Hint:* Use request/timeout metrics over time by route and version; inspect traces to view the specific path; correlate error logs via trace ID.

### Exercise 2 — Calculating error rates

Over 5 minutes, service X processes 8,000 requests with 80 errors; service Y processes 200 requests with 10 errors. Compute each service's error rate and explain why comparing raw error counts misleads.

*Hint:* X: 1%; Y: 5%.

### Exercise 3 — Cardinality

A metric has labels `route` (10 values), `status_class` (5 values), and `region` (3 values). What is the maximum number of combinations? What happens if `request_id` with 1 million values is added?

*Hint:* 10 × 5 × 3 = 150; adding request ID explodes potential combinations up to 150 million, depending on realized tuples.

### Exercise 4 — Avoiding trace double-counting

A trace has a 600 ms root span; inside it are a 300 ms DB span and a non-overlapping 200 ms HTTP client span. Is total request time = 600 + 300 + 200 = 1,100 ms? If not, how should it be read?

*Hint:* The root span already encloses child spans; total elapsed remains ~600 ms. Account for uninstrumented gaps and overhead.

### Exercise 5 — When to use a profiler

A dashboard shows CPU climbing steadily, with few errors or DB waits. Traces reveal `serialize_report` takes 350 ms. Select the right evidence to find which child function burns CPU.

*Hint:* CPU profiler / flame graph; traces only narrow down the timeframe and suspect operation.

### Exercise 6 — Evaluating a conclusion

Someone claims: “Right after deployment A, p99 rose. Therefore A definitely caused the slowdown.” Write three questions or checks required before accepting that conclusion.

*Hint:* Compare canary vs. baseline under identical load; check dependencies and concurrent events; inspect logs/traces tied to new behavior.

### Exercise 7 — Defining an SLI

An order-creation feature targets “99.9% of valid requests must complete with accurate results within 800 ms, measured over 30 days.” Propose the numerator, denominator, timeout classification, and a metric set to collect.

*Hint:* Numerator is valid requests succeeding accurately under 800 ms; denominator is all valid eligible requests. Specify rules for cancellations, retries, and exclusions upfront.

### Exercise 8 — Designing a minimal signal set

Given a system with an Order API, PostgreSQL, and an email queue, propose:

1. Three core metrics to detect degradation.
2. Three structured log events.
3. Spans needed along the order-creation path.
4. An ID linking logs and traces.
5. Two rules preventing sensitive data leaks.

*Hint:* Metrics for request duration, error rate, and DB pool or queue lag; logs on order-save failure, message-publish error, worker retry; spans HTTP → DB → broker, using span links where async requires; `trace_id`; redact secrets/PII at source and bound labels.

## 18. Self-check questions

1. What are the fundamental differences among logs, metrics, and traces?
2. Why are metrics better than counting log lines for measuring impact rates?
3. Why does a single slow trace not prove all requests are slow?
4. How do root spans and child spans relate in time when overlaps occur?
5. When do you need a CPU profiler rather than just reading trace durations?
6. How do counters differ from gauges and histograms?
7. Why should `user_id` or `trace_id` never be metric labels?
8. What can prevent two identically named metrics from being directly comparable?
9. How do SLIs/SLOs help prioritize investigations and alerts?
10. Which facts verify the hypothesis “the DB pool is the bottleneck”?
11. Why does an absence of error logs not prove a system is error-free?
12. Where must telemetry privacy and cost be controlled?

## 19. Summary

**Logs** capture discrete events and their context. **Metrics** reveal trends, blast radius, and resource utilization over time. **Traces** link operations along a single execution flow to show where time goes or failures arise. When you need to know which function runs on the CPU, **profilers** supply specialized evidence.

Do not start by turning on every log or building massive dashboards. Define the question to answer, choose measurements with matching scopes and units, link signals via controlled context, and clearly separate **observations** from **hypotheses requiring verification**.

Good observability helps engineering teams catch degradation early, diagnose root causes with verifiable evidence, and evaluate how changes affect software performance, correctness, and reliability.
