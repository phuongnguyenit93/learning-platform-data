# Propagating Time Budgets Across Sequential Operations

A request rarely executes just one operation. It may wait in a queue, resolve DNS, establish a connection, perform a TLS handshake, call another service, read/write data, retry on transient errors, and assemble the result. If each step sets its own full timeout without tracking time already spent, total duration can far exceed what the caller or user expects.

A **time budget** is the amount of time still allowed for a unit of work. A **deadline** is the final instant by which the work must complete; a **timeout** is the wait limit for a single operation or phase. When a request flows across multiple steps, the runtime should propagate the deadline or remaining budget down to each step and recalculate before starting or waiting further. Each step may spend only the remaining budget, after reserving room for subsequent steps and necessary cleanup.

This lesson belongs to the **Clocks and Timers** chapter of **RUNTIME_FUNDAMENTALS**. "Runtime" here refers to the runtime of programs and software in general, not tied to any single programming language. The principles apply to requests, tasks, workers, I/O, RPCs, pipelines, and background jobs; specific deadline and cancellation representations depend on the platform.

## 1. Why Must Time Budgets Be Propagated?

Suppose an API has a 1-second response limit. To build its response, it performs:

1. Queue wait: up to 200 ms.
2. DNS resolution and connect: up to 300 ms.
3. Call inventory service: up to 500 ms.
4. Call pricing service: up to 500 ms.
5. Assemble and serialize response: 100 ms.

If each step uses its own independent maximum timeout above, total time can reach 2.1 seconds, not even counting scheduling delays and retries. The API may reply long after the caller stopped waiting.

Instead, the request needs a shared deadline. Once the queue consumes 150 ms, remaining steps share roughly 850 ms. After connect consumes another 250 ms, subsequent operations share roughly 600 ms. Every layer must respect the same final cutoff.

### 1.1. Individual Timeouts Add Up

Suppose three sequential operations each set a 2-second timeout:

```text
Operation A: up to 2 seconds
Operation B: up to 2 seconds
Operation C: up to 2 seconds

Total duration can approach 6 seconds
```

If business requirements allow only 2 seconds for the entire chain, giving each step a 2-second timeout is wrong. You need an overall deadline and local caps that never exceed the remaining budget.

## 2. Distinguishing Timeout, Deadline, and Time Budget

| Concept | Meaning | Example |
| --- | --- | --- |
| Timeout | Maximum wait interval for an operation/phase | Connect timeout of 300 ms |
| Deadline | Final instant by which work must finish | Request must finish before instant D |
| Time budget | Amount of time remaining before the deadline | 450 ms left to process |
| Duration/elapsed time | Time already elapsed | Request has been running for 550 ms |
| Idle timeout | Limit on periods with no progress | Socket receives no new bytes for 10 seconds |

Timeouts usually configure a single operation. Deadlines coordinate multiple sequential or nested operations. Budget expresses the time still available to spend at a given point.

### 2.1. A Deadline Is Not a Fixed Per-Step Duration

A deadline is a shared target. When one step finishes early, later steps can use the saved budget; when one step runs slowly, budget for later steps shrinks automatically.

If a step also has a local cap, its effective timeout should be the smaller of the local cap and remaining budget:

```text
remaining = deadline - monotonic_now()
effective_timeout = min(local_timeout, remaining)
```

If `remaining` is already zero or negative, do not start a new operation that clearly cannot finish within the deadline.

## 3. Use a Monotonic Clock to Measure Budgets

To measure elapsed time and remaining time, use a **monotonic clock** whenever provided by the platform.

A monotonic clock is designed to measure steadily advancing intervals without jumping backward or forward due to manual clock changes or system time synchronization. A wall clock/calendar clock represents civil time and can be adjusted.

### 3.1. Why Is the Wall Clock Dangerous for Timeouts?

If a deadline is computed using the wall clock:

- Stepping the clock backward can stretch the timeout unexpectedly.
- Stepping the clock forward can expire requests prematurely.
- Time synchronization can shift timestamps while the request is in flight.

For timeouts inside a single process, calculating deadlines with monotonic time keeps subtraction stable:

```text
start = monotonic_now()
deadline = start + allowed_duration

before_each_step:
    remaining = deadline - monotonic_now()
```

### 3.2. Monotonic Timestamps Are Meaningful Only Within a Clock Domain

Never send a monotonic timestamp directly from machine A to machine B and compare it against machine B's monotonic clock. Two clock domains share no guaranteed epoch, rate, or offset.

When propagating deadlines across a network, use a protocol representation with explicit rules—such as a wall-clock deadline with clock-skew assumptions and caps, or a remaining duration adjusted for transit delay. The sections below detail this.

## 4. Creating the Deadline at the Request Boundary

Budgets are usually created where the request first enters:

```text
function handle_request(request):
    budget = request_policy.allowed_duration
    deadline = monotonic_now() + budget
    return process_request(request, deadline)
```

The deadline should be created once for the request lifecycle and passed down through layers. Avoid adding the full initial timeout again at each layer, which pushes the deadline further away.

### 4.1. Requests Carrying Caller Deadlines

If the caller sends a deadline or timeout, the receiving service should:

1. Validate format and bound values.
2. Enforce an internal maximum cap so callers cannot force the service to hold resources forever.
3. Translate the deadline/budget into the local clock domain per protocol.
4. Use that consistent local target throughout the request.

The service can pick the earlier of the caller deadline and local policy limit:

```text
effective_deadline = min(caller_deadline, local_policy_deadline)
```

Comparison is valid only after both timestamps have been converted to the same clock domain or comparable representation.

## 5. Propagating Budgets Across Sequential Operations

Suppose a request runs A, then B, then C. Each operation receives the same deadline or remaining budget recalculated right before starting:

```text
function process_request(deadline):
    result_a = run_step(A, timeout_for(A, deadline))
    if failed_or_expired(result_a):
        return result_a

    result_b = run_step(B, timeout_for(B, deadline))
    if failed_or_expired(result_b):
        return result_b

    result_c = run_step(C, timeout_for(C, deadline))
    if failed_or_expired(result_c):
        return result_c

    return build_response()
```

Crucially, B does not receive A's original budget again. It receives whatever remains when B starts.

### 5.1. Example of a Shrinking Budget

A request has a 900 ms total budget:

| Checkpoint | Elapsed Time | Remaining Budget |
| --- | ---: | ---: |
| Request received | 0 ms | 900 ms |
| After queue wait | 120 ms | 780 ms |
| After DNS/connect | 310 ms | 590 ms |
| After TLS handshake | 430 ms | 470 ms |
| After inventory RPC | 690 ms | 210 ms |
| After response serialization | 760 ms | 140 ms |

These figures are illustrative. The runtime must measure actual elapsed time rather than assuming each step uses its planned amount.

### 5.2. Reserving Budget for Final Steps

Do not let a downstream operation consume the entire budget if the request still needs to:

- Aggregate results.
- Write final state or audit records.
- Serialize the response.
- Transmit the response back to the caller.
- Clean up resources.

Reserve a portion for final steps when computing dependency timeouts:

```text
usable_budget = remaining_budget - response_reserve - cleanup_reserve
effective_timeout = min(dependency_cap, usable_budget)
```

Reserves should reflect real measurements and requirements. Too large a reserve wastes available time; too small a reserve lets a dependency finish just as the service runs out of time to reply.

## 6. Propagating Deadlines Across Nested Calls

A request may call service A, which calls B and C. If every layer sets an independent timeout, total latency can breach the root request deadline.

Helpful rules:

- Child layers inherit the parent's deadline or remaining budget.
- Child layers may impose a smaller local cap.
- Child layers must never extend the overall deadline without caller permission.
- Each layer recalculates remaining time before queueing, submitting, or waiting.

Example:

```text
API deadline: D
  -> Service A deadline: min(D, A_local_cap)
       -> Service B deadline: min(D, B_local_cap)
       -> Service C deadline: min(D, C_local_cap)
```

Even if B has a 1-second local cap, when A has only 300 ms left, B gets at most the request's remaining budget, not a full second.

### 6.1. Parallel Fan-Out

If A calls B and C in parallel, both can share the same deadline D because their executions overlap. Total duration does not necessarily equal B's time plus C's time, yet the request completes only when aggregation rules are met.

If both B and C are required, the slower branch determines completion time. If only the first valid result is needed, the request can finish early and request cancellation of the remaining branch; cancelled operations still require cleanup per contract.

## 7. Deadlines Across Queues and Worker Pools

Time spent waiting in a queue also consumes budget. Never start an already-expired job simply because a worker became free.

When enqueueing:

- Store the deadline or expiry per queue protocol.
- Prioritize jobs with tighter deadlines if the scheduler supports it.
- Drop or mark expired jobs before dispatch.

When a worker picks up a job:

1. Read the deadline.
2. Compute remaining time using the appropriate clock.
3. If expired, terminate the job per policy and skip downstream calls.
4. If time remains, cap operation timeouts to the remaining budget.

### 7.1. Queue TTL vs. Request Deadline

Queue TTL usually limits how long a message stays in a queue. A request deadline limits the entire business lifecycle, including queue wait and post-dequeue processing.

If queue TTL starts on enqueue while the request deadline started when the caller sent the request, the two boundaries differ. Systems must define clearly when each limit starts counting.

### 7.2. Avoid Processing Expired Jobs

An expired job may still sit in a queue because the queue does not purge promptly or workers ignore expiry. Workers must re-check before performing side effects.

If expiration occurs after execution started, apply cancellation or compensation per work semantics; merely marking a job expired does not stop background work automatically.

## 8. Deadlines Across DNS, Connect, TLS, and I/O

Setting up a network connection typically involves multiple steps:

1. DNS resolution.
2. TCP connect.
3. TLS handshake.
4. Sending the request.
5. Waiting for the response.
6. Reading the body or stream.

Giving each step an independent timeout equal to the total budget multiplies worst-case latency.

Use one overall deadline and cap each step to remaining budget:

```text
deadline = request_deadline

dns_timeout = min(dns_cap, remaining(deadline))
resolve_name(dns_timeout)

connect_timeout = min(connect_cap, remaining(deadline))
connect(connect_timeout)

tls_timeout = min(tls_cap, remaining(deadline))
tls_handshake(tls_timeout)

read_timeout = min(read_cap, remaining(deadline))
read_response(read_timeout)
```

If DNS already exhausted the budget, do not proceed to connect and TLS as if time remained.

### 8.1. Connect Timeout vs. Request Deadline

Connect timeout bounds only connection establishment. The request deadline spans connect, request transmission, waiting for the reply, and processing results.

A pooled connection skips DNS/connect/TLS, yet still must honor the request deadline for all remaining phases.

### 8.2. Read Idle Timeout vs. Overall Deadline

A read idle timeout bounds periods without forward progress. An overall deadline bounds total request duration.

A slow stream can send one chunk right before each idle timeout expires, resetting the idle timer continuously. Without an overall deadline, the stream can drag on indefinitely despite needing a total time limit.

## 9. Retries and Backoff Must Share the Same Budget

Retries also spend time. A request with a 1-second deadline cannot attempt three tries with 1-second waits between them and still finish within 1 second.

Before each retry:

1. Verify the operation is retryable.
2. Determine whether the prior attempt might already have produced side effects.
3. Compute remaining budget.
4. Compute backoff and jitter.
5. Wait only if backoff plus minimum time for the next attempt fit within the budget.
6. Stop retrying if the deadline expires or cancellation is requested.

Pseudocode:

```text
attempt = 0
while true:
    remaining = deadline - monotonic_now()
    if remaining <= minimum_attempt_budget:
        return DEADLINE_EXCEEDED

    result = call_dependency(timeout = min(local_cap, remaining))
    if result.success:
        return result

    if not retryable(result) or attempt == max_attempts:
        return result

    delay = backoff_with_jitter(attempt)
    remaining = deadline - monotonic_now()
    if delay + minimum_attempt_budget >= remaining:
        return DEADLINE_EXCEEDED

    wait(delay)  // must be cancellable
    attempt += 1
```

### 9.1. Retry Budgets Are More Than Attempt Counts

A cap of 3 attempts can still run too long if each attempt waits nearly until the deadline. Conversely, a deadline with no attempt limit can trigger dense retry storms on fast-failing operations.

You typically need all of:

- Overall deadline.
- Maximum attempt count.
- Backoff/jitter.
- Concurrency limits or service-level retry budgets.
- Error classification and idempotency checks.

## 10. Deadlines and Cancellation

When a deadline expires, the runtime usually marks the request expired and signals child operations to stop if possible.

However:

- Cancellation is a request, not proof the operation has stopped.
- An OS operation may complete while cancellation is being processed.
- Completion can arrive after the caller already received a timeout.
- Buffers/handles must remain valid until operations finish using them.
- Cleanup may require its own time or brief protection from immediate cancellation.

### 10.1. Propagating Cancellation to Child Tasks

When a parent task hits its deadline or is cancelled:

1. Stop submitting new operations.
2. Propagate cancellation to child tasks.
3. Reject any additional work that is no longer useful.
4. Collect final completions or cancellation acknowledgments.
5. Clean up resources exactly once.
6. Log or record tasks that fail to stop within the grace period.

Child tasks must not continue retrying after the parent deadline has expired.

### 10.2. Response Deadlines vs. Cleanup

A request may pass its caller deadline while the system still needs cleanup afterward. Distinguish:

- **Response deadline:** When the caller stops waiting for a reply.
- **Execution cancellation deadline:** When background operations need to stop.
- **Cleanup grace period:** Window allocated to release resources and record final state.

A cleanup grace period must never cause a timed-out request to reply late with success; it only ensures resources and state settle safely.

## 11. Deadlines Across Process and Network Boundaries

Within a single process, components can share a monotonic clock domain. Across machines, monotonic timestamps cannot be compared directly.

Two approaches exist for propagating deadline information:

### 11.1. Passing an Absolute Wall-Clock Deadline

The caller sends a calendar instant, such as the UTC time by which the request must finish. The receiving service translates it into an internal budget.

Advantages:

- Services share a common target cutoff.
- Network transit time automatically reduces remaining time when the receiver calculates it.

Risks:

- Clock skew across machines.
- System clock adjustments.
- Time synchronization errors.
- Misinterpretation if timezone/format is nonstandard.

Protocols must specify timezone/epoch, precision, acceptable clock-skew limits, and how past deadlines are handled. Never use unzoned local timestamps.

### 11.2. Passing Remaining Duration

The caller sends the remaining duration instead of an absolute timestamp.

Advantages:

- Avoids comparing monotonic clocks across machines.
- Easily interpreted as a local budget.

Risks:

- Transit time is omitted if the protocol sends the duration as of transmission time.
- Intermediate proxies/retries might accidentally re-grant the full duration.
- Protocols must define where countdown starts and whether each hop deducts spent time.

When using remaining duration, measure or account for transit time per protocol so deadlines are not inadvertently extended. Standardized absolute deadlines can be paired with local monotonic deadlines upon receipt.

### 11.3. Never Send Monotonic Timestamps Across Machines

Machine A's monotonic timestamp has no valid comparison against machine B's monotonic timestamp. Each machine must translate received deadline info into its own local clock domain.

## 12. Deadlines and Clock Skew in Distributed Systems

Clock skew is the offset between different machines' clocks. If caller and service skew apart, an absolute deadline may be interpreted early or late.

Mitigations:

- Synchronize wall clocks with appropriate infrastructure mechanisms.
- Bound acceptable clock skew.
- Cap maximum caller-requested deadlines.
- Convert received deadlines into the local monotonic clock once.
- Track actual per-hop request durations.
- Never use wall clock for in-process elapsed-time measurements.

When tight deadlines are required, design protocols that explicitly account for transit time and skew rather than passing a bare duration number that services reset.

## 13. Time Budgets for Parallel Steps

When a request calls multiple dependencies in parallel, do not sum branch timeouts as if they were sequential. All branches are bound by the same overall deadline.

Example:

```text
deadline = now + 800 ms

start inventory call with deadline
start pricing call with deadline
start profile call with deadline

wait for required results until deadline
cancel or ignore remaining work according to policy
```

If all results are required, the request waits until the slowest branch finishes or the deadline expires. If only a quorum or first result is needed, it can finish early while handling cancellation/late completions for remaining branches.

### 13.1. Fan-Out Amplifies Load

A request fanning out to 20 dependencies launches 20 concurrent operations. Even under one deadline, they still consume connections, buffers, and workers. Use concurrency limits and backpressure so fan-out does not overload the system.

### 13.2. Branch Deadlines vs. Overall Deadline

A branch may have a local cap shorter than the overall deadline—for example, pricing capped at 150 ms so enough time remains for aggregation. However, a local cap must never exceed the request's remaining budget.

## 14. Timers and Scheduler Latency

Timers do not guarantee callbacks run at the exact deadline instant. Usually they simply mark work runnable when due; the scheduler still must dispatch it.

Actual latency can include:

- Timer resolution.
- Timer coalescing or tick granularity.
- Event loop lag.
- Long run queues.
- Busy worker pools.
- CPU contention or system suspend.

Therefore, when a timer callback runs, recalculate remaining time using the monotonic clock. Never assume the callback running means current time equals the exact deadline.

### 14.1. Deadlines Are Not Real-Time Guarantees

A deadline is an application-requested limit. It does not guarantee a general-purpose OS scheduler can run every task on time. Hard real-time guarantees require verified real-time runtimes, schedulers, OSes, and hardware.

## 15. Allocating Budget Across Queue, Execution, and Response

A request can allocate budget across phases:

| Phase | Example Budget | Purpose |
| --- | ---: | --- |
| Queue wait | 100 ms | Prevent requests from lingering too long in queues |
| Dependency calls | 550 ms | Time reserved for downstream work |
| Retry/backoff | 100 ms | Retry only when time permits |
| Aggregate/serialize | 100 ms | Combine data and build response |
| Cleanup reserve | 50 ms | Reclaim resources and record final state |

This is only illustrative. Shared deadlines are often better than hard-coded per-phase splits, though reserves stop one dependency from consuming everything.

### 15.1. Avoid Wasting Budget Through Rigid Splits

If queue wait takes only 10 ms instead of 100 ms, unused budget should carry forward to later steps while the overall deadline allows. Local hard caps remain helpful for bounding individual dependencies without needlessly wasting global budget.

### 15.2. Request Budget vs. Operation Budget

A request may spawn child operations with shorter local timeouts. A child operation owns no time beyond the request; it merely draws from a share of the parent's budget.

## 16. End-to-End Example: Data Aggregation API

An API must fetch profile, pricing, and inventory data and respond within 700 ms.

### 16.1. Initialization

Upon receiving the request, the API computes a local monotonic deadline. It reserves 80 ms for queue/dispatch and 70 ms for response assembly/cleanup, leaving the remainder for dependencies.

### 16.2. Parallel Dependency Calls

The API dispatches three calls with effective deadlines not exceeding the request deadline. Each service receives the deadline per protocol, converts to its local clock domain, and caps according to local policy.

### 16.3. One Slow Dependency

After 500 ms, profile and pricing have returned while inventory is still pending. The API checks remaining time; if 130 ms remain, it may wait up to that bound or trigger an allowed fallback. It never grants inventory a fresh 700 ms.

### 16.4. Deadline Exhausted

The API marks the request timed out, sends cancellation to in-flight operations, suppresses late replies, and keeps operation contexts/buffers alive until final completions settle. If inventory could have side effects, reconcile using operation IDs.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as API
    participant P as Profile
    participant R as Pricing
    participant I as Inventory
    C->>A: Request + deadline/budget
    A->>A: Create local monotonic deadline
    par Fan-out with shared deadline
        A->>P: Call with remaining budget
        A->>R: Call with remaining budget
        A->>I: Call with remaining budget
    end
    P-->>A: Result
    R-->>A: Result
    Note over A,I: Inventory is slow; budget keeps shrinking
    A->>I: Cancel when deadline expires
    I-->>A: Late completion/cancel result may arrive
    A->>A: Clean up and finalize request
    A-->>C: Response before deadline or timeout
```

## 17. Measurement and Diagnostics

Useful metrics:

| Metric | Meaning |
| --- | --- |
| Request deadline | Final cutoff of the request |
| Remaining budget at each hop | Budget left upon entering each service |
| Queue wait duration | Time spent waiting for a worker/queue |
| Per-stage duration | Time spent in DNS, connect, TLS, RPC, read/write, and aggregation |
| Deadline exceeded count | Count of expired requests |
| Timeout by stage | Timeouts broken down by step |
| Retry/backoff duration | Duration and count of retries |
| Cancellation propagation latency | Time from cancel request until operation stops |
| Late completion count | Completions arriving after deadline/cancellation |
| Scheduler/event-loop lag | Dispatch delay for runnable work |
| Budget at downstream entry | Actual budget forwarded to dependencies |
| Response/cleanup reserve usage | Time consumed by response assembly and cleanup |
| Clock skew estimate | Measured clock offset across machines if monitored |

### 17.1. Symptoms and Probable Causes

| Symptom | Probable Cause | What to Check |
| --- | --- | --- |
| Requests breach SLA without individual RPC timeouts | Per-step timeouts adding up | Verify shared deadline and remaining at each hop |
| Downstream keeps running after caller times out | Deadline/cancellation not propagated | Check propagation and late completions |
| Retries stretch request duration | Backoff excluded from budget | Measure retry duration and remaining before each attempt |
| Queues hold many expired jobs | Workers do not check deadline before dispatch | Check expiry/deadline at dequeue time |
| Child service gets larger budget than parent | Intermediate layer resets initial timeout | Trace deadlines/budgets across hops |
| Timeouts fire too early or too late | Local wall clock usage or clock skew | Verify monotonic clock usage and domain conversions |
| Timer callbacks fire late | Event loop/worker queue congestion | Measure timer lag, run queue, and handler duration |
| Request lacks time to serialize reply | Dependency consumed full budget | Add response/cleanup reserves |
| Cancelled operation still holds buffers | Did not await final completion/cancel | Check operation lifecycle and resource ownership |

### 17.2. Investigation Process

1. Identify the root deadline and when counting began.
2. Log remaining budget at every queue, worker, and service hop.
3. Measure stage durations using a local monotonic clock.
4. Check whether local timeouts are being reset to initial defaults.
5. Separate queue wait, execution time, scheduler delay, and network transit.
6. Verify retries and backoff stay within the same deadline.
7. Verify cancellation reaches child operations and late completions clean up properly.
8. Verify cross-machine deadline protocol and clock-skew assumptions.
9. Check whether response/cleanup reserves match actual latency.

## 18. Safe Design Principles

- **One deadline per request:** Create at ingress and pass down through layers.
- **Continuously recompute remaining:** Before enqueueing, dispatching, calling dependencies, retrying, and waiting for completion.
- **Use monotonic clocks internally:** Measure elapsed/remaining locally without wall-clock timeouts.
- **Never transmit raw monotonic timestamps across machines:** Convert via protocol deadlines/budgets with clear semantics.
- **Cap local timeouts by parent budget:** Use `min(local_cap, remaining)`.
- **Count queue wait and backoff:** Waiting time also spends budget.
- **Keep reserves:** Protect time for aggregation, response serialization, and cleanup.
- **Check before starting:** Do not start new operations when budget is insufficient.
- **Propagate cancellation:** Stop child work when parent deadline expires where possible.
- **Keep lifetimes until completion:** A cancellation request does not permit freeing buffers immediately.
- **Bound retries and fan-out:** Prevent load amplification late in the budget.
- **Instrument every hop:** Log/trace remaining budget to spot layers dropping deadlines.

## 19. Common Misconceptions

**"If each step has a 1-second timeout, the total request takes at most 1 second."** Incorrect. Sequential timeouts add together.

**"Just pass the initial timeout to every service."** Incorrect. Each hop must receive the remaining budget, not reset the whole duration.

**"Wall clocks are always fine for measuring timeouts."** Incorrect. Calendar clocks can be adjusted; monotonic clocks fit internal elapsed time.

**"You can send a monotonic timestamp from one machine to another."** Incorrect. Monotonic clocks belong to distinct clock domains.

**"Queue wait does not count toward request time."** If the deadline spans the entire request, queue wait spends budget too.

**"Retries don't affect the deadline because they are just retries."** Incorrect. Backoff and every attempt consume request time.

**"Timeout means the operation stopped."** Incorrect. Cancellation may still be in progress and completion may arrive late.

**"Timer callbacks run right at the deadline."** Not guaranteed. Timers only make work runnable; the scheduler/event loop can dispatch late.

**"Parallel fan-out branches can have independent timeouts."** Branches must still share the overall deadline and limit concurrency.

**"Reserving budget is wasteful."** Reserves give responses and cleanup time to finish; size them based on empirical data.

## 20. Self-Check

**Question 1.** A request has a 1-second deadline and executes three sequential RPCs. Should each RPC be given a 1-second timeout?

**Answer:** No. Each RPC must use the remaining budget of that same deadline; resetting 1 second at each step allows total duration to exceed 1 second.

**Question 2.** Why use a monotonic clock to calculate remaining budget within a process?

**Answer:** Because it is designed to measure elapsed time steadily without jumping due to wall-clock adjustments.

**Question 3.** Can monotonic timestamps from two machines be compared directly?

**Answer:** No. Each machine has its own clock domain/epoch; protocols must pass deadlines or durations with explicit conversion rules.

**Question 4.** Does queue wait consume request budget?

**Answer:** Yes, when the deadline covers the whole request. Workers should verify the deadline upon dequeueing to avoid running expired jobs.

**Question 5.** A retry allows three attempts, each consuming nearly the entire remaining budget. Is this sensible?

**Answer:** No. Account for attempt counts, backoff, minimum time for the next attempt, and the overall deadline together.

**Question 6.** When a parent deadline expires, are child tasks immediately cancelled?

**Answer:** Not necessarily. Cancellation is a request; child tasks may take time to stop and completions may still arrive. Resources must live until operations finish using them.

**Question 7.** Why reserve budget for the response?

**Answer:** To stop dependencies from exhausting the entire budget and leaving no time to assemble, serialize, send the reply, and clean up.

**Question 8.** Does a timer callback firing past the deadline mean the deadline was extended?

**Answer:** No. When the callback runs, recompute remaining time on the monotonic clock; scheduler delay never extends a deadline.

**Key Takeaway:** A chain of operations must share a single request deadline. Every layer recalculates remaining time using a monotonic clock and caps local timeouts to the remaining budget; queue wait, retries, backoff, and downstream calls all spend time. Over the network, never send raw monotonic timestamps between hosts; use a deadline/budget protocol with clear semantics and clock-skew accounting. When the deadline expires, propagate cancellation while waiting for operations to reach terminal state before cleanup. Reserve budget for responses and cleanup, and measure remaining budget at every hop so the runtime enforces end-to-end time limits.
