# Timeout

## 1. What is a timeout in a process DSL?

A timeout is the time limit an activity or an entire process is allowed to continue executing before the system terminates, cancels, or transitions processing states. In a process DSL, timeouts ensure a workflow does not wait indefinitely when an external service stops responding, a worker hangs, a queue backs up, or a step cannot finish.

Example:

~~~text
workflow approveOrder {
    timeout 10 minutes

    step validate {
        call orderService.validate(orderId)
        timeout 5 seconds
    }

    step requestApproval {
        call approvalService.request(orderId)
        timeout 30 seconds
    }
}
~~~

Here the workflow has a maximum duration of 10 minutes, while each step has its own limit. If `validate` takes longer than 5 seconds, the engine must apply that step's timeout policy. If the workflow hits its overall deadline, unfinished steps must also be handled according to defined rules.

Timeout is part of execution semantics, not just a technical configuration knob. It affects workflow state, retries, cancellation, compensation, error reporting, and data consistency.

## 2. Why do workflows need timeouts?

Workflows typically coordinate activities with varying completion times:

- Calling APIs or microservices.
- Reading from or writing to databases.
- Waiting for messages from queues.
- Waiting for human approvals.
- Running background tasks or batch jobs.
- Waiting for an event from an external system.
- Performing computation or file-processing steps.

Without a timeout, a step can wait forever. That can hold workers, connections, locks, or other resources; prevent the workflow from ever ending; and block downstream steps from running.

Timeouts help:

1. Bound resource occupation time.
2. Prevent workflows from getting stuck indefinitely.
3. Establish clear bounds for user experience and SLAs.
4. Detect slow or unavailable services.
5. Enable retries or routing to error-handling branches.
6. Protect the system from backlogged task queues.
7. Aid deadline planning for dependent steps.
8. Provide signals for observability and operational alerting.

A timeout does not guarantee an activity stopped in an external system. It only indicates the caller stopped waiting for a result after a point in time. If the request already reached the target service, that service may continue processing unless a separate cancellation or idempotency mechanism exists.

## 3. Timeout, deadline, and duration

Three concepts must be distinguished:

- **Timeout:** maximum duration an activity is permitted to wait or run.
- **Deadline:** absolute point in time by which the activity must finish or be considered expired.
- **Duration:** a measured or configured time span, such as 5 seconds.

For example, if a workflow starts at 09:00 with a 10-minute timeout, its deadline is 09:10. If the second step starts at 09:08, it only has about 2 minutes remaining under the workflow deadline, even if the step's own timeout is 5 minutes.

Deadlines are usually preferable when multiple sequential steps run back-to-back because they bound total duration across the entire chain. If each step only had a relative timeout and each retry received a fresh full timeout, total workflow time could far exceed expectations.

### 3.1. Relative timeout

A relative timeout is measured from when an activity begins:

~~~text
step callPayment {
    timeout 3 seconds
}
~~~

Each time the step starts, the engine computes a new expiration according to the step's policy. If the step is retried, it must be specified whether the timeout resets per attempt or draws from a total budget.

### 3.2. Absolute deadline

An absolute deadline is a specific point in time:

~~~text
workflow processClaim {
    deadline claim.expiresAt
}
~~~

Deadlines can come from business requirements, such as a claim needing processing before its expiration date. The engine must validate the deadline value and identify the timezone if the deadline is expressed in calendar time.

### 3.3. Monotonic clock and wall clock

Measuring elapsed time should use a monotonic clock because the system wall clock can be synchronized or adjusted. Wall clocks suit representing calendar timestamps and durably persisted deadlines. The engine can convert a wall-clock deadline into remaining duration using a monotonic clock while the process is actively running.

Do not rely solely on subtracting two wall-clock timestamps to measure timeouts in long-running tasks if the system clock can jump.

## 4. Timeout scopes

A workflow can have multiple layers of timeouts:

| Scope | Applies to | Example |
|---|---|---|
| Workflow timeout | Entire workflow instance | Order fulfillment max 10 minutes |
| Stage timeout | A group of steps or phase | Verification stage max 2 minutes |
| Step timeout | A logical step | Validate order max 5 seconds |
| Task timeout | A task or worker execution | Charge fee task max 30 seconds |
| Attempt timeout | One execution attempt before retry | Each API call max 3 seconds |
| Queue timeout | Time waiting to be picked up by a worker | Wait in queue max 1 minute |
| Connection timeout | Time to establish a connection | Open connection to service max 2 seconds |
| Read/write timeout | Time waiting on I/O operations | Read response max 5 seconds |
| Human task timeout | Time waiting for user response | Wait for approval max 2 days |

These scopes do not replace one another. An HTTP request can have a connection timeout and read timeout, while the step calling that HTTP endpoint has an overall step timeout and the workflow has a larger deadline.

## 5. Timeout inheritance and overriding

A DSL must define how timeouts are inherited from parent scopes. A common model:

1. Workflow sets the overall deadline or timeout.
2. Stages can set smaller limits for a group of steps.
3. Steps can set their own timeouts.
4. Connectors have technical timeouts for connections and I/O.
5. The effective deadline of an activity is the earliest of all applicable deadlines.

Example:

~~~text
workflow onboarding {
    timeout 15 minutes

    stage identityCheck {
        timeout 3 minutes

        step verifyDocument {
            call documentService.verify()
            timeout 20 seconds
        }
    }
}
~~~

If `verifyDocument` starts 2 minutes 50 seconds after the stage began, it only has 10 seconds left under the stage deadline, even though its own step timeout is 20 seconds.

A conceptual formula:

~~~text
effectiveDeadline =
    min(
        workflowDeadline,
        stageDeadline,
        stepDeadline,
        attemptDeadline
    )
~~~

The engine must clearly specify when relative timeouts are converted to deadlines. Do not let each connector independently compute timeouts and accidentally exceed the overall deadline.

### 5.1. Can a child scope increase timeout?

Normally, a child scope should not extend a parent scope's deadline. If a workflow has 10 seconds remaining, a step cannot grant itself an extra minute while still honoring the workflow timeout. Configuration of a larger step timeout may be permitted, yet the effective deadline remains capped by the parent deadline.

### 5.2. Default values

If no timeout is declared, the engine needs a default policy:

- Use a default per connector type.
- Use a default per workflow runtime.
- Require explicit declaration for operations at risk of long waits.
- Inherit the workflow deadline if present.

Defaults should be documented and observable. Implicit timeouts that are too large can mask bugs; timeouts that are too small can cause spurious failures under high load.

## 6. Duration units and syntax

A DSL should use explicit units to avoid confusion between milliseconds, seconds, and minutes.

Example:

~~~text
timeout 500 milliseconds
timeout 5 seconds
timeout 2 minutes
timeout 1 hour
~~~

Shorthand forms like `500ms`, `5s`, `2m`, or `1h` can be supported if the grammar specifies them clearly. Avoid unitless numbers because `500` could be interpreted as milliseconds or seconds depending on the implementation.

### 6.1. Value validation

Values that typically must be rejected:

- Negative durations.
- Invalid or overflowing durations.
- Zero values if the runtime does not define zero-timeout semantics clearly.
- Values exceeding platform limits.
- Unparseable deadlines due to invalid timezone or format.

Zero-timeout could mean expire immediately, do not wait, or use default in some APIs. The DSL must pick a single unambiguous meaning.

### 6.2. Precision

If the engine only supports millisecond precision, declarations in microseconds must be rounded or rejected per published rules. Rounding should avoid inadvertently extending limits past deadlines.

## 7. Workflow timeout and instance state

When a workflow hits its deadline, the engine needs to transition the instance to a defined state. Possible states include:

- Running.
- Waiting.
- TimedOut.
- Cancelling.
- Cancelled.
- Failed.
- Compensating.
- Compensated.
- Completed.

Not every workflow needs every state. What matters is distinguishing timeouts from business errors, user cancellations, and system errors.

Example:

~~~text
workflow payment {
    timeout 2 minutes

    on timeout {
        cancel pending steps
        emit PaymentTimedOut
        mark status TIMED_OUT
    }
}
~~~

A workflow timeout does not automatically mean all side effects were reversed. If a card-charging step completed at the payment provider while the response was delayed, the engine may not know whether the transaction succeeded. Status lookup, idempotency, or compensation mechanisms are needed.

## 8. Step and task timeouts

A step timeout limits a logical unit inside a workflow. A step may invoke a function, send a message, run a query, or wait for a result.

~~~text
step reserveInventory {
    call inventory.reserve(orderId)
    timeout 4 seconds
}
~~~

If the step does not finish within 4 seconds, the engine routes it to a timeout branch or error state per configuration.

Task timeouts can apply on workers when a task is dispatched to another process or machine. The engine must track elapsed time from when the task was picked up or started, and distinguish queue wait time from execution time.

If time is measured only after a worker picks up the task, a task could sit in a queue for a long time without timing out. Therefore, queue timeout and execution timeout usually need separate configuration.

## 9. Connection, request, and I/O timeouts

A service call step typically comprises multiple phases:

1. Waiting for a connection from the connection pool.
2. Establishing the network connection.
3. Sending the request.
4. Waiting for response headers.
5. Reading the response body.
6. Parsing and processing the result.

Each phase can have its own limit:

| Timeout | Meaning |
|---|---|
| Pool acquisition timeout | Waiting for an available connection |
| Connect timeout | Establishing the connection |
| TLS handshake timeout | Completing security handshake |
| Request/write timeout | Sending the request |
| Response/read timeout | Waiting for or reading the response |
| Overall request timeout | Total time for the request |

Example:

~~~text
connector paymentApi {
    connectTimeout 2 seconds
    readTimeout 5 seconds
    requestTimeout 8 seconds
}
~~~

The overall request timeout should not be unreasonably smaller than individual phases. If connect timeout is 2 seconds, read timeout is 5 seconds, and total request timeout is 4 seconds, the overall deadline can expire before read timeout becomes meaningful.

## 10. Queue timeout and worker wait time

In asynchronous systems, tasks can be created and placed into a queue before a worker processes them. Distinguish between:

- Queue wait time: time the task waits for a worker.
- Execution time: time the worker spends executing.
- End-to-end time: from when the workflow creates the task until a result arrives.

Example:

~~~text
step generateReport {
    dispatch reportWorker
    queueTimeout 1 minute
    executionTimeout 5 minutes
}
~~~

If no worker picks up the task within 1 minute, the step can fail with a queue timeout. If a worker picks up the task but executes for over 5 minutes, that is an execution timeout.

Queue timeouts help detect insufficient capacity or dead workers. They also prevent stale tasks from running after the workflow has already expired.

When a worker picks up a task, it must check whether the deadline is still valid before performing side effects. Stale messages may remain in queues after a workflow timed out.

## 11. Human task and event timeouts

Workflows can wait a long time for users or external events:

~~~text
step waitForApproval {
    wait for event ApprovalReceived
    timeout 2 days
}
~~~

On expiration, the engine can:

- Route to an escalation branch.
- Send reminders prior to timeout.
- Close the approval request.
- Mark the workflow expired.
- Reassign the work to someone else.

Example:

~~~text
step managerApproval {
    wait for approval
    timeout 24 hours

    on timeout {
        notify escalationTeam
        route to backupApprover
    }
}
~~~

Human task timeouts are usually business deadlines, not network timeouts. They may require working schedules, holidays, timezones, and business calendars. For instance, 2 business days differs from 48 continuous hours.

A DSL should distinguish elapsed durations from business durations:

~~~text
timeout 48 hours
timeout 2 business days
~~~

Business calendars need explicit timezones, holidays, and working hours. Otherwise, outcomes can differ across environments.

## 12. Timeout propagation

When a workflow calls service A, and service A calls service B, the deadline needs to propagate downward so the entire chain does not exceed the overall limit.

Example:

~~~text
workflow checkout {
    timeout 10 seconds

    step authorizePayment {
        call paymentService.authorize()
    }
}
~~~

If `paymentService` has 3 seconds remaining before its deadline, the next call to the bank gateway must not receive a fresh 10 seconds. It should receive only the remaining time or a smaller limit.

One model:

~~~text
remaining = deadline - monotonicNow()

childTimeout = min(
    configuredChildTimeout,
    remaining
)
~~~

Deadlines can be propagated via RPC metadata or request contexts. When crossing system boundaries, proper formats and authentication mechanisms are needed so callers cannot arbitrarily extend deadlines by tampering with values.

### 12.1. Call-chain budget

Suppose a workflow has an 8-second deadline:

| Activity | Expected duration |
|---|---:|
| Validate order | 1 second |
| Authorize payment | 3 seconds |
| Reserve inventory | 2 seconds |
| Persist result | 1 second |
| Buffer | 1 second |

If validation takes 2 seconds, subsequent steps have only 6 seconds total remaining. Deadline propagation informs downstream services of the actual remaining budget instead of relying on independent default timeouts.

### 12.2. Do not set child timeouts larger than remaining budget

A child may be configured with a 30-second timeout while the parent only has 4 seconds left. The effective timeout must be capped by the parent deadline. Otherwise, the workflow can report a timeout while the child keeps running and creates side effects after the parent terminated.

## 13. Cancellation on timeout

When a timeout occurs, the engine typically needs to request cancellation of running activities. Cancellation can be:

- Cooperative cancellation: the task checks a cancellation token and stops cleanly.
- Interrupt: the runtime sends an interrupt or signal to the worker.
- Transport cancellation: closing the request or canceling the RPC.
- Process termination: terminating a hung process if isolation is supported.
- Logical cancellation: marking the outcome unacceptable even though external work may still be running.

Pseudocode example:

~~~text
token = cancellationToken()

start task(token)

when deadline reached:
    token.cancel()
    wait cancellationGracePeriod
    mark task timed out
~~~

### 13.1. Cancellation does not equate to rollback

Canceling a request does not automatically undo side effects that already happened. If a payment provider already recorded a transaction, closing the connection does not erase it.

Workflows must distinguish which activities:

- Can be canceled safely.
- Can stop but require cleanup.
- Cannot be canceled once committed.
- Require compensation or reconciliation.

### 13.2. Grace period

Some tasks need a brief window to release resources upon cancellation. The engine can provide a grace period:

~~~text
on timeout {
    cancel active task
    wait cancellationGrace 2 seconds
    finalize as TIMED_OUT
}
~~~

The grace period must be bounded. Waiting indefinitely for cleanup undermines the workflow's timeout protection.

## 14. Timeout and retry

Timeouts often trigger retries, yet not every timeout can be retried safely.

Example:

~~~text
step callInventory {
    call inventory.reserve(orderId)
    timeout 3 seconds

    retry {
        maxAttempts 3
        backoff exponential
    }
}
~~~

Before retrying, the engine must check:

- Is the timeout a transient error?
- Could the previous request have succeeded with a lost response?
- Is the operation idempotent?
- Is there enough time left within the workflow deadline?
- Are retry budgets and load limits respected?

### 14.1. Attempt timeout and overall retry budget

Suppose each attempt can take up to 3 seconds, with 3 attempts and backoffs of 1 second and 2 seconds. Total time can reach 12 seconds or more including scheduling overhead.

If the workflow only has 5 seconds remaining, the engine should not start an attempt that cannot finish within the remaining budget.

A model:

~~~text
retryPolicy:
  attemptTimeout: 3 seconds
  maxAttempts: 3
  maxElapsedTime: 8 seconds
  backoff: exponential
~~~

`maxElapsedTime` caps total time across the retry sequence. It must be combined with the parent deadline.

### 14.2. Backoff and jitter

Exponential backoff increases wait intervals after each failure. Jitter adds randomness so workers do not retry simultaneously.

Example:

~~~text
delay(attempt) =
    random(0, min(maxDelay, baseDelay * 2^attempt))
~~~

Jitter dampens retry storms when a service recovers. Total backoff time must still fit inside the retry budget.

### 14.3. Error classification

Do not retry every timeout or every exception:

- Connect timeouts may be retried if the service never received the request.
- Read timeouts leave it unclear whether the request was processed.
- Validation errors are generally not retried.
- Authorization denied should not be retried continuously.
- Rate limits can be retried per server-requested intervals.
- Workflow deadline exceeded typically leaves no budget for retries.

Error classification should be defined in connector or activity contracts.

## 15. Idempotency and side effects

A timeout occurring after a request was sent but before a response returned creates an uncertain state. The caller does not know whether the operation succeeded.

Example:

1. The workflow sends a payment charge request.
2. The payment service processes and records the charge.
3. The response is delayed or lost.
4. The workflow times out.
5. The workflow retries and sends the charge again.

Without idempotency, the customer could be charged twice.

An idempotency key can be used:

~~~text
call payment.charge(
    orderId,
    amount,
    idempotencyKey = workflow.id + ":charge"
)
~~~

The target service stores the outcome keyed by that ID and returns the prior result if the same operation is resent. The key must remain stable across retries of the same logical operation, while differing across two independent operations.

Idempotency does not replace timeouts; it makes retrying after timeouts safe.

## 16. Compensation and sagas

Long workflows may contain multiple steps that created side effects. If a later step times out, the engine may need compensation to return the system to an acceptable business state.

Example:

~~~text
workflow placeOrder {
    step reserveInventory {
        call inventory.reserve(orderId)
        compensate inventory.release(orderId)
    }

    step chargePayment {
        call payment.charge(orderId)
        compensate payment.refund(orderId)
        timeout 10 seconds
    }

    step confirmOrder {
        call order.confirm(orderId)
    }
}
~~~

If `chargePayment` times out, the engine needs to know whether payment was actually charged before calling refund. Status can be queried via the idempotency key or transaction reference.

Compensation is not automatic database rollback. It is an inverse or offsetting business action that can fail and require its own retries.

Timeout policy should specify:

- Should compensation run?
- What is the compensation order?
- Does compensation have its own deadline?
- If compensation times out, what is the workflow state?
- Should it escalate to manual recovery?

## 17. Timeouts in parallel execution and branches

A workflow can run multiple branches in parallel:

~~~text
parallel {
    branch checkCredit {
        call creditService.check(customerId)
        timeout 4 seconds
    }

    branch checkFraud {
        call fraudService.score(orderId)
        timeout 6 seconds
    }
}
timeout 8 seconds
~~~

The engine needs to define what happens when a branch times out:

- Fail-fast: cancel remaining branches.
- Wait-all: wait for other branches to complete within the deadline.
- Continue-on-error: record the branch failure and proceed.
- Quorum: proceed once enough branches succeed.

### 17.1. Parallel group timeout

A parallel group has its own deadline or uses the workflow deadline. If one branch is slow, others may have finished. When the group times out, never assume all branches are in the same state.

### 17.2. Race and first-completed

A workflow can wait for the first branch to complete:

~~~text
race {
    branch primaryProvider {
        call providerA.lookup()
    }
    branch backupProvider {
        call providerB.lookup()
    }
}
timeout 5 seconds
~~~

When one branch wins, the engine can cancel the remaining branch. Yet the losing branch may have already produced side effects; proper cancellation and idempotency are needed.

## 18. Timeouts in loops and polling

A workflow can loop until a condition is met:

~~~text
repeat until payment.status == SETTLED {
    wait 2 seconds
    refresh payment.status
    timeout 1 minute
}
~~~

Loops need time or iteration limits to avoid running forever. You can combine:

- Overall loop timeout.
- Maximum iterations.
- Poll interval.
- Per-poll request timeout.
- Backoff on transient errors.

If the poll interval exceeds the remaining time, the engine should terminate on the deadline rather than sleeping through a cycle that cannot finish.

Tight polling can generate heavy load. Event-driven waits or subscriptions are often more efficient when supported.

## 19. Timeout and event/message correlation

When a workflow waits for messages, correlation IDs identify which instance a message belongs to. Wait-state timeouts must coordinate with late-arriving messages.

Example:

~~~text
step waitForShipment {
    wait for ShipmentDispatched
    where event.orderId == orderId
    timeout 3 days
}
~~~

If an event arrives after the deadline, the engine must specify:

- Ignore the event.
- Route to a dead-letter or late-event queue.
- Record it without reopening the workflow.
- Route to late-arrival handling.

Late messages must not automatically revive a finished workflow unless explicit reopen semantics exist.

### 19.1. Timer persistence

Durable workflow engines need to persist timers or deadlines so they resume after process restarts. Do not keep timers strictly in memory without durable state if workflows can be long-lived.

Upon recovery, the engine computes remaining time from the persisted deadline. Clock skew and downtime must be handled per defined policy.

## 20. Timeouts and transactions

Timeouts within transactions demand special care:

- Transaction timeout limits how long a transaction holds locks or resources.
- Statement timeout limits a single statement.
- Connection timeout limits acquiring or opening a connection.
- Workflow timeout limits the overall process.

If a statement times out, the database may roll back the statement or the whole transaction depending on the engine and isolation mode. The workflow needs to know whether commit status is certain.

A response timeout during commit creates an uncertain state: the database may have committed while the client missed the ACK. Transaction IDs, idempotency, or queryable state are needed.

Never hold a database transaction open while a workflow waits on a human for hours or days. For long processes, use short per-step transactions and sagas/compensation where needed.

## 21. Timeout and circuit breaker

Timeouts cap how long a single request waits. Circuit breakers monitor error rates or latency and temporarily block new requests to failing services.

The two mechanisms complement each other:

- Timeouts prevent a request from waiting too long.
- Circuit breakers reduce requests sent to failing dependencies.
- Retries handle transient errors within budget.
- Bulkheads cap concurrent requests so failures do not cascade.

Example:

~~~text
connector customerService {
    timeout 3 seconds
    circuitBreaker {
        failureThreshold 5
        openDuration 20 seconds
    }
    bulkhead {
        maxConcurrent 30
    }
}
~~~

Values are illustrative. Configuration must rely on actual latencies, capacity, and dependency SLAs. Retrying heavily while a circuit breaker is open increases load and log noise.

## 22. Timeout and SLA/SLO

Timeouts can be chosen based on service requirements:

- SLA: service commitment to users or customers.
- SLO: internal reliability or latency target.
- SLI: actual measured indicator, such as completion rate within target time.

For example, if an SLO requires 99% of workflows to finish within 30 seconds, the workflow deadline can be set at or above an appropriate budget after allocating time across dependencies.

Never pick timeouts arbitrarily. Consider latency percentiles, peak loads, queue times, retries, and downstream processing times.

### 22.1. Too-short timeouts

Too-short timeouts cause spurious failures under high load, network jitter, or dependency tail latency. This increases retries, overloading the service further.

### 22.2. Too-long timeouts

Too-long timeouts hold resources longer, delay failure detection, and accumulate waiting tasks. They can also make users wait past SLAs.

### 22.3. Tail latency

Average latency is insufficient for choosing timeouts. Examine percentiles like p95 or p99, per-endpoint distributions, and load conditions. Timeouts should balance valid completion probability against workflow time limits.

## 23. Observability for timeouts

Timeouts must be observed as a distinct outcome category rather than lumped together with generic errors.

Useful metrics:

- Timeout count per workflow, step, and connector.
- Timeout rate.
- Execution duration.
- Queue wait duration.
- Remaining deadline when a step starts.
- Retry count and retry delay.
- Cancellation success rate.
- Late completion count.
- Compensation duration.
- Workflow age.

Logs or traces should contain:

- Workflow instance ID.
- Step ID and attempt number.
- Configured timeout.
- Effective deadline.
- Elapsed time.
- Remaining budget.
- Timeout source or scope.
- Cancellation outcome.
- External request correlation ID.

### 23.1. Distinguishing timeouts across layers

A generic "timeout" message is insufficient for diagnosis. Distinguish:

- Queue timeout.
- Connection timeout.
- Read timeout.
- Attempt timeout.
- Step timeout.
- Workflow deadline exceeded.
- Human task expired.

Accurate classification pinpoints whether the bottleneck lies in worker capacity, network, target service, or workflow configuration.

### 23.2. Trace spans

Each step or external call can produce its own span. When a workflow times out, traces show where time was spent and which steps were still active. Spans should record deadlines and attempt numbers as metadata, while avoiding placing sensitive data in traces.

## 24. Error handling on timeout

A DSL should allow defining dedicated timeout-handling branches:

~~~text
step fetchCustomer {
    call customerService.get(customerId)
    timeout 2 seconds

    on timeout {
        retry
        then useCachedCustomer
        otherwise fail workflow
    }
}
~~~

A timeout policy can choose to:

- Retry within budget.
- Fall back to a cache or backup service.
- Route to manual review.
- Emit an event and continue another branch.
- Cancel the workflow.
- Start compensation.
- Flag a state needing reconciliation.

Timeouts should have distinct error codes so catch branches can distinguish them from validation or authorization failures.

### 24.1. Fallback

Fallbacks are safe only when substitute data meets business requirements. For instance, using a cache suits rarely changing reference data, not account balances requiring real-time accuracy.

DSLs or connectors should allow tagging fallback responses with stale-data flags and last-updated timestamps.

### 24.2. Manual recovery

Some timeouts produce uncertain states. Workflows can transition to a manual recovery queue rather than retrying forever. Operators need to see request IDs, external statuses, and completed steps.

## 25. Semantics when timeout and completion happen concurrently

A common race occurs when a completion result arrives at almost the same instant as the deadline. The engine needs deterministic rules for the final state.

Examples:

- Completion recorded before deadline: Completed.
- Deadline processed before completion: TimedOut; the subsequent result is treated as late.
- Events with close timestamps: use commit order or engine-managed sequence numbers.

Never rely solely on the order callbacks arrive on threads, as that varies across runs.

In durable workflows, state transitions must be atomic or use optimistic concurrency/versioning so only one transition wins. Late results must be logged and handled separately without arbitrarily overwriting terminal states.

## 26. Timeouts and durable workflows

Workflows can outlive the running process. The engine needs to persist:

- Workflow deadline.
- Step deadline.
- Attempt start and attempt deadline.
- Retry state and next retry timestamp.
- Timer registrations.
- Cancellation state.
- Outcomes or uncertain statuses of side effects.

Upon process restart, the engine restores timers and resumes tracking remaining time. If a deadline passed during downtime, the workflow must transition into timeout handling upon recovery.

Timer schedulers should be durable and tolerate duplicate deliveries. If the same timeout event fires twice, state transitions must be idempotent so workflows do not run compensation twice.

## 27. Timeout configuration across environments

Development, test, staging, and production can have different latencies. However, adjusting timeouts per environment must not unintentionally alter business semantics.

Separate:

- Business-meaningful workflow deadlines.
- Technically meaningful connector timeouts.
- Test clocks or fake schedulers used strictly in tests.
- Bounded and audited operational overrides.

Example:

~~~yaml
workflow:
  approvalDeadline: 2 business days

connectors:
  inventory:
    requestTimeout: 3s
  payment:
    requestTimeout: 5s
~~~

Never allow production overrides to extend deadlines infinitely or disable timeouts without controls. Configuration changes need versioning and auditing.

## 28. Testing timeouts

Timeout tests must verify both timing and workflow state.

### 28.1. Unit tests with a fake clock

Do not force tests to wait many real seconds. Use a fake clock or virtual time to advance time and confirm timers fire properly.

### 28.2. Step timeout tests

Simulate a task that does not finish before its deadline. Verify the step transitions states, cancellation is dispatched, and the timeout branch executes correctly.

### 28.3. Workflow deadline tests

Compose multiple steps with varying durations. Verify total time does not exceed the deadline and child steps cannot extend the parent deadline.

### 28.4. Retry budget tests

Simulate repeated timeouts and backoffs. Verify `maxAttempts`, `maxElapsedTime`, and overall deadlines are all respected.

### 28.5. Late completion tests

Have a task complete after the workflow has timed out. Verify the result does not overwrite terminal state and is handled by the late-result policy.

### 28.6. Cancellation tests

Verify cooperative tasks stop, resources are freed, and grace periods are bounded. For external requests, verify the system does not assume cancellation rolled back side effects.

### 28.7. Idempotency tests

Resend requests with the same idempotency key after a timeout. Verify side effects are not executed twice.

### 28.8. Persistence/restart tests

Persist a waiting workflow, restart the engine, and confirm deadlines are restored accurately, including when the deadline expired during downtime.

### 28.9. Load tests

Increase load to observe timeout rates, queue delays, retry storms, and resource usage. Verify the system does not amplify incidents when dependencies slow down.

## 29. Common design mistakes

### Putting timeouts only on HTTP clients

Workflows can still wait indefinitely in queues or other steps. Enforce deadlines at multiple layers with a workflow-level budget.

### Granting every retry a fresh full timeout

Total elapsed time can far exceed limits. Use `maxElapsedTime` and propagate remaining deadlines.

### Timing out without canceling tasks

The workflow terminates while workers keep running and creating side effects. Dispatch cancellation, bound grace periods, and handle late results.

### Assuming timeout means the request failed

The service may have completed while the response was lost. Use idempotency keys and queryable statuses.

### Retrying non-idempotent operations

May charge, email, or create records multiple times. Classify errors and design idempotency/compensation.

### Not distinguishing queue wait from execution

Cannot tell whether slowness stems from too few workers or slow task execution. Measure and configure both timeouts separately.

### Child timeout exceeding parent deadline

Children keep running after the workflow expires. Compute the effective deadline as the earliest limit.

### Keeping timers only in memory

Restarts lose timeouts for long-running workflows. Persist deadlines and timer states durably.

### Not handling late completions

Stale results overwrite timeout states or trigger duplicate side effects. Use state versions and late-result policies.

### Choosing too-short or too-long timeouts

Short timeouts cause retry storms; long timeouts hold resources and mask errors. Choose based on latency percentiles, SLAs, and total budgets.

## 30. Process for designing timeouts in a process DSL

When designing timeout semantics, follow these steps:

1. **Define business bounds.** How long should the workflow take to complete?
2. **Decompose the budget.** Allocate time across queues, steps, dependencies, and buffers.
3. **Define scopes.** Workflow, stage, step, task, attempt, connector, and human task.
4. **Choose clock semantics.** Relative durations, absolute deadlines, monotonic clocks, and business calendars.
5. **Define inheritance.** Effective deadlines and override rules.
6. **Design cancellation.** Cooperative cancellation, transport cancellation, and grace periods.
7. **Design retries.** Attempt timeouts, max elapsed time, backoff, jitter, and retryable errors.
8. **Protect side effects.** Idempotency, status lookups, and compensation.
9. **Handle parallel execution and events.** Branch timeouts, late events, timer persistence, and completion races.
10. **Integrate observability.** Metrics, logs, traces, and distinct error codes.
11. **Test timing behavior.** Fake clocks, restarts, late completions, load, and retry storms.
12. **Document defaults.** Default timeouts, maximum limits, and behavior when undeclared.

Timeout policies should be treated as part of activity/connector contracts. Workflow authors need to know maximum durations, cancellation capabilities, idempotency properties, and error handling for each activity.

## 31. End-to-end example: order processing with deadlines

Suppose an order confirmation process must finish within 20 seconds. It includes order validation, inventory reservation, payment charging, and confirmation:

~~~text
workflow checkout {
    timeout 20 seconds

    step validateOrder {
        call orderService.validate(orderId)
        timeout 2 seconds
    }

    step reserveInventory {
        call inventory.reserve(
            orderId,
            idempotencyKey = workflow.id + ":reserve"
        )
        timeout 4 seconds
        retry {
            maxAttempts 2
            maxElapsedTime 6 seconds
            backoff exponential
        }
        compensate inventory.release(orderId)
    }

    step chargePayment {
        call payment.charge(
            orderId,
            idempotencyKey = workflow.id + ":charge"
        )
        timeout 5 seconds
        on timeout {
            lookup payment.status by idempotencyKey
            if status == UNKNOWN {
                move to manualRecovery
            }
        }
        compensate payment.refund(orderId)
    }

    step confirmOrder {
        call orderService.confirm(orderId)
        timeout 2 seconds
    }
}
~~~

At runtime:

1. The engine creates a workflow deadline at start time.
2. Each step receives an effective deadline never exceeding the workflow deadline.
3. Inventory retries reuse the same idempotency key and respect `maxElapsedTime`.
4. If payment times out, the engine queries status before deciding between retry or compensation.
5. If the workflow deadline expires, the engine dispatches cancellation to running tasks.
6. Already-committed side effects are handled by compensation or manual recovery.
7. Timers and state transitions are durably persisted so restarts do not lose deadlines.
8. Traces capture queue time, each attempt, remaining budget, and timeout causes.

This example shows timeout is not merely a number of seconds placed next to a step. It must coordinate with overall deadlines, retries, idempotency, cancellation, compensation, and recoverability.

## 32. Conclusion

Timeouts in process DSLs bound waiting and execution times for workflows, stages, steps, tasks, attempts, connectors, or human tasks. Proper design distinguishes relative timeouts from deadlines, queue wait time from execution time, and timeout errors from uncertain side-effect states.

A workflow engine should propagate deadlines down to child steps, bound retries within an overall budget, support cancellation, handle late results, and persist timers durably. For side-effecting activities, idempotency and compensation enable safe handling when responses are lost or tasks end ambiguously.

Timeouts should be derived from SLAs/SLOs, real latency profiles, and overall process time budgets. With dedicated error codes, metrics, traces, and fake-clock testing, timeouts become a predictable operational mechanism rather than arbitrary time caps.
