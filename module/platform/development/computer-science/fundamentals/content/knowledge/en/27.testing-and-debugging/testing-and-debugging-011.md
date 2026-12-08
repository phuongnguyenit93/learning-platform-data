# Purposeful Logging, Root-Cause Hypotheses, and Verifying Fixes

> **Chapter:** Testing and Debugging  
> **Course:** COMPUTER_SCIENCE_FUNDAMENTALS — building computer science foundations through computational thinking, information representation, logic, algorithms, data structures, and complexity; connecting concepts to how programs run across operating systems, networks, databases, and real-world problems.

A software bug rarely explains itself. A user reports "the order was charged twice"; a monitoring screen shows slow requests; logs contain `Payment completed`; one developer suspects the database, another suspects retries, and a third wants to increase the timeout. If the team immediately applies a guessed patch, the program may **temporarily hide the symptom while the underlying bug persists**, or even develop new failures.

The systematic approach treats debugging as an **evidence-based hypothesis-testing process**. First, describe the wrong behavior in a testable way. Next, collect minimal yet relevant data: inputs, state, control paths, timestamps, program decisions, and actual outputs. From that data, form falsifiable hypotheses; design experiments to distinguish them; edit only what causes the flaw; and finally prove the bug is fixed under failure-triggering conditions without **breaking any other valid behaviors**.

~~~mermaid
flowchart TD
    A["Receive bug report"] --> B["Describe expected vs. actual"]
    B --> C["Reproduce or gather evidence"]
    C --> D["Form falsifiable hypotheses"]
    D --> E["Pick a discriminating experiment"]
    E --> F{"Does result support hypothesis?"}
    F -->|"No"| D
    F -->|"Yes, with evidence"| G["Isolate root cause"]
    G --> H["Make small, targeted change"]
    H --> I["Old failure test + regression tests"]
    I --> J{"All criteria met?"}
    J -->|"Not yet"| C
    J -->|"Met"| K["Monitor and close issue with evidence"]
~~~

Important note: arrow `F → G` **does not mean a single passing experiment proves a unique cause**. In empirical science, one observation can fit multiple hypotheses. Design experiments that rule out competing explanations, verify causal mechanisms, and check conditions under which the bug could return.

## 1. Learning objectives and scope

After this lesson, learners will be able to:

1. Distinguish **symptom, observable signal, fault/defect, error state, and observable failure**.
2. Write a **reproducible bug report** with inputs, version, environment, steps, expected/actual outcomes, and impact.
3. Distinguish **purposeful logging** from scattering random `print()` statements; choose appropriate events, fields, levels, and timing.
4. Design **structured logging**, request/correlation IDs, and context propagation to stitch related events without logging sensitive data.
5. Understand **log levels, sampling, cardinality, rotation, retention, and operational cost**, including how logging can alter timing and performance.
6. Combine **logs, metrics, traces, exceptions, and debuggers** based on the question being asked instead of forcing one tool everywhere.
7. Form **falsifiable** root-cause hypotheses with measurable predictions and discriminating experiments.
8. Shrink inputs and build **minimal reproducible examples** without stripping away trigger conditions.
9. Apply **delta debugging, binary search, invariants, assertions, boundary-value analysis, and state-transition reasoning** to isolate bugs.
10. Separate **immediate cause, trigger condition, systemic cause, and contributing factors** without confusing correlation with causation.
11. Write **regression tests** that fail before the fix and pass after; combine unit, integration, property-based, and end-to-end tests appropriately.
12. Distinguish **verifying symptom relief** from **verifying business contracts, correctness, and safety across neighboring variants**.
13. Debug failures driven by **timing, concurrency, caches, networks, databases, and environments** without relying solely on context-free logs.
14. Design **feature flags, canaries, rollbacks, and monitoring** for production fixes with proper approvals and data safeguards.
15. Know when to **halt changes and preserve evidence** during security, data, or production incidents.
16. Apply the **report → evidence → hypothesis → experiment → fix → verify → monitor** cycle end to end.

In this lesson, Python, SQL, JSON configs, and pseudocode serve as illustrations. They are **educational examples**; no commands were executed against learner machines or production systems while authoring this material. When running examples that write files or create records locally, use isolated test environments and synthetic data only. Never collect personal information, secrets, or live request bodies purely for debugging.

## 2. Scientific thinking in debugging: from observation to explanation

### 2.1. One symptom can have many causes

Suppose `GET /orders/42` occasionally returns status `pending` even though the user already received a `completed` notification. Possibilities include:

- **Replica lag:** reads are routed to a replica that has not caught up yet.
- **Stale cache:** the cache still holds a `pending` entry within its TTL.
- **Unprocessed event:** the notification service has not updated the database yet.
- **Race condition:** a `pending` write finished after a `completed` write.
- **Mapping bug:** the database is right, yet the serializer reads an old field.
- **Misunderstood contract:** the `completed` notification actually meant "request accepted."

Seeing a single `pending` response **cannot decide the cause**. A valuable experiment is one that **predicts different outcomes** under competing hypotheses.

### 2.2. Fault, error, and failure

Reliability engineering commonly distinguishes:

| Term | Intuition | Example |
| --- | --- | --- |
| Fault / defect | Flaw in code, data, configuration, or design | Using `<=` instead of `<` in a condition |
| Error state | Internal state deviating from expected right state | Negative index or wrong total already computed |
| Failure | Observable behavior failing to meet specifications | API returns wrong result to caller |
| Symptom | Signal alerting observers to an issue | Exception, warning log, blank screen |
| Trigger | Condition driving execution onto the faulty path | Empty input, DST transition day, concurrent load |

A fault can **lie dormant without causing a failure** until triggered. A failure can result from several chained faults. "An exception occurred" is only a symptom until you know **which exception is the root flaw** and which are downstream effects.

### 2.3. Expected behavior requires an authoritative source

You cannot debug accurately without knowing **what counts as right**. Expectation sources include:

- Business specifications or API contracts.
- Mathematical invariants, e.g., \(\sum\) quantities cannot be negative.
- A reviewed test.
- Protocol or data-format standards.
- Agreed rules for time, currency, or consistency.

Never treat "the old version used to return this" as absolute truth: the old version may have had a bug, or the contract may have evolved. When expectations are unclear, **clarify the specification first** instead of editing code to match a screenshot.

### 2.4. Example of a strong bug report

~~~text
Issue ID: ORDER-RETRY-001
Environment: staging, build 2026.11.29-r7 (example)
Feature: create order with idempotency key
Input: request_id="REQ-42", product="P-1", quantity=1
Condition: simulate dropped response after database commit
Steps to reproduce:
  1. Send create-order with request_id=REQ-42.
  2. Let server commit, but force client timeout in test harness.
  3. Retry with the same request_id.
Expected: exactly one order; return stored result.
Actual: two orders appear with different IDs.
Lab frequency: 8/8 trials under stated fault injection.
Evidence: trace ID T-01, DB order count before/after.
Impact: can create duplicate orders when clients retry.
~~~

This is a **simulated scenario**, not a real production incident. The fields let others reproduce the bug **without repeatedly asking the reporter for details**. Never paste tokens, customer addresses, or personal request bodies into tickets.

### 2.5. Observations, inferences, and hypotheses are distinct

| Statement | Category | Certainty |
| --- | --- | --- |
| "Request A returned HTTP 500 at 10:03:04" | Observation | Verifiable from response/logs |
| "Database connection pool used 100/100 slots" | Metric observation | Depends on metric accuracy |
| "Connection exhaustion caused Request A to fail" | Causal hypothesis | Needs trace/experiment |
| "Increasing pool size will fix the bug" | Fix prediction | Unverified |
| "After raising pool size, zero errors in 100 runs" | Experimental observation | Does not prove bug never recurs |

A log message like `database is slow` may reflect **the log author's interpretation**, not proof that the database caused the slowdown. Prefer measurable fields like **query duration, queue wait, timeout type, and connection ID** before inferring causation.

### 2.6. Misleading causation example: the last log line

~~~text
10:00:00.000 request started
10:00:00.020 user loaded
10:00:00.025 inventory checked
10:00:00.110 failed to send email
10:00:00.115 request returned 500
~~~

Email might be the cause; or email failure might only have been logged inside an error-handling path triggered by an earlier failure whose exception was swallowed. **The last log line before failure is not automatically the root cause.** Inspect control flow, exception chaining, state, and traces across steps.

### 2.7. Debugging as a bounded learning loop

A productive cycle:

1. **Predict in advance** what will be observed if hypothesis H holds.
2. Pick a change or measurement that **separates H from alternative hypotheses**.
3. Record results, even when they **refute H**.
4. Update the causal model.
5. Edit code only with strong backing; afterward test both the failing case and neighboring variants.

Repeatedly bumping "timeout from 1s to 2s, then 3s" without measuring what timed out is **trial-and-error tweaking**, not controlled root-cause verification.

### 2.8. Unreproducible bugs can still be investigated

Rare production bugs may depend on live traffic, data, concurrency, or infrastructure absent in labs. When immediate reproduction fails:

- Gather **artifact versions, safe config, request/correlation IDs, timestamps, metrics, and stack traces** within policy limits.
- Compare successful vs. failing requests.
- Look for shared attributes: platform, region, endpoint, feature flag, dependency version.
- Add targeted instrumentation with **bounded time and scope**.
- Avoid mutating live production data to "test directly" without safety procedures.

Not reproducing locally **does not mean the user misreported**; equally, it is no excuse to ship an unverified fix to production.

## 3. What is purposeful logging?

### 3.1. Logs must answer a question

A **log** is an event record of program behavior. Purposeful logging is designed to answer one or more concrete questions:

- Which request failed and **at which step**?
- Which **validation checks** did the input pass?
- At a decision point, what were **the control variable values**?
- Which **branch** did the program pick, and based on which version/state?
- What error code did a dependency return, after how long, on which attempt?
- Did the transaction **commit/roll back**, or is the outcome uncertain?
- Are there signs of retries, duplicate messages, or stale caches?

Compare:

~~~text
BAD LOGGING:
print("here")
print("something wrong")

USEFUL LOGGING:
event="order.validate"
request_id="REQ-42"
quantity=0
decision="rejected"
reason="quantity_must_be_positive"
~~~

The second log provides **relevant state and verifiable decisions**. Still avoid exposing sensitive fields and log only necessary data per policy.

### 3.2. How logs differ from debuggers and traces

Debuggers let you pause at breakpoints, inspect stacks/variables, and step line by line in controlled environments. Logs capture **event milestones**, ideal for observing systems you cannot pause freely. Traces link multiple spans into **one request's journey** across services. Metrics summarize trends across vast numbers of requests.

No single tool suffices:

- Logging every variable creates massive data volume.
- Breakpoints alter timing in race conditions.
- Trace sampling may miss rare failing requests.
- Average metrics hide tail latency.

Choose tools based on **the question and observation cost**, not habit.

### 3.3. Events, state, and decisions

In debugging, three log elements carry high diagnostic value:

**Events:** request accepted, retry scheduled, transaction committed, cache invalidated.

**Relevant state:** item count, queue size, version number, attempt count, `elapsed_ms`—values explaining the event, not full object dumps.

**Decisions:** `cache_hit=false`, `policy_result=deny`, `selected_replica=R2`, `reason=deadline_exceeded`.

Do not log every line of code. Log **state-transition milestones and decision boundaries** sufficient to reconstruct the timeline.

### 3.4. Before/after I/O boundaries

A useful pattern:

~~~text
Before DB call: operation="reserve", request_id="R7", expected_version=4
After DB call:  operation="reserve", request_id="R7",
                result="conflict", observed_version=5,
                elapsed_ms=18
~~~

Logging `before` shows where execution hung if it stops; logging `after` captures the outcome. Yet remember:

- If the process dies between the two logs, you cannot conclude the DB **definitely did not commit**.
- With buffered or async logging, output order may diverge slightly from real wall-clock order.
- With multiple workers, `request_id`/`span_id` is essential to pair before and after lines.

### 3.5. Logs should have a clear purpose and lifespan

For temporary debugging instrumentation, document upfront:

~~~text
Question: does cache serve stale data after an update?
Logged fields: cache_key_hash, entry_version, source_version, cache_hit
Scope: 1% of endpoint X requests in staging, zero PII
Duration: only during approved investigation window
Shutoff criteria: hypothesis verified or enough data collected
~~~

Temporary logs should not turn into **permanent noise** because nobody remembered to remove them. Long-lived production logs need schemas, retention policies, access controls, and clear owners.

### 3.6. Never equate "more logs" with "better observability"

A service emitting 50,000 lines/sec without request IDs, event types, or outcomes is harder to debug than one emitting concise structured events. Excessive logging can:

- Spike CPU/I/O and storage bills.
- Bury critical signals in noise.
- Cause backpressure or dropped log events.
- Increase data-exposure risks.
- Shift timing of concurrency bugs.

Guiding rule: optimize **diagnostic signal per log event**, not raw log line count.

### 3.7. Logging must preserve error paths

Bad pattern:

~~~python
try:
    process_payment()
except Exception as exc:
    print("failed:", exc)
    return {"success": True}  # Intentionally illustrating wrong behavior.
~~~

Catching every exception, printing a line, and **lying to the caller that it succeeded** breaks correctness. Logging never fixes bugs. When an exception affects the contract, propagate or translate it accurately, update state appropriately, and prevent duplicate side effects.

### 3.8. Distinguish descriptive logs from proof logs

A line reading `"write succeeded"` might be logged **before the DB actually commits**, or after sending a request without waiting for acknowledgment. When debugging, verify log placement against **actual commit points**. Example:

~~~text
event="payment.request_sent"    does not prove payment processed
event="payment.provider_acked"  requires knowing what provider ACK guarantees
event="payment.local_committed" local DB committed per DB contract
~~~

Event names must reflect **what is actually evidenced**, not wished outcomes.

## 4. Structured logging: events with schemas and context

### 4.1. Why use named fields?

A raw text log:

~~~text
R7 0 18 fail
~~~

leaves ambiguity whether `0` is quantity, return code, or retry count. A structured event:

~~~json
{
  "timestamp": "2026-11-29T10:00:00.123Z",
  "level": "WARNING",
  "event": "order.validation_rejected",
  "service": "order-api",
  "request_id": "req-lab-7",
  "order_type": "standard",
  "quantity": 0,
  "reason_code": "QUANTITY_NOT_POSITIVE",
  "duration_ms": 2
}
~~~

allows filtering by `event`, `reason_code`, `service`, and aggregating `duration_ms` distributions. All IDs and timestamps here are **illustrative synthetic values**, not from a live system.

### 4.2. High-value fields

| Field | Meaning | Note |
| --- | --- | --- |
| `timestamp` | Event time on specified clock | Include timezone/UTC; do not infer causal order from unsynced clocks |
| `severity` or `level` | Attention tier of the event | Consistent policy across the service |
| `event` | Business/technical event type name | Stable, machine-readable |
| `service`, `version` | Component/artifact emitting the log | Compares pre/post-deploy behavior |
| `environment`, `region` | Execution context | Avoid over-exposing secrets or sensitive topology |
| `request_id` | Links steps within one request | Must not be an authentication token |
| `trace_id`, `span_id` | Links spans across services | Propagate properly; avoid collisions within scope |
| `operation` | Action being performed | Never log raw URLs containing PII |
| `outcome` | Success/reject/retry/unknown per contract | Never log success prematurely |
| `reason_code` | Structured reason category | Stable for filtering/aggregation |
| `duration_ms` | Measured elapsed time | Measure with monotonic clock |
| `attempt` | Attempt sequence number | Avoid confusing retries with independent requests |
| `component_version` | Relevant dependency version | Pull from build metadata |
| `error_type` | Error/exception class | Avoid leaking secrets in exception strings |

Not every event needs all fields. Bloated schemas inflate maintenance and cost; capture the **minimum context needed to answer diagnostic questions**.

### 4.3. Event names and reason codes should remain stable

Logging `"db error"`, later `"database broke"`, then `"sql failure"` breaks string-filtering dashboards. Prefer:

~~~text
event="db.query_failed"
reason_code="CONNECTION_TIMEOUT"
dependency="orders-db"
~~~

Human-readable messages can add context, while **machine-readable fields** need naming conventions and versioning. When evolving schemas, check dependent alerts, parsers, and dashboards.

### 4.4. Log levels are operational tools, not taxonomies

| Common level | Meaning in illustrative policy | Example |
| --- | --- | --- |
| DEBUG | Detailed diagnostic trace | Rule branch chosen, cache hit |
| INFO | Significant normal operational milestone | Batch completed, service ready |
| WARNING | Abnormal recoverable condition | Retry on dependency timeout |
| ERROR | Operation failed or missed contract | Request rejected due to server error |
| CRITICAL | Broad outage threatening primary goals | Loss of service availability past threshold |

Frameworks vary in level names and conventions; this table is one **viable convention**, not a universal standard. Invalid client input is often an **expected validation outcome** and rarely warrants `ERROR`, which creates alert noise.

### 4.5. Exceptions need stack traces without dumping secrets

When an unexpected exception occurs, capture **type, location, stack/cause, and minimal context**. Python's `logging.exception` includes tracebacks inside `except` blocks:

~~~python
import logging

logger = logging.getLogger("orders")


def process_order(order):
    try:
        return validate_and_store(order)
    except DatabaseUnavailable:
        logger.exception(
            "order.db_unavailable request_id=%s",
            order.request_id,
        )
        raise
~~~

This snippet assumes `validate_and_store` and `DatabaseUnavailable` exist elsewhere in the app; **it does not run standalone**. Never log full `order` payloads, connection strings, passwords, or tokens. If exceptions may carry sensitive data, **sanitize/redact in the logging layer** and test that redaction.

### 4.6. Do not abuse exceptions for normal business validation

For `quantity > 0`, quantity 0 should receive a normal validation response. Logging full stack traces for every invalid user input:

- Increases noise and log volume costs.
- Obscures genuine unexpected server exceptions.
- Triggers false alarms.
- Risks leaking sensitive input payloads.

Use **structured rejection events or metric counters** for validation failures, saving stack traces for unexpected faults.

### 4.7. Sampling and data cost

Suppose a service handles \(r=2000\) requests/s, emitting 5 events per request averaging 400 bytes/event. Raw volume before compression/indexing:

\[
B=r\times 5\times 400
=4\,000\,000\ \mathrm{bytes/s}.
\]

Over one hour in this model:

\[
B_{\mathrm{hour}}=4\,000\,000\times 3600
=14\,400\,000\,000\ \mathrm{bytes}
=14{,}4\ \mathrm{GB}.
\]

Actual storage/indexing/network costs vary. Uniform 1% sampling cuts volume by 99%, **yet risks dropping rare failing requests**. Use smart strategies: retain error events reliably within quotas, maintain aggregate metrics, and apply controlled trace/log sampling.

### 4.8. Dangerous label cardinality

Unique `request_id` values are invaluable in **logs and traces**, yet must never become **time-series metric labels** like `http_errors{request_id="..."}`, because distinct series grow unboundedly with request count.

Prefer **low-cardinality** metric labels such as `route`, `status_class`, `region`, and `service`; use request IDs for **drilling down into logs/traces**. Label explosions can overload metrics backends.

### 4.9. Logs can be lost or delayed

When a process crashes, unflushed log buffers can vanish. When log shippers saturate, events may be delayed or dropped by policy. Therefore:

- Never treat "missing COMMIT log" as proof **COMMIT never happened**.
- Never treat ordinary logs as the **sole source of truth for financial transactions**.
- Anchor critical correctness on durable business state.
- Monitor **log ingestion lag and drop rates**, not only received log counts.

### 4.10. Rotation and retention

Unbounded logs fill disks. Operational systems need:

- File rotation or external log shipping.
- Retention aligned with debugging needs and policy.
- Role-based access controls.
- Encryption where required.
- Purge rules for sensitive records upon expiration.
- Safeguards so logging never **takes down the primary service**.

### 4.11. Designing events around hypotheses

Hypothesis: **"cache returns stale data because invalidation runs before transaction commit."** Useful logs are not 200 lines of cache internals, but:

~~~text
event=inventory.transaction_started
item_key_hash=K
db_version_before=7

event=inventory.cache_invalidated
item_key_hash=K
cache_version=7

event=inventory.transaction_committed
item_key_hash=K
db_version_after=8
~~~

Logical ordering and version numbers let investigators see exactly when invalidation fired. Still verify **tracing/sequence IDs and commit semantics** before drawing conclusions solely from timestamps.

## 5. Correlation IDs, tracing, and sensitive data

### 5.1. When logs span multiple processes

One request:

~~~mermaid
flowchart LR
    C["Client"] --> G["Gateway"]
    G --> O["Order service"]
    O --> I["Inventory"]
    O --> P["Payment"]
    I --> D["DB"]
    P --> Q["External provider"]
~~~

If Gateway logs `500`, Order logs `retry`, and Payment logs `timeout`, you need to know **which events belong to the same logical request**. Propagating a `request_id` or trace context links the journey without guessing from nearby timestamps.

### 5.2. Request IDs and business IDs are not the same

`request_id` typically identifies a single API call attempt; `order_id`, `payment_id`, or `idempotency_key` identifies an entity or **logical operation spanning multiple attempts**.

~~~text
Logical payment ID: PAY-9
  Attempt 1 request_id=REQ-A → timeout
  Attempt 2 request_id=REQ-B → status fetched successfully
~~~

Using only `request_id` hides the link between retries and the logical payment. Using only business IDs blurs individual attempts and traces. Combine **clearly scoped IDs**, avoiding personal data inside loggable identifiers.

### 5.3. Traces, spans, and parent–child hierarchy

Example timeline:

~~~text
Trace T1
  Span G1 gateway 0–550 ms
    Span O1 order 10–530 ms
      Span I1 inventory 20–50 ms
      Span P1 payment 52–500 ms
        Span Q1 provider 60–480 ms
~~~

Numbers are hypothetical. Structured traces isolate where time was spent, **yet do not automatically prove the dependency is the root cause**: a slow provider might stem from caller retry storms, oversized payloads, pool contention, or network drops.

### 5.4. Context propagation across async tasks

A request can enqueue a background job:

~~~text
HTTP request T1 → enqueue job J-27 → worker processes 10 minutes later.
~~~

The worker may start a **new trace**, yet should preserve `job_id` and a valid correlation link back to the originating request—without copying auth credentials or full HTTP headers into queue messages. Async tasks require explicit **correlation links** rather than assuming shared stacks or connections.

### 5.5. Clock order is not causal order

If two services have skewed clocks:

~~~text
Service A logs 10:00:00.120 "event published"
Service B logs 10:00:00.100 "event consumed"
~~~

Never conclude B consumed the event before A published it from wall-clock timestamps. Message IDs, broker offsets, causal/vector context, or parent-span links provide **logical ordering** per protocol. Use **monotonic clocks** for intra-process durations; never compare raw monotonic values across separate machines without special protocols.

### 5.6. Preventing sensitive data leaks in logs

**Never log raw**:

- Passwords, access/refresh tokens, API keys, cookies, authorization headers.
- Card numbers, security codes, sensitive payment details.
- Unnecessary PII: full emails, phone numbers, addresses, government IDs.
- Request/response bodies holding secrets or customer data.
- DB credentials, private keys, session material.

Instead, log **error codes, event types, lengths, counts, keyed hashes/fingerprints under a threat model**, or authorized synthetic IDs. Plain unsalted hashes of emails or phone numbers remain vulnerable to **dictionary attacks**, so SHA-256 alone does not anonymize PII.

### 5.7. Redaction must be tested

Stating "we won't log tokens" fails if:

- Exception messages include full URLs containing query tokens.
- SDK debug loggers print HTTP headers automatically.
- Error middleware dumps raw requests.
- Stack traces expose sensitive arguments.

Write tests scanning emitted logs for sensitive patterns, and verify sink/retention configs. Redactors can miss unexpected formats; **avoiding collection at the source** is safer than logging everything and hoping filters catch it.

### 5.8. Treat untrusted IDs as untrusted data

Clients can send arbitrary `X-Request-ID` headers. Blindly trusting or concatenating them into plain-text logs enables **log injection/confusion** (e.g., injecting newlines to forge log entries).

Defenses:

- Validate/normalize IDs against strict schemas and length caps.
- Generate internal IDs when untrusted context is missing or invalid.
- Encode JSON/structured fields instead of concatenating raw strings.
- Never treat correlation IDs as **proof of authentication or authorization**.

### 5.9. A trace ID does not prove a transaction committed

Seeing a payment span succeed? Know **at which layer** it succeeded. If the response drops after DB commit, the client trace records a timeout while durable storage holds the commit. Confirm outcomes via **business IDs and authoritative state sources**, not a single log line or span status.

### 5.10. Securing the log pipeline

Logs are operational assets that may carry business identifiers. Enforce:

- Role-based access, audit trails, and encrypted transport/storage.
- Clear retention/deletion policies and collection purposes.
- Minimization of sensitive fields entering logs.
- Isolation between staging and production access.
- Monitoring for exporter failures or dropped log backlogs.

Never ask learners or teammates to paste unredacted production logs into external services just for debugging; use **synthetic samples or sanitized summaries**.

### 5.11. Connecting logs, metrics, and traces

An operational pattern:

~~~text
Metric: P99 latency spikes on /orders.
    ↓
Trace: payment-provider span dominates duration.
    ↓
Log with trace_id: retry_count=4, reason=connection_timeout.
    ↓
Hypothesis: per-attempt timeout + retry budget misconfigured.
    ↓
Experiment: fault injection matching client deadline, compare attempts.
~~~

Metrics **detect scope**, traces **narrow the path**, logs **explain events/decisions**, and tests **discriminate causes**—far more effective than grepping cluster logs at random.

## 6. Python example: turning logs into verification tools

### 6.1. Start with a testable requirement

A store computes total price:

~~~python
def total_price(prices: list[int], discount_percent: int) -> int:
    """Prices measured in integer units; discount_percent from 0 to 100."""
    if not 0 <= discount_percent <= 100:
        raise ValueError("Invalid discount_percent")
    if any(price < 0 for price in prices):
        raise ValueError("Negative price")
    subtotal = sum(prices)
    discount = subtotal * discount_percent // 100
    return subtotal - discount
~~~

This function uses integer division `//`. If the spec demands **different rounding** (e.g., nearest integer under a specific tie-breaker), the formula is wrong even though zero exceptions occur. Lesson: before debugging "wrong money total," verify **currency units, rounding policy, discount order, and negative handling**. Never blame Python floats when the real issue is **unclear specifications**.

### 6.2. A small, observable bug

Suppose a programmer writes:

~~~python
def buggy_total(prices: list[int], discount_percent: int) -> int:
    subtotal = sum(prices)
    # BUG: computes 100 - discount, then subtracts from subtotal.
    discount = subtotal * (100 - discount_percent) // 100
    return subtotal - discount
~~~

For `prices=[100, 200]`, `discount_percent=10`:

- `subtotal=300`.
- Spec-correct discount: `300*10//100=30`.
- Expected total: `270`.
- Bug computes discount `300*90//100=270`.
- Actual total: `30`.

This bug confuses **percent off with percent retained**, not a network, SQL, or runtime anomaly.

### 6.3. Logging decisions purposefully

Using `logging`:

~~~python
import logging

logger = logging.getLogger("price-calculator")


def calculate_with_logs(
    prices: list[int], discount_percent: int, request_id: str
) -> int:
    subtotal = sum(prices)
    discount = subtotal * (100 - discount_percent) // 100  # BUG
    total = subtotal - discount

    logger.debug(
        "event=price.calculated request_id=%s "
        "item_count=%d subtotal=%d discount_percent=%d "
        "discount_amount=%d total=%d",
        request_id,
        len(prices),
        subtotal,
        discount_percent,
        discount,
        total,
    )
    return total
~~~

This log supplies enough fields to ask **which part of the formula broke** without dumping item lists or customer details. Where `prices` constitutes sensitive financial data under policy, **enable only in labs or sampled/aggregated forms** rather than assuming subtotals are harmless.

### 6.4. Logging driven by hypotheses, not guesswork

Hypothesis \(H_1\): subtotal is wrong because an item was dropped.  
Hypothesis \(H_2\): discount used the **retention rate** instead of discount rate.

Test `prices=[100,200]`, `discount_percent=10`:

~~~text
item_count=2
subtotal=300
discount_percent=10
discount_amount=270
total=30
~~~

`item_count=2` and `subtotal=300` match expected inputs, weakening \(H_1\) here. `discount_amount=270` vs. expected `30` supports \(H_2\). To confirm and fix, **inspect the expression, verify the contract, and add tests**.

### 6.5. Minimal fix and regression tests

~~~python
def fixed_total(prices: list[int], discount_percent: int) -> int:
    if not 0 <= discount_percent <= 100:
        raise ValueError("discount_percent must be 0..100")
    if any(price < 0 for price in prices):
        raise ValueError("price must be non-negative")

    subtotal = sum(prices)
    discount_amount = subtotal * discount_percent // 100
    return subtotal - discount_amount


assert fixed_total([100, 200], 10) == 270
assert fixed_total([100, 200], 0) == 300
assert fixed_total([100, 200], 100) == 0
assert fixed_total([], 10) == 0
~~~

These assertions test **the failing case, both 0/100 boundaries, and empty lists**. They do not exhaust the domain, yet verify far more than a log line saying "ran cleanly."

### 6.6. Using Python logging instead of ad-hoc `print`

In a typical Python application:

~~~python
import logging

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)

logger = logging.getLogger(__name__)
logger.info("event=service.started version=%s", "lab-1")
logger.debug("event=internal.state step=%d", 1)
~~~

This outputs **plain-text logs** using placeholder formatting. `DEBUG` is suppressed when root level is `INFO`; that enables tuning verbosity. For production structured JSON logs, configure an appropriate **JSON formatter/library and handlers**; `format=` here does not produce true JSON.

### 6.7. Do not configure the root logger inside libraries

A reusable library should normally do:

~~~python
import logging
logger = logging.getLogger(__name__)


def parse_count(text: str) -> int:
    logger.debug("event=parse.started text_length=%d", len(text))
    return int(text)
~~~

It **must not call `logging.basicConfig()`** at import time; the application entrypoint configures handlers, levels, and sinks so one dependency does not hijack global log formatting.

### 6.8. Do not substitute logging for invariant validation

Wrong:

~~~python
def withdraw(balance: int, amount: int) -> int:
    if amount > balance:
        logger.warning("insufficient balance")
    return balance - amount  # BUG: deducts anyway despite insufficient funds.
~~~

Right per a simple "no negative balance" contract:

~~~python
def withdraw_checked(balance: int, amount: int) -> int:
    if balance < 0 or amount <= 0:
        raise ValueError("Invalid balance or amount")
    if amount > balance:
        raise ValueError("Insufficient balance")
    return balance - amount


assert withdraw_checked(100, 60) == 40
~~~

Logging a warning never makes an invalid state safe; **guards and invariants** enforce correctness. Under concurrent requests, check and update must run inside an appropriate **atomic operation/transaction**: this local function alone does not block two concurrent withdrawals of the same balance.

### 6.9. A minimal structured logger for labs

To illustrate JSON events without external packages:

~~~python
import json
import logging
from datetime import datetime, timezone

logger = logging.getLogger("lab")


def emit_event(event: str, **fields: object) -> None:
    safe_fields = {
        key: value
        for key, value in fields.items()
        if key in {"request_id", "attempt", "result", "duration_ms"}
    }
    record = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "event": event,
        **safe_fields,
    }
    logger.info("%s", json.dumps(record, ensure_ascii=False))


emit_event(
    "calculation.finished",
    request_id="R-LAB-1",
    result="success",
    duration_ms=4,
)
~~~

This is a **static field allowlist example**, not a complete production redactor. `request_id` still requires safe validation/generation; `result` could hold PII if callers pass arbitrary strings, so production needs strict schemas/typing/validation. ISO-8601 timestamps carry timezone info; durations must use a **monotonic clock**, never subtracting two wall-clock timestamps.

### 6.10. Measuring duration with a monotonic clock

~~~python
import time

start = time.perf_counter()
try:
    result = fixed_total([100, 200], 10)
finally:
    elapsed_ms = (time.perf_counter() - start) * 1000
    logger.debug("event=price.duration elapsed_ms=%.3f", elapsed_ms)
~~~

`time.perf_counter` fits monotonic/high-resolution elapsed intervals in Python. Very short timings are noisy due to interpreter, scheduler, and logging overhead; **never judge performance from one sample**. Benchmarking requires warm-ups, repeated runs, distributions, and controlled environments.

### 6.11. Logging inside tight loops distorts timing

Inside a million-iteration loop, logging `logger.info` on **every iteration** can multiply runtime and alter scheduling. A race condition may "vanish" after adding logs because log locks and I/O serialize threads differently.

Prefer **sampled logs, aggregate counters, ring buffers, trace snapshots, or deterministic test harnesses** rather than concluding "adding logs fixed the race."

### 6.12. Guidelines for choosing log detail

Before logging a variable, ask:

1. Does this variable help **discriminate between hypotheses**?
2. Can I log an **aggregate value** instead of a raw object?
3. Should it log **on every call or only on errors/state transitions**?
4. Can events link via request/span IDs?
5. Is there any PII/secret or high-cardinality risk?
6. Could it distort timing or availability?

Purposeful logs have **few fields, clear names, tight scope, and high diagnostic value**.

## 7. Reproducing bugs and shrinking the problem

### 7.1. Why reproduction matters

When a bug happens once, we still do not know:

- Which input was actually required.
- Which version was running.
- Which initial state triggered it.
- Whether randomness, timing, or concurrency played a role.
- Which test will prove the fix works.

**Reproduction** turns a vague description into a **repeatable procedure producing an observable failure**. The more consistently it reproduces, the easier root-cause isolation and verification become.

### 7.2. A minimal reproducible example (MRE)

Suppose a 20,000-line app crashes when given an empty list:

~~~python
def average(values: list[float]) -> float:
    return sum(values) / len(values)


# average([]) -> ZeroDivisionError.
~~~

An MRE needs only `values=[]` and `average`, with no web server, database, or UI. It highlights the **empty-list boundary condition**, prompting us to check whether the specification requires raising `ValueError`, returning `None`, or skipping empty inputs.

### 7.3. Do not over-shrink and lose the cause

If a bug triggers only when two concurrent requests update the same row, a sequential single-call MRE **will not reproduce the race**. A faithful MRE preserves **all necessary trigger conditions**:

- Worker/thread counts.
- Synchronization points.
- Database isolation levels.
- Specific delays or timeouts.
- Cache or network states.

Rule: **strip irrelevant components**, never strip trigger conditions.

### 7.4. Record exact inputs and environment

A reproducible test should pin:

~~~text
Source revision: S
Runtime: Python 3.x matching exact test version
OS/platform: lab machine / container image digest H
Config: feature_x=on, timezone=UTC
Input: exact bytes of test payload
Initial DB state: seed dataset v3
Random seed: 4242 (if randomness used)
Expected/actual: explicit
~~~

Not every bug needs every field. For date/formatting bugs, **timezone and locale** matter more than CPU count. For race bugs, **concurrency and scheduler state** matter more than browser UI.

### 7.5. Delta debugging

**Delta debugging** systematically **shrinks inputs or conditions** while preserving the failure. For a 200-line config file crashing a parser:

1. Split input in half.
2. Test each half or complement subsets systematically.
3. Keep whichever subset still triggers the failure.
4. Repeat until no further reduction preserves the failure under tested edits.

Testing only "left half / right half" is not always enough: a bug might require **interaction between two lines in opposite halves**, so full delta debugging explores smaller subsets and complements.

### 7.6. Example shrinking an invalid payload

Original payload:

~~~json
{
  "user": "lab-user",
  "items": [
    {"sku": "A", "quantity": 1},
    {"sku": "B", "quantity": 0}
  ],
  "coupon": null,
  "notes": "",
  "metadata": {"source": "demo"}
}
~~~

If the failure stems from **quantity=0** causing division by zero, it may shrink to:

~~~json
{"items": [{"sku": "B", "quantity": 0}]}
~~~

Still verify the **shrunk input triggers the exact same failure type, stack, and root cause**, rather than triggering a different error from missing required fields.

### 7.7. Golden inputs and reproduction fixtures

A fixture can store the minimal synthetic input alongside expected output and version. This supports:

- Rerunning immediately after fixing.
- Guarding future releases against regressions.
- Sharing safely with reviewers without exposing production records.

If real user data triggered the bug, **sanitize or synthesize equivalent dummy data** before committing to the repository. Evaluate anonymization carefully; stripping names/emails alone rarely guarantees de-identification.

### 7.8. Flaky reproduction and probability

A race occurring 1 in 20 runs does not mean "unreproducible." Record:

~~~text
Test condition: 8 workers, seeded synthetic input
20 trials: 1 failure
200 trials: 12 failures
After synchronization fix: 0 failures in 2000 trials
~~~

Numbers are illustrative. Under an independent per-trial failure probability \(p\), the probability of **observing zero failures in \(n\) trials** is:

\[
P(\mathrm{zero\ failures})=(1-p)^n.
\]

If \(p=0{,}01\) and \(n=100\), then \((0{,}99)^{100}\approx0{,}366\)—roughly a **36.6%** chance of seeing zero failures despite a 1% defect rate. Hence **100 passing runs do not prove a bug is gone**.

### 7.9. Keep a failing test before applying the fix

Workflow:

~~~text
1. Write test expressing expected behavior.
2. Run against old code → FAIL for the expected reason.
3. Apply minimal fix.
4. Rerun that test → PASS.
5. Run neighboring/full tests → PASS within scope.
6. Verify logs and behavior outside tests if needed.
~~~

If the test **passes even before the fix**, it may miss the bug, assert wrong expectations, or omit real trigger conditions. Never rely on such a test as proof of a fix.

### 7.10. Reproduction is not limited to unit tests

Depending on the bug, reproduction may require:

- **Unit tests:** pure algorithms.
- **Integration tests:** transactions, cache invalidation, parsers/serializers.
- **Contract tests:** client/server compatibility.
- **End-to-end tests:** multi-component user journeys.
- **Fault-injection tests:** timeouts, crashes, duplicate messages.
- **Concurrency tests:** interleavings and atomicity.

Pick the **lowest layer that preserves the failure mechanism** for speed and stability, adding higher-layer tests when cross-component wiring must be verified.

### 7.11. Reproducing from production incidents

With request/trace IDs, artifact versions, and sanitized data, build an equivalent lab scenario. Never:

- Replay raw payment requests against production.
- Copy live customer data into unauthorized test environments.
- Disable security controls "to reproduce faster."
- Try reproducing by mutating production records.

If live production testing is ever unavoidable, require **authorization, tight scope, rollback plans, and live monitoring**; strongly prefer staging/labs with synthetic data.

## 8. Forming falsifiable root-cause hypotheses

### 8.1. "Maybe it's the database" is not a good hypothesis

A hypothesis must be **specific enough to predict data**. Compare:

| Vague guess | Testable hypothesis |
| --- | --- |
| "Database is broken." | "Connection pool exhausts slots above 32 concurrent requests; requests wait past the 500 ms deadline." |
| "Cache is wrong." | "Invalidation fires before commit, causing cache reload from the old row version." |
| "Code has a race." | "Two workers both read counter=5 and write counter=6 due to non-atomic updates." |
| "Timezone bug." | "Date comparison uses local midnight while DB stores UTC, shifting boundary dates." |
| "User typed bad input." | "API accepts quantity=0 even though contract requires quantity >= 1." |

A strong hypothesis states **mechanism, trigger condition, and predicted observations**. It must be **falsifiable** by a meaningful test.

### 8.2. Writing in the H–P–E format

Template:

~~~text
H (hypothesis):
  Requests return stale data because cache holds version 7 after DB commits version 8.

P (prediction):
  For key K after commit, DB version=8, cache entry version=7,
  and response returns version=7.

E (experiment):
  In lab, fix key K, commit version 8,
  read cache/DB versions and repeat request along the same routing path.

Falsifier:
  If cache already holds version=8 before the response yet response stays wrong,
  H does not explain this failure.
~~~

This forces investigators to name **what evidence would change their mind**. Never tweak a variable and call it verification without knowing **what you predicted beforehand**.

### 8.3. A hypothesis can explain symptoms without being the root cause

H: "API is slow because the DB query takes 2 seconds." Traces confirm a 2-second query. That does not prove query execution is the root cause. Possibilities:

- Query waits on locks held by another long transaction.
- N+1 queries saturate the connection pool.
- Retry storms amplify load.
- Packet loss hits the DB network link.
- Disk I/O saturates from a concurrent backup.

Pinpoint the **immediate wait point**, then keep asking what caused it. Stopping at "slow database" risks scaling hardware without solving lock contention.

### 8.4. Categorizing hypotheses

Bugs can live in:

1. **Input/validation:** wrong input assumptions.
2. **Control flow:** wrong conditions, branches, or exception handling.
3. **State transitions:** missing or overwritten updates.
4. **Algorithms:** wrong formulas or violated invariants.
5. **Data representation:** integer/float/encoding/timezone bugs.
6. **Resources:** memory, CPU, disk, pools, or queues.
7. **Concurrency:** races, lost updates, ordering errors.
8. **Environments:** configs, permissions, dependency versions.
9. **Network/distributed behavior:** timeouts, retries, duplicates, stale replicas.
10. **Specification mismatch:** code matches an old rule while the current contract differs.

Categories build a checklist, yet avoid turning it into an endless ritual: prioritize from the closest observed evidence.

### 8.5. Evidence updates: raising or lowering confidence

Suppose two hypotheses:

- \(H_A\): stale cache.
- \(H_B\): serializer reads the wrong field.

Read database and cache directly:

| Observation | Impact on hypotheses |
| --- | --- |
| DB version 8, cache version 7, API returns 7 | Supports \(H_A\), though does not fully rule out serializer flaws |
| DB version 8, cache version 8, API returns 7 | Argues against pure \(H_A\); shifts focus to serializer |
| Bypassing cache still makes API return 7 | Argues against cache being a necessary condition |
| Returning response from new DTO yields 8 | Supports mapping/serializer hypothesis |

No single experiment **must** settle the root cause if hypotheses are not independent. Progress means **narrowing the set of viable explanations**.

### 8.6. Avoiding confirmation bias

**Confirmation bias** makes engineers seek only logs backing their first hunch. Countermeasures:

- List at least **one plausible competing explanation**.
- State explicit **falsification criteria**.
- Actively hunt for negative evidence.
- Invite peer review on bugs affecting critical data.
- Preserve baseline data and observations before trying multiple fixes.

If suspecting the database, verify whether **the error persists with a DB test double** or **which exact query** blocks, rather than grepping only for `ERROR DB`.

### 8.7. Comparing successful and failing cases

A contrastive table helps:

| Attribute | Passing case | Failing case |
| --- | --- | --- |
| App revision | A7 | A7 |
| Region | X | Y |
| Runtime version | 3.x | 3.x |
| Cache TTL | 30 s | 30 s |
| DB replica lag | 0 ms | 1800 ms |
| Request class | Read | Read |

Replica lag is a **promising candidate variable**, though Region Y may also differ in network or config. Compare multiple cases or run controlled experiments to separate factors.

### 8.8. Watch out for contradicting data

If a hypothesis predicts **every failing request had a cache miss**, yet 30% of failures logged `cache_hit=true`, the hypothesis is incomplete or wrong. Two distinct bugs might share one symptom. Never discard 30% of data to force a neat story.

### 8.9. Prioritizing experiments

Good experiments offer:

- **Discriminating power:** outcome A vs. B leads to different fixes.
- **Low risk:** never corrupts production data.
- **Low cost:** easy to build in a lab or test harness.
- **Repeatability:** clear input, seed, and initial state.
- **Observability:** clear measurements and expected vs. actual checks.

Start with **simple, safe, high-elimination checks**: confirm versions/configs, read stack traces, verify contracts, and reproduce boundary inputs.

### 8.10. Limitations of a single negative test

Seeing 100 requests pass after disabling cache does not prove "cache is definitely the root cause" if disabling cache simultaneously:

- Altered timing.
- Changed routing.
- Changed concurrency.
- Bypassed another code path.

Control changed variables or add instrumentation to isolate the **specific caching mechanism**. Any intervention often shifts multiple variables at once, especially in distributed systems.

### 8.11. When is a hypothesis strong enough to fix?

Not every bug needs a mathematical proof, yet you need persuasive grounds:

1. Reproduced failure with concrete conditions and inputs.
2. Identified **exact statement or state transition** violating the contract.
3. Explained how it produces the observed failure.
4. Demonstrated via test/experiment that **altering that faulty mechanism eliminates the failure**.
5. Considered remaining plausible alternative causes.

Aim for **reviewable, falsifiable evidence**, not "I'm pretty sure I found it."

## 9. Discriminating experiments: vary one variable and observe

### 9.1. Designing experiments before editing code

Suppose stale reads occur only through cache, with two hypotheses:

- \(H_1\): entry invalidated too early.
- \(H_2\): serializer drops the `version` field.

An experiment:

~~~text
Hold DB version=8 and request payload fixed.
Case A: response goes through cache.
Case B: response bypasses cache, reading DB directly.

If A=7, B=8 → supports cache-related explanation.
If A=7, B=7 → inspect serializer or shared data source.
~~~

Requirement: Cases A and B must differ only in the cache path within controllable bounds. If bypassing cache also hits a different app version or host, conclusions are confounded.

### 9.2. Control groups and baselines

When measuring post-fix latency, use a baseline:

~~~text
Baseline: build S1, config C, workload W.
Candidate: build S2, config C, workload W.
~~~

If the candidate runs under lighter traffic or warmer DB caches, **lower latency** might not come from the fix. Compare under **equivalent environments, workloads, warm-ups, and configs**, or parallel canaries/controls within statistical bounds.

### 9.3. Changing one variable is not always possible

If a build updates both a DB driver and a runtime version and tests start passing, we cannot tell which upgrade helped. Try to:

- Shrink patches.
- Split upgrades into separate PRs.
- Toggle single-factor feature flags when safe.
- Run a version/config test matrix.

When isolation is impossible, document **all co-varying changes** and temper causal claims accordingly.

### 9.4. Boundary checks

For functions processing `n` items:

~~~text
n = 0
n = 1
n = 2
n = max supported
n = max supported + 1
~~~

These catch **off-by-one errors, division by zero, skipped loops, overflows, and size-validation flaws**. For numeric inputs, add negative values, extremes, `None`/null, and `NaN` if permitted by the domain; never blast production with huge loads unapproved.

### 9.5. Binary search over revision history

If a bug appeared somewhere across 64 consecutive commits, **binary search / bisection** finds the first failing commit provided:

- Each revision builds and runs tests cleanly.
- Tests are reliable.
- Pass-to-fail behavior is roughly monotonic across history.

Halving intervals takes roughly \(\lceil\log_2 64\rceil=6\) steps in the ideal model; real runs face build costs, flaky tests, and non-monotonic fixes/reverts. Bisection isolates the **correlated commit**, after which you must still read the code to explain the cause.

### 9.6. How delta debugging differs from binary search

**Binary search** finds a transition threshold in a monotonic sequence, such as the first regression commit.

**Delta debugging** finds a minimal failing subset of inputs/configs, handling subset interactions via complement testing.

Do not call every "halving a file" true binary search when monotonicity fails or partial files break syntax.

### 9.7. Using assertions at invariants

In a lab:

~~~python
def insert_sorted(values: list[int], item: int) -> list[int]:
    result = values + [item]
    result.sort()
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )
    return result
~~~

Assertions state algorithmic **postconditions** in tests. Remember Python `assert` can be stripped by optimization flags; never replace **runtime validation or security checks** in production with `assert`. Mandatory business invariants must run unskippable enforcement logic.

### 9.8. Designing a test that distinguishes two formulas

Two candidate formulas:

\[
f_1(x)=x(x-1)/2,\qquad
f_2(x)=x(x+1)/2.
\]

If a function must compute \(\sum_{i=0}^{x-1}i\), the right formula is \(f_1\). At \(x=0\), both return 0—**no discriminating power**. At \(x=3\):

\[
f_1(3)=3,\qquad f_2(3)=6.
\]

A single well-chosen input has far higher **discriminating power** than repeated checks at \(x=0\).

### 9.9. Testing time bugs with a fake clock

Code reading `datetime.now()` struggles to reproduce midnight rollover bugs. Design functions to accept **clock/now** via dependency injection:

~~~python
from datetime import datetime, timezone


def is_expired(expires_at: datetime, now: datetime) -> bool:
    if expires_at.tzinfo is None or now.tzinfo is None:
        raise ValueError("Need timezone-aware datetimes")
    return now >= expires_at


deadline = datetime(2026, 12, 1, 0, 0, tzinfo=timezone.utc)
assert not is_expired(
    deadline, datetime(2026, 11, 30, 23, 59, tzinfo=timezone.utc)
)
assert is_expired(deadline, deadline)
~~~

Instead of waiting until midnight or shifting production clocks, test boundaries using **controlled time inputs**.

### 9.10. Testing concurrency with controlled schedules

A lost update:

~~~text
Initial counter = 0
Worker A reads 0
Worker B reads 0
Worker A writes 1
Worker B writes 1
Actual final = 1; expected after two increments = 2
~~~

This is an **illustrative interleaving**, not proof a specific DB always fails. A barrier/scheduler test forces this interleaving to reproduce deterministically. The fix requires **atomic increments, transactions, or proper locks**, never inserting logs between read and write just because slowdowns shift scheduling.

### 9.11. Scoped fault injection

To test retry logic, use a **test double** returning timeout on attempt 1 and success on attempt 2. To test message duplicates, send the same event ID twice in a test harness. To test DB conflicts, use a controlled two-worker interleaving.

Never cause network partitions, drop data, kill services, or throttle production without **approved chaos testing procedures**, scope caps, metrics, and rollbacks.

### 9.12. Recording results in reviewable form

A short experiment record:

~~~text
Hypothesis: retry creates duplicate order because no idempotency key.
Prediction: two deliveries of same logical request create two rows.
Control: one delivery → one row.
Treatment: same delivery repeated → two rows in buggy version.
Fix: unique key + transaction handling; repeated delivery → one row.
Version: source revision and DB schema revision recorded.
Limitations: single DB, no region failover test.
~~~

Only claim what experiments **actually measured**. Without failover tests, never write "exactly-once guaranteed across all distributed failures."

## 10. Isolating root causes: control flow, data flow, and state

### 10.1. Where along the data path can a bug sit?

~~~text
Raw input
   ↓ parse
Validated input
   ↓ normalize
Domain model
   ↓ business rule
State transition
   ↓ persistence
Database record
   ↓ query/cache
Response model
   ↓ serialization
Client output
~~~

When the client sees a wrong price, use **boundary checkpoints** to pinpoint where it first goes wrong:

1. Are raw/validated inputs right?
2. Did the domain model compute right?
3. Did the DB store right?
4. Did cache/query return right?
5. Did serializer/UI format right?

Instead of logging full stacks everywhere, log **minimal values/versions at layer boundaries** sharing one correlation ID.

### 10.2. First bad state

A strong strategy is locating **the earliest moment an invariant breaks**. Example:

~~~text
T0: balance=500
T1: withdrawal request amount=300 accepted
T2: withdrawal request amount=300 accepted
T3: balance=-100  <- failure observed
~~~

The flaw is not necessarily at T3 where negative balance appears. It likely occurred at **the second withdrawal approval** lacking atomicity. Find the earliest transition breaking the invariant.

### 10.3. Control-flow debugging

Consider:

~~~python
def shipping_cost(weight: int, premium: bool) -> int:
    if weight <= 0:
        raise ValueError("Invalid weight")
    if premium:
        return 0
    if weight < 10:
        return 5
    return 10
~~~

If a user reports `weight=10` should cost 5 yet returned 10, check the **boundary specification**. Code uses `weight < 10`; if requirements specify `weight <= 10`, this is an **off-by-one branch boundary bug**. A log `selected_rule="heavy"` confirms which branch ran, yet cannot decide which branch is right without the specification.

### 10.4. Data-flow debugging

A value may transform across multiple stages:

~~~text
input quantity=2
validated quantity=2
normalized quantity=2
mapped order.quantity=0
DB saved quantity=0
~~~

Since corruption appears first at mapping, inspect mappers, DTOs, and default values. Patching the database layer to "turn 0 back into 2" hides an upstream bug and breaks explainability.

### 10.5. Stack traces: reading from throw site and causal chain

Exceptions typically provide:

- Exception type.
- Call stack.
- File and line number.
- Chained cause (`__cause__`) when preserved.

With wrapper exceptions, logging only the outer error hides the original cause. In Python:

~~~python
def parse_quantity(raw: str) -> int:
    try:
        value = int(raw)
    except ValueError as exc:
        raise ValueError("quantity must be an integer") from exc
    if value < 1:
        raise ValueError("quantity must be positive")
    return value
~~~

Chaining preserves technical root details for debugging. Still, never return **full internal stack traces** to end users if they expose internal paths, structures, or sensitive data.

### 10.6. Causation differs from correlation

Errors spike after deploying revision S2. S2 might be at fault, or:

- Traffic surged simultaneously.
- A separate database migration ran.
- A feature flag flipped.
- An external provider suffered an outage.
- Monitoring changed how metrics count.

Inspect **release timelines, diffs, canary/control comparisons, tracebacks, and matched-condition reruns**. "Happened after deploy" is a strong clue, not standalone proof of causation.

### 10.7. Root cause vs. contributing factors

An out-of-memory crash:

~~~text
Immediate trigger: request rate triples.
Mechanism: unbounded queue with slow consumer.
Latent design defect: missing backpressure / admission control.
Contributing factor: no monitoring alert on queue depth.
Observed failure: process OOM / restart.
~~~

Raising RAM limits merely delays crashes while **the queue still grows unboundedly**. Durable remediation fixes the missing control mechanism and early alerting, not just the trigger threshold.

### 10.8. Do not overuse "5 whys"

Asking "why?" repeatedly reveals deeper causes, yet risks single-branch bias. Complex systems usually involve **multiple contributing factors**. Pair timelines, event graphs, change histories, fault trees, and quantitative evidence, avoiding blaming an individual for "carelessness" while ignoring missing systemic safeguards.

### 10.9. Knowing when a fix is only a workaround

Raising a timeout from 1s to 10s lets some requests pass. That might be:

- A **proper fix** if the updated contract allows 10s and real workloads genuinely need it.
- A **workaround** if the true cause is a missing DB index or retry amplification.
- **Harmful** if slow requests now hold connections/threads 10x longer.

Record explicitly whether a change "relieved symptoms" or "fixed the underlying mechanism," along with monitoring plans for remaining risk.

### 10.10. Using invariants to audit causal stories

For double-charging bugs, the invariant is:

\[
\forall r,\ \mathrm{chargeCount}(r)\le1
\]

within one logical request ID. A hypothesis explaining a response timeout without explaining why \(\mathrm{chargeCount}=2\) occurred is **incomplete**. A root-cause story must connect trigger through state transitions to the invariant violation.

## 11. Verifying fixes: regression tests and test oracles

### 11.1. "Works on my machine" is insufficient

An author might test one input, verify no exception fired, and stop—without checking business outputs, boundary inputs, side effects, or whether production actually runs the updated artifact.

A **verified fix** requires evidence that **the broken behavior became right**, without breaking neighboring behaviors within a reasonable test scope.

### 11.2. What is a test oracle?

A **test oracle** is the source deciding right from wrong: expected outputs from specs, simple independent reference implementations, mathematical properties/invariants, API contracts, reviewed golden fixtures, or business state models.

Computing expected results using the **buggy function itself** always passes:

~~~python
actual = buggy_total([100, 200], 10)
expected = buggy_total([100, 200], 10)
assert actual == expected  # Verifies zero correctness.
~~~

Correct check against the 10% discount spec:

~~~python
assert buggy_total([100, 200], 10) == 270
# FAILS: buggy_total returns 30.
~~~

### 11.3. Red → Green → Refactor

A classic loop:

1. **Red:** write a test reproducing the failure; confirm it fails on old code for the right bug.
2. **Green:** apply minimal fix; confirm the test passes.
3. **Refactor:** clean up code if needed while keeping behavior intact; rerun tests.

This is not a rigid mandate for every emergency incident—where containment comes first—but a **powerful verification discipline** preventing recurrence in future edits.

### 11.4. Tests must verify outcomes, not just return codes

For an order-creation API:

~~~text
Request create order with stable idempotency key K.
API returns HTTP 200.
~~~

Asserting only `HTTP 200` does not prove:

- Exactly **one** order committed?
- Zero duplicate payment side effects?
- Retries return the exact same order ID?
- DB and cache states stay consistent per contract?
- Outbox events persisted durably?

Strong regression tests assert **outcomes and invariants**, not merely "no exception thrown."

### 11.5. Test adjacent boundaries

When fixing a bug at `quantity=0`, test more than `quantity=0`:

| Input | Purpose |
| --- | --- |
| `-1` | Below lower bound |
| `0` | Exact condition that failed |
| `1` | Minimum valid value |
| `2` | Typical valid value |
| Max contract value | Overflow/memory/resource limits |
| Non-numeric | Type/schema validation |
| Null / missing | Required-field semantics |

Never send extreme inputs at production for "stress checking" without approval and limits. Keep lab tests bounded to protect resources.

### 11.6. Metamorphic testing when exact answers are hard to compute

Some problems lack easy exact answers yet obey **relations across multiple inputs and outputs**. For sorting:

- Output is non-decreasing.
- Output holds the exact same multiset of items as input.
- Sorting twice leaves output unchanged.

~~~python
from collections import Counter


def check_sort_properties(values: list[int]) -> None:
    result = sorted(values)
    assert all(
        result[i] <= result[i + 1]
        for i in range(len(result) - 1)
    )
    assert Counter(result) == Counter(values)
    assert sorted(result) == result


check_sort_properties([3, 1, 3, -2, 0])
~~~

These properties are valuable yet note: this snippet calls built-in `sorted`, not a custom implementation under test. In real projects, invoke your own implementation and check properties so the oracle never duplicates the tested algorithm.

### 11.7. Property-based testing

Instead of a handful of fixed inputs, property-based testing generates many domain inputs and checks invariants:

\[
\forall x\in D,\quad P(f(x)).
\]

For non-negative prices and 0–100% discount:

\[
0\le\mathrm{fixedTotal}(\mathrm{prices},d)\le\sum\mathrm{prices}.
\]

~~~python
def check_total_properties(
    prices: list[int], discount_percent: int
) -> None:
    assert all(x >= 0 for x in prices)
    assert 0 <= discount_percent <= 100
    value = fixed_total(prices, discount_percent)
    assert 0 <= value <= sum(prices)


check_total_properties([100, 200], 10)
check_total_properties([], 100)
~~~

These are **two illustrative inputs**, not an automated generator. Real PBT tools generate diverse inputs and **shrink** failing cases; ensure generators respect domain preconditions.

### 11.8. Mutation testing

After fixing `<`, mutate it deliberately to `<=`. If all tests still pass, **boundary coverage is missing** where that mutation alters outputs.

Mutation testing measures **fault-detection sensitivity**, though it does not prove all bugs are caught. Semantically equivalent mutants naturally survive even strong test suites.

### 11.9. Never fix tests by weakening or rewriting expectations blindly

~~~text
Bug report: expected 270, actual 30.
Developer edits expected value in test from 270 to 30.
Test flips FAIL → PASS.
~~~

That is not a fix if specs still require 270. Specs can genuinely change, yet require explicit contract review—never edit expected answers merely to turn CI green.

### 11.10. Verify bugs at the right layer

Wrong input parsing belongs in unit tests. Transaction/locking bugs need integration tests on real DBs or high-fidelity test environments. Cross-service serialization needs contract or E2E tests.

Putting too much into E2E creates slow, flaky suites; putting **everything into unit tests** misses config, network, and DB semantics. Choose **the smallest test layer preserving the failure mechanism**.

### 11.11. Avoid "passing because the feature is disabled"

If a bug occurs under `feature_x=true`, yet post-fix tests run with default `feature_x=false`, passing tests prove nothing about the bug. Regression tests must set:

~~~text
feature_x=true
failing input
relevant environment/version
assert expected outcome
~~~

Add a separate `feature_x=false` compatibility test rather than replacing the failing branch's test.

### 11.12. Verify negative paths

For an order API:

- Valid input creates one order.
- Invalid input creates zero orders.
- Retrying with the same ID creates no extra orders.
- Retrying with the same ID but different payload returns conflict.
- DB timeout after commit yields unknown/recoverable status per contract.
- Exhausted quota rejects requests cleanly without leaking resources.

Fixes must check both **what is allowed and what must never happen**.

### 11.13. Before/after comparison

~~~text
Bug: duplicate orders after response timeout.
Before: 10/10 trials create 2 rows with same logical request.
After: 0/1000 trials create duplicates in deterministic lab test.
Invariant: unique(order.request_id) enforced by DB.
Performance: latency P99 measured against baseline under test load.
Limitations: multi-region failover not exercised.
~~~

Numbers are illustrative. The strongest evidence is an **enforced invariant** backed by targeted interleaving tests; pass counts support confidence rather than proving all schedules.

### 11.14. Verify side effects too

Fixing response JSON while still silently sending two emails leaves users broken. Check DB writes, outbox/broker events, idempotent external calls, final states, and metrics. Use **test doubles or sandboxes** instead of real charges or emails.

### 11.15. Coverage does not equal correctness

100% line coverage can still miss boundaries, condition combinations, timeouts/retries, concurrency, malicious inputs, and commit-boundary exceptions.

Coverage shows **which lines ran**, not whether assertions verified contracts or protocols preserved invariants.

## 12. Layered verification and bug closure criteria

### 12.1. Verification ladder

An important fix may climb through:

~~~mermaid
flowchart TD
    A["Unit regression: old bug"] --> B["Boundary / property tests"]
    B --> C["Integration / contract tests"]
    C --> D["CI full suite + static/security checks"]
    D --> E["Staging reproduction + fault cases"]
    E --> F["Canary / feature flag"]
    F --> G["Production SLO & invariant monitoring"]
~~~

Not every typo needs the entire ladder, yet money, data-integrity, and concurrency fixes deserve **evidence proportional to failure impact**.

### 12.2. Each layer answers a different question

| Layer | Question | Example |
| --- | --- | --- |
| Unit | Does the algorithm match selected inputs? | 10% discount on 300 |
| Boundary/property | Do invariants hold across broad domains? | Non-negative, monotonicity |
| Integration | Do components coordinate properly? | Transaction + cache invalidation |
| Contract | Do client/server agree on schemas? | Error codes and field types |
| End-to-end | Does the user journey reach expected outcomes? | Placing an order |
| Fault injection | Do invariants survive timeouts/crashes/duplicates? | No second order created |
| Performance | Does the fix stay within latency/throughput budgets? | P99 under threshold |
| Canary | Any regressions under limited real traffic? | Error rate and invariant alerts |

### 12.3. Checklist before merging

- Clear **bug description**, mechanism, and expected behavior.
- Test reproducing the old failure, or explicit justification if unreproducible.
- Patch **small and reviewable**.
- Boundary cases and side effects checked.
- Can explain "why this fix is right" via **logic, tests, and evidence**.
- No leftover sensitive debug logs or uncontrolled temporary feature flags.
- Rollout and rollback plans ready if production is affected.

### 12.4. Code reviews must check patch scope

Refactoring 15 modules inside a tiny bugfix PR makes it hard to tell which change fixed the bug, whether tests pass from the fix or refactor, and what to roll back if a canary fails.

Prefer **small, focused changes**, leaving large refactors for separate PRs unless essential. Multi-module fixes for distributed invariants are valid, provided **each change's relationship is clearly explained**.

### 12.5. Rollback capability is not proof of safety

If a new fix fails, rollback may be needed. Yet rolling back brings back **the old bug** and may break against newer database schemas. Data mutations or external side effects often cannot be undone merely by swapping binaries.

Plan for binary rollback when data-compatible, conditional feature-flag disablement, roll-forward hotfixes, or state reconciliation. Never promise "rollback is always safe" without testing backward data compatibility.

### 12.6. Production verification after deployment

After deploying a fix, verify:

1. **Exact tested artifact/version** is actually running.
2. Traffic routes to updated instances as planned.
3. Logs/traces on relevant paths show the new behavior.
4. Error metrics and business invariants improve/meet SLOs.
5. No unexpected spikes in P95/P99, CPU, memory, queue depth, or retries.
6. No regressions in adjacent user journeys.
7. An owner monitors across an observation window matching **the old bug's frequency**.

For a bug that previously hit once a month, watching 10 minutes post-deploy cannot declare "never recurs." Pair monitoring with proactive tests and strong invariants.

### 12.7. Statistical bounds for rare bugs

If independent trials each have failure probability \(p\), observing 0 failures in \(n\) trials does not prove \(p=0\). A rough 95%-confidence upper bound under independent Bernoulli trials for large \(n\) is the **rule of three**:

\[
p_{\mathrm{upper}}\approx\frac{3}{n}.
\]

Zero failures in 1000 trials gives an upper bound around **0.3%**, not 0%. This rule assumes independent, identically distributed trials; concurrency tests are often **correlated and unrepresentative of production**, so never cite that number as proof of real-world reliability.

### 12.8. Distinguishing fixed, mitigated, and unresolved

Classify issues accurately:

- **Fixed:** root cause identified and verified against the contract.
- **Mitigated:** symptoms/risk reduced via temporary measures while root cause persists.
- **Cannot reproduce:** not yet reproduced within tested scope, lacking decisive evidence.
- **Monitoring:** candidate fix deployed, awaiting signals on a rare bug.
- **Not a bug / spec change:** behavior matches contract or contract was clarified.

Never close high-risk bugs as `fixed` merely because **error logs stopped appearing**, especially if logging was turned off or sampling changed.

### 12.9. Definition of Done for a bug fix

PR template:

~~~text
Issue: <id>
Expected vs actual: <explicit>
Root cause / evidence: <state transition or code line>
Reproduction: <steps, input, version>
Before-fix test: FAIL (same mechanism)
After-fix test: PASS
Other tests: <scope/results>
Risk/side effects: <assessed>
Observability: <metrics/logs, privacy checked>
Rollout: <environment, canary, owner>
Rollback: <known-good artifact and data-compatibility notes>
Remaining uncertainties: <stated>
~~~

The goal is not bureaucracy for every typo, but **turning "fixed" into a claim others can inspect and verify**.

### 12.10. Locally right yet globally broken

Suppose a function handles timeouts by retrying 10 times, passing unit tests cleanly. At 1,000 production requests/s, 10x retries amplify load **tenfold**, pushing an overloaded dependency into collapse.

Always verify **whole-workflow properties**: deadline budgets, max attempts, idempotency, backpressure, and system load—not just one function's return value.

### 12.11. Regression tests outlive temporary debug logs

Temporary debug logs may need removal for privacy or performance after investigation. By contrast, **reliable regression tests** stay in the codebase permanently. Never keep verbose logs forever out of fear a bug might return; rely on tests, metrics, and purposeful event logs.

### 12.12. Disclosing untested boundaries

~~~text
PASS: 1000 repeated requests, one DB instance, no duplicates.
NOT TESTED: regional failover, duplicate payment provider webhooks.
~~~

That is far **more honest** than "all retry bugs fixed." If untested paths carry high risk, plan follow-up tests or mitigations before broad rollout.

## 13. Debugging concurrency, networks, and distributed systems

### 13.1. Why timestamps alone are insufficient

Threads and services interleave execution. Clocks across processes drift, log buffers flush asynchronously, and adding logs **alters scheduling**. A wall-clock timeline never proves read/write ordering without **versions, lock/transaction IDs, sequence numbers, or causal links**.

### 13.2. Lost updates

Model:

~~~text
Initial DB counter=10.
Worker A SELECT counter → 10.
Worker B SELECT counter → 10.
A UPDATE counter=11.
B UPDATE counter=11.
Expected after 2 increments=12; actual=11.
~~~

Hypothesis: two workers **read–modify–write** without atomicity/serialization. Purposeful logs record **logical operation ID, read version, expected version, commit outcome**. Tests force this interleaving using barriers or competing DB transactions.

One DB fix using atomic updates:

~~~sql
UPDATE counters
SET value = value + 1
WHERE id = :counter_id;
~~~

This replaces separate read–modify–write steps with a DB-managed atomic update under its transaction/isolation contract. Multi-row invariants still need explicit transactions, constraints, or locks; one SQL snippet **does not make multi-key transactions safe**.

### 13.3. Optimistic concurrency control

Prevent stale overwrites with versions:

~~~sql
UPDATE items
SET quantity = :new_quantity,
    version = version + 1
WHERE id = :item_id
  AND version = :expected_version;
~~~

After updating, check **affected row count**. Zero rows means either **missing row or version conflict**—distinguish them per contract so stale updates fail explicitly instead of overwriting silently.

Useful log:

~~~text
event=item.update_conflict
item_key_hash=K
expected_version=7
observed_version=8
request_id=R2
~~~

Never log just `"update failed"`; version numbers directly test stale-write hypotheses. Avoid logging raw keys if sensitive.

### 13.4. Deadlocks differ from slow queries

A deadlock occurs when:

~~~text
Transaction A holds lock on row 1, waits for row 2.
Transaction B holds lock on row 2, waits for row 1.
~~~

The DB detects and aborts one transaction. Never dismiss every transaction timeout as "slow DB." Capture **deadlock error codes, transaction IDs, lock waits, and row-access ordering**. Fixes may standardize **lock acquisition order**, shrink transaction scope, or retry with backoff if permitted.

### 13.5. Heisenbugs caused by logging

A race may strike when two threads increment a shared counter unsafely. Adding `print()` between read and write makes the bug "vanish" due to I/O locks and changed scheduling.

Never conclude "print fixed the race." Instead:

- Inspect shared mutable state.
- Use constrained schedulers/test harnesses to force interleavings.
- Assert invariants like **final count equals valid increment count**.
- Fix with atomicity, locks, or message passing.
- Keep tests capable of exposing races without slow debug logs.

### 13.6. Timeouts do not prove remote operations failed

~~~mermaid
sequenceDiagram
    participant C as Client
    participant S as Server
    participant D as DB
    C->>S: Create order K
    S->>D: COMMIT order K
    D-->>S: Commit success
    Note over S,C: Response lost
    C--xS: Timeout
~~~

The client sees a timeout even though the operation **committed**. Retrying with a new ID risks duplicates. Debugging requires **business request IDs and durable state queries**, not just client `"request failed"` logs.

### 13.7. Hypothesis for duplicate side effects

H: "A logical operation failed to reuse a stable idempotency key on retry."

Prediction:

- Two attempts share business intent yet carry **two distinct IDs**.
- DB/provider records two side effects.
- Using the same stable ID with durable deduplication yields a single side effect per contract.

Experiments must use **mock/sandbox providers or test DBs**, never real charges. Reproduce response-loss-after-commit and test both same-ID and new-ID retries.

### 13.8. Retry storms and cascading failures

When a dependency slows down, clients retry in unison. 3 attempts at Gateway × 3 attempts at Service A produce up to **9 attempts** hitting the downstream dependency under multiplicative retries.

Useful log fields:

~~~text
event=dependency.retry
logical_request_id=K
attempt=3
elapsed_ms=420
deadline_remaining_ms=80
reason=UPSTREAM_TIMEOUT
~~~

Logging each attempt as `ERROR` makes dashboards **count 9 errors for one logical request** while hiding retry amplification. Track separate metrics for **logical failures** and **attempt failures**.

### 13.9. Replication lag and stale reads

In a primary–replica setup:

~~~text
T1: Primary accepts write status=completed at log position 88.
T2: Client reads Replica B still at log position 86.
T3: B returns status=pending.
~~~

If the API promises read-your-writes, this violates the contract. Hypothesis: reads routed to a lagging replica. Verify via **commit position, replica applied position, route, and read tokens** instead of logging `"read stale"`.

Fixes include routing reads to primary or caught-up replicas, waiting within deadlines for catch-up, or adjusting **consistency contracts and UI state** if business allows. Never pick the fastest stale replica when freshness is mandated.

### 13.10. Message duplicates and consumer idempotency

At-least-once brokers redeliver events when ACKs are lost. If a consumer commits to DB then crashes before ACKing, redelivery is **normal protocol behavior**.

Tests should send **the same event ID multiple times**, checking that side effects run once via durable deduplication/transactions. Logs should distinguish:

~~~text
event=consumer.delivery_received event_id=E attempt=2
event=consumer.duplicate_skipped event_id=E
~~~

Never blame the broker for every duplicate; the fault may be a consumer **missing idempotency** under the promised delivery model.

### 13.11. Do not confuse correlation with consistency

A trace ID links client, API, and DB, yet proves neither **linearizable reads, transactional atomicity, nor exactly-once side effects**. Those require dedicated protocols and verification. Logs and traces provide **observable footprints** only within what was instrumented.

### 13.12. Limits of distributed testing

Two containers on one laptop reproduce certain message orderings, yet miss **regional failures, complex partitions, disk/fsync durability, clock drift, and mixed-version rollouts**. Reports must state the tested fault model.

Combine **deterministic simulations, integration tests, model checking where appropriate, and authorized fault injection**. Never treat a single happy-path test as proof of cluster-wide safety.

### 13.13. Resource contention can masquerade as logic bugs

A parser returning wrong outputs under memory pressure may reflect:

- Unhandled allocation failures.
- Shared state corrupted by another worker.
- Timeouts falling back to stale responses.
- Truncated payloads from an upstream proxy.

Measure **memory, GC pauses, network status, payload length/checksums, and exact code paths** to differentiate causes. Adding RAM might shift symptoms without guaranteeing correct outputs.

### 13.14. Concurrency debugging summary

For concurrency bugs, state clearly:

1. Which **shared state** is accessed.
2. Which operations **must be atomic**.
3. Which interleaving breaks the invariant.
4. Which logs, traces, or DB versions reveal that schedule.
5. Which test forces that exact interleaving.
6. How the fix makes the bad interleaving **impossible to break invariants** under stated assumptions.

A race disappearing on one slower run never equals a **safety argument across all schedules**.

## 14. Debugging data, time, environments, and representations

### 14.1. Environment differences

Production-only bugs often trace to:

- Different configs or feature flags.
- Different runtime, OS, or library versions.
- Different locales or timezones.
- Different file permissions or working directories.
- Different data volumes or schema migrations.
- Different traffic patterns, thread counts, or pool sizes.

A controlled **environment diff** often beats sprinkling `print` into every function. Compare **versions and allowlisted non-sensitive configs**, never dumping full `os.environ` which may hold secrets.

### 14.2. Encoding and bytes

Strings that look identical onscreen can contain **different Unicode code-point sequences**, or bytes decoded with the wrong encoding. To debug:

- Confirm encoding at boundaries.
- Inspect byte counts, code-point counts, and normalization where required.
- Test with accented characters, emojis, and multibyte text.
- Avoid logging raw PII user text.

Example:

~~~python
text = "Tiếng Việt"
raw = text.encode("utf-8")
assert raw.decode("utf-8") == text
assert len(raw) >= len(text)
~~~

Never use `len(text)` instead of byte length for network payload limits. Python strings measure code points, whereas UTF-8 byte lengths can be larger.

### 14.3. Floating-point numbers and currency

~~~python
assert 0.1 + 0.2 != 0.3
~~~

Binary floating-point cannot represent all decimal fractions exactly. Comparing money via float `==` or summing millions of entries calls for **`Decimal`/integer minor units and explicit rounding rules** per specification. Never sprinkle arbitrary intermediate rounding if specs forbid it.

### 14.4. Off-by-one errors

Example:

~~~python
def has_at_least_n_items(items: list[object], n: int) -> bool:
    return len(items) > n  # BUG if meaning is "at least n".
~~~

For `n=3`, a 3-item list must return `True`; `> 3` returns `False`. Fixing to `>=` needs tests at `n-1, n, n+1`, plus policies for `n=0` and `n<0`.

### 14.5. Timezones, DST, and clocks

A calendar day in a user's local timezone is not always 24 UTC hours when **Daylight Saving Time** applies:

- Store absolute instants as timezone-aware/UTC timestamps.
- Use `zoneinfo` or standard libraries for **civil time** conversions.
- Distinguish **elapsed durations** from **calendar intervals**.
- Test ambiguous or nonexistent local hours during DST shifts.

Never fix timezone bugs by adding a hardcoded 1-hour offset, as DST rules change across regions and years.

### 14.6. Database NULL differs from empty strings or zero

Query:

~~~sql
SELECT *
FROM orders
WHERE paid_at = NULL;
~~~

In standard SQL three-valued logic, `= NULL` never evaluates to `TRUE`; use `IS NULL` to match missing values:

~~~sql
SELECT *
FROM orders
WHERE paid_at IS NULL;
~~~

When debugging "missing unpaid orders," log **query shapes, redacted parameters, and row counts**, never raw table dumps. Keep tests aligned with real SQL dialect/DB semantics.

### 14.7. Caching and invalidation

When caches serve wrong values, inspect:

- What is the source of truth?
- How is the cache key constructed?
- What are entry version, TTL, and last update time?
- Who invalidates, and when relative to transaction commit?
- Is there a stale-while-revalidate or fallback policy?
- Is the cache shared or per-process?

High cache hit rates do not prove **freshness**. Logging `key_version` and `source_version` within scoped tests separates broken invalidation from uncommitted DB writes.

### 14.8. Inputs mutated between layers

Proxies may compress/decompress, cap body sizes, or rewrite headers; serializers may turn `null` into omitted fields; DB drivers may coerce ints to strings or decimals.

To debug "input changed in transit," check **length, type, schema, and checksums at boundaries** using safe synthetic data rather than dumping raw PII. Locate the **first bad representation**, just like locating the first bad state.

### 14.9. Environment variables can contain secrets

Never log:

~~~text
logger.debug("env=%s", os.environ)
~~~

in production, since `os.environ` often holds API keys, DB passwords, tokens, or private identifiers. Instead:

~~~python
config_summary = {
    "feature_x_enabled": True,
    "worker_count": 8,
    "app_version": "lab-v2",
}
logger.info("config.summary %s", config_summary)
~~~

This allowlists non-sensitive fields; in real systems, evaluate even environment metadata against your threat model.

### 14.10. Dependency updates can cause regressions

When bugs appear after upgrading a package:

1. Confirm **resolved versions** and lockfiles.
2. Read relevant changelogs and breaking changes.
3. Run tests against both versions in a lab.
4. Pinpoint the behavioral diff.
5. Never downgrade past critical security advisories blindly.
6. Apply a compatibility fix or verified package version.

A passing build only proves compilation/tests passed in scope, not compatibility across every runtime path.

### 14.11. Use targeted diffs

When two environments differ in hundreds of variables, never expose secrets in public diffs. Compare **allowlisted config keys, version hashes, feature flags, runtime versions, schema versions**, and safety checks. For secret rotation checks, inspect **secret version/status metadata** in your secret manager rather than secret values.

### 14.12. Representation fixes must preserve data contracts

Switching decoders from Latin-1 to UTF-8 suits modern text, yet corrupts legacy bytes still stored in the old encoding. Plan **data migrations, backward compatibility, and historical fixtures**; never "fix" decoding errors by silently dropping unparseable records.

## 15. Live incident investigation: prioritizing safety and preserving evidence

### 15.1. Not every bug moves at normal sprint speed

A whitespace glitch in UI can wait for a sprint. Data loss, duplicate payments, leaked secrets, or broad outages require **incident response** and immediate containment.

A scoping guide:

| Incident category | First question |
| --- | --- |
| UI cosmetic | Which users are affected, and is there a workaround? |
| Business correctness | Are invariants violated or money miscalculated? |
| Data integrity | Is data being lost/corrupted, and must evidence be preserved? |
| Security/privacy | Are secrets/PII exposed; must access be isolated/revoked? |
| Availability/performance | Are user-facing SLOs actively breached? |

Categories are not rigid severity rules; evaluate **actual blast radius and real risk**.

### 15.2. A controlled production investigation loop

~~~mermaid
flowchart TD
    A["Detect / report"] --> B["Assess severity + blast radius"]
    B --> C["Contain harm when needed"]
    C --> D["Preserve evidence, assign owner"]
    D --> E["Form & test hypotheses safely"]
    E --> F["Fix / mitigate + verify in lab"]
    F --> G["Approved rollout / canary"]
    G --> H["Monitor + reconcile state"]
    H --> I["Post-incident review"]
~~~

"Turn on full logging first" is not right for every incident: if **an active exploit or data leak** is underway, contain damage safely first while preserving forensic evidence reasonably.

### 15.3. Establish ownership and decision paths

Effective incident response assigns:

- **Incident owner:** coordinates priorities and decisions.
- **Investigator:** examines evidence and tests hypotheses.
- **Fix owner:** prepares tested remediations.
- **Communicator:** shares impact and status updates per policy.
- **Reviewer/approver:** gates risky production changes.

In small teams one person may wear multiple hats, yet never let people edit production configs simultaneously **without recording changes**.

### 15.4. Incident timelines separate three types of entries

~~~text
09:00:00  OBSERVED  P99 /orders rises 300ms→1500ms.
09:01:10  OBSERVED  Connection pool wait increases.
09:02:00  CHANGE    Enabled circuit breaker mitigation.
09:02:30  OBSERVED  HTTP 5xx drops, yet payment pending rises.
09:03:00  HYPOTHESIS Retry amplification from Gateway layer.
09:04:00  TEST      Lab fault injection reproduces 9 attempts/call.
09:10:00  CHANGE    Scoped retry owner via reviewed hotfix.
09:13:00  OBSERVED  Attempts/logical request returns to expected threshold.
~~~

This timeline is **illustrative**, not a real incident. Tagging **OBSERVED, CHANGE, HYPOTHESIS, TEST** stops speculation from masquerading as fact.

### 15.5. Investigations must not worsen the outage

Hazards of live production debugging:

- Enabling `DEBUG` logs cluster-wide, saturating I/O.
- Taking memory dumps exposing secrets or PII.
- Running full-table scan queries on an overloaded database.
- Running `SELECT ... FOR UPDATE` "just to peek" and holding locks.
- Restarting consensus nodes simultaneously and breaking quorum.
- Retrying payments with fresh IDs, causing double charges.

Before any impactful action, evaluate **load, authorization, data impact, rollback safety, and low-intrusion evidence collection**.

### 15.6. Canary rollouts with stop conditions

A fix can roll out to 1% of traffic under an approved plan. Define upfront:

- Which metrics, traces, and logs are monitored?
- How are they compared against baseline/control under matched conditions?
- Which error-rate or latency spike triggers an immediate halt?
- Which business invariants **must never break even at tiny volume**?
- Who holds authority to roll back or disable?
- Which artifact is **known-good**, and is it data-compatible?

Never treat 1% traffic as permission **to experiment with financial bugs on live users**. For high-risk fixes, test in sandboxes/staging first with dedicated guardrails.

### 15.7. Monitor the "root mechanism," not only symptoms

If an outage stemmed from a retry storm, post-fix monitoring must watch more than `5xx rate`:

- Attempts per logical request.
- Retry budget exhaustion.
- Dependency queue waits.
- Request timeout rates.
- Circuit-breaker states.
- End-to-end business completion latency.

5xx rates may fall simply because failures turned into `pending` backlogs. A solid fix **eliminates or bounds the amplification mechanism**, not merely one HTTP status code.

### 15.8. Corrupted data requires reconciliation

If duplicate orders or corrupted states already occurred, fixing code **does not repair historical rows**. Steps:

1. Identify the exact affected time window and IDs.
2. Reconcile against authoritative sources of truth.
3. Decide remediation per business rules.
4. Run idempotent migration/reconciliation scripts in a controlled environment.
5. Audit every mutation and verify intact surrounding state.

Never delete apparent duplicates in production using an unreviewed ad-hoc query; two similar-looking orders made seconds apart can be genuine transactions.

### 15.9. Postmortems focus on systems, not blame

A post-incident review should document:

- Customer impact and timeline.
- Technical mechanism / root cause.
- Triggers and contributing factors.
- Detection/recovery duration and blind spots.
- What went well and what went poorly during response.
- Concrete code, test, observability, and architectural action items.
- Owners, due dates, and completion verification criteria.

Focus on **mechanisms and controls** preventing recurrence; blaming a "careless developer" produces zero verifiable safeguards.

### 15.10. Status communication must reflect certainty

Avoid declaring "fully resolved" right after toggling a mitigation. Separate states:

~~~text
Detected: symptom confirmed.
Investigating: hypotheses active, inconclusive.
Mitigated: impact reduced, root cause may persist.
Fix deployed: patch rolled out to defined scope.
Monitoring: watching SLOs/invariants.
Resolved: closure criteria satisfied per process.
~~~

Organizations use varying labels; the core principle is **tying every status claim to verified evidence and scope**.

### 15.11. Safe log handling in security investigations

When suspecting compromise, never upload evidence logs to unapproved third-party tools. Instead:

- Preserve evidence, metadata, and access logs per security incident procedures.
- Restrict access to logs holding credentials or PII.
- Never run malicious payloads "to see what happens" on production or secret-holding developer machines.
- Use isolated sandboxes or forensic environments when needed.
- Partner with security/forensics specialists when scope exceeds team expertise.

### 15.12. One-time fix cost vs. ongoing maintenance cost

Every fix needs:

- Regression tests protecting behavior.
- Appropriate monitoring for early detection.
- Documentation updates for contracts or threat models where needed.
- Cleanup of temporary debug logs and feature flags.
- Safe deployment and rollback readiness.

If code was patched yet **tests are missing, logs stay noisy, and alerts remain unconfigured**, similar incidents will recur at future releases.

## 16. Complete example: tracking down duplicate orders on retry

### 16.1. Problem and invariant

An API:

~~~text
POST /orders
Input: request_id, product_id, quantity
Output: order_id, processing_status
~~~

Assumed contract:

- `request_id` identifies **one logical operation** within a customer/tenant scope.
- Resending **the same ID + same payload** must not create a second order.
- Resending the same ID with a different payload must return **conflict**, never silently overwriting or creating a new order.
- A request may observe **unknown/pending** on timeout; a lookup API fetches status by ID.

Invariant:

\[
\forall k,\ \mathrm{countCommittedOrders}(k)\le1.
\]

This is a **lab model**, not a promise about any specific live endpoint.

### 16.2. Initial symptom

A customer reports two orders after the app displayed "connection interrupted." Client logs:

~~~text
attempt=1 request_id=REQ-A result=timeout
attempt=2 request_id=REQ-B result=success
~~~

The DB shows two orders with matching product/quantity yet different `request_id`s. It could be **two intentional user clicks**, or a retry failing to preserve a stable ID. Two similar rows alone are not conclusive.

### 16.3. Listing competing hypotheses

- \(H_1\): client retries generate a new request ID per attempt.
- \(H_2\): client preserves IDs, yet the server lacks a uniqueness constraint.
- \(H_3\): broker delivers duplicate events and consumer lacks deduplication.
- \(H_4\): user genuinely submitted two separate logical orders.

**Distinguish** business duplicates from two valid transactions—never delete rows purely for matching products and close timestamps.

### 16.4. Collecting purposeful logs

Proposed events:

~~~text
event=order.request_received
logical_request_id=K
attempt_id=A1
payload_fingerprint=F

event=order.db_commit
logical_request_id=K
order_id=O1
db_transaction_id=TX1

event=order.response_send_attempted
logical_request_id=K
attempt_id=A1
result=connection_closed
~~~

**Payload fingerprint** follows privacy policy; if low-entropy inputs carry PII, unkeyed hashes can be reversed via dictionary lookup. Never log raw customer payloads merely to compare payload equality.

### 16.5. Predictions per hypothesis

| Hypothesis | Predicted evidence |
| --- | --- |
| H1 | Two attempts tied to one UI action carry two distinct logical IDs |
| H2 | Two DB rows share one logical ID, or concurrent insert conflict is mishandled |
| H3 | Same broker event ID appears multiple times and commits side effects repeatedly |
| H4 | Two distinct user actions with valid separate IDs and intents |

If logs show two IDs emitted from **the same UI action ID** and the retry helper calls `new_request_id()`, \(H_1\) gains strong backing. Still, the server needs **idempotency enforcement** against varied clients or network retries.

### 16.6. Test reproducing response loss

A lab harness:

~~~text
1. Seed empty DB.
2. Client sends create-order with logical ID K.
3. Server COMMITs order K successfully.
4. Test harness drops response before client receives it.
5. Client retries the same intended operation K.
6. Query DB by K and verify row count and payload.
~~~

Expected \(\mathrm{countCommittedOrders}(K)=1\). If step 5 generates a new ID, the test exercises **the client identity bug**, not server deduplication for the same key. Maintain **two separate tests** for client ID preservation and server key deduplication.

### 16.7. A buggy sequential model

~~~python
class BuggyOrderStore:
    def __init__(self):
        self.orders = []

    def create(self, request_id: str, product_id: str, quantity: int):
        new_order = {
            "order_id": len(self.orders) + 1,
            "request_id": request_id,
            "product_id": product_id,
            "quantity": quantity,
        }
        self.orders.append(new_order)
        return new_order


store = BuggyOrderStore()
store.create("K", "P", 1)
store.create("K", "P", 1)
assert len(store.orders) == 2  # Violates lab invariant.
~~~

The bug is **skipping logical ID checks before side effects**, independent of networks or DBs; the sequential model exposes the flaw immediately.

### 16.8. Fixing the local model with persisted lookup

~~~python
class ToyIdempotentOrderStore:
    def __init__(self):
        self.orders_by_request = {}

    def create(self, request_id: str, product_id: str, quantity: int):
        if not request_id or not product_id or quantity < 1:
            raise ValueError("Invalid order request")

        payload = (product_id, quantity)
        if request_id in self.orders_by_request:
            previous_payload, old_result = self.orders_by_request[request_id]
            if payload != previous_payload:
                raise ValueError("ID reused with different payload")
            return old_result

        new_order = {
            "order_id": len(self.orders_by_request) + 1,
            "request_id": request_id,
            "product_id": product_id,
            "quantity": quantity,
        }
        self.orders_by_request[request_id] = (payload, new_order)
        return new_order


store = ToyIdempotentOrderStore()
first = store.create("K", "P", 1)
second = store.create("K", "P", 1)
assert first == second
assert len(store.orders_by_request) == 1
~~~

Critical limitation: this runs **in-memory within a single sequential process**. Two processes with separate dicts or process restarts break deduplication; never cite toy code as proof of production exactly-once orders/payments.

### 16.9. A production design direction

In a properly configured transactional DB:

1. Enforce `(tenant_id, request_id)` as a unique key for logical requests.
2. Store **policy-compliant payload identity/hash** alongside durable status/result.
3. Perform **request-ID claim and order creation inside the same transaction** or an invariant-equivalent workflow.
4. Concurrent retries must receive the stored result, pending state, or conflict error per contract.
5. Dispatch external side effects via transactional outbox + idempotent workers, never calling payment providers twice blindly.
6. On client timeout, query status by ID rather than assuming rollback.

**A unique constraint on order ID alone is insufficient** if every retry invents a fresh order ID. Uniqueness must anchor on the **logical operation boundary**.

### 16.10. Layered regression tests

| Test | Setup | Assertion |
| --- | --- | --- |
| Unit toy store | Same ID twice | One record/result |
| Payload conflict | Same ID, different quantity | Reject conflict |
| DB integration | Two concurrent transactions, same ID | One committed order |
| Response loss | Commit then drop response | Retry creates no new row |
| Broker duplicate | Event ID delivered twice | Side effects do not repeat |
| Process restart | Retry after restart | Durable result still recognized |
| Canary monitoring | Real traffic per policy | Duplicate business ID violations = 0 |

Never send live payment requests in tests; use authorized sandboxes and test doubles.

### 16.11. Verify state without over-relying on logs

Even if an `order.db_commit` log disappears, verify **database rows and authoritative state**. When logs are sampled or dropped by shippers, real commits vanish from log views. For critical invariants, rely on transaction constraints and state reconciliation—not log aggregators alone.

### 16.12. Writing scoped conclusions

A strong technical summary:

~~~text
Root mechanism:
  Client retry generated a new logical ID after response timeout.
  Server had no durable idempotency constraint at business operation scope.

Evidence:
  Same UI action produced two request IDs.
  Test harness reproduced response loss after commit.
  Both requests created distinct DB records.

Fix:
  Stable logical ID at client + durable DB uniqueness/result reuse.

Validation:
  Before-fix reproduction failed invariant.
  After-fix unit/integration/response-loss/concurrent tests passed.
  Staging monitored without duplicate results in tested workload.

Limitations:
  Multi-region failover and external provider webhooks require separate tests.
~~~

Never write "all retry bugs fixed" without testing every delivery and commit path. **A trustworthy fix states mechanism, evidence, and tested boundaries.**

## 17. Daily engineering workflow and handing off evidence

### 17.1. A 10-step debugging loop

Teams can follow this framework when triaging bugs:

1. **Define the failure:** expected vs. actual, severity, trigger conditions.
2. **Determine scope:** version, environment, impacted users, business paths.
3. **Gather initial evidence:** error/trace/request IDs, logs, metrics, code paths.
4. **Reproduce:** minimal input/state/harness preserving required conditions.
5. **Form at least two hypotheses when sensible:** mechanism, prediction, falsifier.
6. **Pick experiments:** high discriminating value, low risk; log outcomes.
7. **Locate first bad state/branch:** link input to invariant violation.
8. **Make a small, clear fix:** repair the faulty mechanism instead of masking symptoms.
9. **Verify:** red-before/green-after, boundary/regression, integration/fault paths.
10. **Deploy and monitor:** exact artifact, canary, outcome/SLO checks, cleanup, documentation.

This framework **does not mean every typo needs ten meetings**. It is a reasoning sequence that compresses cleanly for simple bugs while preserving **evidence and verification** for critical ones.

### 17.2. Matching tools to questions

| Question | Helpful tool / method | Pitfall |
| --- | --- | --- |
| Which line threw the exception? | Stack trace, debugger | Exception site may be downstream effect |
| Which input triggers it? | Deterministic fixture, property-based test | Fixture may omit real trigger |
| Where did the variable diverge? | Boundary logs, assertions, watch expressions | Excessive logs shift timing |
| Which service delayed the request? | Distributed tracing, latency metrics | Slow span may not be root cause |
| Why did the workflow retry? | Attempt/logical IDs + retry reason | Counting attempts as logical errors |
| When was state overwritten? | DB versions, transaction/audit logs | Wall-clock order is unreliable |
| Which commit introduced the bug? | Revision bisection / test harness | Flaky or non-monotonic tests |
| Is the bug intermittent? | Repeated trials, deterministic scheduler | One PASS proves nothing |
| Is the fix right? | Regression test + invariant verification | Oracle copied from buggy code |
| Is production running the fix? | Artifact/deployment inventory | Checking merge status alone |

### 17.3. Hypothesis log template

A concise record:

~~~text
Issue: CACHE-008
Observed: response version=7 after successful version=8 write.
Context: staging, build S, one cache and primary DB.

H1: Cache invalidation fires before DB transaction commit.
Prediction: cache reload in interval sees DB version=7.
Experiment: instrument commit position + cache version;
            test controlled ordering in integration lab.
Observed: reload query executes before commit.
Conclusion: H1 supported in reproduced path.

Alternative H2: serializer uses old field.
Falsifier: serialized DTO reflects current cache value;
           bypass cache after commit returns version=8.

Fix: invalidate after commit via appropriate coordination.
Before: test FAIL with stale response.
After: test PASS under the reproduced schedule.
Limitations: message delays and multi-region paths not tested.
~~~

Such records let reviewers verify **which observation supports each conclusion** rather than trusting "looks right to me." If invalidation is asynchronous, also specify **idempotency and delivery semantics**, since post-commit events can be delayed or duplicated; never claim caches are instantaneously consistent.

### 17.4. Investigation notes vs. application logs

**Application logs** are runtime events emitted by the system. **Investigation notes** record:

- Hypotheses tested.
- Experiments and conditions.
- Observed results.
- Why hypotheses were refuted or retained.
- Fix decisions and limits.

Never turn investigation guesses into `logger.error("ROOT CAUSE DATABASE")` in source code. Code emits **measurable events**; reasoning and conclusions belong in reviewed tickets and incident records.

### 17.5. Small fixes still need clear rationale

A commit message or PR description:

~~~text
Fix: avoid duplicate order creation after retry timeout

Symptom: same logical request created two DB rows.
Mechanism: retry generated new key; server lacked durable dedupe.
Change: preserve key across attempts and enforce uniqueness.
Regression: forced response loss after commit + concurrent retry.
Risks: migration of existing duplicate records handled separately.
~~~

No essay is needed—just preserve the **explanatory thread from symptom to fix and tests**.

### 17.6. One bug often has candidate "fixes" at multiple layers

For duplicate messages, choices include:

- Disable retries completely → cuts duplicates yet drops legitimate requests.
- Add delay → shifts timing without removing the duplicate mechanism.
- Add idempotency keys → handles duplicate deliveries purposefully.
- Use transactions/unique constraints → enforces durable uniqueness.
- Add outbox pattern → pairs event publishing with consumer deduplication.

Never apply a choice out of context. Check **which layer enforces the final invariant**; when data integrity matters, never rely solely on clients behaving nicely.

### 17.7. When hypotheses remain indistinguishable

A solid investigation can honestly conclude "insufficient evidence yet." Next steps:

1. Design **one new measurement** separating remaining hypotheses.
2. Bound event scope and sampling safely.
3. Increase test-harness fidelity toward live conditions.
4. Apply mitigations only if necessary, explicitly labeled as mitigations.
5. Assign an owner and schedule to revisit investigation.

Admitting **uncertainty over a guessed root cause** beats pushing a random patch to production when critical data is at stake.

### 17.8. Knowledge worth keeping long-term

After closing an issue, retain:

- Regression tests and sanitized fixtures.
- Clarified contracts and invariants.
- Root-cause explanation clear enough for newcomers.
- Architectural decisions preventing recurrence.
- Links to changes, tests, and rollout evidence per policy.
- Metrics/alerts where residual risk remains.

There is no need to retain raw verbose debug payloads indefinitely; tie retention to **purpose and privacy**.

### 17.9. Knowing when to stop adding instrumentation

Once a hypothesis is confirmed, review:

- Does the new event provide **lasting operational visibility**?
- Does it risk PII/secrets or high cardinality?
- Does it noticeably degrade I/O or performance?
- Can an aggregate metric replace it?
- Should **temporary verbose logging** be cleaned up via a follow-up task?

Helpful diagnostic logging becomes **technical debt and privacy risk** if left unmanaged.

### 17.10. Handoff checklist for teammates

Anyone picking up an ongoing bug should receive:

~~~text
WHAT: wrong behavior, expected behavior, severity.
WHERE: source revision, environment, involved components.
WHEN: timestamps/windows with timezones, without assumed causality.
HOW TO REPRODUCE: exact sanitized input and setup.
EVIDENCE: trace/log IDs, metrics, DB versions, tests.
HYPOTHESES: predictions and tested/falsified alternatives.
CHANGE: patch and why it fixes the mechanism.
VALIDATION: before/after tests and their limitations.
OPERATIONS: rollout status, monitoring, rollback plan.
OWNER: next action and closure criteria.
~~~

Structured handoffs prevent successors from **re-discovering facts already established**.

## 18. Misconceptions and anti-patterns in logging, root-cause analysis, and fixes

### 18.1. Misconceptions table

| Misconception | More accurate understanding |
| --- | --- |
| "More logs make debugging easier." | Logs need context, schemas, privacy controls, and discriminating signal. |
| "The last log line is the root cause." | It may be a downstream symptom; trace the causal chain. |
| "No error log means no bug." | Logs may be sampled, dropped, or buffered; silent wrong logic throws no error. |
| "HTTP 200 proves the workflow succeeded." | Verify persisted data, side effects, and invariants. |
| "Database timeout exception means a DB bug." | Pools, networks, locks, or retries can cause DB timeouts. |
| "Raising timeouts fixes every timeout." | Often masks bottlenecks and worsens resource contention. |
| "Restarting fixed it, so RAM was the root cause." | Restarts reset memory, caches, connections, and leaders simultaneously. |
| "Disabling cache fixed it, so cache code is buggy." | Bypassing cache changes timing and routing; verify the exact mechanism. |
| "A correlation ID proves transaction commit." | IDs link events; they are not durable state. |
| "Multi-machine timestamps prove causal order." | Clock skew and log buffers scramble display order. |
| "Enabling DEBUG cluster-wide is fastest." | Risks I/O overload and leaking sensitive data. |
| "Logging raw request bodies gives best debug info." | Risks exposing PII/secrets; prefer safe minimized fields. |
| "Hashing emails anonymizes them completely." | Unkeyed hashes fall to dictionary attacks and linkage risks. |
| "Catching and logging an exception handles it." | Can swallow failures, return fake success, or strip context. |
| "A flaky test passing once means the bug is gone." | Schedules vary randomly; enforce reproducers and invariants. |
| "Adding sleep fixes race conditions." | Sleeps alter scheduling without adding atomicity. |
| "One passing test proves all cases." | Tests prove only their chosen input/setup and oracle scope. |
| "100% coverage means zero bugs." | Coverage measures execution, not oracle or invariant correctness. |
| "Regression tests require full production setups." | Use the smallest layer preserving the failure mechanism with fixtures/sandboxes. |
| "Bisection found the commit, so root cause is clear." | The commit is a change marker; explain the faulty behavior inside it. |
| "Production-only bugs must be debugged directly on live data." | Prefer lab repros, non-intrusive evidence, and approved change controls. |
| "Rolling back an image undoes corrupted writes." | Data migrations and external side effects may be irreversible. |
| "No more exceptions means the bug is fixed." | Output values or business invariants may still be wrong. |
| "Cannot reproduce means the user lied." | Missing data, timing, scope, or environment differences may block repro. |
| "Alerts stopped after deploy means fixed." | Alerts may be silenced or sampled differently; check business SLOs. |
| "One instance working means the whole system works." | Races, networks, replicas, and coordination behave differently at scale. |
| "The fastest patch is always best." | Quick hacks can raise load, risk, or break contracts. |
| "Every outage has a single root cause." | Incidents often involve multiple faults, triggers, and contributing factors. |
| "A senior colleague's hunch needs no testing." | Hypotheses need evidence and falsifiers regardless of seniority. |

### 18.2. Anti-pattern: logging an error and returning fake success

~~~python
try:
    charge_payment()
except Exception as exc:
    logger.error("Payment failed: %s", type(exc).__name__)
    return {"status": "paid"}  # Wrong: claims paid without evidence.
~~~

Define explicit API contracts for **success/rejected/pending/unknown** and idempotency; logging a failure while returning success is a severe business defect.

### 18.3. Anti-pattern: masking symptoms with infinite retries

~~~text
while not success:
    retry()
~~~

For permission denied or invalid input, infinite retries never help. For overloaded dependencies, retries worsen collapse. Enforce **error classification, max attempts, deadlines, exponential backoff/jitter, rate limits, and stable logical IDs** for side-effecting calls.

### 18.4. Anti-pattern: changing multiple variables at once to "try everything"

Upgrading runtime, DB driver, cache TTL, and timeouts together stops errors—leaving you ignorant of what worked and unable to maintain it if one piece reverts. Test **one factor at a time or a controlled matrix** when feasible, noting any confounders.

### 18.5. Anti-pattern: counting log lines instead of business transactions

One logical request retrying 5 times emits 5 error logs while representing one user failure. When evaluating SLOs, define **exact counting units** (requests, attempts, users, payments)—never alert on "500 errors" without clarifying attempts vs. distinct users.

### 18.6. Anti-pattern: altering expected values to turn tests green

If the spec requires \(f(3)=6\) and code returns 3, changing expected from 6 to 3 without reviewing the contract **buries the bug under the test**. Expected answers require authoritative backing: specifications, invariants, or reviewed product decisions.

### 18.7. Anti-pattern: concluding causation from correlation

"Errors occurred when CPU > 80%, so CPU caused the outage." CPU may have spiked from an infinite retry loop **after** a dependency failed. Inspect timestamps/causal events, per-process CPU scope, traces, and controlled tests to separate **cause from effect**.

### 18.8. Anti-pattern: skipping regression tests after fixing

A bug fixed today without a test returns six months later during refactoring. Temporary logs are long gone, leaving the team with **neither reproducer nor oracle**. Retaining concise, stable regression tests is one of the highest returns of systematic debugging.

### 18.9. Ten tough questions before declaring "fixed"

1. Which test **failed before the fix and passed after**?
2. Does it reproduce the exact failing input, state, and schedule?
3. Are **boundaries and negative paths** tested?
4. Does the fix preserve **data invariants**?
5. Are related race, network, timeout, or duplicate paths covered?
6. Do logs carry enough context without leaking secrets or overloading I/O?
7. Is production running the exact verified artifact/version?
8. Which monitoring alerts will catch a recurrence?
9. Is rollback safe for post-deploy persisted data?
10. What remains **unverified**, and who owns following up?

### 18.10. The goal is not proving your first guess right

Strong debugging means **updating hypotheses from evidence**. An experiment that refutes your initial hypothesis is still valuable because it eliminates a wrong path. Reviewed patches rest on **clear causal reasoning** rather than "I've seen this three times before." That is the heart of computational thinking and the scientific method in software engineering.

## 19. Practice exercises, case scenarios, and solutions

### Exercise 1 — Distinguishing symptoms from causes

**Prompt:** Endpoint `/orders` returns HTTP 500. The final log line reads `payment service unavailable`. A developer concludes "payment service is the root cause." Is there enough evidence?

**Solution:** **Not yet.** HTTP 500 and the log line are observations; payment unavailability might be the immediate failure or a consequence of retry storms, network drops, or connection exhaustion. Inspect traces, timeout types, attempt counts, health metrics, and prior steps; form hypotheses and discriminating tests.

### Exercise 2 — Which log is purposeful?

**Prompt:** Pick the more useful log for order validation rejection.

~~~text
A: "bad order"
B: event=order.validation_rejected request_id=R1
   reason_code=QUANTITY_NOT_POSITIVE quantity=0
~~~

**Answer:** B, because it records **event, ID, condition, and structured reason**. Also confirm `quantity` complies with privacy policies, validate `request_id`, and avoid logging unnecessary customer payloads.

### Exercise 3 — Authentication and logging

**Prompt:** An API developer plans to log the raw `Authorization` header to debug 401 responses. What is wrong?

**Answer:** The header can hold **bearer/access tokens**, letting anyone with log access hijack sessions/permissions. Log **auth failure reason codes, token type, issuer category, or request IDs** per policy—never raw tokens. Verify log formatters and SDKs do not dump headers implicitly.

### Exercise 4 — Is HTTP 200 enough?

**Prompt:** An API returns `200 OK` after creating an order. The test asserts only the status code. The reported bug was duplicate orders. Does this test prove the fix?

**Answer:** Insufficient. Verify **record counts per logical request ID**, payload consistency, and side effects; when retries exist, simulate response loss and concurrent identical-ID requests.

### Exercise 5 — Reading stack traces

**Prompt:** `ValueError("invalid integer")` fires inside `int(raw_quantity)`, yet the logger only writes `"request failed"`. What should be logged?

**Answer:** At an authorized exception boundary, log **sanitized exception type/stack, operation, and sanitized input metadata (type/length), plus request ID**. Never dump raw payloads or secrets; separate client validation errors from unexpected server bugs.

### Exercise 6 — Falsifiable hypotheses

**Prompt:** Turn "Cache is broken" into a hypothesis H, prediction, and falsifier.

**Sample solution:**

~~~text
H: Cache invalidation fires before DB commit, reloading the old version into cache.
Prediction: in the reproduced schedule, cache reload sees DB version=V,
            DB then commits version=V+1, and response returns V.
Falsifier: reload after commit sees V+1 yet response still returns V.
Experiment: controlled integration test instrumenting commit and cache events.
~~~

The falsifier refutes **this specific explanation** of H, without disproving every possible cache bug.

### Exercise 7 — Experiment distinguishing two formulas

**Prompt:** A function must sum \(0+1+\ldots+(n-1)\). Candidate formulas: \(n(n-1)/2\) and \(n(n+1)/2\). Pick `n=0` or `n=3` to distinguish them.

**Solution:** At `n=0`, both equal 0; at `n=3`, they yield **3 and 6**, discriminating them. Choose inputs where **competing hypotheses predict different outputs**, not only trivial happy paths.

### Exercise 8 — Reproducing an empty-list bug

**Prompt:** `sum(xs)/len(xs)` fails on `xs=[]`. Write a testable expected behavior.

**Hint:** Define the contract first—e.g., requiring an explicit **`ValueError`**:

~~~python
def safe_average(xs: list[float]) -> float:
    if not xs:
        raise ValueError("average requires nonempty input")
    return sum(xs) / len(xs)
~~~

Test non-empty, empty, and valid numeric cases. Returning `None` could suit a different contract; never guess expectations without a specification.

### Exercise 9 — Delta debugging

**Prompt:** A 100-field payload crashes a parser. After stripping 99 fields, it still crashes with just `quantity=0`. Can we conclude division by zero is definitely the root cause?

**Answer:** Not yet. The MRE identifies a **minimal failure trigger**; inspect the stack trace and code path to confirm the shrunk failure shares the exact same mechanism as the original bug—rather than crashing from missing required fields.

### Exercise 10 — Red/Green

**Prompt:** A developer fixes a bug, then writes a test; the test passes. Is that sufficient proof the bug is fixed?

**Answer:** Weaker than a test proven to fail beforehand. Verify the test hits the real failure condition, and when feasible run it on the old commit (**Red**) and patched code (**Green**). If impractical, document why and attach reproduction evidence.

### Exercise 11 — Regression test for off-by-one

**Prompt:** A function should return `True` if a list has at least `n` items, yet uses `len(xs)>n`. Choose a minimal suite for `n=3`.

**Solution:** `len=2 → False`, `len=3 → True`, `len=4 → True`. `n=3` at the exact boundary fails before the fix and passes after switching to `>=`.

### Exercise 12 — Implementation-coupled test oracle

**Prompt:** Why is `assert f(x)==f(x)` a poor test?

**Answer:** It tests only **self-consistency**, passing even when `f` is wrong. Expected values need an **independent** source: contracts, properties, or reference implementations—plus side-effect checks for impure functions.

### Exercise 13 — Timestamps across two machines

**Prompt:** Machine A logs `10:00:00.120 publish E`; Machine B logs `10:00:00.100 consumed E`. Does that prove B processed the event before A published it?

**Answer:** No. Wall clocks drift. Use **message/event IDs, broker offsets/causal links**, and protocol semantics to establish send/receive ordering. Never compare raw monotonic clocks across machines.

### Exercise 14 — Concurrency lost updates

**Prompt:** Initial counter is 7. Two threads read 7 and write 8. What is expected for two valid increments, and what is missing?

**Solution:** Expected **9**; actual **8**. Atomicity across read–modify–write is missing. Fix with **atomic increments, DB transactions, or proper locks**; sleeps or logs merely shift timing.

### Exercise 15 — HTTP timeout after commit

**Prompt:** Server committed the order, yet the response was lost. Client concludes "order not created" and retries with a new ID. What is the risk?

**Answer:** **Duplicate side effects.** A timeout means unknown outcome on the client. Use **stable logical IDs**, durable deduplication/status lookups, and loss-after-commit tests—never blindly retry with fresh IDs.

### Exercise 16 — Debugging dependency timeouts

**Prompt:** When service B slows down, Gateway retries 3 times and Service A retries 3 times to B. How many attempts can hit B per logical request under multiplicative retries?

**Solution:**

\[
3\times3=9.
\]

Log **logical request ID, per-attempt ID, retry reason, and deadline remaining**; place retry budgets at a single layer to curb amplification.

### Exercise 17 — Flaky tests and zero-failure probability

**Prompt:** A bug occurs independently per trial with \(p=0{,}01\). Running 100 trials shows 0 failures. What is the probability of that outcome under the model?

**Solution:**

\[
P(\mathrm{zero})=(1-0{,}01)^{100}
=0{,}99^{100}\approx0{,}366.
\]

About **36.6%**. Zero failures in 100 trials remains quite plausible; never declare the bug fixed on this evidence. Moreover, independence rarely holds strictly in real concurrency races.

### Exercise 18 — Rule of three

**Prompt:** After fixing, 0 failures occur across 2000 independent trials under a Bernoulli model. What is the approximate 95% upper bound via the rule of three?

**Solution:**

\[
p_{\mathrm{upper}}\approx\frac{3}{2000}
=0{,}0015=0{,}15\%.
\]

This neither proves \(p=0\) nor generalizes beyond the **trial model's assumptions** to differing production workloads.

### Exercise 19 — Hourly log volume

**Prompt:** A service serves 1000 requests/s, logging 4 events/request averaging 500 bytes/event. Compute raw hourly volume before overhead.

**Solution:**

\[
B=1000\times4\times500
=2\,000\,000\ \mathrm{bytes/s},
\]

\[
B_{\mathrm{hour}}=2\,000\,000\times3600
=7\,200\,000\,000\ \mathrm{bytes}
=7{,}2\ \mathrm{GB}.
\]

Before indexing, compression, or replication. Cluster-wide `DEBUG` logging burns disk and hurts performance; apply sampling, retention, and metrics wisely.

### Exercise 20 — Metric label cardinality

**Prompt:** A metric uses `request_id` as a label, seeing 500,000 distinct IDs per hour. What is the risk?

**Answer:** **High-cardinality time series**, exhausting memory, storage, and query capacity in the metrics backend. Use bounded labels like route/status/region, keeping request IDs in logs/traces for drill-down.

### Exercise 21 — Logging before and after transactions

**Prompt:** `"write requested"` appears, `"write completed"` is missing, and the client timed out. Can we conclude the DB definitely did not commit?

**Answer:** No. The process may have committed before losing the response/log, or async logs dropped/lagged. Query **authoritative durable state** by business/transaction ID rather than trusting an absent log line.

### Exercise 22 — Race vanishes when adding logs

**Prompt:** A counter lost updates 1 in 50 runs. After adding `print()` in the critical section, 1000 runs show zero errors. Why is this not a fix?

**Answer:** Logging alters scheduling, locks, and I/O, masking the race. Apply **atomicity/locks/transactions** to remove the lost-update mechanism, and verify with controlled interleaving tests. Absent failures after logging prove nothing about arbitrary schedules.

### Exercise 23 — Database NULL

**Prompt:** `WHERE paid_at = NULL` fails to return unpaid orders in standard SQL. Why?

**Answer:** SQL uses **three-valued logic**; `= NULL` evaluates to unknown rather than TRUE. Use `IS NULL` per requirements, and test against the real SQL dialect and schema.

### Exercise 24 — Timezone boundaries

**Prompt:** The system stores UTC expirations while the backend uses local midnight to compute dates. Bugs appear around DST switches. Can we fix it by adding 1 hour to every day?

**Answer:** No. DST rules and offsets vary by region and date, creating ambiguous or nonexistent local hours. Use timezone-aware timestamps, zone databases, clock injection, and boundary tests.

### Exercise 25 — Fix relieves symptoms yet increases load

**Prompt:** Raising retries per request from 2 to 10 increases lab pass rates yet overloads production. Classify this change.

**Answer:** A **misguided mitigation or system-level regression**, unverified as a root-cause fix. Measure `attempts per logical request`, queues, load, deadlines, and side effects. Implement retry budgets, backoff, idempotency, and fix why the dependency slowed down.

### Exercise 26 — Test never touches the buggy branch

**Prompt:** A bug occurs under `feature_x=true`. Post-fix tests pass under `feature_x=false`. What does that prove?

**Answer:** Only that `feature_x=false` satisfies those assertions. It **never exercised** the failing branch. Test with config `true`, the failing input/state, and expected outcomes; keep `false` tests separately for compatibility.

### Exercise 27 — Binary search over commits

**Prompt:** A bug appeared across 128 commits with a monotonic, deterministic build/test check. How many bisection steps are needed ideally?

**Solution:**

\[
\lceil\log_2 128\rceil=7.
\]

That assumes ideal halving; build costs, flaky tests, and non-monotonic changes alter real counts. Once the commit is found, **read its diff and explain the mechanism**—the commit hash alone is not a root-cause explanation.

### Exercise 28 — Tracing does not prove causality

**Prompt:** A trace shows an HTTP call waiting 900 ms on a payment provider. Enough to conclude "provider bug"?

**Answer:** Not yet. Latency could stem from networking, client retries, pool waits, DNS, TLS handshakes, or the provider. Inspect **sub-spans/metrics, attempt counts, and controlled tests** to find where delay first starts.

### Exercise 29 — Fixing a cache bug

**Prompt:** An API occasionally returns `version=7` after `version=8` wrote successfully. State two hypotheses and one discriminating experiment.

**Hint:**

- \(H_1\): cache failed to invalidate or catch up after commit.
- \(H_2\): serializer reads an old field even when cache/DB hold `version=8`.
- Experiment: in lab with DB pinned at `version=8`, compare responses **via cache** against **authoritative source reads**, while inspecting cache version and serialized DTO. Bypassing cache returning 8 while cache returns 7 points to cache; both returning 7 despite source version 8 points to mapping/serialization.

Control routing/config and never rely on a single timestamp.

### Exercise 30 — Designing logs for a rate-limiting bug

**Prompt:** An API erroneously returns HTTP 429 on some requests. Propose log fields distinguishing wrong policies, skewed clocks, and stale state without leaking tokens or PII.

**Hint:** `event=rate_limit.decision`, policy-compliant hashed/keyed bucket ID, rule version, window start, remaining quota, evaluated count, decision, reason code, monotonic elapsed duration, sanitized request/trace ID, service/region/version. Never log `Authorization` headers or raw IP/user identifiers without basis; avoid high-cardinality metric labels.

### Exercise 31 — Synthesis: debugging a duplicate payment

**Prompt:** An app reports two charges after a client timeout. Team logs show:

~~~text
Client attempt 1: request_id=A, timeout
Client attempt 2: request_id=B, 200
Payment provider: two successful charges, different keys
Database: one order row
~~~

Form hypotheses, experiments, and fix verification criteria.

**Solution hint:**

1. Symptom: **two charges**, not HTTP status; invariant "one logical payment charges at most once."
2. H1: retry created a **new idempotency key**, so the provider treated them as two separate transactions.
3. H2: backend emitted two independent requests from duplicate queue delivery.
4. H3: UI actually received two genuine user clicks; must distinguish.
5. Gather redacted **logical payment ID, provider request IDs, attempts, event IDs, and commit status**.
6. Test against provider sandbox injecting response loss after successful charge.
7. Verify client/backend preserve a stable operation ID across retries; check durable mappings and provider idempotency contracts.
8. Post-fix, verify a single charge across retries, concurrent duplicates, and process restarts using provider sandbox—never live money.
9. Add duplicate-business-payment metrics and reconcile historical records.
10. Document tested scope and untested webhook/region paths.

### Exercise 32 — Synthesis: post-deploy regression

**Prompt:** A newly deployed API sees P99 jump from 150 ms to 1000 ms and rising error rates. Simultaneously, a DB driver upgraded and a new feature flag turned on. Design an unbiased investigation.

**Solution hint:**

1. Record deploy version/time window, error/metric scope, and baseline.
2. Two variables changed together: DB driver and feature flag; neither can be blamed immediately.
3. Capture traces for slow paths, pool waits, query durations, retry counts, and error types.
4. In controlled staging/canary, test the 2×2 matrix **old/new driver × flag off/on** under matched workload.
5. Inspect release diffs, lockfiles, and configs to locate the first bad state.
6. Once a combination triggers failure, write an integration regression test.
7. Fix the mechanism; test boundaries, load, and side effects.
8. Roll out the verified artifact with stop thresholds, rollback compatibility checks, and monitoring.
9. Never claim "driver was root cause" if evidence shows an interaction between feature and driver.

### 19.1. Quick self-check questions

**1. Can logging make a race bug disappear?**  
Yes; logging changes timing without adding atomicity.

**2. Is the last log line before an exception always the root cause?**  
No; it may be a downstream effect or unrelated event.

**3. Does a missing COMMIT log prove the DB did not commit?**  
No; responses or logs can drop after commit.

**4. Do correlation IDs replace business idempotency keys?**  
No; scopes and roles differ.

**5. What does red-before/green-after prove?**  
That the test genuinely catches the old failure and the candidate fix resolves it.

**6. Does 100% line coverage prove code correctness?**  
No; oracles, boundary data, interleavings, and side effects still matter.

**7. Does one passing test prove a rare bug is gone?**  
No; apply reasoning and trials suited to the fault model.

**8. Do unit tests always catch DB lost updates?**  
No; transaction/concurrency integration tests are usually required.

**9. Can production-only bugs stem from environments?**  
Yes; configs, versions, traffic, timezones, data, and concurrency.

**10. Is logging full request bodies safe by default?**  
No; they may hold PII or secrets.

**11. Can wall-clock timestamps across two hosts prove causal order?**  
No; rely on causal context or protocol ordering.

**12. Does adding sleep fix races?**  
No; it only masks scheduler interleavings.

**13. Does HTTP 200 prove a payment was not charged twice?**  
No; verify authoritative state and idempotency invariants.

**14. Does rolling back an image always roll back data?**  
No; migrations and external side effects can be irreversible.

**15. Does inability to reproduce mean the bug report is wrong?**  
No; trigger conditions may simply be missing.

**16. Are "fixed" and "mitigated" identical states?**  
No; mitigation reduces impact while the underlying mechanism may persist.

## 20. Summary: investigate as verification, not guesswork

### 20.1. Twelve core principles

**One — Start from testable behavior.** "The app seems wrong" is insufficient; specify expected/actual, inputs, version, environment, and impact. Clarify specs before editing code.

**Two — Separate symptoms from causes.** Exceptions, HTTP 500s, P99 spikes, and warning logs are **observations**, not root faults. Locate the first bad state or invariant-breaking transition.

**Three — Purposeful logs answer questions.** Record events, relevant state, and decisions to discriminate hypotheses; avoid ad-hoc `print()` calls or full-object dumps.

**Four — Use structured context.** Event names, request/trace IDs, attempts, versions, reason codes, and elapsed durations stitch journeys together. IDs help only when **scoped and propagated properly**; IDs never prove commits.

**Five — Protect data and availability when logging.** Never log tokens/PII/secrets; check redaction, sampling, retention, log drops, I/O cost, and metric cardinality. Logging can shift bug timing.

**Six — Reproductions are assets.** Minimal examples preserving trigger conditions and expected outcomes speed up investigation. Keep concurrency/network triggers inside test harnesses when needed.

**Seven — Hypotheses must be falsifiable.** Specify **mechanism, prediction, and discriminating experiment**, actively seeking competing explanations. Supporting evidence rarely proves unique causation on its own.

**Eight — Locate the first bad state.** Trace data through parsing, validation, business rules, persistence, cache/queries, and serialization; fix where values first diverge rather than patching display layers.

**Nine — Fixes must repair mechanisms.** Raising timeouts, adding sleeps, restarting, or silencing logs can hide symptoms while invariants still break. Explain why your edit prevents the bug within defined bounds.

**Ten — Tests need independent oracles.** Good regression tests fail before the fix and pass after; check boundaries, negative paths, side effects, and contracts—not just "no exception."

**Eleven — Verify at the right layer and fault model.** Unit tests for algorithms, integration/fault tests for DB/network/concurrency, and risk-matched production canaries with SLO/invariant alerts. Never extrapolate "never fails" from 100 passes.

**Twelve — Conclusions need transparent bounds.** Document what was tested, what was not, rollout criteria, data reconciliation, and monitoring owners. **Use "fixed" only when backed by contract-verified evidence**, not when logs go quiet.

### 20.2. Three mental templates to master

**Observation template:**

~~~text
What happened?       (observed data)
What should happen?  (spec / oracle)
Under what context?  (input, version, config, state)
How often?           (reproduction frequency/method)
What evidence?       (traces, logs, DB state, tests)
~~~

**Hypothesis template:**

~~~text
Hypothesis H: <concrete mechanism>
If H is true, then <measurable prediction>.
If <falsifying outcome>, revise/reject H.
Alternative: <competing mechanism also explaining symptom>.
Experiment: <safe test separating both mechanisms>.
~~~

**Fix verification template:**

~~~text
Before: reproduced test FAILS (same mechanism).
Change: focused patch addresses faulty transition.
After: regression test PASSES, boundary/integration tests PASS.
Business: invariant preserved, side effects checked.
Operations: exact artifact deployed, SLO monitored.
Limits: untested scenarios identified, owner assigned.
~~~

### 20.3. A "question → evidence" table

| Question to answer | Useful evidence | Does not automatically prove |
| --- | --- | --- |
| Which branch did code take? | Event/branch code and validated inputs | That the chosen branch is the right one |
| Where did data flip from right to wrong? | Checkpoints/versions along data flow | Every deeper upstream cause |
| Why is the request slow? | Trace spans, queue/pool waits, dependency metrics | That the slow dependency is the sole root cause |
| Is there a race? | Controlled interleavings, state/versions, invariant breaches | That adding sleep/logs fixed the race |
| Did a timed-out request commit? | Durable DB/business state by ID | That client timeout equals rollback |
| Is the cache stale? | Entry version, source version, cache route | That cache is the sole root cause |
| Is the fix right? | Red/green tests, property/integration assertions | That every future input/schedule works |
| Is production clean? | Artifact versions, SLO/invariant monitoring | That zero alerts mean zero bugs |
| Should this log stay? | Diagnostic value, privacy, cost, retention policy | That more logs are always better |

### 20.4. Checklist before adding a new log

1. Which **hypothesis** am I testing?
2. Should the event fire **before or after** the condition or operation?
3. Which fields distinguish **success, failure, retry, and unknown**?
4. Are request, trace, and business IDs scoped clearly?
5. Can I log **reason codes, versions, or counts** instead of raw payloads?
6. Is there any sensitive data or log-injection risk?
7. Will high event frequency strain I/O, metric cardinality, or storage?
8. How will I verify the log actually fires under target conditions?
9. Could loggers buffer, drop, or reorder events?
10. After investigation, should this event be **kept, sampled, lowered in level, or removed**?

### 20.5. Checklist before locking a hypothesis

1. Is expected behavior grounded in a clear specification?
2. Is the failure reproduced or backed by reliable evidence?
3. Does the hypothesis describe **a concrete execution mechanism**?
4. Did I predict **what observations confirm it**?
5. What outcome would refute the hypothesis?
6. Have I considered at least one plausible competing explanation?
7. How tightly did the experiment control other variables?
8. Did I locate the first bad state along data/control flow?
9. Am I confusing correlation or the last log line with causation?
10. Are unverified limitations on the conclusion documented?

### 20.6. Checklist before closing a bug

1. Is there a **regression test** for the trigger condition?
2. Did it fail before the fix and pass after, or carry equivalent evidence?
3. Does the fix protect invariants rather than masking symptoms?
4. Are boundaries, negative paths, and side effects covered?
5. For concurrency/distributed bugs, do tests match the interleaving/fault model?
6. Are logs, metrics, and traces configured safely and usefully?
7. Were performance, retry, and load regressions checked?
8. Is production running the **exact approved artifact/version**?
9. Are rollback, data migration, or compensation plans ready?
10. Are untested limits explicitly recorded with assigned owners?

### 20.7. Connecting back to computer science fundamentals

This topic integrates core areas:

- **Logic and reasoning:** hypotheses, counterexamples, falsifiers, invariants.
- **Algorithms and data structures:** binary search, delta debugging, control/data-flow graphs, complexity.
- **Programming:** functions, contracts, exceptions, stack traces, scoping.
- **Information representation:** encodings, integers/floats, JSON, timestamps, byte lengths.
- **Operating systems:** processes/threads, scheduling, files, memory, I/O, logging buffers.
- **Networking:** timeouts, retries, correlation IDs, packet loss/delays.
- **Databases:** transactions, locks, versions, NULLs, stale reads.
- **Distributed systems:** replica lag, idempotency, unknown commits, causal order.
- **Security:** least privilege, secret/PII protection, secure incident response.
- **Testing:** test oracles, regressions, properties, deterministic reproduction, fault injection.

These domains do not operate in silos. A currency-display bug may start in **numeric units**, duplicate orders may arise from **network retries**, and irreproducible bugs may stem from **schedulers**; every investigation relies on **state modeling, observation, hypotheses, experiments, and invariants**.

### 20.8. Final conclusion

**Great debugging is not guessing the right line to edit quickly.** It is asking testable questions: what actually happened, where state first diverged, which evidence separates competing causes, and which mechanism change aligns behavior with specifications. Purposeful logs capture **key events and decisions**; falsifiable hypotheses prevent guesswork; and regression tests plus invariant checks turn fixes into **repeatable, reviewable evidence**.

In real systems, verification must also respect **side effects, durable data, timing, concurrency, versions, environments, and privacy**. A timed-out request may have committed; a race may vanish under added logging; a merged build may not yet be running everywhere in production; and passing tests may miss the true failure trigger. Maintain a **transparent chain of explanation from bug report to deployment verification**, never claiming more than the evidence supports.

Applied consistently, the **observe → reproduce → hypothesize → experiment → fix → regression-test → monitor** cycle solves today's bugs while building systems that are **clearer, easier to operate, less prone to regressions, and genuinely trustworthy**.
