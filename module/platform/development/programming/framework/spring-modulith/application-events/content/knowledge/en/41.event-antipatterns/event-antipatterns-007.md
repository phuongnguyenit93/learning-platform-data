# Unbounded Retries

*Recognizing and eliminating infinite retry loops in application event flows*

Retries help a system recover when an operation fails transiently. However, if a consumer automatically retries forever with no limits on attempts, elapsed time, rate, or stopping conditions, retries can turn a small failure into a widespread outage. A listener unable to process a poison payload will repeatedly receive the same event; an overloaded database will have to serve even more attempts; an old publication can consume resources and push newer events behind.

**Unbounded retries** is an anti-pattern in which an event is retried infinitely or nearly infinitely without a retry budget, processing deadline, error classification, or clear exit path. Systems often confuse "do not drop events" with "must keep retrying forever." Reliability requires both the ability to recover and the ability to terminate a failing execution in an observable, investigable, and actionable way.

## 1. Why infinite retries are dangerous

Suppose a billing module listener receives OrderCompleted and writes an invoice. The database suffers a connection outage for 10 minutes. If the listener retries immediately, every failure generates yet another database call. When the database begins recovering, thousands of concurrent retries keep contending for connections, locks, and CPU. The originally failing dependency therefore struggles even harder to return to normal.

Infinite retries create several risks:

- **Retry amplification:** a single incoming event generates dozens or thousands of dependency calls.
- **Resource exhaustion:** threads, connections, heap, queues, and storage get consumed by work that cannot finish.
- **Poison message loop:** a payload with an invalid schema or invariant violation is redelivered endlessly even though it can never self-heal.
- **Starvation:** newer or high-priority events wait behind a group of old failing events.
- **Duplicate side effects:** an attempt committed partially without recording completion; retries repeat the effect.
- **Rising costs:** brokers, databases, and external services bear unnecessary load, potentially incurring quota exhaustion or per-request charges.
- **Loss of observability:** excessive repeated error logs bury root causes and make alerts noisy.
- **Harder deployments and recovery:** unbounded backlogs make draining, cutovers, or rollbacks unpredictable.

Retry is a recovery mechanism, not proof that an operation will eventually succeed.

## 2. Distinguishing transient errors from non-retryable errors

Not every exception can be resolved by trying again. Before designing a policy, classify errors by their ability to self-recover:

| Error category | Examples | Appropriate action |
|---|---|---|
| Transient | Brief timeout, connection reset, broker leader election | Retry with backoff and limits |
| Overload | HTTP 429, pool exhaustion, database throttling | Slow down, honor Retry-After, retry within budget |
| Dependency outage | Database or external service unavailable | Circuit breaker, backoff, cap total elapsed time |
| Data/contract | Malformed JSON, unsupported schema version, missing required field | Quarantine or DLQ to fix data/contract |
| Business | Aggregate not in allowed state, missing reference | Handle as business outcome or mark failed with reason |
| Configuration/auth | Expired credentials, ACL denial, wrong destination | Stop retrying fast, alert, and fix configuration |
| Programming bug | Unexpected null, broken invariant | Break the loop, record error, and fix code |

A timeout may be transient, yet retries still need limits because the dependency might not recover within the application's waiting window. A 401/403 or invalid schema error generally will not disappear after a few seconds. Classify by error code, exception type, and business context rather than catching every exception and retrying them all identically.

## 3. Unbounded retries vs. controlled retries

Controlled retries enforce at least four limits:

1. **Maximum attempts:** the maximum number of tries for an event or processing step.
2. **Maximum elapsed time:** the total maximum duration allowed for retries.
3. **Retry rate/budget:** the number of retries allowed within a time window or as a ratio of normal traffic.
4. **Terminal state:** the final state once the budget is exhausted, such as FAILED, QUARANTINED, or DEAD_LETTERED.

For example, a listener may retry up to five times over 15 minutes with increasing wait intervals. Afterward, the event moves to a failure handling flow for operator inspection. Numbers must be grounded in SLOs and dependency recovery behavior rather than applying one blanket configuration to every event.

Capping attempts does not mean deleting the event when retries run out. The event must be retained alongside its failure reason, attempt count, last timestamp, and recovery path. A terminal state can be handled manually or replayed once the root cause is fixed.

## 4. Exponential backoff and jitter

Immediate retries often inflict peak load right when a dependency is failing. Exponential backoff increases the wait interval after each failure. An illustrative formula:

    delay(n) = min(maxDelay, initialDelay × multiplier^(n - 1))

Where n is the attempt number. For instance, an initial delay of 1 second, multiplier of 2, and max delay of 1 minute produce intervals of 1, 2, 4, 8, 16, 32, and then 60 seconds.

If every consumer uses the exact same retry schedule, they can wake up together and trigger a fresh load spike. Jitter adds randomness to the wait interval to spread attempts out:

    actualDelay = random(0, calculatedDelay)

Or use full jitter/equal jitter per the retry library's policy. When a dependency returns Retry-After, consider honoring that interval within the overall retry budget.

Backoff does not replace maximum attempts or maximum elapsed time. A progressively increasing retry schedule with no stopping point is still an infinite retry.

## 5. Retry budgets and capping total load

A retry budget bounds the extra load generated by failures. A system can permit retries up to a set percentage of successful requests or cap retries per minute. When the budget is depleted, the system pauses new retries or transitions events to a waiting-for-recovery state.

Examples:

- At most 4 retries per event.
- Do not retry beyond 10 minutes from the first attempt.
- At most 100 retries per minute for a given dependency.
- When error rates cross a threshold, open the circuit breaker and throttle consumer rate.
- Do not concurrently retry the same event while another attempt still holds a lease.

Budgets should be partitioned by dependency or listener group. If an external reporting API is down, retries from the reporting module should not exhaust resources reserved for the payments module. Use bulkheads, rate limiters, and concurrency limits to isolate load.

## 6. Bounded retry example in Spring

With Spring Retry or the application's chosen retry mechanism, configuration must specify both attempt limits and backoff. Conceptual annotation example:

    @Retryable(
        retryFor = TransientDataAccessException.class,
        maxAttempts = 4,
        backoff = @Backoff(
            delay = 1_000,
            multiplier = 2.0,
            maxDelay = 10_000,
            random = true
        )
    )
    public void updateProjection(OrderCompleted event) {
        projectionRepository.apply(event);
    }

This is an example for Spring Retry; use the exact dependencies, imports, and library version of your project. Retry only exceptions identified as transient. Do not default retryFor to Exception.class, as validation, schema, and programming errors would also be retried.

Once attempts are exhausted, you can use a recovery callback or let the exception propagate so the publication handling layer records the failure. A recovery callback should not merely swallow the error and return normally if side effects did not complete; doing so can cause the system to mark the listener as successful.

## 7. Do not write custom retry loops with no exit

A loop like the following is an anti-pattern:

    while (true) {
        try {
            dependency.call();
            break;
        } catch (Exception ex) {
            log.warn("Call failed; retrying", ex);
        }
    }

The loop has no delay, attempt limit, deadline, or error classification. It can block a thread indefinitely, generate a log storm, and keep hammering an overloaded dependency.

If manual retrying is required, use an abstraction with explicit bounds:

    for (int attempt = 1; attempt <= maxAttempts; attempt++) {
        try {
            return dependency.call();
        } catch (TransientDependencyException ex) {
            if (attempt == maxAttempts || deadlineExceeded()) {
                throw ex;
            }
            sleep(backoffWithJitter(attempt));
        }
    }

This example only illustrates structure. In asynchronous applications, avoid keeping a listener thread sleeping for long periods between retries; schedule retries via a scheduler, retry topic, or appropriate broker mechanism. If thread sleep is used, account for thread hold time and shutdown behavior.

## 8. Retries in Spring Modulith listeners

In Spring Modulith, @ApplicationModuleListener is commonly used for asynchronous listeners running after the publisher's transaction commits and in their own transaction. The Event Publication Registry tracks publications to deliver and helps detect incomplete publications.

When a listener throws an exception, the listener's transaction can roll back and the publication is not marked completed according to registry mechanics. This aids recovery, but it does not mean the framework automatically supplies an infinite retry policy or a bounded retry policy suited to every application.

The application must decide:

- Which listener exceptions are retried automatically and at which layer.
- Whether retries run in-process, via a scheduler, or through a broker.
- Maximum attempts, wait intervals, and total elapsed time.
- Where budget-exhausted publications are stored and who owns handling them.
- How resubmission of old publications is rate-limited.
- Whether handlers are idempotent when side effects committed before completion was recorded.

Do not catch an exception and log it as if handling succeeded. If the error has not been resolved, let the transaction fail or transition to an error state through a clearly tracked workflow.

## 9. Incomplete registry entries are not a reason to retry forever

The Event Publication Registry records delivery state for publications targeting transactional listeners or externalization targets. An incomplete publication can result from a listener failure, process shutdown, or unavailable dependency. Resubmission may be appropriate once the root cause is resolved.

Do not run a scheduler that scans incomplete publications and resubmits all of them unconditionally on every tick. That creates an operational infinite retry loop, even if the listener itself performs no internal retries.

A recovery workflow must:

1. Select publications by age, listener/target, and error category.
2. Check attempt count and most recent failure timestamp.
3. Exclude permanent errors or invalid payloads from automatic retries.
4. Confirm the dependency has recovered.
5. Limit batch size and resubmission rate.
6. Enforce a retry budget and next wait interval.
7. Move budget-exhausted publications to an intervention-required state.
8. Monitor outcomes and avoid repeating resubmissions when conditions have not changed.

The registry does not replace a distributed scheduler or retry budget on its own. If multiple application instances run recovery jobs, a lease, lock, or coordination mechanism is needed to avoid concurrently resubmitting the same publication.

## 10. Broker retries: RabbitMQ

With RabbitMQ, NACK/reject can requeue a message or route it to a dead-letter exchange depending on flags and queue configuration. Immediate requeueing when a listener consistently fails causes the message to be redelivered nonstop, creating a hot loop.

Common measures:

- Use retry queues or delayed message patterns to introduce a delay between attempts.
- Track delivery/attempt counts in application-managed headers or metadata.
- Cap retry attempts and route messages exceeding the limit to a DLQ.
- Configure dead-letter exchanges and queues with retention, access controls, and alerts.
- Monitor redelivery counts, unacknowledged messages, and queue age.
- Avoid immediate NACK requeue for errors that cannot self-heal.

Do not rely solely on the redelivered flag as a durable retry counter across every topology. If messages are republished through retry queues or multiple exchanges, transport metadata can change. Use standardized retry headers/records and test against the actual topology.

## 11. Broker retries: Kafka

Kafka typically handles retries by withholding offset commits for incomplete records, using an error handler/retry topic, or routing failed records to a dead-letter topic. If a consumer repeatedly rereads the same offset with no backoff or escape hatch, the partition stalls and subsequent records are blocked.

Key aspects to define:

- Offsets advance only past contiguously succeeded records within each partition.
- Retry topics must preserve event ID, original topic/partition/offset, and attempt metadata.
- Retry timing must align with business ordering requirements; moving retries to another topic can alter relative order.
- Records exhausting their retry budget must go to a DLT/quarantine so the main partition can advance per policy.
- Replaying from a DLT must preserve original identifiers and maintain idempotency.

Do not commit an offset before side effects are durable solely to avoid stalling a partition. If later records must keep flowing, design explicit retry topics or stream-splitting mechanisms while understanding ordering trade-offs.

## 12. Dead-letter and quarantine as controlled exits

A dead-letter queue/topic (DLQ/DLT) or quarantine stores messages that cannot continue automatic retries. It is not a trash bin; it is an isolation area for investigation, data repair, or controlled replay.

A quarantine record should contain:

- Event ID, event type, and schema version.
- Failing consumer/listener or destination.
- Attempt count, first failure timestamp, and latest failure timestamp.
- Error category and sanitized error message stripped of sensitive data.
- Source details such as topic/partition/offset or exchange/queue where applicable.
- Correlation ID and relevant tracing identifiers.
- Manual handling status and assigned owner.

Do not send messages to a DLQ and forget them. Set alerts on message count and age, establish a triage workflow, restrict replay permissions, and define retention. Before replaying, fix the root cause and confirm handlers are idempotent.

## 13. Idempotency remains necessary even with bounded retries

Bounded retries do not eliminate duplicates. A listener may update the database successfully, only for the application to stop before the publication registry or broker records completion. The next delivery will process the same event again.

Measures:

- Keep eventId stable across every retry and resubmission.
- Store an inbox keyed by consumerName and eventId with a unique constraint.
- Update the inbox and read model in the same transaction.
- Use idempotency keys on external APIs if supported by the target service.
- Use aggregate sequence/version to detect stale or out-of-order events.
- Do not generate a new event ID when republishing the same historical fact.

For irreversible side effects such as charging money, issuing refunds, or sending notifications, query target system state before retrying whenever the prior call's outcome is ambiguous.

## 14. Circuit breakers and backpressure working with retries

Retries and circuit breakers solve different problems. Retries attempt an operation again after failure; a circuit breaker temporarily stops calling a dependency when error rates or timeouts breach a threshold. Backpressure and rate limiting reduce incoming work when the system is overloaded.

A coordinated policy:

1. Brief retries with backoff for transient errors.
2. When the dependency continues failing, the circuit breaker opens and rejects new calls for an interval.
3. Listeners do not block threads or connections during long waits; events are scheduled for retry or moved to a waiting state.
4. When the circuit enters half-open, allow only a small number of probe requests.
5. As the dependency recovers, gradually ramp concurrency and backlog drain rate.

Do not configure retries at every layer without calculating total attempts. If the HTTP client retries 3 times, the service retries 4 times, and the broker retries 5 times, a single event can generate dozens of downstream calls. Designate one primary layer responsible for retries and bound the total cross-layer retry budget.

## 15. Observing retries and detecting infinite loops

Metrics and logs should show whether events are making progress or merely looping:

- Retry attempts by listener, event type, and dependency.
- Count of events exhausting their retry budget or routed to DLQ.
- Age of the oldest incomplete publication.
- Delivery/redelivery counts and skipped duplicates.
- Interval between retries and total elapsed time.
- Retry success rate vs. retry failure rate.
- Circuit breaker state, dependency latency, and connection pool utilization.
- Queue depth, consumer lag, and completion throughput.

Alert when attempt counts exceed thresholds, an event persists too long, retry rates spike, DLQs grow, or backlogs fail to drain. Do not use eventId as a metric tag due to high cardinality; place IDs in controlled logs to investigate specific events.

Logs should include retry attempt, next retry time, error category, consumer/listener, event ID, and correlation ID. Avoid logging full payloads, credentials, or personal data.

## 16. Runbook when retries spike abnormally

When retry rates climb or publication backlogs linger:

1. Identify affected listeners, destinations, and dependencies.
2. Compare event rate, completion rate, backlog age, and retry rate.
3. Classify errors as transient, overload, data, business, or configuration.
4. Check for overlapping retry layers multiplying attempts.
5. Pause or throttle resubmissions if a dependency is overloaded.
6. Fix the root cause before re-enabling retries.
7. Move poison messages or unrecoverable errors to quarantine/DLQ.
8. Resubmit a small batch and observe completion and duplicates.
9. Ramp rate gradually once the dependency stabilizes.
10. Reconcile read models or side effects and document any events requiring manual handling.

Do not delete incomplete publications, purge queues, or raise retry limits indefinitely just to silence alerts. Those actions can lose event trails or amplify incidents.

## 17. Testing retry policies

Tests should verify both bounds and recovery capability:

1. Transient errors are retried the configured number of times and eventually succeed.
2. Permanent errors are not retried infinitely and transition to failure/quarantine states.
3. Exponential backoff and jitter stay within configured bounds.
4. Maximum elapsed time or retry budgets halt retries on schedule.
5. Circuit breakers open on sustained dependency failures and cut call volume.
6. Multi-layer retries do not multiply calls beyond the total budget.
7. RabbitMQ requeue/DLX or Kafka retry topic/DLT behavior works properly.
8. The publication registry retains incomplete publications and resubmits per policy.
9. Duplicates occurring after commit but before ACK/completion do not repeat side effects.
10. DLQs retain enough metadata for investigation and controlled replay.
11. Backlogs drain smoothly after dependency recovery without causing a retry storm.
12. Shutdowns or restarts between retries do not lose attempt/checkpoint state.

Retry tests should use controllable clocks/schedulers or short test delays. Avoid long wall-clock waits and do not rely on Thread.sleep as sole proof. For brokers, use integration tests or Testcontainers to verify redelivery, offsets, and dead-letter semantics.

## 18. Key takeaways

- Unbounded retries are an anti-pattern because they amplify incidents, tie up resources indefinitely, and make backlogs unrecoverable.
- Classify errors before retrying; schema, business, and configuration errors typically require quarantine or intervention.
- Define maximum attempts, maximum elapsed time, retry budgets, and terminal states.
- Use exponential backoff, jitter, respect Retry-After, and avoid concurrent retries of the same event.
- Never write infinite loops or catch every exception and blindly retry.
- Spring Modulith's Event Publication Registry helps track incomplete publications; resubmissions still require bounds and idempotency.
- Immediate RabbitMQ requeues and nonstop Kafka offset rereads can create hot loops; use appropriate retry queues/topics and DLQs/DLTs.
- Combine inbox/idempotency, circuit breakers, backpressure, metrics, and runbooks.
- DLQs/quarantines need owners, retention policies, alerts, and controlled replay procedures.

Reliable retries require bounds and an exit path. When errors are properly classified, attempt counts and total elapsed times are controlled, and unrecoverable events are isolated for handling, a Spring Modulith application can recover from transient failures without turning a degraded dependency into a larger outage.
