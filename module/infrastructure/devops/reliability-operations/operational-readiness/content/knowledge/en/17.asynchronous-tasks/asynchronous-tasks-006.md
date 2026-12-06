# Backpressure When Processors Cannot Keep Up

In an asynchronous system, producers can generate messages faster than consumers can process them. Queues help absorb short bursts and decouple submission time from execution time, yet queues do not increase processing capacity. When the arrival rate consistently exceeds the processing rate, backlogs grow, wait times stretch, data can expire, and resources such as memory, disk, connections, or workers get exhausted. Once a queue fills, failures can cascade backward to producers or across shared services.

Backpressure is the set of mechanisms that propagate downstream capacity constraints back upstream so producers slow down, pause, throttle, or reject new work. The objective is keeping backlogs bounded safely, protecting critical flows, and maintaining completion times that meet business requirements.

In the `DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS` module, backpressure must be designed and verified prior to production. Services must understand incoming load, processing capacity, queue limits, work deadlines, rejection policies, and backlog recovery workflows. Operational Readiness Review (ORR) requires evidence that the system absorbs bursts, responds gracefully when consumers slow down, avoids unbounded work accumulation, and has clear owners and runbooks when backlogs exceed thresholds.

## 1. Why consumers fall behind producers

An asynchronous pipeline typically spans producers, a broker or queue, consumers, and one or more downstream dependencies. Each component has distinct capacities and limits. Backlogs accumulate whenever the message arrival rate exceeds the successful processing rate over a sustained interval.

### 1.1. Producer and consumer model

Example order-processing flow:

~~~text
Checkout API
    |
    v
Order event producer
    |
    v
Message broker / queue
    |
    +----> Inventory consumer
    |
    +----> Payment consumer
    |
    +----> Notification consumer
~~~

Producers might emit 2,000 events/second during a flash sale while a consumer group only sustains 1,200 events/second. The queue absorbs the initial gap, but prolonged high load drives continuous backlog growth. If messages must finish within 2 minutes and queue age climbs to 10 minutes, the system may still accept messages while the business already misses its SLA.

### 1.2. Causes of slow consumers

Common causes:

- Insufficient consumer CPU or memory, making each message take longer than expected.
- Slow dependencies such as databases, payment providers, or internal APIs.
- Undersized connection pools, thread pools, or concurrency caps.
- Consumer restarts, deployments, crash loops, or broker disconnects.
- Hot partitions or keys skewing load distribution.
- Large payloads or batches of unusually expensive messages.
- Continuous retries re-executing the same work repeatedly.
- Downstream rate limits or quotas lower than consumer request rates.
- Too few consumer instances or scaling blocked by partition counts, quotas, or infrastructure limits.
- Poison messages failing repeatedly and consuming processing cycles.

Adding more consumers does not always solve the problem. If the bottleneck sits at a database or external API, scaling consumers adds concurrent requests and degrades the dependency faster.

### 1.3. Distinguishing bursts from sustained overload

A burst is a brief spike in work that soon returns to normal. Bounded queues can absorb bursts if capacity suffices and consumers drain the backlog within acceptable bounds.

Sustained overload happens when average arrival rate equals or exceeds processing capacity. In this case, backlogs never drain on their own; queues merely delay when failures become visible.

| Scenario | Symptoms | Approach |
|---|---|---|
| Short burst | Queue depth spikes then drops; queue age stays within limits | Bounded buffer; scale or boost processing temporarily if downstream has headroom |
| Temporary consumer slowdown | Processing latency rises; lag climbs during a window | Throttle producers, lower bottlenecked concurrency, fix dependency |
| Sustained overload | Arrival rate persistently exceeds completion rate | Admission control, quotas, load shedding, or sustainable capacity increases |
| Poison message | Specific messages repeatedly fail; retries rise without progress | Bounded retries, quarantine/DLQ, and data investigation |
| Hot partition/key | One partition lags heavily while others sit idle | Review key distribution, partitioning, and sequential constraints |
| Dependency outage | Multiple consumers time out or retry together | Circuit breaker, pause/slow pulls, cap retries, protect downstream |

## 2. Understanding backlog, lag, and wait time

Backpressure relies on measurable signals. Counting queued messages alone is insufficient because 10,000 tiny messages behave differently from 10,000 huge or expensive messages.

### 2.1. Concepts to distinguish

- **Queue depth:** number of messages waiting to be processed.
- **Queue bytes:** total payload size currently queued.
- **Consumer lag:** distance between messages read/committed by consumers and the latest broker position.
- **Oldest message age:** age of the oldest unfinished message.
- **Processing latency:** time for a consumer to process one message or batch.
- **Completion rate:** messages successfully processed per unit time.
- **Arrival rate:** messages created or accepted per unit time.
- **In-flight work:** work fetched from the queue but not yet completed or acknowledged.
- **Retry/DLQ rate:** messages retried or routed to dead-letter queues.

Consumer lag is calculated differently across brokers—some measure offsets, some count unacknowledged messages, and some track time delays. Understand your platform's exact semantics before setting thresholds.

### 2.2. Arrival rate and processing rate

Notation:

- λ (lambda): message arrival rate.
- μ (mu): successful processing rate.
- B: current backlog.

When λ exceeds μ, backlog grows approximately by their difference:

~~~text
Backlog growth rate = arrival rate - completion rate
~~~

For example, if producers emit 1,500 messages/second and consumers finish 1,000 messages/second, backlog grows by roughly 500 messages/second. Over 10 minutes at steady rates without caps, backlog grows by about 300,000 messages.

Only when arrival drops below processing capacity can the backlog drain. With an arrival rate of 700 messages/second and processing capacity of 1,000 messages/second, net drain capacity is 300 messages/second. A 90,000-message backlog takes roughly 300 seconds to clear, assuming steady throughput and no new errors/retries.

### 2.3. Little's Law and wait time

In steady state, Little's Law links items in the system, throughput, and average wait time:

~~~text
L = lambda x W
~~~

Here `L` is average work in the system, `lambda` is average throughput, and `W` is average residence time. If throughput is 500 messages/second and average work in the system is 30,000 messages, average residence time is around 60 seconds.

Because this is a steady-state relationship, do not apply it mechanically during rapid backlog growth or volatile traffic. For readiness, track actual queue age and completion time percentiles, as averages hide long-waiting subsets.

### 2.4. Estimating queue bounds

Queue capacity should be sized from memory/disk limits, message sizes, processing rates, and maximum business-acceptable wait times.

Simple estimation rules:

~~~text
Max queued messages <= available queue memory / average message size
Queue target <= sustainable completion rate x allowed queue wait
~~~

For instance, if consumers sustain 800 messages/second and the business allows at most 30 seconds of queue wait before starting, a target queue size might be around 24,000 messages. This is only an estimate; also account for in-flight work, payload size distributions, retries, bursts, broker overhead, and headroom.

Never configure unbounded queues just to avoid rejecting requests. Huge queues can hide overloads for hours while driving up latency, inflating costs, and complicating post-outage recovery.

## 3. How backpressure works

Backpressure signals upstream that downstream is approaching or has hit its limits. Upstream uses those signals to slow emission rates or stop accepting new work.

### 3.1. Basic feedback loop

~~~mermaid
flowchart TD
    A[Producer creates work] --> B[Admission control]
    B --> C[Bounded queue]
    C --> D[Consumer processes]
    D --> E[Dependency]
    E --> F[Completion / acknowledgement]
    F --> C
    C --> G{Queue or age over threshold?}
    G -->|No| A
    G -->|Yes| H[Emit backpressure signal]
    H --> I[Throttle / pause / reject / defer]
    I --> A
~~~

A well-designed system does not wait until the queue hits 100% capacity to react. It throttles as queue depth, queue age, or dependency saturation approaches defined thresholds, preserving headroom for in-flight work.

### 3.2. Backpressure, rate limiting, and load shedding

These mechanisms are related yet distinct:

| Mechanism | Purpose | Typical behavior |
|---|---|---|
| Backpressure | Propagate downstream capacity constraints upstream | Producers slow down, wait, pause, or send only against demand/credit |
| Rate limiting | Cap request acceptance rate or count | Reject or delay once time-window quotas are exceeded |
| Concurrency limiting | Cap simultaneous active executions | Stop granting slots once max in-flight limit is reached |
| Admission control | Decide whether new work enters the system | Accept, enqueue within bounds, or reject based on capacity |
| Load shedding | Drop or reject lower-priority work under overload | Preserve resources for critical flows |
| Autoscaling | Add/remove processing capacity | Add consumers or workers when infrastructure and downstream headroom permit |

Rate limiting can operate without awareness of downstream queue health. Backpressure typically responds directly to downstream feedback or state. Load shedding protects critical paths when throttling and scaling fall short.

### 3.3. End-to-end backpressure

Backpressure only works if signals reach a component able to regulate load. If consumers pause reading while producers write infinitely to a broker, backlogs still accumulate. If the broker throttles producers while an API gateway keeps accepting requests and holding threads, overload simply shifts to the gateway.

Trace the full chain:

1. Client or upstream calls the API.
2. API authenticates and decides whether to admit the request.
3. Producer writes the message to the broker.
4. Broker persists and distributes the message.
5. Consumer fetches the message and calls dependencies.
6. Consumer acknowledges completion per semantics.
7. Results return or trigger downstream events.

At every hop, define queue sizes, concurrency caps, timeouts, retries, and full-queue policies. Ensure backpressure propagates back to load sources or an admission-control point authorized to reject early.

## 4. Mechanisms for implementing backpressure

No single mechanism fits every architecture. Choose based on protocols, brokers, producer control, message semantics, and latency requirements.

### 4.1. Pull-based consumption

Consumers pull messages when ready rather than letting the broker push endlessly. Consumers can shrink fetch batch sizes, poll less often, or temporarily pause fetching when dependencies slow down.

Advantages:

- Consumers control intake pace.
- Simple to bound in-flight counts.
- Producers need no visibility into individual consumer states.

Watchouts:

- Polling too slowly adds latency even when capacity is free.
- Oversized batches raise memory usage and processing times.
- If fetched messages sit waiting while consumers slow down, configure visibility/lease/ack timeouts carefully.
- Partition pausing must be controlled to preserve fairness and ordering.

### 4.2. Demand- or credit-based flow control

Some protocols and frameworks let consumers advertise how many items they can accept. Producers send only within granted demand/credits.

For example, a consumer with 20 free processing slots requests at most 20 items. As each completes and frees a slot, it grants fresh demand. This directly ties intake to real-time processing capacity.

Credits must reflect actual resource consumption. If credits count messages while payload sizes vary wildly, a small message batch can still exhaust memory. Consider bounding both message count and byte size.

### 4.3. Bounded queues

Queues must be bounded by message count, total bytes, or both. As a queue nears capacity, upstream receives slowdown signals; once full, the system enforces a defined policy.

Full-queue policies:

- Wait a bounded time for a free slot.
- Reject immediately with a retryable overload error.
- Spill to an alternate durable queue designed for overflow.
- Deprioritize or shed droppable tasks.
- Return `accepted` only after work is durably persisted per API contract.

Never report success if a message has not been durably stored or accepted for processing. If an API returns `202 Accepted`, clearly define when work counts as accepted and how clients poll status.

### 4.4. Producer throttling

Producers can slow down based on broker or consumer feedback:

- Shrink batch sizes.
- Reduce concurrent requests.
- Wait per `Retry-After` or credit signals.
- Pause emission for specific partitions or job types.
- Lower generation frequency for periodic jobs.

If producers cannot slow down directly, enforce admission control at the API or gateway before generating messages. Avoid blocking producer threads or connections indefinitely waiting for slots; use async waits, deadlines, and bounded pending queues.

### 4.5. Concurrency limits

Capping concurrent work protects dependencies. For instance, a consumer may permit at most 40 concurrent database requests regardless of queue depth.

Concurrency limits must be calculated globally across instances. If each instance allows 40 requests and autoscaling adds 20 instances, downstream receives up to 800 concurrent requests. Use global quotas, dependency-side pools, or per-instance caps sized against maximum replica counts.

### 4.6. Adaptive throttling

Adaptive throttling tunes rates using signals like queue age, completion latency, error rates, or dependency saturation. When downstream is healthy, rates climb; when queues or latencies rise, rates fall.

Adaptive controllers require:

- Reliable, timely telemetry signals.
- Min/max bounds to avoid extreme swings.
- Hysteresis or cooldowns to prevent rapid oscillation.
- Fallbacks when metrics are missing or stale.
- Per-tenant/priority bounds to prevent starvation.

Never deploy an untested automatic controller directly to production. Faulty signals can cause a controller to accelerate load right as downstream fails.

### 4.7. Pausing and resuming consumers

During dependency outages, consumers can pause fetching to avoid buffering more messages in memory or holding leases. Once healthy, they resume safely.

Pausing must address:

- Messages already fetched but unprocessed.
- Ack/visibility timeouts and potential redelivery.
- Partition ownership and rebalances.
- Business deadlines on waiting messages.
- Whether other consumers might pick up paused partitions.
- Automatic vs. authorized manual resume mechanics.

Pausing does not erase backlogs; it only stops new in-flight work and increases queue age. Pair pausing with producer throttling or explicit backlog policies.

## 5. Admission control and rejection policies

Admission control decides whether new work enters the system—a critical defense against overloads reaching internal queues and workers.

### 5.1. Capacity-based admission

Requests can be admitted when:

- Queues have space and projected queue age stays within deadlines.
- Concurrency or worker slots are available.
- Dependencies have quota/headroom.
- Work has not expired and is not a duplicate.
- The tenant is within quota.

When critical conditions fail, reject early. Early rejection consumes far less resources than admitting requests, holding connections for minutes, and failing anyway.

### 5.2. Overload responses for clients

For HTTP APIs:

- **429 Too Many Requests** when clients or tenants exceed rates/quotas.
- **503 Service Unavailable** when the service temporarily lacks capacity.
- **Retry-After** when a reasonable retry delay can be advised.
- Specific business error codes for jobs rejected due to expired deadlines or invalid state.

Clients must know which errors are retryable. Never automatically retry every 4xx/5xx. If clients retry immediately in unison upon 503, load worsens; advise exponential backoff, jitter, and maximum attempt limits.

### 5.3. Deadlines and useful wait windows

Every job should have a deadline or validity window. A task requiring completion within 2 minutes should not sit in a queue for 20 minutes before running.

Upon intake, store `created_at`, `deadline_at`, and priority class. Consumers inspect deadlines before starting and before expensive steps. Expired tasks follow policy: drop safely, mark `expired`, move to DLQ, or ask upstream to resubmit.

Never silently drop messages carrying side effects or legal obligations. Maintain terminal states and audit trails so producers/clients know whether work expired.

### 5.4. Avoiding unbounded request waits

An API may wait briefly for a queue slot, but wait duration must remain shorter than the overall deadline. If a client times out at 5 seconds while the server holds the request for 60 seconds, the server wastes connections and workers on abandoned work.

Use async waits, cancellation propagation, and deadlines. When a client cancels, abort work only if business semantics allow—never abort already-committed transactions or tasks required for consistency.

## 6. Load shedding and protecting critical flows

When throttling, pausing, or autoscaling are insufficient, the system must decide which work gets priority and which gets delayed or rejected.

### 6.1. Priority classification

Example for an e-commerce platform:

| Work category | Illustrative priority | Overload policy |
|---|---|---|
| Transaction confirmation or order recording | Critical | Protect capacity; reject early if unable to process safely |
| Inventory sync affecting sellability | High | Guarantee minimum throughput; monitor age closely |
| Sending notification emails | Normal | Can be deferred within business limits |
| Generating reports and exports | Low | Pause, reduce concurrency, or reject new jobs |
| Non-urgent cache rebuilds | Low | Pause to yield capacity |

Never let low-priority jobs consume all workers or database connections needed by transactions. Use dedicated queues, separate worker pools, weighted fair scheduling, or priority quotas.

### 6.2. Fairness and preventing starvation

Strict priority scheduling can starve low-priority tasks indefinitely. Fairness policies include:

- Weighted fair queues.
- Minimum capacity quotas per tier.
- Aging: boosting priority as work waits longer.
- Per-tenant or per-producer ceilings.
- Round-robin across partitions or job groups.

Align policies with business needs. Short-deadline work may fit earliest-deadline-first; multi-tenant workloads may require fair-share quotas so one tenant cannot monopolize capacity.

### 6.3. Controlled load shedding

Load shedding can:

- Reject new non-essential jobs.
- Drop regenerable events or tasks past their useful deadlines.
- Reduce frequency of auxiliary updates.
- Pause batch jobs, exports, or enrichment pipelines.
- Trim non-essential replicas or processing steps if business permits.

Every shed task requires metrics, logs/audits, and recovery rules. Never silently drop messages after telling producers they succeeded. Durably accepted messages require terminal states, DLQs, or compensating flows.

## 7. Retries, timeouts, and circuit breakers in async pipelines

Retries help recover from transient failures, yet amplify overload when consumers slow down due to dependencies. Unbounded retries multiply call volume, tie up workers, and lengthen queues.

### 7.1. Bounded retries

Retry policies must define:

- Eligible error categories.
- Maximum attempts.
- Exponential backoff and jitter.
- Overall deadline.
- Idempotency keys or duplicate protections.
- Destination once retries exhaust.

Never infinitely retry permanent errors such as invalid schemas or denied permissions. Quarantine or DLQ those messages for investigation.

### 7.2. Backoff and jitter

Exponential backoff lengthens delays after consecutive failures:

~~~text
delay_n = min(max_delay, base_delay x 2^n) + jitter
~~~

Jitter spreads retry attempts so consumers do not flood recovering dependencies together. Cap total retry duration so messages do not exceed deadlines.

### 7.3. Circuit breakers

Circuit breakers stop consumers from calling failing or overly slow dependencies. When open, consumers can pause, defer messages, or apply business fallbacks. Once the dependency shows signs of recovery, the breaker lets probe requests verify health before fully reopening.

Breakers do not replace backpressure: they gate downstream calls, while queue backlogs and producer rates still require management. If breakers open while producers keep publishing endlessly, queues continue filling.

### 7.4. Dead-letter queues and poison messages

Messages failing repeatedly route to a dead-letter queue after max attempts. DLQs isolate bad messages from the main flow, requiring owners, alerts, retention, and replay procedures.

Before replaying a DLQ, confirm root causes are fixed, schemas match, messages remain valid, and operations are idempotent. Uncontrolled bulk replays trigger secondary load bursts.

## 8. Scaling consumers and autoscaling limits

Autoscaling adds processing capacity as backlogs grow, but works only when infrastructure resources exist and downstream can absorb extra load.

### 8.1. Autoscaling signals

Useful signals:

- Consumer lag or queue depth.
- Oldest message age.
- Arrival/completion rates.
- Consumer CPU/memory.
- Processing latency.
- In-flight counts and slot wait times.

Low CPU does not prove consumers have spare capacity if they are blocked on databases or concurrency limits. Conversely, high queue depth may reflect a burst that just ended; scaling too aggressively can shock downstream.

### 8.2. Scaling bounds

Define min/max replicas, scale-up rates, scale-down stabilization windows, and quotas. Calculate peak downstream load at max replicas:

~~~text
Maximum downstream concurrency =
    max consumer replicas x per-instance concurrency
~~~

If a database supports 200 concurrent queries, never configure 20 consumer instances at 30 queries each. Cap total concurrency or budget pools against database capacity.

### 8.3. Partitions and parallelism

On partitioned brokers, partition count caps parallelism per consumer group. Adding instances beyond partition count will not raise throughput. Changing partition counts can disrupt ordering or key distribution and requires prior review.

A single hot key can cause one partition to lag heavily while others stay nearly idle. Adding consumer instances cannot help if that partition processes sequentially. Revisit key design, partitioning, and work splitting.

### 8.4. Safe scale-down

When scaling down consumers, drain in-flight work, stop pulling new messages, and complete or release leases cleanly. Avoid killing processes with unacknowledged messages whenever possible. Verify shutdown timeouts, visibility timeouts, and rebalance behavior.

## 9. Backpressure and message processing guarantees

Load throttling must not break message semantics. When rejecting, pausing, or retrying, the system must still know how far messages were accepted, processed, or committed.

### 9.1. Acknowledging at the right time

Acking before side effects are durably stored loses work if a crash follows. Acking too late or improperly causes redelivery and duplicate processing.

Choose ACK semantics suited to broker and business needs. Under at-least-once delivery, consumers require idempotency or deduplication. When coordinating messages and databases, consider transactional outbox/inbox patterns or broker-supported transactions.

### 9.2. Idempotency

Messages can be redelivered after timeouts, rebalances, consumer crashes, or failed ACKs. Use event IDs or idempotency keys so reprocessing produces no duplicate side effects.

For example, a payment capture must never run twice simply because a consumer missed an ACK. Persist idempotency records durably with retention exceeding retry and replay windows.

### 9.3. Ordering

When ordering matters, backpressure and retries can let later messages overtake earlier ones or stall an entire partition. Define ordering scope: global, per-entity/key, or unordered.

Enforce ordering only where strictly needed. Global ordering limits throughput and worsens head-of-line blocking. For scoped keys, route matching keys to ordered lanes/partitions and design retries to preserve state integrity.

### 9.4. Expired messages

Messages can lose value after deadlines—such as UI refreshes, transient status notices, or rebuildable cache updates. Broker TTL/expiry can evict stale items, provided these are clearly separated from transactions or audit events that must never be dropped.

Log counts, work types, and reasons for expired messages; notify owners if thresholds breach. Never use queue TTLs to hide oversized backlogs without an explicit business decision.

## 10. Backpressure implementation examples

### 10.1. Producer sending only when capacity exists

Illustrative pseudocode for a producer bounding pending sends with a semaphore:

~~~text
onRequest(command):
    if command.deadline has passed:
        return EXPIRED

    permit = admission.acquire(timeout = 50 ms)
    if permit unavailable:
        return OVERLOADED with retry guidance

    try:
        result = broker.publish(command, deadline = command.deadline)
        if result is durable:
            return ACCEPTED with job_id
        else:
            return TEMPORARILY_UNAVAILABLE
    finally:
        admission.release(permit)
~~~

This caps concurrent publish calls. In production systems, separate API request permits from consumer slots; capping publishes alone does not replace queue bounds or downstream concurrency limits.

### 10.2. Consumer adjusting in-flight message counts

~~~text
while running:
    if downstream_is_healthy and queue_age < target:
        demand = min(free_worker_slots, configured_batch_limit)
        messages = broker.fetch(demand)
    else:
        broker.pause_fetch()
        wait_with_deadline_and_jitter()
        continue

    for message in messages:
        if message.deadline has passed:
            mark_expired_or_route_by_policy(message)
            acknowledge_if_terminal()
            continue

        process_with_timeout_and_idempotency(message)
        acknowledge_only_after_durable_completion()
~~~

This pseudocode shows the concept; real brokers differ in poll, credit, lease, visibility timeout, and pause/resume APIs. Always handle shutdowns, rebalances, cancellations, and already-fetched unprocessed messages.

### 10.3. Policy configuration example

~~~yaml
async_pipeline:
  name: order-notifications
  queue:
    max_messages: 50000
    max_bytes: 268435456
    target_oldest_age_seconds: 30
  consumer:
    min_replicas: 2
    max_replicas: 12
    max_in_flight_per_instance: 40
    batch_size: 20
    processing_timeout_seconds: 10
  admission:
    max_pending_publish_requests: 200
    wait_timeout_ms: 50
    overload_response: 503
  retry:
    max_attempts: 5
    base_delay_ms: 500
    max_delay_seconds: 60
    jitter: true
    dead_letter_after_max_attempts: true
  protection:
    pause_when_oldest_age_seconds: 60
    resume_when_oldest_age_seconds: 20
    downstream_concurrency_limit: 100
  ownership:
    service_owner: order-platform
    operations_oncall: messaging-oncall
~~~

This configuration is illustrative, not a broker-specific schema. Queue limits, concurrency, and timeouts must be sized from actual workloads, message sizes, dependency capacities, deadlines, and max replicas. Pause/resume thresholds include hysteresis to prevent flapping; define fallback behavior when metrics are missing or stale.

## 11. Practical example: slow order-processing consumer

Suppose checkout emits 1,800 order events/second during a promotion. The inventory consumer sustains 1,200 events/second. The payment consumer depends on a provider experiencing rising latency, dropping throughput to 600 events/second. Notifications can tolerate extra delay since they do not block transaction confirmation.

**Detection:** queue depth and oldest message age rise; completion rate trails arrival rate; payment timeouts and retries increase. Dashboards break down metrics by consumer group, partition, dependency, and priority.

**Load limiting:** checkout admission control checks capacity before admitting non-essential tasks. Producers receive 503 or 429 with retry guidance when limits hit; durably accepted transactions receive job IDs for status tracking.

**Dependency protection:** the payment consumer trips its circuit breaker on provider errors, throttles fetching, and caps in-flight requests. Retries use backoff and jitter strictly for transient faults. Operators avoid adding payment consumer replicas because the provider is the bottleneck.

**Prioritization:** inventory and order state maintain minimum guaranteed capacity; notifications and reporting jobs are deferred. Fairness quotas prevent any single tenant from monopolizing queues.

**Recovery:** once the provider stabilizes, consumers resume gradually, increase concurrency within headroom, and monitor oldest age. The DLQ is triaged separately after resolving root causes. The queue returns to normal only when age, lag, completion rate, and error rates recover to targets.

This shows how backpressure coordinates producers, brokers, consumers, and dependencies. Scaling consumers before dependencies have headroom can worsen incidents.

## 12. Observing and alerting on backpressure

Backpressure needs dedicated telemetry so operations teams know why throttling is active and whether users or business flows are impacted.

### 12.1. Metrics to monitor

| Category | Metric | Operational question |
|---|---|---|
| Inflow | Producer arrival rate, publish success/reject | Is incoming load spiking abnormally? |
| Queue | Depth, bytes, utilization, oldest age | Are backlogs within bounds and deadlines? |
| Consumer | Completion rate, processing latency, in-flight count | Are consumers keeping pace and holding free slots? |
| Lag | Consumer lag per group/partition | Which consumer or partition is bottlenecked? |
| Retry | Retry rate, attempt distribution, DLQ count | Are transient errors amplifying into retry storms? |
| Dependency | Latency, timeouts, connection pools, quotas | Which downstream slows consumers down? |
| Admission | Accepted, delayed, rejected, overload responses | How much work is the system turning away? |
| Fairness | Queue/throughput per tenant and priority | Is one tier starving others or hogging capacity? |
| Recovery | Drain rate, estimated drain time, backlog age | Once load drops, how long until full recovery? |

Monitor both message counts and bytes. Variable payload sizes can fill memory or disk before message-count thresholds trigger.

### 12.2. Impact- and deadline-based alerts

Alerts should trigger when:

- Oldest message age nears business SLAs or deadlines.
- Arrival rate stays above completion rate persistently.
- Queue bytes or utilization near limits.
- Consumer lag rises steadily on critical partitions/groups.
- Rejection or delayed-job rates climb enough to affect users.
- Retries/DLQs rise without processing progress.
- Dependency saturation forces consumer throttling.
- Estimated drain time exceeds acceptable recovery windows.

High queue depth alone may not warrant a page if backlogs are draining and age stays low. Conversely, shallow queues with critical jobs past deadlines can still be severe incidents.

### 12.3. Pipeline and priority dashboards

Dashboards should plot arrival/completion rates, queue age, lag, in-flight work, retries, and DLQs by consumer group, partition, tenant tier, and priority. Time-to-queue-full forecasts can help, provided assumptions and confidence bounds are shown.

Avoid high-cardinality labels like message IDs. Use trace/correlation IDs in logs or traces for per-item investigations.

## 13. Runbook for backlogs exceeding thresholds

Runbooks must help on-call locate bottlenecks, throttle load, and drain backlogs in a safe order.

### Step 1: Determine scope

Identify affected queues, consumer groups, partitions, priorities, tenants, and start times. Check oldest age, arrival rate, completion rate, queue bytes, and in-flight counts.

### Step 2: Locate the bottleneck

Compare processing latency against dependency latency. Check CPU/memory, worker pools, connection pools, broker throttling, partition skew, retries, and DLQs. Never assume consumers need more replicas while dependencies are saturated.

### Step 3: Protect critical flows

Slow down or pause low-priority jobs, enforce quotas or rate limits, pause non-essential consumer groups, and reserve capacity for critical flows. If APIs receive excessive traffic, engage approved admission control.

### Step 4: Relieve dependency pressure

Lower concurrency, open circuit breakers, or widen backoff. Never increase retries or worker counts before downstream recovers. Confirm changes do not introduce data errors or break ordering.

### Step 5: Recover consumers

Fix dependencies, quotas, credentials, configs, or consumer bugs. Resume a small group first, verify completion and error rates, then expand.

### Step 6: Drain backlog under control

Estimate drain time, respect downstream caps, and watch oldest age and deadlines. Handle expired, duplicate, or DLQ messages per business rules. Never replay entire backlogs simultaneously.

### Step 7: Verify and close the incident

Close only once queue age and lag return to targets, completion rates stabilize, retries/DLQs are controlled, user flows recover, and no critical messages are left behind. Document root causes, impact, shedding decisions, and preventive actions.

## 14. Pre-production backpressure testing

Bounded queues alone do not prove backpressure works. Drive load past processing capacity and verify signals propagate upstream, resource usage stays bounded, and the system recovers cleanly.

### 14.1. Test scenarios

| Scenario | How to induce | What to verify |
|---|---|---|
| Short burst | Spike producer rate briefly | Queue absorbs burst and drains within target time |
| Sustained overload | Hold arrival rate above completion rate | Backpressure/admission control activates before queue fills |
| Consumer slowdown | Inject processing latency or cut workers | Producers throttle or requests reject gracefully |
| Dependency outage | Slow/fail a dependency in test | Circuit breakers, timeouts, and retries avoid storms |
| Queue full | Hit queue capacity limits | Clear overload status returned; zero silent data loss |
| Hot partition | Send high traffic to one key | Impact stays scoped; fairness/isolation protects other traffic |
| Priority contention | Flood low-priority queues | Critical flows maintain guaranteed capacity |
| Slow recovery | Ramp down load or restore dependency | Drain rate, oldest age, and error rates recover smoothly |

### 14.2. Verification checklist

- Were messages rejected cleanly without corrupting state?
- Did producer/API memory and connection pools stay bounded?
- Did consumers respect dependency concurrency caps?
- Were critical tasks prioritized over low-priority tasks?
- Did expired messages follow business policies?
- Did redeliveries avoid duplicate side effects?
- Did alerts and dashboards display accurate backlog and age signals?

Never run destructive overload drills directly against production without explicit authorization, blast-radius caps, and rollback plans.

## 15. Evidence for Operational Readiness Review

ORR requires proof that asynchronous pipelines protect themselves and dependencies when processors fall behind.

### 15.1. Evidence package

| Artifact | Contents |
|---|---|
| Flow inventory | Producers, queues/topics, consumers, priorities, and dependencies |
| Capacity model | Arrival rate, sustainable completion rate, payload size, and headroom |
| Queue & admission policy | Count/byte bounds, oldest age target, timeouts, and 429/503 rules |
| Concurrency & scaling | Per-instance caps, max replicas, downstream budgets, and partition limits |
| Backpressure design | Pull/credit/throttling/pause/load-shedding mechanics and priority tiers |
| Retry & DLQ policy | Classification, backoff/jitter, max attempts, DLQ owners, and replay procedures |
| Deadline & expiry policy | Deadlines, TTLs, expired-message outcomes, and audit trails |
| Observability | Dashboards and alerts for age, lag, growth rate, bytes, retries, and admissions |
| Test report | Overload, dependency outage, hot-key, queue-full, and drain-time results |
| Runbook & ownership | Triage, throttling, draining, escalation, and authorized operators |

### 15.2. Readiness checklist

- [ ] Producers, consumers, brokers, and dependencies are mapped per flow.
- [ ] Workload models cover normal, peak, and sustained loads.
- [ ] Arrival rates, completion rates, processing latencies, and payload sizes are measured.
- [ ] Queues enforce count/byte limits and oldest age targets.
- [ ] Admission control or producer/consumer flow control is implemented.
- [ ] Global concurrency limits align with dependency capacities.
- [ ] APIs distinguish accepted, delayed, rejected, and job status states.
- [ ] Client retries enforce backoff, jitter, deadlines, and attempt caps.
- [ ] DLQs, poison-message policies, and replay procedures exist.
- [ ] Priorities, tenant quotas, and fairness rules are defined.
- [ ] Job expiration and past-deadline handling policies are documented.
- [ ] Metrics/alerts cover queue age, lag, rates, bytes, retries, DLQs, and drain time.
- [ ] Sustained overload, dependency slowdown, and queue-full scenarios are tested.
- [ ] Pause/resume, consumer restarts, and recovery replays are tested.
- [ ] Runbooks, owners, and escalations for threshold breaches are clear.

If a service cannot prove it rejects or throttles load when consumers lag, log this as a readiness risk. Large queues or autoscaling are not substitutes for backpressure.

## 16. Common mistakes

- **Unbounded queue growth:** delays failures until memory/disk exhausts. Cap count/bytes and oldest age.
- **Watching only queue depth:** misses aged messages, oversized payloads, or stalled partitions. Track age, bytes, and lag by group/partition.
- **Unbounded consumer autoscaling:** overloads databases or providers. Cap concurrency against downstream capacities.
- **Immediate retries:** sparks retry storms during dependency outages. Use backoff, jitter, and max attempts.
- **Acking before durable processing:** drops work on consumer crashes. Align ACKs with semantics and idempotency.
- **Holding requests indefinitely:** ties up connections and workers after clients time out. Enforce deadlines and bounded waits.
- **Rejecting without retry guidance:** causes client retry storms or lost work. Return explicit errors and retry instructions.
- **Un-audited load shedding:** drops work invisibly. Track, classify, and notify owners.
- **Strict priority without fairness:** starves low-priority work. Apply fairness, minimum quotas, or aging.
- **Pausing consumers without throttling producers:** keeps growing broker backlogs. Pair with admission control or producer throttling.
- **Ignoring partition skew:** adding replicas does not speed up a hot partition. Measure per-partition lag and revisit key design.
- **Replaying entire backlogs at once:** triggers secondary overloads. Drain in batches within downstream limits.
- **Mistaking autoscaling for backpressure:** scaling only adds capacity when resources exist; it does not regulate or reject excess load.
- **Omitting deadlines:** expired tasks waste capacity. Enforce business expiry and terminal states.

Backpressure succeeds when systems measure the gap between incoming load and processing capacity, keep queues bounded, propagate throttling upstream, and protect shared dependencies. When admission control, bounded queues, concurrency limits, capped retries, fairness, and load shedding operate together around business deadlines, services absorb bursts without turning overload into unbounded backlogs. Evidence from overload tests, dashboards, runbooks, and owners gives ORR confidence that asynchronous pipelines can operate and recover safely when processors fall behind.
