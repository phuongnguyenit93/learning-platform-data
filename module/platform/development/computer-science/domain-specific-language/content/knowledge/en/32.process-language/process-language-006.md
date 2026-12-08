# Retry and Compensation

## 1. Retry and compensation in process DSLs

A Domain-Specific Language (DSL) for processes typically describes workflow steps, state transition conditions, service calls, data operations, and step dependencies. When a process runs across multiple systems, a step can fail due to network disruption, service overload, timeouts, invalid data, or business errors. Some errors are only temporary and may succeed on retry; other operations have already completed when the process later fails, requiring the system to perform compensating actions.

**Retry** is a mechanism for re-executing an operation or process step after failure according to a defined policy. Retry is useful for transient errors such as connection resets, rate limits, or service unavailability. It requires limits on attempt count, wait intervals, and total duration to avoid amplifying load or looping forever.

**Compensation** is a business action executed to bring the system to an acceptable state after part of a process has produced changes that cannot be atomically rolled back. Compensation typically applies to distributed processes spanning multiple independent services or resources.

Travel booking process example:

~~~text
reserve_flight
      |
      v
reserve_hotel
      |
      v
charge_payment
      |
      v
send_confirmation
~~~

If `reserve_hotel` encounters a temporary network error, the process can retry. If `reserve_hotel` succeeds but `charge_payment` permanently fails, the system can cancel the hotel reservation and release the flight seat. Those cancellation operations are compensations.

Retry and compensation solve two different problems:

- Retry attempts to complete the current step after a recoverable error.
- Compensation handles the consequences of earlier succeeded steps when the overall process cannot proceed as planned.

A process DSL needs to express both mechanisms alongside timeouts, states, idempotency, resource limits, auditing, and error handling. Having only `retry` or `compensate` syntax without defining semantics can cause duplicate operations or out-of-order compensation.

## 2. Classifying errors before retrying

Not every error should be retried. The decision to retry must be based on the error category and the likelihood that the operation will succeed on the next attempt.

### 2.1. Transient errors

Transient errors may disappear after a period of time:

- Connection resets or temporary DNS errors.
- HTTP 429 due to rate limiting.
- HTTP 503 due to service overload or maintenance.
- Database deadlocks or transaction serialization conflicts.
- Temporarily unavailable resources.
- Leader election or failover errors in distributed systems.

These errors can usually be retried with backoff and jitter, while respecting signals from the target system.

### 2.2. Permanent errors

Permanent errors will generally not be fixed by repeating the same request:

- Input data violating schema.
- Missing required fields.
- Account does not exist.
- Caller lacks permission.
- Unsupported operation.
- Business state does not permit the transition.
- Invalid resource ID.

Retrying these errors wastes resources and can increase load. The process should transition to an error-handling branch or require data correction.

### 2.3. Unknown outcome errors

Some errors leave the caller unsure whether the operation succeeded. For instance, the client sends an order creation command, the server writes it successfully, but the response is lost. The caller sees a timeout even though the server completed the operation.

This is dangerous because retrying could create a second order. Idempotency keys, status lookups, or deduplication are required to determine the outcome.

### 2.4. Classification by error code

A DSL can allow declaring error categories:

~~~text
retry when error.kind in [NETWORK, RATE_LIMIT, TEMPORARY_UNAVAILABLE]
fail when error.kind in [VALIDATION, PERMISSION, NOT_FOUND]
~~~

This is illustrative syntax. In practice, use structured error types or error codes rather than matching message strings, as messages can change or be localized.

### 2.5. Error taxonomy

A stable taxonomy can distinguish:

| Error category | Example | Common behavior |
|---|---|---|
| Transient | Network reset, 503 | Bounded retry |
| Throttling | 429, quota exceeded | Respect `Retry-After`, backoff |
| Conflict | Optimistic lock conflict | Retry transaction if safe |
| Validation | Invalid data | Do not retry; return error |
| Authorization | Access denied | Do not retry unless permissions are intentionally updated |
| Not found | Resource does not exist | Usually no retry; may retry if eventual consistency is expected |
| Unknown outcome | Timeout after sending request | Look up status or idempotent retry |
| Business rejection | Insufficient limit | Follow business branch |

A "not found" error can be transient in an eventual consistency system, so classification must rely on service contracts and context rather than exception names alone.

## 3. Retry policy

A retry policy specifies when to retry, how many times, how long to wait, and when to stop.

### 3.1. Basic parameters

- **maxAttempts:** total number of executions, usually including the first attempt.
- **initialDelay:** wait duration before the first retry.
- **multiplier:** factor by which wait duration increases.
- **maxDelay:** cap on wait duration per retry.
- **jitter:** random variation to keep multiple clients from retrying together.
- **retryOn:** error categories eligible for retry.
- **retryBudget:** limit on total time or retry count.
- **timeout:** time limit for each execution attempt.
- **deadline:** latest point in time the overall step or workflow may continue.

### 3.2. Example policy

~~~text
retry_policy "network-retry" {
    max_attempts = 5
    initial_delay = 200ms
    multiplier = 2
    max_delay = 5s
    jitter = 0.2
    retry_on = [NETWORK, RATE_LIMIT, TEMPORARY_UNAVAILABLE]
}
~~~

If `max_attempts = 5` is defined as total executions, there will be one initial attempt and at most four retries. The DSL must document this convention because some libraries treat "max retries" as extra attempts after the first.

### 3.3. Unbounded retries

Infinite retries can hold workers, connections, and state indefinitely. In long-running workflows, durable wait states can avoid holding threads, yet deadlines, cancellation, or operational mechanisms are still needed to decide when to stop.

### 3.4. Per-step retry

Each task can have its own policy. A data-read step can retry many times with short delays; a payment step needs fewer attempts and strict idempotency.

### 3.5. Policy inheritance

A workflow can define a default policy and override it at the task level. Precedence rules must be clear:

1. Task-specific policy.
2. Group or scope policy.
3. Workflow default policy.

Do not silently merge two policies if the outcome is unpredictable. The compiler can warn when an override relaxes security or budget limits.

## 4. Backoff and jitter

If many clients retry immediately after a service outage, they can trigger a new traffic spike right when the service is vulnerable. Backoff and jitter spread retry attempts out over time.

### 4.1. Fixed delay

Each retry waits the same interval:

~~~text
attempt 1 -> fail
wait 1s
attempt 2 -> fail
wait 1s
attempt 3
~~~

Fixed delay is simple to understand, yet can cause multiple clients to synchronize retries at the same time.

### 4.2. Exponential backoff

Wait times grow exponentially:

\[
delay_n = \min(maxDelay,\ initialDelay \times multiplier^{n-1})
\]

For example, `initialDelay` 200 ms and `multiplier` 2 produce the sequence 200 ms, 400 ms, 800 ms, 1,600 ms before `maxDelay` caps it.

### 4.3. Jitter

Jitter adds randomness to wait times. Full jitter picks randomly between 0 and the backoff cap:

\[
delay_n = random(0,\ exponentialCap_n)
\]

Another variant multiplies wait time by a random factor around 1. Clearly define the algorithm and seed if simulations need to be reproducible.

### 4.4. Retry-After

Some services return a `Retry-After` header or metadata. Clients should honor that duration per the service contract while also enforcing internal deadlines and caps. Do not retry sooner than the server requests just because a local policy has a shorter delay.

### 4.5. Backoff does not replace rate limiting

Backoff paces attempts for a single request. A rate limiter controls overall request rate. High-load systems often need both.

## 5. Timeout, deadline, and retry budget

A retry policy cannot rely solely on attempt counts. An operation may take longer than expected, or combined retries may exceed the business deadline.

### 5.1. Per-attempt timeout

Per-attempt timeout limits the duration of a single call:

~~~text
task "fetch-profile" {
    timeout = 2s
    retry max_attempts = 4
}
~~~

### 5.2. Overall deadline

A deadline caps the entire process, including execution time and wait time:

~~~text
task "fetch-profile" {
    deadline = 10s
    retry max_attempts = 4
}
~~~

If total delays and execution time have exhausted the deadline, do not start a new attempt.

### 5.3. Retry budget

A retry budget caps the share of resources or time spent on retries. For example, within a window, total retries may not exceed a fixed ratio relative to original requests. Budgets prevent retry amplification during system-wide degradation.

### 5.4. Timeout ambiguity

A timeout does not prove the operation failed on the server. If the request could have been processed, the caller must treat the outcome as unknown until verified via lookup or an idempotency protocol.

### 5.5. Deadline propagation

Parent workflows should propagate remaining deadlines to child tasks. If every service sets an independent timeout unaware of the caller's deadline, total elapsed time can exceed expectations.

### 5.6. Cancellation

When a workflow is canceled, the scheduler must prevent new attempts, propagate cancellation to running tasks, and handle already completed steps per policy. Caller cancellation does not automatically undo side effects that already occurred.

## 6. Idempotency and retry safety

Idempotency is the property where executing the same operation multiple times with the same request identifier produces a business effect equivalent to executing it once.

### 6.1. Why idempotency is needed

Suppose a payment task sends a request to the payment service. The server creates the payment, but the response is lost. The workflow retries. If the server does not recognize the duplicate request, the customer could be charged twice.

### 6.2. Idempotency key

Each logical operation can carry a stable key:

~~~text
charge_payment {
    order_id = order.id
    amount = order.total
    idempotency_key = workflow.run_id + "/charge-payment"
}
~~~

The key must remain unchanged across attempts of the same logical operation. Generating a new key on every retry causes the server to treat them as distinct operations.

### 6.3. Server-side deduplication

The receiving service persists the idempotency key alongside the result or processing status. When an existing key arrives, the service returns the prior result or current in-progress status per contract.

### 6.4. Key scope and retention

Keys need a clear scope, such as tenant, operation, and workflow run. Retention of deduplication records must exceed the possible retry and replay window.

### 6.5. Idempotent PUT vs. non-idempotent POST

Some HTTP methods have idempotent semantics by specification, yet application APIs must still define concrete behavior. Never assume every POST is unretryable or every PUT is safe if an implementation has secondary side effects.

### 6.6. Read-after-timeout

If a service supports querying by operation ID, the workflow can check status before resending:

1. Send request with an operation ID.
2. On timeout, query operation status.
3. If already succeeded, continue.
4. If certainly not executed, retry.
5. If still processing, wait or re-query with backoff.

## 7. Retry amplification and retry storms

Retries can worsen an outage if multiple layers retry simultaneously.

### 7.1. Nested retries

Suppose the client retries 3 times, the service gateway retries 3 times, and the database driver retries 3 times. One logical operation can generate up to 27 calls at the bottom layer, depending on counting and layer coordination.

### 7.2. Retry storm

When a service recovers, thousands of clients may retry at once. That synchronized wave can overload the service again.

### 7.3. Single layer responsible for retries

Designate which layer owns the retry policy for an operation. Lower layers may perform very narrow internal error retries, yet must coordinate budgets and avoid unpredictable call multiplication.

### 7.4. Circuit breaker

A circuit breaker temporarily stops sending requests to a dependency experiencing high error rates:

- Closed: requests are allowed through.
- Open: requests fail fast for a period of time.
- Half-open: allows a limited number of probes to test recovery.

Circuit breakers and retries complement each other. Retries handle transient per-request errors; circuit breakers stop the system from loading a failing dependency.

### 7.5. Bulkhead

Bulkheads isolate resources allocated to each dependency or task group. When one dependency slows down, it cannot exhaust all workers or connections of the entire workflow.

### 7.6. Load shedding

When overloaded, systems can reject some requests early rather than accepting everything and retrying endlessly. A process DSL can describe fallback branches or deferred states.

## 8. Retries in process DSLs

A process DSL can attach retry policies to tasks or activities.

### 8.1. Retry block

~~~text
task "load-customer" {
    retry {
        max_attempts = 4
        backoff = exponential(
            initial = 200ms,
            multiplier = 2,
            max = 3s
        )
        jitter = full
        on = [NETWORK, TEMPORARY_UNAVAILABLE]
    }

    execute customer_service.load(customer_id)
}
~~~

### 8.2. Per-error retry rules

~~~text
retry_policy {
    when RATE_LIMIT:
        max_attempts = 6
        respect_retry_after = true

    when NETWORK:
        max_attempts = 4
        backoff = exponential(100ms, 2, 2s)

    otherwise:
        do_not_retry
}
~~~

### 8.3. Retry and error branches

~~~text
task "reserve-inventory" {
    retry policy "inventory-retry"

    on_exhausted {
        transition to "inventory-unavailable"
    }
}
~~~

When retries are exhausted, the workflow must transition to an error state, fallback, compensation, or wait for intervention. Never let a task vanish from its active state.

### 8.4. Retry condition

Retry conditions can inspect error type, status code, attempt number, or structured metadata. Do not write expressions relying on arbitrary message strings.

### 8.5. Retry callbacks

Some systems need callbacks before or after attempts to record metrics or update traces. Callbacks should not create unintended repeating business side effects.

### 8.6. Workflow-level retry

Retrying an entire workflow can re-run tasks that already succeeded. If a workflow contains side effects, checkpoints and idempotency are required to avoid re-executing unnecessary operations.

## 9. Compensation: concept and purpose

In distributed processes, not every step runs inside a single database transaction. One step may create a booking in service A, the next an invoice in service B, and another a payment request in service C. If the last step fails, a local rollback command cannot undo all systems.

**Compensation** is a new business action aimed at mitigating or reversing the effect of an earlier step.

Examples:

| Executed step | Possible compensation |
|---|---|
| Reserve flight seat | Cancel reservation |
| Book hotel room | Cancel booking |
| Charge money | Refund |
| Create order | Cancel order or mark cancelled |
| Grant temporary access | Revoke access |
| Provision cloud resource | Delete or mark for cleanup |

Compensation does not always restore the exact original state. For instance, refunds may incur fees, ticket cancellations may carry penalties, and a sent email cannot be recalled from a recipient's inbox.

### 9.1. Business compensation

Compensation reflects business rules. Actions can be cancellation, refund, credit issuance, notification, or escalation to manual processing.

### 9.2. Technical rollback

Rollback usually restores state inside a transaction or system with an undo mechanism. Compensation is typically a new operation that can itself fail and require separate retries.

### 9.3. Forward recovery and backward recovery

- **Forward recovery:** continue driving the process to success via retries or alternative paths.
- **Backward recovery:** execute compensation to return the business to an acceptable state when continuing is impossible.

A workflow can combine both. For example, retry a payment request on network errors, but if payment is permanently declined, cancel prior reservations.

## 10. Saga pattern

A saga is a design pattern for distributed transactions in which a long-running process is split into local transactions. Each local transaction can have a corresponding compensation.

Example:

~~~text
T1: Reserve Flight
       |
       v
T2: Reserve Hotel
       |
       v
T3: Charge Payment
       |
       v
T4: Confirm Trip

If T3 fails:
C2: Cancel Hotel
       |
       v
C1: Cancel Flight
~~~

In this example, compensation runs in reverse order of completed steps to unwind dependencies. However, actual ordering must follow business semantics; not every compensation requires simple reversal.

### 10.1. Local transaction

Each saga step executes within the transaction boundary of the service owning the data. For instance, the inventory service creates its reservation and records its state.

### 10.2. Compensation

Each step can declare a compensation. The compensation needs enough data to identify the created object, such as `reservationId` or `paymentId`.

### 10.3. Saga state

The orchestrator persists step states, results, correlation IDs, and pending compensations. State must be durable if workflows can span restarts.

### 10.4. No global atomic commit

A saga does not turn multiple services into a single ACID transaction. While a saga runs, intermediate states can be observed. The system must tolerate or hide intermediate states according to business needs.

### 10.5. Eventual consistency

After a saga completes or compensates, services converge toward eventual consistency. While processing, some read models may reflect intermediate states.

## 11. Orchestration and choreography

Sagas can be coordinated in two primary ways.

### 11.1. Orchestration

A central orchestrator decides the next step, records state, and invokes participants:

~~~text
             Orchestrator
             /    |    \
            v     v     v
         Flight Hotel Payment
~~~

Pros:

- Process flow is expressed centrally.
- Overall state is easy to observe.
- Centralized handling of timeouts, retries, and compensation.
- Fits declarative process DSLs well.

Cons:

- The orchestrator becomes critical infrastructure requiring high availability.
- Coordination logic can grow complex.
- Versioning of running workflows must be managed.

### 11.2. Choreography

Services emit and consume events, each deciding its next action:

~~~text
OrderCreated
    |
    v
InventoryReserved
    |
    v
PaymentRequested
    |
    v
PaymentCompleted
~~~

Pros:

- Services have low direct coupling to an orchestrator.
- Scales naturally with events.
- Fits event-driven architectures.

Cons:

- Hard to visualize the overall flow when there are many events and subscribers.
- Hard to track retries, duplicates, and cross-service compensation.
- Requires very clear correlation and event contracts.

### 11.3. Hybrid

Some systems use an orchestrator for key decisions and event choreography for notifications or read-model updates.

### 11.4. Choosing a model

If a process has complex branching, timeouts, and compensation, orchestration usually expresses semantics more clearly. If independent services react to events without needing centralized control flow, choreography can be suitable.

## 12. Defining compensation in a DSL

A DSL can declare compensating actions right next to tasks that create side effects.

### 12.1. Compensation block

~~~text
task "reserve-hotel" {
    execute hotel.reserve(trip.hotel)

    compensate {
        hotel.cancel(result.reservation_id)
    }
}
~~~

### 12.2. Persisting results needed for compensation

Compensation often needs an ID or token returned from the original operation. The workflow engine must persist results durably so compensation can execute after restarts.

### 12.3. State-based compensation

Do not run compensation if the original operation produced no side effect. The DSL or runtime must know whether a task succeeded, failed before commit, or has an unknown outcome.

### 12.4. Conditional compensation

~~~text
compensate when reservation.status == CONFIRMED {
    hotel.cancel(reservation.id)
}
~~~

Conditions must rely on trustworthy state. If status is unknown due to a timeout, query the service before deciding.

### 12.5. Compensation registration

Some engines register compensation only after a local transaction succeeds. If a task has not finished, its compensation is not pushed onto the stack. For unknown outcomes, the engine needs a reconciliation step to determine whether to register it.

### 12.6. Compensation scope

Compensation can be declared per task, scope, or workflow. Prefer specific actions tied directly to side effects to keep the link between effect-producing steps and compensations clear.

## 13. Ordering and dependencies of compensation

In sequential sagas, compensations usually execute in reverse order of completed local transactions.

~~~text
Forward:
T1 -> T2 -> T3 -> T4

Compensation:
C3 -> C2 -> C1
~~~

T4 did not succeed, so there is no C4 in this example.

### 13.1. Compensate only completed steps

If T3 failed before producing a side effect, do not assume C3 needs to run. If T3's outcome is unknown, query or reconcile first.

### 13.2. Dependency graph

In parallel workflows, compensation order is not necessarily a simple reversed list. If task B depends on A and both produced side effects, compensating B before A usually makes sense to unwind dependencies cleanly.

### 13.3. Parallel compensation

Two independent compensations can run in parallel to shorten recovery time. However, if they touch the same resource or share a dependency, serialize them.

### 13.4. Compensation dependency

Separate dependencies can be declared:

~~~text
compensation "cancel-hotel" depends_on "release-flight"
~~~

Relation names must reflect the actual order understood by the engine. Clearly specify which action must complete first under `depends_on`.

### 13.5. Compensation graph

The engine can build a graph from dependencies and topologically schedule eligible compensations. If the graph has cycles, the compiler or validator must report an error.

## 14. Compensation is not an inverse function

Not every operation has an exact mathematical inverse.

### 14.1. Approximately reversible actions

Creating and then canceling a reservation can return a resource to a bookable state, though fees may apply or queue priority may change.

### 14.2. Irreversible actions

Sent emails, displayed notifications, or data already read by external parties cannot be undone. Compensation might send a correction notice or open a follow-up workflow.

### 14.3. Compensation has its own side effects

A refund is a new transaction that can incur fees, stay pending, or fail. It requires its own retries, idempotency, and audit.

### 14.4. Business semantics

Compensation must be defined by business owners. Never automatically infer compensation by negating an arithmetic operation or running code backward.

### 14.5. Compensated state

After compensation, the state is typically `CANCELLED`, `REFUNDED`, or `COMPENSATED`, not the original state as if no transaction ever happened. History must be kept for auditing.

## 15. Retrying compensation and handling compensation failures

Compensation can also fail due to network errors, overloaded services, or changed state.

### 15.1. Retrying compensation

A compensation can have its own retry policy:

~~~text
compensate "cancel-reservation" {
    retry {
        max_attempts = 8
        backoff = exponential(500ms, 2, 30s)
        on = [NETWORK, TEMPORARY_UNAVAILABLE]
    }
}
~~~

### 15.2. Compensation failure

If compensation fails after exhausting retries, the saga must not report a full rollback. It can transition to `COMPENSATION_FAILED` or `MANUAL_INTERVENTION_REQUIRED`.

### 15.3. Retrying compensation must be idempotent

If a cancellation command succeeded on the server but the response was lost, retries must not create new business errors or cancel the wrong resource. Compensation APIs should tolerate duplicate operations or support querying by operation ID.

### 15.4. Partial compensation

Some steps may compensate successfully while others fail. The engine needs to record each compensation's state and continue processing independent compensations if policy permits.

### 15.5. Escalation

When automatic recovery is impossible, the workflow can:

- Alert operators.
- Create a manual-handling case.
- Route to an intervention queue.
- Set a resolution deadline.
- Keep business state as pending compensation.

### 15.6. Do not hide compensation errors

If the original task failed and compensation also failed, reports must preserve both errors. Showing only the initial error leaves operators unaware of lingering side effects.

## 16. Pivot transactions and points of no return

In a long saga, a step can act as a pivot: after this step, the process no longer uses normal backward compensation, instead switching to forward recovery or completion.

### 16.1. Pivot step

For example, once a non-refundable payment is confirmed, the workflow can treat that as the pivot point. If sending a notification subsequently fails, the system retries sending the notification rather than automatically refunding payment.

### 16.2. Compensable, pivot, and retryable steps

A saga can consist of:

- Compensable steps: have compensating actions.
- Pivot: decision point of no return by policy.
- Retryable steps: after the pivot, the system drives to completion via retries or alternative handling.

### 16.3. Declaring in a DSL

~~~text
workflow "purchase" {
    task "reserve-stock" compensable
    task "authorize-payment" pivot
    task "create-shipment" retryable
}
~~~

This is conceptual syntax. The engine must clearly specify what happens on errors before versus after the pivot.

### 16.4. Pivot is not always a technical commit

A pivot is a decision defined by business semantics. It does not magically turn multiple systems into an atomic transaction.

## 17. Retry, compensation, and durable execution

Long workflows can span minutes, hours, or days. The engine should not hold threads while waiting for retries or compensations.

### 17.1. Durable state

The engine persists workflow state, tasks, attempts, timers, results, and compensation registrations to durable storage.

### 17.2. Timer-based retry

When waiting on backoff, the engine persists the next retry timestamp and releases the worker. At the scheduled time, the scheduler resumes the task.

### 17.3. Checkpoint

Checkpoints persist enough progress to resume after process restarts, including completed states and side-effect references.

### 17.4. Event log

Event logs can record task scheduled, attempt started, attempt failed, retry scheduled, task completed, compensation started, and compensation completed.

### 17.5. Recovery

After a restart, the engine reads state and event logs to identify waiting tasks, tasks with unknown outcomes, and remaining compensations to run.

### 17.6. Exactly-once execution

In distributed systems, never assume an engine can guarantee an external call happens strictly once under all failure modes. In practice, at-least-once delivery is combined with idempotency, deduplication, and reconciliation to achieve an effectively once business outcome.

## 18. Transactional outbox and event coordination

When a service updates a database and emits an event, the database may commit while sending the event fails, or the event may be sent while the database rolls back.

### 18.1. Transactional outbox

The service writes business changes and an outbox record in the same local transaction. A separate publisher reads the outbox, dispatches the event, and marks it sent.

~~~text
Local DB transaction
   |-- update order
   |-- insert outbox event
   v
Commit
   |
   v
Outbox publisher
   |
   v
Message broker
~~~

The publisher may resend the same event if acknowledgement is missed. Consumers still need idempotency or inbox deduplication.

### 18.2. Inbox deduplication

Consumers persist processed event IDs alongside local changes in one transaction. When an event repeats, the consumer detects it and skips applying the side effect a second time.

### 18.3. Outbox does not replace sagas

Outbox coordinates local state changes with reliable event emission. Sagas are still needed to manage multi-step progress, retries, compensation, and final outcomes.

## 19. Dead-letter queues and manual handling

A message or task can fail repeatedly due to poison data, unclassified errors, or unrecoverable dependencies.

### 19.1. Dead-letter queue

After exceeding the retry policy, messages can be moved to a dead-letter queue (DLQ) for investigation or separate processing.

### 19.2. DLQ metadata

Record:

- Message ID.
- Workflow/run ID.
- Attempt count.
- Error category and code.
- Last failure timestamp.
- Consumer or task.
- Correlation ID.
- Schema version.

Avoid storing secrets or unnecessary sensitive payloads.

### 19.3. Replaying from DLQ

Replaying requires deciding:

- Use the old or new ruleset version?
- Keep the old idempotency key?
- Skip already partially processed events?
- Is operator approval needed?
- Do prior side effects already exist?

Uncontrolled replay can duplicate transactions or scramble ordering.

### 19.4. Poison messages

A poison message always fails, such as an unparseable payload. Continuous retrying does not help. Detect and route it to a DLQ or error branch.

### 19.5. Manual intervention

Some compensations require human decisions, such as partial refunds or contacting partners. Workflows need an intervention-waiting state, operator auditing, and safe resumption after a decision.

## 20. Concurrency and compensation

Workflows can run multiple tasks in parallel, making compensation ordering more complex.

### 20.1. Parallel branches

~~~text
             Start
             /   \
            v     v
       Reserve A  Reserve B
            \     /
             v   v
             Join
               |
               v
             Charge
~~~

If both Reserve A and Reserve B succeed but Charge fails, the two compensations can run concurrently if independent.

### 20.2. Join semantics

A join may wait for all branches, a subset, or a quorum. Compensation policy must know which branches finished and which are still running.

### 20.3. Canceling in-flight tasks

When one branch fails, the engine can cancel running branches. However, cancellation stops work only if participants support it; an already-committed request may still need compensation.

### 20.4. Race between completion and cancellation

A task may complete at the same time a cancel command arrives. The engine needs to persist consistent state so no occurred side effect is missed. Unknown outcomes must be reconciled.

### 20.5. Compensation dependency

If compensation A needs the result of task B, A cannot run until B's state is known. The dependency graph must cover both forward and compensation paths.

## 21. DSL expressing an end-to-end retry and compensation flow

Travel booking workflow example:

~~~text
workflow "book-trip" {
    input traveler_id: String
    input flight_id: String
    input hotel_id: String

    task "reserve-flight" {
        retry {
            max_attempts = 4
            backoff = exponential(200ms, 2, 4s)
            on = [NETWORK, TEMPORARY_UNAVAILABLE]
        }

        result flight_reservation =
            flight.reserve(
                traveler_id,
                flight_id,
                idempotency_key = run.id + "/flight"
            )

        compensate {
            flight.cancel(
                flight_reservation.id,
                idempotency_key = run.id + "/cancel-flight"
            )
        }
    }

    task "reserve-hotel" {
        retry {
            max_attempts = 3
            backoff = exponential(300ms, 2, 3s)
            on = [NETWORK, RATE_LIMIT]
        }

        result hotel_reservation =
            hotel.reserve(
                traveler_id,
                hotel_id,
                idempotency_key = run.id + "/hotel"
            )

        compensate {
            hotel.cancel(
                hotel_reservation.id,
                idempotency_key = run.id + "/cancel-hotel"
            )
        }
    }

    task "charge-payment" {
        retry {
            max_attempts = 2
            on = [NETWORK]
        }

        result payment =
            payment.charge(
                traveler_id,
                idempotency_key = run.id + "/payment"
            )
    }

    on_failure {
        compensate_completed_tasks
        if compensation_failed {
            transition to "manual-recovery"
        }
    }
}
~~~

This illustrative example must be interpreted under the engine's concrete semantics. If the payment request times out with an unknown outcome, the engine needs to query payment status before deciding compensation. If payment actually succeeded, canceling flight and hotel may no longer match business policy; a refund or a different branch might be needed.

## 22. State machine for retry and compensation

A task can have states:

~~~text
PENDING
   |
   v
RUNNING
   | success
   +--------------------> SUCCEEDED
   |
   | retryable failure
   v
RETRY_WAIT
   |
   v
RUNNING
   |
   | attempts exhausted
   v
FAILED
   |
   | compensation required
   v
COMPENSATING
   | success
   v
COMPENSATED
~~~

Additional states can include:

- `CANCEL_REQUESTED`.
- `CANCELLED`.
- `OUTCOME_UNKNOWN`.
- `COMPENSATION_RETRY_WAIT`.
- `COMPENSATION_FAILED`.
- `MANUAL_INTERVENTION_REQUIRED`.
- `TIMED_OUT`.

### 22.1. State transition rules

The engine must define valid transitions. For example, a task cannot move directly from `PENDING` to `COMPENSATED` if there was no side effect to compensate.

### 22.2. Durable transitions

State transitions must be durably persisted before executing dependent steps. If the process crashes between two operations, recovery must determine the last committed state.

### 22.3. Duplicate signals

Completion or timeout events may arrive multiple times. The state machine must handle repeated signals idempotently.

### 22.4. Terminal states

`SUCCEEDED`, `COMPENSATED`, `FAILED`, and `MANUAL_INTERVENTION_REQUIRED` carry different meanings. Do not collapse them all into `DONE`, as operators need to know how the process ended.

## 23. Observability for retry and compensation

Retries and compensations can span extended durations, so every attempt and compensating action must be observable.

### 23.1. Attempt metrics

Metrics can include:

- Attempts per task.
- Retry rate.
- Retry exhaustion rate.
- Backoff wait time.
- Duration per attempt.
- Errors by category and dependency.

### 23.2. Compensation metrics

Track:

- Sagas requiring compensation.
- Compensation success/failure rate.
- Time from start to completion of compensation.
- Workflows waiting for manual intervention.
- Side effects not yet reconciled.

### 23.3. Correlation

Logs, traces, and events should carry workflow ID, run ID, task ID, attempt number, and operation ID. This ties a retry directly to its side effect and corresponding compensation.

### 23.4. Trace spans

Each attempt can be a child span. Compensation can have its own span linked to the original task. Avoid creating a single massive span for an entire workflow if detailed breakdown is needed.

### 23.5. Alerting

Alerts can fire when retry exhaustion spikes, a dependency keeps its circuit breaker open, compensation fails, or workflows pending recovery exceed thresholds.

### 23.6. Avoid logging sensitive payloads

Traces need metadata for investigation, not passwords, tokens, payment data, or unnecessary personal data.

## 24. Testing retry and compensation

Recovery mechanisms must be tested under controlled faults, not just happy paths.

### 24.1. Retrying transient failures

Simulate a dependency failing twice and then succeeding. Verify attempt count, delays, and final outcome.

### 24.2. Permanent failures

Return validation or permission errors. Verify the engine does not retry if policy disallows it.

### 24.3. Timeout with unknown outcome

Have the server commit the side effect but drop the response. Verify the retry uses the idempotency key or queries status without creating a second side effect.

### 24.4. Backoff and jitter

Use a fake clock and seeded random generator to verify delays, `maxDelay`, and jitter conform to policy.

### 24.5. Deadline exhaustion

Verify no new attempt starts after the deadline and task status reflects timeout or budget exhaustion.

### 24.6. Compensation order

Let multiple tasks succeed and then fail a subsequent task. Verify compensations execute according to defined dependencies and order.

### 24.7. Compensation failure

Simulate compensation failing and then succeeding on retry. Verify status, audit logs, and attempt counts are accurate.

### 24.8. Crash recovery

Stop the engine after a service committed but before the engine persisted completion. Upon restart, verify the engine reconciles the operation and does not miss compensation.

### 24.9. Parallel branches

Run multiple branches concurrently, fail one branch, and verify cancellation, completion races, and compensation of other branches.

### 24.10. Duplicate events

Resend events or completion signals. Verify the workflow does not execute side effects twice.

### 24.11. Property-based testing

Random sequences of events and errors can be generated, then invariants checked such as:

- Never compensate a task that never produced a side effect.
- Each operation ID has at most one logical effect.
- Never exceed retry budget.
- Workflows eventually reach a terminal state or recorded intervention-pending state.

## 25. Implementing retry in Java

The following example illustrates synchronous retry structure. A production workflow engine additionally needs deadlines, cancellation, durable scheduling, and target-service idempotency.

### 25.1. Retry policy

~~~java
import java.time.Duration;
import java.util.Set;

public record RetryPolicy(
        int maxAttempts,
        Duration initialDelay,
        double multiplier,
        Duration maxDelay,
        Set<Class<? extends Exception>> retryable
) {
}
~~~

### 25.2. Simple retry executor

~~~java
import java.time.Duration;
import java.util.concurrent.ThreadLocalRandom;

public final class RetryExecutor {
    public static <T> T execute(
            RetryPolicy policy,
            java.util.concurrent.Callable<T> operation
    ) throws Exception {
        Duration delay = policy.initialDelay();

        for (int attempt = 1;
             attempt <= policy.maxAttempts();
             attempt++) {
            try {
                return operation.call();
            } catch (Exception error) {
                boolean retryable = policy.retryable().stream()
                    .anyMatch(type -> type.isInstance(error));

                if (!retryable || attempt == policy.maxAttempts()) {
                    throw error;
                }

                long capMillis = Math.min(
                    policy.maxDelay().toMillis(),
                    delay.toMillis()
                );
                long waitMillis =
                    ThreadLocalRandom.current().nextLong(capMillis + 1);

                Thread.sleep(waitMillis);
                long nextMillis = Math.min(
                    policy.maxDelay().toMillis(),
                    (long) (delay.toMillis() * policy.multiplier())
                );
                delay = Duration.ofMillis(nextMillis);
            }
        }

        throw new IllegalStateException("Retry loop ended unexpectedly");
    }
}
~~~

This example demonstrates full jitter with a delay cap. Production implementations must validate policy parameters, handle interrupts cleanly, honor `Retry-After`, deadlines, retry budgets, and cancellation. Never block threads with `Thread.sleep` inside an engine orchestrating many workflows; use durable schedulers or timers.

### 25.3. Do not retry every exception

The retryable list must be based on stable error types or error codes. Validation, authorization, and business rejection exceptions should generally not be retried.

## 26. Implementing compensation in Java

A workflow engine can register compensations after tasks complete.

### 26.1. Compensation action

~~~java
@FunctionalInterface
public interface CompensationAction {
    void compensate() throws Exception;
}
~~~

### 26.2. Compensation stack

~~~java
import java.util.ArrayDeque;
import java.util.Deque;

public final class CompensationStack {
    private final Deque<CompensationAction> actions =
        new ArrayDeque<>();

    public void register(CompensationAction action) {
        actions.push(action);
    }

    public void compensateAll() throws Exception {
        Exception firstFailure = null;

        while (!actions.isEmpty()) {
            CompensationAction action = actions.pop();
            try {
                action.compensate();
            } catch (Exception error) {
                if (firstFailure == null) {
                    firstFailure = error;
                } else {
                    firstFailure.addSuppressed(error);
                }
            }
        }

        if (firstFailure != null) {
            throw firstFailure;
        }
    }
}
~~~

The stack demonstrates LIFO order. It is not a durable implementation: if the process stops, the in-memory stack is lost. A production engine must persist compensation registrations and per-action states in durable storage.

### 26.3. Registering after success

~~~java
Reservation reservation = hotel.reserve(request);

compensationStack.register(
    () -> hotel.cancel(
        reservation.id(),
        "workflow-123/cancel-hotel"
    )
);
~~~

Compensation needs the ID returned from the original operation and a stable idempotency key. If `reserve` times out with an unknown outcome, you cannot simply skip registration; you must query the reservation first.

### 26.4. Recording status

In durable implementations, each compensation can have states `PENDING`, `RUNNING`, `SUCCEEDED`, `RETRY_WAIT`, or `FAILED`. State updates and operation results must be recorded to support crash recovery.

## 27. API design for tasks with retry and compensation

A task with side effects should expose a contract sufficient for safe orchestration by the workflow engine.

### 27.1. Operation identity

Each logical operation has an operation ID stable across retries. This ID is used for deduplication and status queries.

### 27.2. Result contract

Results should include resource ID, operation ID, and explicit status. Do not return just a success/failure boolean if callers need to reconcile.

### 27.3. Compensation contract

Compensation needs to:

- Accept the exact resource ID created by the original operation.
- Tolerate retries or support status queries.
- Define behavior when the resource has already been compensated.
- Return structured results.
- Never delete audit history.

### 27.4. Error contract

APIs should classify errors using stable codes, retryability flags, or retry-after metadata. Callers should not guess from free-form messages.

### 27.5. Versioning

When APIs or compensation semantics change, running workflows may still rely on old versions. Maintain compatibility or store contract versions per run.

## 28. Managing running workflows when the DSL changes

A workflow can span days. During that time, the DSL source may be updated.

### 28.1. Pin workflow version

Runs should pin to the workflow definition version or digest that started them. This determines which retry and compensation logic applies.

### 28.2. Versioned task handlers

Old task handlers may need to remain available for old workflow runs. Deleting handlers right after deployment can leave running workflows unable to continue or compensate.

### 28.3. Migration

An engine can support state migration, but migrations must define how retrying tasks, registered compensations, and unknown-outcome operations are handled.

### 28.4. Forward compatibility

Never assume old workflow state can be read by a new engine if the state schema changed. Versioning and migration paths are required.

### 28.5. Compensation code retention

Compensation code may need to outlive forward-path code because an old workflow can fail late. Retain handlers and contracts long enough to cover maximum workflow lifetimes and retention policies.

## 29. Common mistakes

### 29.1. Retrying all errors

Validation and permission errors rarely fix themselves. Classify errors before retrying.

### 29.2. Setting no limits

Unbounded retries hold resources and can hang workflows. Set max attempts, deadlines, and budgets.

### 29.3. Retrying non-idempotent operations

Timeouts can happen after side effects completed. Use idempotency keys or query status before resending.

### 29.4. Using backoff without jitter

Many clients can retry simultaneously. Add jitter and respect `Retry-After`.

### 29.5. Retrying at every layer

Nested retries multiply requests and cause retry storms. Designate policy ownership and coordinate budgets.

### 29.6. Treating timeout as confirmed failure

Callers can time out while the server already committed. Use operation status or idempotency to resolve unknown outcomes.

### 29.7. Treating compensation as rollback

Compensation is a new business action that may not completely reverse effects and can itself fail. Track compensated states separately.

### 29.8. Compensating tasks that did not succeed

If a task produced no side effect, compensation can cancel the wrong resource or raise new errors. Register compensation after confirming the operation succeeded.

### 29.9. Ignoring compensation failures

Never report a workflow as rolled back if any compensation has not finished. Maintain an intervention-required state and alert.

### 29.10. Non-idempotent compensation

Retrying refund or cancel commands can duplicate effects. Compensations need operation IDs and deduplication contracts.

### 29.11. Not persisting durable state

In-memory compensation stacks vanish on process restarts. Durably store registrations, task states, and attempt histories.

### 29.12. Not reconciling unknown outcomes

If a service commits but the response is lost, the engine does not know if a side effect exists. Query status by operation ID before retrying or compensating.

### 29.13. Compensating in the wrong order

Compensations can depend on one another. Use a dependency graph and run only eligible actions.

### 29.14. Changing workflow handlers too soon

Old workflows may need retries or compensation after a new version deploys. Pin versions and retain compatible handlers.

### 29.15. Observing only the final outcome

Without attempt traces and compensation history, it is hard to investigate why a process failed or which side effects remain.

## 30. Process for designing retry and compensation in a DSL

An implementation process can include:

1. **Inventory side effects.** Identify which tasks call external systems, create resources, write data, or emit events.
2. **Classify errors.** Separate transient, throttling, conflict, permanent, and unknown outcomes.
3. **Define retry policies.** Choose attempts, backoff, jitter, timeouts, deadlines, and retry budgets.
4. **Design idempotency.** Create stable operation IDs and dedup/status-query contracts on target services.
5. **Define compensations.** Describe business actions for each compensable side effect.
6. **Identify pivots.** Clarify the point after which workflows must forward-recover or complete.
7. **Model dependencies.** Define task and compensation ordering, including parallel branches.
8. **Choose orchestration model.** Orchestration, choreography, or hybrid based on complexity and observability needs.
9. **Persist durable state.** Save attempts, timers, results, compensation registrations, and workflow versions.
10. **Design recovery.** Handle crashes, duplicate events, timeouts, and unknown outcomes.
11. **Isolate side effects.** Use local transactions, outbox/inbox, sandboxes, or appropriate adapters.
12. **Add observability.** Log workflow ID, operation ID, attempt, error category, and compensation state.
13. **Provide manual recovery.** Include states, queues, and procedures for cases that cannot auto-recover.
14. **Test failure paths.** Simulate failures at each step, lost responses, compensation failures, and restarts.
15. **Manage versions.** Keep semantics and handlers compatible for running workflows.

## 31. Self-check questions

1. How do retry and compensation differ in a process DSL?
2. Distinguish transient errors, permanent errors, and unknown outcomes.
3. What parameters does a retry policy require?
4. What problems do exponential backoff and jitter solve?
5. How does a timeout differ from a deadline and a retry budget?
6. Why does a timeout not prove an operation failed on the server?
7. How stable must an idempotency key be across attempts?
8. Under what situations do retry amplification and retry storms occur?
9. How do circuit breakers and bulkheads coordinate with retries?
10. How does compensation differ from technical rollback?
11. Into what components does the saga pattern split a distributed process?
12. What are the pros and cons of orchestration and choreography?
13. Why do compensations usually run in reverse dependency order of completed steps?
14. When can compensation not restore the exact original state?
15. How should compensation failures be represented and handled?
16. What is the significance of a pivot transaction in a saga?
17. How does durable execution help retries and compensations survive restarts?
18. What problems do transactional outbox and inbox deduplication solve?
19. Why does a workflow need to store definition versions and matching handlers?
20. Design an order saga comprising reserve inventory, charge payment, and create shipment; specify retry, idempotency, compensation, and pivot.
