# Unspecified Behavior and Diagnostic Limits of Runtimes

When a program runs, developers often rely on observed patterns: an operation always seems to finish in a few milliseconds, one thread consistently wakes before another, temporary files seem to vanish when a process exits, or a bug appears only under heavy load. Yet what happened across a handful of runs does not automatically become a runtime guarantee. When environments, execution schedules, versions, load, or resource states shift, the program may behave differently.

Proper error handling and recovery require distinguishing **what is guaranteed by contract**, **what merely happens commonly**, **what depends on implementation or environment**, and **what has no guaranteed outcome**. At the same time, you must understand the limits of logs, stack traces, dumps, metrics, and tracing: they provide evidence of partial observed state, rarely proving the entire cause alone. Reliable diagnosis separates known facts from hypotheses, inspects observation boundaries, and selects recovery actions proportional to confidence levels.

In the **RUNTIME_FUNDAMENTALS** module, this lesson addresses program and software runtimes in general, independent of any specific programming language. Terms such as *undefined behavior* carry formal meanings in specific language or platform specifications; do not apply them as catch-all labels for every strange runtime behavior. The focus here is operational contracts, nondeterminism, observability limits, and building resilient systems.

## 1. Contracts and What Runtimes Actually Guarantee

### 1.1. Contracts Define Expectation Boundaries

A runtime, API, protocol, or service defines a **contract**: accepted inputs, valid states, possible return outcomes, raisable errors, operation ordering, and conditions callers may rely upon.

For example, an API may guarantee:

- An operation returns success once data has been accepted into an internal buffer.
- A completion callback is invoked at most once.
- A mutex has only one owner at a time.
- A stream returns the actual byte count read, which may be less than requested.
- A committed transaction persists at the advertised durability level.

These commitments have specific scopes. "Data accepted into a buffer" does not mean data reached the physical device; "callback invoked at most once" does not guarantee the callback is invoked in every scenario.

### 1.2. Observed Behavior Is Not Automatically a Contract

Suppose a program runs 1,000 times in tests and Worker A always runs before Worker B. If documentation does not guarantee that ordering, the program must not rely on it. A new runtime version, different core count, or different system load can alter execution order.

~~~text
Observed in one environment:
  A usually runs before B
          │
          ▼
Insufficient to conclude:
  Runtime guarantees A always runs before B
~~~

Frequently repeated behavior may merely be an accidental artifact of the current implementation, load, timing, or hardware.

### 1.3. Contract Layers

A program may depend on multiple layers:

| Layer | Examples of Defined Guarantees |
|---|---|
| Application | Business rules, operation order, valid state |
| Runtime/API | Semantics of tasks, streams, locks, callbacks, exceptions |
| Operating system | Permissions, process lifecycles, file handles, signals |
| Protocol | Framing, ACKs, timeouts, ordering, retries |
| Storage/device | Atomicity, durability, caches, and device errors |
| Hardware | Memory models, instruction behavior, hardware limits |

A guarantee at one layer does not automatically extend to another. For example, a network protocol may guarantee in-order byte delivery on one connection yet not guarantee in-order application processing if the server fans messages across multiple workers.

### 1.4. Read Contracts Conditionally

Commitments typically hold only while preconditions are met:

- Handles remain open and belong to the proper owner.
- Inputs stay within supported ranges.
- Callers obey synchronization rules.
- The system stays within quotas and resource limits.
- APIs are called from the correct thread or executor.
- Transactions and storage syncs complete per procedure.

Once preconditions break, you can no longer assume contract guarantees still hold.

## 2. Commitment Levels and Unspecified Behavior

### 2.1. Specified and Guaranteed

Behavior is specified when the contract clearly defines conditions and outcomes. If the caller satisfies preconditions, it may rely on the documented postconditions.

Example: a queue API guarantees FIFO order for items successfully enqueued from a single producer within a stated scope. The program can rely on that ordering strictly within that stated scope.

### 2.2. Implementation- or Environment-Dependent

Certain details vary across implementations, OSes, architectures, or configurations:

- Default buffer sizes.
- Worker pool sizing.
- Scheduler priority policies.
- How the runtime picks executors for continuations.
- File handle limits.
- How a specific device error class is handled.

When a contract states a detail is implementation-chosen, read the active implementation's configuration or docs—or avoid depending on that detail.

### 2.3. Unspecified Behavior

In certain formal specifications, *unspecified behavior* denotes cases where the spec allows multiple possibilities without requiring implementations to choose or document a fixed one. Programs must work properly across all permitted outcomes.

At a general runtime level, we can speak more broadly of **under-specified behavior**. Still, avoid applying formal spec terminology if the contract itself does not use it.

Conceptual example: if an API does not promise execution order between two independent tasks, A may run before B or B before A. Both are valid; application logic must not require an unpromised order.

### 2.4. Implementation-Defined Behavior

In specifications that define *implementation-defined behavior*, the implementation may pick one behavior and must document its choice. Choices can vary across implementations, yet users can verify the chosen behavior in the corresponding docs.

In operations, verify the exact runtime version, OS, config, and implementation docs rather than extrapolating from another host.

### 2.5. Undefined Behavior

*Undefined behavior* carries a formal meaning in certain specifications, especially at the language or platform level: once a program violates stated rules, the specification places no requirements on subsequent behavior.

This does not simply mean "the runtime will throw an error" or "the program will definitely crash". Results can manifest in any way, and observing a consistent outcome does not make the behavior valid.

Do not label every race condition, timeout, network glitch, or cross-OS difference as formal undefined behavior. Match terminology accurately to the contract under discussion.

### 2.6. Comparing Commitment Levels

| Level | Meaning | Design Approach |
|---|---|---|
| Guaranteed | Contract specifies clear outcomes or bounds | Can rely upon under stated conditions |
| Implementation-defined | Implementation chooses and documents behavior | Inspect implementation docs/configuration |
| Unspecified | Multiple outcomes allowed, no fixed choice mandated | Do not depend on one specific outcome |
| Uncovered by contract | Lacks commitments at current scope | Avoid guessing; seek clearer contracts or handle all possibilities |
| Formal undefined behavior | No requirements on behavior after violating rules | Eliminate the violation; never rely on observed symptoms |

## 3. Environment-Dependent Behavior

### 3.1. Runtimes Do Not Run in a Vacuum

Actual behavior depends on:

- Runtime and library versions.
- OS and kernel.
- CPU architecture and memory model.
- Core counts and scheduler settings.
- RAM, swap, and process resource limits.
- Filesystem types and storage devices.
- Networks, proxies, DNS, and external services.
- Environment variables, permissions, and sandboxes.
- System load and competing processes.

Two machines running the same binary can behave differently if any condition above differs.

### 3.2. Timing and Scheduling

Concurrent programs generally lack fixed execution ordering among independent tasks. Timing shifts with schedulers, interrupts, I/O completions, cache misses, page faults, and system load.

A race condition absent in light tests can surface when:

- Worker counts increase.
- Threads preempt at different points.
- I/O finishes faster or slower.
- Logging alters timing.
- CPUs have different core counts or memory topologies.

Never treat "could not reproduce on dev laptop" as proof a bug is gone.

### 3.3. Resource Exhaustion

Operations that normally succeed can fail upon:

- Out of memory.
- Out of file descriptors/handles.
- Out of connection pool slots.
- Full queues.
- Out of disk space or quotas.
- Exhausted worker or thread slots.
- CPU/time throttling by containers or supervisors.

If contracts allow resource errors, handle them as expected possibilities rather than assuming them impossible because tests never hit them.

### 3.4. Platform Differences

Platforms vary on:

- Filesystem case sensitivity.
- Permissions and deleting open files.
- Signals and process termination.
- Data type sizes and alignment.
- Default newlines and encodings.
- Rename semantics and durability guarantees.
- Scheduling and priority policies.

Cross-platform software should build on supported abstractions/contracts and verify differences affecting correctness.

## 4. Faults, Errors, and Failures

### 4.1. Fault Is the Underlying Cause or Defect

A **fault** is a defect or abnormal condition capable of causing deviation. Examples:

- A bit flip in memory or storage.
- An unresponsive dependency.
- Unsynchronized thread access.
- Misconfiguration.
- Corrupted input data.
- A false assumption about execution ordering.

### 4.2. Error Is the Detected Incorrect State

An **error** is an incorrect state or result observed by a component—such as a checksum mismatch, failure to open a file, request timeout, or rolled-back transaction.

Errors may be caught immediately, caught late, or go undetected.

### 4.3. Failure Is a Service Failing Its Requirements

A **failure** is the external manifestation when a system fails to deliver expected behavior to users or callers. Examples:

- Process exits.
- Request receives no timely response.
- Wrong data is returned.
- A side effect happens twice.
- System stays alive yet stops making progress.

~~~text
Fault
  │ may trigger
  ▼
Error
  │ may propagate into
  ▼
Failure

Not every fault is detected.
Not every error leads to a failure.
~~~

Systems can mask faults or recover errors before users ever observe failures. Conversely, undetected faults can cause silent data corruption.

### 4.4. Distinct Failure Modes

| Failure Mode | Manifestation |
|---|---|
| Fail-stop | Component halts and ceases serving |
| Crash failure | Process or node exits unexpectedly |
| Omission failure | Fails to send, receive, or process an expected message |
| Timing failure | Responds too early, too late, or outside deadline |
| Value/response failure | Component returns wrong or invalid results |
| Fail-slow | Component stays up yet responds abnormally slowly |
| Partial failure | Part of the system fails while other parts keep running |

Classifying modes guides remedies. Restarts handle crashes yet do not fix wrong answers; retries help transient omissions yet risk duplicating side effects; timeouts catch timing failures yet do not prove execution stopped.

## 5. Partial Failure and Uncertain State

### 5.1. Part of a System Can Fail While Other Parts Run

In distributed software, a client can lose server connectivity while the server keeps running. A service can reach its database yet fail to reach its message broker. A worker can finish processing yet fail to deliver an ACK.

This is **partial failure**: there is no simple global state of "system alive" vs. "system dead".

### 5.2. Timeouts Do Not Reveal Final Outcomes

If a client times out after sending a request, the server may:

- Have never received the request.
- Still be processing it.
- Have committed while the response was lost.
- Have failed without sending the error yet.

The client knows only that no reply arrived within the deadline. It cannot deduce business state with certainty.

### 5.3. Unknown Outcomes Must Be Explicitly Represented

When the system cannot tell whether an operation occurred, keep an **unknown outcome** state instead of forcing success or failure.

Potential resolutions:

- Query via operation ID.
- Retry safely via idempotency keys.
- Reconcile against authoritative data sources.
- Await published terminal states.
- Escalate to manual handling if side effects cannot be auto-resolved.

### 5.4. Do Not Over-Extrapolate From a Single Health Check

Liveness proves only that a process passed a liveness probe. Readiness shows willingness to take work. Dependency health shows a dependency responds. None of these proves a specific request committed or data stays intact.

## 6. Nondeterminism and Hard-to-Reproduce Bugs

### 6.1. What Is Nondeterminism?

**Nondeterminism** occurs when identical inputs or logical operations yield different results due to shifting factors like execution schedules, timing, external data, or event ordering.

Not all nondeterminism is a bug. Concurrent systems permit many valid execution orders. Bugs arise when programs rely on unguaranteed ordering or fail to protect invariants across permitted interleavings.

### 6.2. Heisenbugs

A **Heisenbug** is an informal term for a bug that changes or disappears when observed, debugged, or instrumented. Examples:

- Adding logging alters timing so a race stops triggering.
- Debuggers slow threads down.
- Tracing adds latency and flips completion orders.
- Rerunning tests shifts scheduler choices.

Never conclude instrumentation "fixed" the bug. It merely shifted the trigger conditions.

### 6.3. Race Conditions

Race conditions occur when outcomes depend on the timing or ordering of competing operations. Under specific memory models, data races can produce severe consequences beyond merely picking an alternate valid order; adhere to the relevant runtime/language contract.

Conceptual example:

~~~text
Thread A: checks state == READY
Thread B: transitions state to STOPPING
Thread A: uses now-closed resource
~~~

If check and use are not synchronized atomically, A can touch the resource after B closed it.

### 6.4. Timing Bugs Are Not Always Memory Data Races

Bugs can stem from deadlines, timeouts, message ordering, retries, or shifting external state without any bad concurrent memory access. Distinguish memory races, resource races, protocol races, and timing races.

## 7. Limits of Logs

### 7.1. Logs Record Only What Code Chose to Emit

Logs are not a complete record of reality. They hold only events explicitly emitted by code or runtimes within configured levels and collector capacity.

Errors can happen between two log lines. Absence of an error log does not prove absence of an error.

### 7.2. Logs Can Be Lost or Delayed

Logs may be buffered, written asynchronously, shipped over networks, or batched. Process crashes lose unflushed buffered logs. Overloaded collectors drop or delay entries.

Displayed log order can also diverge from actual event order across concurrent threads or skewed machine clocks.

### 7.3. Timestamps Do Not Establish Absolute Ordering

Wall-clock time can jump due to NTP syncs, admins, or hypervisors. Different hosts skew apart. Timestamps alone cannot prove strict distributed event ordering.

Combine:

- Monotonic clocks for intra-process durations.
- Sequence numbers or logical clocks for protocol ordering.
- Correlation/trace IDs to link events belonging to one operation.
- Wall timestamps for approximate human correlation.

### 7.4. Logging Can Alter Behavior

Logging consumes CPU, locks, I/O, and memory. Adding logs inside contended regions shifts timing, raising or hiding race probabilities. Excessive logging can fill disks or cause backpressure.

Keep log levels disciplined, formats structured, volumes bounded, and secrets or unnecessary personal data excluded.

## 8. Limits of Stack Traces and Crash Dumps

### 8.1. What Do Stack Traces Tell Us?

Stack traces capture active call frames at sampling or exception/crash capture time. They illuminate call paths, yet rarely reveal:

- Full history leading to the fault.
- Which earlier thread mutated the data.
- Which external request triggered the state.
- Which side effects already committed.
- Why state became invalid.

### 8.2. Stack Traces Can Be Incomplete or Imprecise

Frames can be compiler-optimized, inlined, stripped of symbols, or unwound poorly under stack corruption. Dumps may lack sufficient memory regions, modules, or debug symbols for accurate interpretation.

Without symbols matching the exact binary build, raw dump addresses resist mapping to source functions or lines.

### 8.3. Dumps Are Point-in-Time Snapshots

Crash or memory dumps record partial state at capture instant. They do not record prior event timelines and omit state on remote machines or external services.

Dumps can also hold secrets, tokens, user payloads, or sensitive data. Enforce access controls, retention caps, transfer policies, and redaction procedures.

### 8.4. A Stack Trace Does Not Prove Root Cause

The top frame is often where the error was detected, not created. A reader function might crash upon inspecting data corrupted earlier by a different thread's write.

Root-cause analysis must combine stacks, logs, traces, inputs, state transitions, versions, and environment conditions.

## 9. Limits of Metrics, Tracing, and Telemetry

### 9.1. Metrics Are Aggregates

Metrics like CPU utilization, request latency, queue depth, or error rates reveal trends and anomalies. Yet aggregates cannot pinpoint which exact request or operation misbehaved.

Low CPU does not prove health; the process might be deadlocked or blocked on dependencies. High CPU does not prove an infinite loop; it could reflect valid load or a retry storm.

### 9.2. Distributed Traces Can Drop Spans

Traces link spans across services, yet spans can disappear due to sampling, exporter errors, broken context propagation, or uninstrumented components. Missing spans do not prove a component never executed.

Trace IDs connect operations yet do not prove strict cross-host ordering or confirm transaction commits.

### 9.3. Sampling and Aggregation

Sampling cuts telemetry cost yet risks dropping rare failing requests. Aggregation hides outliers or merges distinct error classes into one counter.

For rare incidents, apply selective retention—such as tail-based error sampling, recording operation IDs, and keeping minimal lookup metadata.

### 9.4. Observability Does Not Replace Correctness

Having logs, metrics, and traces does not make systems correct. Observability aids visibility and investigation; correctness demands contracts, invariants, synchronization, transactions, and validation.

## 10. Distinguishing Symptoms, Correlation, and Causation

### 10.1. Symptoms

Symptoms are observable effects:

- Rising request timeouts.
- A worker becoming unresponsive.
- Growing queue depth.
- Process restarts.
- Checksum mismatches.
- Some users receiving stale data.

### 10.2. Correlation

Two events may coincide—such as rising CPU alongside request timeouts. That alone does not prove high CPU caused timeouts; both could stem from a retry storm or a slow dependency.

### 10.3. Root Cause

The root cause is the condition or chain of conditions generating the failure within investigation scope. Incidents often involve multiple contributing factors:

- An unguaranteed ordering assumption.
- An unbounded queue.
- Retries lacking backoff.
- A lock held across blocking I/O.
- A slow dependency lacking an overall deadline.

### 10.4. State Conclusions With Confidence Levels

Distinguish:

- **Confirmed:** backed by direct, sufficient evidence.
- **Probable:** consistent with multiple pieces of evidence while alternatives remain.
- **Undetermined:** available data cannot separate competing explanations.
- **Ruled out:** evidence contradicts the hypothesis.

Never declare "the root cause is definitely X" based merely on a correlated timestamp or a single stack frame.

## 11. Recovery Does Not Mean Masking Errors

### 11.1. Recovery Must Preserve Invariants

Proper recovery returns state to a contract-valid condition. Restarting a process may free some resources yet does not repair unfinished transactions or corrupted data.

### 11.2. Fail-Fast vs. Fail-Safe

- **Fail-fast:** detect invalid conditions and stop early rather than building harder-to-contain bad state.
- **Fail-safe:** when normal operation is impossible, fall back to a business-safe state.

For example, if security config cannot be read, a service refuses to start instead of falling back to weak defaults. A hardware controller drops into a safe idle state upon losing control connectivity.

Not every system should fail-fast immediately; balance fault tolerance against business impact.

### 11.3. Containment

**Fault containment** limits blast radius:

- Isolating faulty workers.
- Setting task time and resource caps.
- Separating processes or sandboxes.
- Enforcing bounded queues.
- Quarantining malformed input data.
- Avoiding overly broad shared mutable state.

Containment keeps local faults from escalating into system-wide outages.

### 11.4. Layered Recovery Levels

Potential recovery levels:

1. Retry an idempotent operation.
2. Restart a worker or connection.
3. Rebuild a regenerable cache.
4. Roll back an uncommitted transaction.
5. Replay messages from durable queues.
6. Restore from checkpoints.
7. Restart a process or instance.
8. Fail over or enter degraded mode.
9. Reconcile or restore data from authoritative sources.

Choose the smallest level capable of restoring invariants. Restarting whole processes disrupts service and cannot undo miscommitted data.

## 12. Retries, Fallbacks, and Risk of Introducing New Errors

### 12.1. Retries Can Amplify Failures

When a dependency slows down, immediate retries pile on load and spawn more timeouts. A minor glitch can snowball into a broad outage.

Retries require:

- Retryable error classification.
- Backoff and jitter.
- Overall deadlines.
- Retry budgets.
- Idempotency or deduplication on side effects.

### 12.2. Fallbacks Can Skew Data

Cached or default fallbacks preserve availability yet must signal stale or reduced accuracy. Inappropriate fallbacks turn clear failures into silent wrong answers.

### 12.3. Circuit Breakers

Circuit breakers halt calls to persistently failing dependencies to avoid worsening outages. Yet opening a circuit neither repairs the dependency nor resolves requests already stranded in unknown outcomes.

### 12.4. Do Not Retry Unrecoverable Errors

Validation errors, permission denials, or version conflicts usually demand fixing inputs, granting permissions, or re-reading state. Resending identical requests wastes load without altering conditions.

## 13. Reproducibility and Investigating Elusive Bugs

### 13.1. Record Environmental Conditions

To compare runs, log relevant context:

- Build/version and dependency versions.
- OS, kernel, and architecture.
- Runtime configurations and feature flags.
- CPU/RAM/handle/quota limits.
- Thread pool, queue, and timeout settings.
- Inputs or input fingerprints.
- Operation/correlation IDs.
- Dependency and network states.
- Timestamps and sequences of key events.

Do not collect everything on every request; choose metadata sufficient to separate hypotheses within data-policy rules.

### 13.2. Deterministic Replay

If a system logs input events, sequences, and needed state, segments of execution can be replayed for debugging. However, replay reproduces outcomes accurately only if all influencing factors are controlled or simulated:

- Event ordering.
- Dependency responses.
- Clocks/timers.
- Random seeds.
- Relevant scheduling or interleavings.
- Initial state.

Replaying high-level business logs does not automatically reproduce thread-level races.

### 13.3. Fault Injection

Fault injection deliberately triggers failures in test environments:

- Dropping connections.
- Injecting latency.
- Returning errors or truncated responses.
- Filling queues or disk quotas.
- Halting workers mid-stage.
- Killing processes at checkpoint boundaries.
- Slowing or blackholing dependencies.

The goal is verifying invariant preservation and contract recovery—not merely testing happy paths.

### 13.4. Stress Tests and Repeated Runs

Repeating tests under varied concurrency, load, and timing boosts bug exposure. Still, failing to reproduce proves nothing about non-existence. Combine logic verification, instrumentation, fault injection, and contract analysis.

### 13.5. Do Not Make Instrumentation a Precondition

If a bug vanishes when debug flags or logs turn on, treat that as a clue about timing or memory layout, not proof of a fix. Consider low-overhead sampling, ring buffers, conditional tracing, or testing on production-like builds.

## 14. Limits of Verification and Testing

### 14.1. Tests Cover Only Executed Cases

A passing test suite proves only that those specific cases passed under those conditions. It does not prove correctness across all schedules, inputs, environments, or failure modes.

### 14.2. Test Environments Diverge From Production

Production differs from test in:

- Data volumes.
- Client and worker counts.
- Network latencies.
- Dependency failure rates.
- Access permissions.
- Quotas and resource caps.
- OS/runtime versions.
- Uptimes and update cycles.

### 14.3. Invariant Testing

Rather than asserting only one fixed output, assert invariants that must hold universally:

- No two owners hold an exclusive mutex simultaneously.
- Balances stay non-negative where prohibited.
- One idempotency key never creates two business records.
- Queues never exceed configured limits.
- Messages are ACKed only after side effects commit per contract.
- Post-shutdown, no worker touches closed resources.

Invariant checks typically carry higher value than asserting one unguaranteed execution order.

## 15. When to Fail, Retry, Degrade, or Quarantine?

| Situation | Potentially Appropriate Action | Reason |
|---|---|---|
| Malformed input | Reject/fail request | Retrying the same input will not fix it |
| Transient dependency fault, idempotent op | Retry with backoff within deadline | Can recover without duplicating side effects |
| Outcome possibly committed but ACK lost | Query/reconcile via operation ID | Avoid guessing and duplicate effects |
| Cache failure where regenerable | Rebuild cache or run degraded | Cache is not authoritative state |
| Corrupted input data | Quarantine and record | Prevents further state corruption |
| Isolated worker fault | Restart worker after checking state | Bounds blast radius |
| Data invariant violated | Fail closed, halt writes, recover | Prevents amplifying corruption |
| Prolonged dependency overload | Circuit breaker and load shedding | Protects system from retry storms |
| Cannot verify whether side effect occurred | Keep unknown outcome and reconcile | Avoids extra side effects via blind retry |

No single recovery policy fits every failure. Decisions depend on idempotency, data criticality, reconstructibility, and continuation risk.

## 16. Comprehensive Example: Load-Dependent Bug

A service processes requests via a worker pool. Simple tests all succeed. Under high production load, latency climbs, timeouts appear, and users occasionally see duplicate results.

### 16.1. What Is Known

- Request timeouts rise alongside queue depth.
- Some clients resend requests after timing out.
- Server logs show similar payloads arriving close together.
- Some responses finish after clients already timed out.

### 16.2. What Cannot Yet Be Concluded

- You cannot assume the server skipped processing simply because the client timed out.
- Identical payloads do not prove two requests share one business intent.
- Missing response logs do not prove the server failed to commit.
- Queue depth rising with latency does not prove the queue is the sole root cause.

### 16.3. Hypotheses to Test

1. Clients generate a fresh idempotency key per retry.
2. Server deduplication checks are non-atomic under concurrent arrival.
3. Worker pool saturates due to a slow dependency.
4. Multi-layer retries multiply call counts.
5. Responses drop after transaction commits.

### 16.4. Evidence to Gather

- Stable operation ID across retries.
- Distinct attempt ID per transmission.
- Timestamps for receipt, processing start, commit, and response send.
- Queue wait times and worker utilization.
- Deduplication records alongside transaction status.
- Retry counts, deadlines, and backoffs.
- Distributed traces spanning client, server, and database.

### 16.5. Mitigations

- Keep one idempotency key per operation.
- Enforce atomic claims/unique constraints on the server.
- Bound retries with deadlines and budgets.
- Add backoff/jitter.
- Partition queues and cap concurrency per dependency.
- Query operation status on unknown outcomes.
- Report success only upon reaching defined business confirmation.

This example shows diagnosis requires multi-layer evidence. One metric or log line points where to look rather than crowning a root cause.

## 17. Disciplined Diagnostic Workflow

1. **Record exact symptoms.** Who observed it, which operation, what wrong result, and over which timeframe?
2. **Identify relevant contracts.** What do the API, runtime, OS, protocol, or storage commit to?
3. **Separate facts from hypotheses.** What do logs/dumps confirm vs. what is still speculation?
4. **Determine blast radius.** Single request, worker, process, instance, or entire system?
5. **Construct timelines.** Use operation IDs, sequence numbers, and monotonic durations where appropriate.
6. **Inspect environment.** Versions, configs, resource limits, dependencies, and load.
7. **Classify failure mode.** Crash, omission, timing, fail-slow, wrong value, or partial failure?
8. **Protect data.** Verify whether transactions/side effects committed before retrying or rolling back.
9. **Generate competing hypotheses.** List supporting evidence, contradicting evidence, and missing data.
10. **Experiment carefully.** Reproduce, inject faults, or vary one factor at a time.
11. **Select invariant-preserving recovery.** Retry, restart, roll back, replay, quarantine, or fail safe.
12. **Verify post-recovery.** Inspect business state and data integrity, not merely whether the process came back up.

## 18. Common Reasoning Fallacies

| Fallacy | Why Wrong | Fix |
|---|---|---|
| "It always ran that way on my machine, so runtime guarantees it" | Observation is not a contract | Read docs and guarantee conditions |
| "Timeout means the server did nothing" | Response may drop post-commit | Track unknown outcomes and operation status |
| "No error log means no error occurred" | Logs may be omitted, buffered, or dropped | Combine multiple evidence sources |
| "The top stack frame is the root cause" | It may merely be the detection point | Build timelines and locate first invariant breach |
| "Crash dumps contain full history" | Dumps are single-instant snapshots | Pair with event logs, traces, and state |
| "Low CPU metric means healthy" | Could be deadlocked or blocked on I/O | Monitor queues, latency, and progress |
| "Passing tests prove all interleavings work" | Tests cover only executed schedules | Test invariants and run stress/fault injection |
| "Restarting means data is recovered" | Restarts do not undo/repair all side effects | Inspect transactions and durable state |
| "Retries fix transient errors" | Retries can duplicate side effects and overload | Add idempotency, budgets, backoff, and dedup |
| "Adding logs made the bug vanish, so it's fixed" | Logs shift timing | Suspect Heisenbugs; use low-impact instrumentation |
| "Undefined behavior means guaranteed crash" | Specs impose no outcome requirements | Eliminate violations instead of relying on symptoms |
| "Every error should recover and continue" | Some require failing safe to preserve invariants | Choose actions by confidence and impact |

## 19. Self-Check Questions

**Question 1.** Why is repeatedly observed behavior not automatically a contract?

**Answer:** It can result from current implementation details, schedulers, environments, or timing. Only documented contract commitments are safe to depend upon.

**Question 2.** How do implementation-defined and unspecified behavior differ in specs using those terms?

**Answer:** Implementation-defined requires the implementation to choose and document a choice; unspecified permits multiple outcomes without mandating a documented fixed choice.

**Question 3.** Does undefined behavior mean a program will definitely crash?

**Answer:** No. In specifications using the term, no requirements govern behavior after violating rules; crashing is merely one possible manifestation.

**Question 4.** How do faults, errors, and failures differ?

**Answer:** A fault is the underlying defect/condition; an error is a detected invalid state; a failure is the service failing external expectations.

**Question 5.** What is a partial failure?

**Answer:** Part of a system or dependency fails while other parts stay running, leaving no simple global state from which to infer outcomes.

**Question 6.** Why do timeouts frequently produce unknown outcomes?

**Answer:** The request may have processed and committed while the response dropped or arrived late; the client lacks evidence to conclude success or failure.

**Question 7.** Does a missing log event prove the event never happened?

**Answer:** No. The log may not have been emitted, remained in an unflushed buffer, been dropped, or escaped collection.

**Question 8.** Do stack traces always point to the root cause?

**Answer:** No. They typically identify where the exception/crash was detected or captured, whereas corrupted state may have formed earlier.

**Question 9.** Why can instrumentation make Heisenbugs disappear?

**Answer:** Logging, tracing, or debuggers alter timing, scheduling, and contention, preventing the triggering interleaving from occurring.

**Question 10.** How can retries introduce additional failures?

**Answer:** Retries can repeat side effects if the prior request succeeded, or amplify load against an overloaded dependency.

**Question 11.** Does restarting a process automatically guarantee data recovery?

**Answer:** No. You must inspect transactions, durable state, messages, and side effects; restarting only reinitializes the process.

**Question 12.** Why test invariants instead of only one specific execution order?

**Answer:** Runtimes permit multiple valid interleavings. Invariants specify conditions that must always hold regardless of which contract-valid order occurs.

## 20. Summary of Mental Models

Runtimes guarantee only what is stated in contracts and under accompanying preconditions. Observed behavior can depend on implementations, environments, timing, or load. *Unspecified*, *implementation-defined*, and *undefined behavior* carry formal scope in specific specs; avoid misusing them as blanket labels for all operational bugs.

Faults can trigger errors, and errors can escalate into failures, yet these transitions are not always detected or fully observed. Partial failures, timeouts, and nondeterminism prevent any component from deducing global system state solely from connectivity or a single health check.

Logs, stack traces, dumps, metrics, and traces are bounded evidence sources. They can drop events, perturb timing, capture only instants, or fall short of proving root cause alone. Disciplined diagnosis separates confirmed facts from hypotheses, builds timelines, and verifies contracts.

Recovery must uphold invariants: retry when safe, reconcile unknown outcomes, contain errors when possible, and fail safe when continuing risks corrupting data. Testing, replay, and fault injection raise confidence yet cannot prove every schedule works. These principles form the foundation for understanding unguaranteed runtime behavior and diagnostic limits across programs and software in general.
