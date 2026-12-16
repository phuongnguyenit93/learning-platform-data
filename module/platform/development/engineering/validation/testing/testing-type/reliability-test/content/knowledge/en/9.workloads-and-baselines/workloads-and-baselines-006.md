# Tracking Goodput Instead of Only Counting Total Responses

## Lesson Objectives

In load and reliability testing, responses per second alone do not reveal how much useful work the system actually completed. A service may return plenty of HTTP 200s while data is wrong, operations are duplicated, or results arrive past the deadline. Conversely, retries can inflate total response counts without increasing completed user transactions.

Goodput measures the rate of completing valid work according to defined criteria. Tracking goodput helps teams evaluate real serving capacity during load increases, slow dependencies, fault injection, failover, or long-running soak tests.

After completing this lesson, you will be able to:

- Distinguish offered load, response throughput, successful throughput, and goodput.
- Define a successful logical operation by both correctness and business deadlines.
- Calculate goodput rate and goodput ratio from test data.
- Handle retries, duplicate responses, timeouts, and late completions without miscounting.
- Design workloads and telemetry to track goodput across baseline, fault, and recovery windows.
- Connect goodput to SLIs/SLOs, latency, backlog, data consistency, and recovery evidence.

## 1. Why Can Total Response Count Be Misleading?

Suppose an API receives 1,000 order-placement operations per second. During the same interval, the server emits 1,000 responses per second. Looking solely at that number, the system appears to handle the full load. Yet upon reconciliation, only 900 operations meet on-time criteria; 50 operations end in business errors, 30 operations produce duplicate side effects, and 20 operations finish after the deadline. These outcome groups are classified mutually exclusively so they total 1,000 logical operations.

Response throughput remains 1,000 responses/second, while useful work is only 900 operations/second under the example criteria. Looking only at response counts could lead the team to falsely conclude the system retained full capacity when actual goodput dropped.

Another case occurs when retries surge. One logical operation can spawn multiple request attempts and multiple responses. Total responses can climb while users are still waiting on the same transaction or receiving indeterminate outcomes.

Therefore, distinguish:

- How much work the system receives.
- How many responses the system emits.
- How many business operations actually complete.
- How many operations complete correctly, without duplicates, and within acceptable deadlines.

Goodput focuses on that final question.

## 2. Throughput and Goodput Concepts

### 2.1. Offered Load

Offered load is the amount of work a workload generator or client attempts to send into the system per unit of time. It can be expressed in requests/second, logical operations/second, messages/second, or batches/hour.

Offered load is requested demand; it does not guarantee the system received or processed it all. If the generator saturates, actual request rates may fall below configuration. If the gateway rejects early, accepted rates may also fall below offered rates.

### 2.2. Response Throughput

Response throughput is the number of responses a component emits per unit of time. Depending on the measurement point, a response may be an HTTP response, RPC result, message acknowledgment, or worker output.

This metric is useful for gauging communication activity, yet does not necessarily reflect completed business operations. A request retried multiple times can generate multiple responses; error responses are also counted if a counter merely sums total responses.

### 2.3. Successful Throughput

Successful throughput typically counts requests or attempts that succeed at the transport/protocol layer, such as HTTP 2xx. This metric is better than total responses, yet can still overestimate actual progress if the response does not confirm committed data or business completion.

For example, an API returns `202 Accepted` once it enqueues a job. That represents success at the ingestion step, not proof that the job finished. Accepted rate and worker completion rate must be measured separately.

### 2.4. Goodput

Goodput is the rate of completing useful, valid work according to the business contract and defined quality criteria. For a transactional API, a logical operation counts toward goodput only when:

- It reaches a successful business terminal state.
- Data results are accurate and durably persisted at the designated commit point.
- It is not double-counted across multiple request attempts or message deliveries.
- It satisfies timing limits if the goodput criterion requires on-time completion within a deadline.

There is no single universal definition of goodput for all systems. The team must define the unit of work, completion point, correctness criteria, and time window before measuring.

## 3. Two Goodput Measurements to Distinguish

In practice, "goodput" is sometimes used to mean useful operations per second and other times to mean the proportion of useful work out of total submitted work. To avoid ambiguity, name the two measurements separately.

### 3.1. Goodput Rate

Goodput rate is the number of valid logical operations completed per unit of time:

\[
\text{Goodput rate} =
\frac{\text{Valid logical operations completed}}{\text{Measurement duration}}
\]

Units may be operations/second, transactions/second, messages/second, or records/second. For mixed workloads, do not sum operation types with differing costs and business values into one number without an explicit conversion rule.

### 3.2. Goodput Ratio

Goodput ratio is the proportion of valid logical operations completed out of valid logical operations submitted within the same cohort or measurement set:

\[
\text{Goodput ratio} =
\frac{\text{Valid logical operations completed}}{\text{Valid logical operations submitted}}
\times 100\%
\]

The denominator must be clearly defined. It can be valid operations emitted by the client, or valid operations accepted by the system. The two choices answer different questions:

- Relative to emitted operations: reflects both pre-acceptance rejections and processing failures.
- Relative to accepted operations: reflects completion quality after the ingestion point.

Track offered operation rate, accepted operation rate, and completion/goodput rate together to identify at which stage work is lost.

### 3.3. Defining the Counting Unit Before Calculating

For an order-placement API, the unit might be a user's order-creation intent. For message processing, the unit might be a unique message ID processed successfully. For batch jobs, the unit might be a valid record or a fully committed batch.

Never mix request attempts, message deliveries, and logical operations in the same denominator. One operation may be retried multiple times yet remain a single business unit.

## 4. Defining Criteria for an Operation to Count as Goodput

Defining success is the most critical step. If criteria are too loose, goodput is inflated; if criteria are ill-suited, the metric may undervalue a system that is actually meeting user needs.

### 4.1. Terminal Business State

Choose a state considered complete. For example:

- The order is committed with a valid order ID.
- Payment is confirmed by the authoritative system.
- The message is processed by the consumer and side effects are durably stored.
- The report is fully generated and retrievable.

Do not count an operation merely because the gateway returned a response or the broker accepted a message if actual work remains pending.

### 4.2. Correctness and Integrity

An operation counts as goodput only if its outcome satisfies business rules. Checks may include:

- Required fields and values in the output.
- Invariants or business constraints.
- Unique keys and idempotency to prevent duplicate writes.
- Durable commit state.
- Referential integrity and cross-system consistency.

For asynchronous operations, define the completion point: consumer ack, downstream transaction commit, or converged final state. This point must align with the promise exposed by the API or product.

### 4.3. Deadlines and Latency

An operation may finish accurately yet too late to remain useful. If the business requires a response within 2 seconds, finishing after 15 seconds can be classified as `completed-late` rather than `goodput-in-deadline`.

Distinguish:

- `completed_success`: completed accurately in business terms, regardless of timing.
- `completed_on_time`: completed accurately and within deadline.
- `completed_late`: completed accurately but past deadline.
- `failed`: ended in an error state.
- `unknown`: final outcome not yet determined.

From this, report overall goodput rate and on-time goodput separately. Do not drop `completed-late` from all reports; it remains valuable for understanding backlog and recovery, though it should not count toward on-time metrics if the SLO enforces a deadline.

### 4.4. Scope of Success for Multi-Step Workflows

For a multi-step workflow, clearly specify which step is the business commit point. For instance, creating an order might involve reserving inventory, writing the order, and emitting an event. If the order commits yet a notification has not been sent, the operation may still count as goodput for order creation, while notifications are tracked by a separate SLI.

Optional side effects do not always have to complete for the primary operation to succeed. Conversely, if inventory sync is mandatory to confirm an order, goodput cannot be counted until that condition holds. Criteria depend on the business contract, not technical architecture alone.

## 5. Goodput Calculation Examples

### 5.1. Response Count vs. Goodput for a Synchronous API

During a 10-second window, the workload emits 10,000 valid logical operations. The server records:

| Outcome | Count |
|---|---:|
| Total responses emitted | 10,200 |
| 2xx responses | 9,700 |
| Operations reaching business success state | 9,400 |
| Operations succeeding and on time | 9,100 |

Response throughput is:

\[
10\,200 / 10 = 1\,020\text{ responses/second}
\]

On-time goodput rate is:

\[
9\,100 / 10 = 910\text{ operations/second}
\]

On-time goodput ratio relative to emitted operations is:

\[
9\,100 / 10\,000 \times 100\% = 91\%
\]

The 1,020 responses/second figure exceeds 910 useful operations/second because response counts can include retries, error responses, or responses that do not confirm business completion.

### 5.2. Retries Inflating Response Counts

Suppose 1,000 logical operations generate 1,250 request attempts due to retries. The server emits 1,250 responses; 1,100 are 2xx, yet after deduplication and reconciliation only 960 operations succeed on time.

| Metric | Value |
|---|---:|
| Emitted logical operations | 1,000 |
| Request attempts | 1,250 |
| Total responses | 1,250 |
| 2xx responses | 1,100 |
| On-time good operations | 960 |
| On-time goodput ratio | 96% |

Reporting only 1,250 responses or 1,100 2xx responses overlooks that 40 logical operations missed on-time goodput criteria and 250 extra attempts occurred due to retries.

### 5.3. Asynchronous Workloads

For an API returning `202 Accepted`, measure at least three stages:

1. **Accepted rate:** rate at which the system accepts valid jobs.
2. **Completion goodput:** rate at which jobs reach valid terminal business states.
3. **Backlog/age:** queued job count and oldest job age.

If the API accepts 500 jobs/second while workers only complete 420 jobs/second, backlog can grow by roughly 80 jobs/second under simple conditions. Accepted throughput is not goodput. When measuring by cohort, follow the same set of jobs to their terminal state to compute completion ratios.

## 6. Counting Retries, Duplicates, and Indeterminate Operations

### 6.1. Request Attempts Differ from Logical Operations

One logical operation can generate multiple attempts due to retries, reconnects, or redeliveries. Each attempt needs its own ID to observe technical behavior, while all attempts reference the same operation ID.

Example:

```text
operation_id = order-test-000042
  attempt_id = 1 -> caller timeout
  attempt_id = 2 -> HTTP 200 response
  operation state -> committed, on time per final deadline
```

The operation is counted once in goodput. The first attempt is still recorded as a timeout to analyze request-path reliability. If the second attempt creates a duplicate order, the operation fails correctness criteria despite returning 200.

### 6.2. Idempotency and Deduplication

For write operations, use a stable idempotency key or operation ID across retries. The server must return the outcome of the already-processed operation or prevent duplicate side effects per contract.

To compute goodput:

- Count unique operation IDs.
- Verify final state at the authoritative data source.
- Verify side effects were not duplicated.
- Track duplicate attempts, duplicate commits, and idempotency conflicts separately.

Do not deduplicate solely on matching payloads if two identical-looking operations represent two independent user intents.

### 6.3. Timeouts and Unknown Outcomes

A caller timeout does not prove the server failed to commit. An operation may remain `unknown` until queried by operation ID or reconciled against the authoritative data source.

Do not count `unknown` as goodput. Nor should every `unknown` automatically be counted as a final failure if the system is still processing. Reports should list indeterminate operation counts and their durations; after recovery, update final states once evidence arrives.

### 6.4. Retry Amplification

Track the ratio of attempts per logical operation:

\[
\text{Attempt amplification} =
\frac{\text{Total request attempts}}{\text{Logical operations emitted}}
\]

Values above 1 can be normal when retries exist, yet a sharp spike during a fault window warrants investigation. Combine with retry rate, timeout rate, and goodput to determine whether retries help finish work or merely amplify load.

## 7. Measuring Goodput by Time Window and Cohort

Measuring goodput over time requires careful handling of operations that start in one window and finish in a later window.

### 7.1. Completion-Window Goodput

Completion-window goodput counts valid operations completed within a time window divided by the window length. This is useful for observing current completion capacity and minute-by-minute shifts.

However, an operation started before the window can still finish inside the window. Thus, completion-window goodput alone does not reveal the success ratio of the exact cohort of requests emitted during that window.

### 7.2. Cohort Completion Ratio

Cohort completion ratio groups operations by when they were emitted or accepted, then tracks them to their terminal states:

\[
\text{Cohort completion ratio} =
\frac{\text{Cohort operations completed per criteria}}{\text{Valid operations in cohort}}
\times 100\%
\]

Specify a maximum settlement wait time for a cohort to be considered mature. Operations without a terminal state when that limit expires must be classified separately rather than disappearing from the denominator.

### 7.3. Choosing Measurement Windows

Choose windows long enough to gather meaningful operation counts yet short enough to reveal changes during the fault window. You can track:

- Short windows to detect immediate degradation.
- Per-minute windows to compare baseline, fault, and recovery.
- SLO windows to evaluate long-term targets.
- Emission-based cohorts to measure final outcomes of a batch of operations.

Do not mix one window's completion rate with another window's offered load without clearly explaining how data is aligned.

## 8. Designing Workloads and Baselines for Goodput

### 8.1. Selecting a Representative Workload

The workload must reflect critical operation types and their relative shares. For example, an e-commerce system may include catalog reads, searches, order creation, payments, and inventory updates. A workload consisting solely of cheap reads will not reveal goodput for write transactions.

Explicitly record:

- Ratio of each operation type.
- Payload sizes and data distributions.
- Request rate, concurrency, and arrival model.
- Proportion of operations with dependencies or asynchronous side effects.
- Deadlines and correctness criteria per type.
- ID generation, retry, and operation reconciliation mechanisms.

If operation types carry different business values, report goodput per type. Do not sum a cache read and a payment transaction into a single figure without an agreed weighting rule.

### 8.2. Baseline

Run the fault-free workload in a stable environment to measure:

- Offered operation rate and accepted operation rate.
- Response throughput and successful response rate.
- Goodput rate, goodput ratio, and completed-late ratio.
- p50/p95/p99 latency.
- Retry amplification, timeouts, and error rates.
- Worker/connection pools, CPU, memory, queue depth, and message age.
- Duplicate counts, unknown operations, and reconciliation results.

The baseline serves as the comparison point for fault runs. If goodput is already below expectations without faults, investigate the workload, environment, or success definition before drawing conclusions about fault injection.

### 8.3. Ensuring the Load Generator Does Not Skew Measurements

Verify that the generator actually emits the intended offered load and continues recording latency when the server slows down. Monitor generator CPU, memory, network, sockets, connections, and request emission schedules.

With closed-loop workloads, send rates can drop as responses slow, making the system appear to maintain high completion ratios. With open-loop workloads, generators maintain arrival rates more independently of response times, yet must record delayed or skipped requests. Choose the model fitting the test question and document it in the report.

## 9. Tracking Goodput in Reliability Scenarios

### 9.1. Overload

As offered load climbs, response throughput may continue rising while goodput peaks and then falls. That signals the system has passed its useful capacity region.

Simultaneously monitor:

- Offered load, accepted rate, and completed goodput.
- Error rate, timeouts, 429s, and retry amplification.
- p95/p99 latency and `completed-late` counts.
- Queue depth, queue age, and drain rate.
- Pool/worker resources and saturation.

The useful saturation point is typically the highest load at which the system still maintains goodput and SLOs within limits—not the point with the highest raw response count.

### 9.2. Slow or Partially Failing Dependencies

Fault injection may increase dependency latency or return proportional errors. Observe goodput for both dependent features and independent features.

If a circuit breaker opens and rejects early, response counts may drop while resources stay protected. Dependent feature goodput may drop per policy while independent feature goodput remains stable. That can be expected behavior if graceful degradation was designed.

### 9.3. Failover

During zone or replica switchovers, total responses can rise due to retries and reconnects. Measure completed logical operations, duplicates, unknown operations, and when goodput returns to steady levels.

Do not conclude failover succeeded solely because health checks turn green or 2xx responses reappear. Verify end-to-end transactions, committed data, backlogs, and consistency.

### 9.4. Soak Tests

In long-running tests, goodput may erode gradually due to memory leaks, connection leaks, accumulating queues, cache degradation, or periodic jobs. Track goodput across windows and compare trends against latency, resource utilization, and backlog.

A system can maintain raw response throughput while goodput steadily declines because more operations finish late or downstream data fails to converge. Store time-series results rather than just a full-run average.

### 9.5. Recovery Windows

After fault removal, goodput may temporarily exceed baseline as the system clears backlogs. Distinguish:

- Goodput of newly accepted operations.
- Completion rate of older backlog items.
- Total completion throughput.
- Timestamp when queues and age return to normal bounds.

Lumping everything into one number can mislead the team about capacity for serving new requests. Report new-work goodput and backlog drain rate separately whenever significant backlogs exist.

## 10. Building Goodput-Based SLIs/SLOs

Goodput can serve as an appropriate SLI for capabilities where final outcomes matter more than transport responses. A good SLI requires a clear unit, denominator, success criterion, and window.

Example definition:

```yaml
service: order-api
window: 30d
goodput_sli:
  unit: logical_order_operation
  numerator: unique_operations_committed_correctly_within_deadline
  denominator: eligible_operations_offered_by_test_or_client
  target: 99.5%
  deduplicate_by: operation_id
  verify_commit_at: order_database
  deadline: 2s
```

This is an illustrative example, not a recommended SLO for every service. For asynchronous APIs, deadlines may measure up to job completion rather than `202 Accepted` response time. For some workflows, the denominator may be accepted operations; publish the choice and rationale.

### 10.1. Goodput SLIs Do Not Replace Other SLIs

Goodput should be read alongside:

- Time-based and request-based availability.
- Latency percentiles and deadline misses.
- Error rates, retry rates, and timeouts.
- Saturation, queue depth, and backlog age.
- Correctness/consistency and missing/duplicate data.

High goodput in one window can mask rising latency or growing queues. Conversely, low goodput may stem from an under-performing load generator or a flawed success criterion. Verify measurement sources before attributing blame to the service.

### 10.2. Error Budget

If the goodput ratio SLO is 99.5%, the maximum allowed proportion of non-conforming operations per denominator definition is 0.5%. Out of 200,000 valid operations, the error budget corresponds to 1,000 failed operations.

Do not convert this error budget directly into minutes of downtime. Goodput measures useful work; time-based availability measures uptime duration. The two metrics have different denominators and should be tracked separately if both matter.

## 11. Querying and Organizing Measurement Data

To calculate goodput accurately, maintain one record per logical operation or a summary table ensuring each operation appears only once.

### 11.1. Minimal Data Model

| Field | Purpose |
|---|---|
| `experiment_id` | Links to the experiment |
| `run_id` | Distinguishes test runs |
| `operation_id` | Unique identifier for the logical operation |
| `attempt_id` | Identifier for each request attempt |
| `operation_type` | Segments work types |
| `offered_at` | Timestamp when client emitted operation |
| `accepted_at` | Timestamp when system accepted operation |
| `completed_at` | Timestamp when terminal status was reached |
| `terminal_status` | Success, failed, cancelled, or unknown |
| `correctness_status` | Data/business validation outcome |
| `deadline_at` | Operation deadline |
| `commit_reference` | Reference to commit evidence |

Storing full payloads is not strictly necessary. IDs, statuses, timestamps, and commit references usually suffice for measurement; sensitive data must be stripped or protected.

### 11.2. Goodput Calculation Pseudocode

```sql
SELECT
  COUNT(DISTINCT operation_id) AS good_operations,
  CAST(COUNT(DISTINCT operation_id) AS DECIMAL(18, 4)) / 60.0 AS goodput_per_second
FROM operation_results
WHERE run_id = :run_id
  AND terminal_status = 'SUCCESS'
  AND correctness_status = 'VALID'
  AND completed_at <= deadline_at
  AND completed_at >= :window_start
  AND completed_at < :window_end;
```

This query is illustrative only. In real systems, ensure each `operation_id` has a single consolidated terminal state rather than counting duplicate attempt rows. If the denominator is a cohort emitted during the window, filter the cohort by `offered_at` and follow to terminal state rather than filtering solely by `completed_at`.

### 11.3. Data Segmentation

Analyze goodput by operation type, endpoint, test tenant, region, dependency, and baseline/fault/recovery phase. Avoid creating high-cardinality metric labels like operation IDs on every time series; use a log/event store for per-operation queries and aggregated metrics for dashboards.

## 12. Common Mistakes

- **Equating response throughput with goodput:** counts error responses or responses that fail to complete business work.
- **Using HTTP 2xx as the sole success criterion:** ignores commits, correctness, and downstream state.
- **Counting every retry as an operation:** artificially inflates goodput.
- **Ignoring unknown operations:** timed-out operations may have committed or still be processing.
- **Omitting deadlines:** very late completions still count as goodput even though they are no longer useful.
- **Mixing request attempts and logical operations:** numerator and denominator use mismatched units.
- **Failing to distinguish accepted from completed:** especially misleading with `202 Accepted` APIs and async workers.
- **Summing disparate workloads without weights:** cheap operations can mask degradation in critical transactions.
- **Skipping duplicate and data reconciliation:** responses succeed while side effects repeat.
- **Measuring only full-run averages:** misses gradual goodput erosion or slow recovery over time.
- **Skipping load generator verification:** an under-generating tool causes low goodput unrelated to the service.
- **Converting goodput error budgets into downtime:** mixes incompatible units and denominators.

## 13. Completion Checklist

- [ ] Logical operation and business completion point are defined.
- [ ] Offered load, accepted rate, response throughput, and goodput are distinguished.
- [ ] Goodput rate and goodput ratio are defined with explicit denominators.
- [ ] Correctness, commit, deduplication, and deadline conditions are specified.
- [ ] Request attempts are tracked separately from operation IDs.
- [ ] Timeouts, `completed-late`, and `unknown` states are handled properly.
- [ ] Representative workloads are chosen and load generators verified.
- [ ] Baselines are saved and fault/recovery windows are measured separately.
- [ ] Goodput is analyzed alongside latency, throughput, saturation, and backlog.
- [ ] Data, duplicates, and downstream states are reconciled.
- [ ] Goodput SLIs/SLOs and error budgets use consistent units.
- [ ] Logs, metrics, traces, operation IDs, and commit evidence are retained for re-verification.

Response counts show how many replies the system emitted; goodput shows how much valid work actually completed under agreed criteria. Tracking both alongside offered load, latency, backlog, and data accuracy enables teams to locate true saturation points, accurately assess fault impact, and prove serving capacity after recovery.
