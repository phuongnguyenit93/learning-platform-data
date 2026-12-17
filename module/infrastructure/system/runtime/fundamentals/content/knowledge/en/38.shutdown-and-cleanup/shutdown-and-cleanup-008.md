# Exit Codes, Termination Status, and Information for Supervisors

When a process terminates, the operating system and the launcher need to know how it ended and whether the outcome counts as a success. A program may complete work normally, stop voluntarily on request, hit an unrecoverable error, be terminated by a signal, exceed its allotted time, or be forcibly stopped by the system. If every case reported only a generic message like "process exited", the supervisor could hardly decide whether to restart, retry, alert, or mark a deployment failed.

An **exit code** is a value a process supplies upon normal termination to indicate the outcome under the application's contract. **Termination status** is broader information observed by the OS or supervisor, capable of distinguishing a self-initiated exit from a signal or forced termination. The **shutdown reason** explains the business or operational cause for stopping, while logs and telemetry provide context for investigation.

These concepts relate closely yet do not replace one another. Exit codes do not capture full internal state; a killed process may never get a chance to return an application-chosen exit code. Conversely, a process can exit with code 0 while still failing to complete a business task if the contract is poorly designed.

This lesson belongs to **RUNTIME_FUNDAMENTALS – Understanding runtimes independent of programming languages**. Here, runtime refers to the runtime of programs and software in general, not belonging to a specific language. The principles apply to executables, services, workers, batch jobs, containers, and distributed systems; exact status representations depend on the OS, runtime, shell, and supervisor.

## 1. Exit codes are part of the process contract

An exit code is a simple communication channel between a terminating process and whatever launched it. Callers can use this value to distinguish success, bad input, configuration errors, dependency failures, or internal errors per application convention.

A good contract defines:

- Which value signifies successful completion.
- Which error categories receive dedicated codes and which use a general code.
- Which codes are retryable vs. requiring intervention.
- How intentional shutdown is represented.
- How process exits are distinguished from signal/forced termination.
- Where additional diagnostic details are recorded.
- Whether semantics remain stable across application versions.

Exit codes are commonly read by shell scripts, schedulers, CI jobs, service managers, process supervisors, and container platforms. Changing the meaning of a published code can break automation even when the program runs properly when invoked directly.

## 2. Exit code, termination status, and health are three separate things

Distinguish three layers of information:

| Concept | Question answered | Example |
| --- | --- | --- |
| Exit code | With what contract outcome did the process exit itself? | 0 = success, non-zero = unsuccessful outcome |
| Termination status | How did the OS observe the process end? | Normal exit, signal, forced termination |
| Health/readiness | Can the running process serve properly? | Healthy, degraded, not ready |

A running process can be unhealthy without having exited. A process can exit 0 after finishing a successful run. An OOM-killed process may never get the chance to emit its own exit code or shutdown reason.

Therefore, supervisors must combine exit status with health checks, restart events, resource events, and telemetry. Never infer a process is healthy merely because it still exists, or infer all business work succeeded purely because the process exited.

## 3. Common termination types

Terminations can be categorized as:

- **Normal success:** work completed per contract.
- **Expected stop:** process stopped intentionally via administrative command or exhaustion of work.
- **Application failure:** application detected an error and actively exited with a failure status.
- **Unhandled failure/crash:** an unhandled error caused the runtime or OS to terminate the process.
- **Signal termination:** process was ended by a signal or equivalent control mechanism.
- **Forced termination:** supervisor/OS ended the process without waiting for graceful cleanup.
- **Resource enforcement:** process was terminated for exceeding memory, CPU, time, or platform policies.

Each type calls for different responses. For example, a completed batch run needs no restart; a configuration error warrants an alert where immediate retry is pointless; a transient error can retry with backoff; an OOM requires investigating memory limits or leaks.

## 4. Success and failure conventions

A widespread convention is:

- Code 0: success.
- Non-zero code: error or unsuccessful outcome.

This is a broad convention for command-line processes and automation, yet the exact meanings of non-zero codes are defined by the application or platform. No universal error-code table applies to all software.

For long-running services, exit code 0 can denote intentional shutdown; for batch jobs, it usually signifies all work finished. Define the contract according to process type and status consumers.

## 5. Value ranges and portability of exit codes

Not every OS represents exit codes identically.

On Unix-like systems, process wait status has a dedicated structure. When a process exits normally, the parent retrieves the exit status; in common interfaces, the status portion observed by the parent is typically limited to 8 bits. Consequently, CLI apps usually keep a small set of codes and avoid relying on arbitrarily large integers.

On Windows, process exit codes are represented as 32-bit values via the API. Applications can define custom semantics, yet avoid assuming shells, service managers, or external tools interpret them the same as on Unix.

For portability, use a small, stable, well-documented set of codes without depending on how a particular shell displays them.

## 6. Designing a stable exit code table

An application might define code groups such as:

~~~text
0  SUCCESS
1  GENERAL_FAILURE
2  INVALID_ARGUMENT
3  INVALID_CONFIGURATION
4  DEPENDENCY_UNAVAILABLE
5  OPERATION_FAILED
6  PARTIAL_RESULT
7  INTERNAL_ERROR
~~~

This is an illustrative example, not a universal standard. Choose enough distinct codes for automation to take different actions.

Design principles:

- Each code has one clear, non-overlapping meaning.
- Public codes do not change meaning arbitrarily across releases.
- Use a general code when finer distinctions do not change caller behavior.
- Keep detailed error context in logs/diagnostic records.
- Clearly document which codes are retryable, fatal, or require an operator.
- Never use exit codes to pass long data or secrets.

## 7. Internal error codes vs. external exit codes

Inside an application, there may be many error domains, exceptions, error objects, or status codes. Do not let every internal code automatically become an exit code.

A mapping layer should translate internal errors to the external contract:

~~~text
internal error:
    domain = DATABASE
    code = CONNECTION_TIMEOUT
    retryable = true

external process result:
    exit_code = DEPENDENCY_UNAVAILABLE
    reason = DATABASE_CONNECTION_TIMEOUT
~~~

This keeps the supervisor's interface stable even when internal implementations change. It also avoids leaking internal details or forcing automation to understand every library-specific code.

## 8. Classifying retryable vs. non-retryable

Supervisors often need to know whether an error is potentially self-healing. However, a bare exit code classifies this only if the contract defines it clearly.

Examples:

- Invalid arguments: non-retryable for the same input.
- Invalid configuration: fix configuration before retrying.
- Dependency unavailable: retryable with backoff.
- Resource temporarily exhausted: retryable after load drops or waiting.
- Data validation failure: typically needs input correction.
- Internal invariant violation: typically stop and investigate.
- Expected maintenance stop: may not need restarting depending on orchestration.

Retry policies also need limits on attempt counts, duration, and rate. A retryable error does not mean restart continuously without pause.

## 9. Exit codes are not the place for every detail

Exit codes have a small value space and are mostly read by automation. Trying to pack error domain, request ID, file path, line number, retry delay, and full cause into a single integer produces an unwieldy contract.

Separate responsibilities:

- **Exit code:** process-level outcome classification.
- **Shutdown reason:** operational phrasing of why it ended.
- **Structured diagnostics:** component, phase, error domain, retryability, correlation ID.
- **Logs/traces:** detailed timeline and evidence.
- **Core dump/crash report:** technical state at crash time, if collection is permitted.

Each channel serves a different audience. Supervisors need fast decisions; operators need causes; engineers need stacks, profiles, or dumps.

## 10. Normal termination on Unix-like systems

On Unix-like OSes, parent processes typically obtain status via wait-family APIs. This status distinguishes normal process exit from signal-driven termination.

Common macros/interfaces include:

- WIFEXITED: process ended via normal exit.
- WEXITSTATUS: extracts the code when WIFEXITED is true.
- WIFSIGNALED: process ended due to a signal.
- WTERMSIG: extracts the terminating signal.
- WIFSTOPPED: process is in stopped state under certain wait flows.
- WCOREDUMP: core dump info on platforms that support it.

Parents must check the status kind before reading the exit code portion. Never interpret the raw wait status as a simple exit code integer.

## 11. How shells display process status

Shells typically provide variables or syntax to read the most recent command's outcome. On many Unix shells, normal exit status reflects the process code; when terminated by a signal, shells commonly display 128 plus the signal number.

This is a shell/tooling convention, not the process choosing its own exit code. A program actively exiting with a number matching that convention can confuse consumers looking only at the final integer.

When exact distinction between normal exit and signal termination matters, use APIs/process supervisors that preserve the original termination status rather than relying solely on a shell-converted number.

## 12. Signal termination and forced termination

A process terminated by a signal may skip normal cleanup. For example, SIGKILL on Unix-like systems cannot be caught or delayed by the process. Similar forced mechanisms exist on other platforms.

Distinguish:

- Application exiting on its own after a stop request.
- Application receiving a signal and completing graceful shutdown.
- Process killed by a signal before finishing.
- Supervisor force-terminating past the grace period.
- OS ending the process via resource enforcement.

If the process had no chance to run final code, an application-selected exit code and final log may not exist. Parents/supervisors must rely on termination status and external events.

## 13. Signal conventions and 128-plus-signal codes

On many Unix shells, if a process dies from signal N, the shell represents status as 128 + N. For example, some shells display 143 for SIGTERM or 137 for SIGKILL.

Do not treat 137 or 143 as universal application exit codes. This is a common shell/container-tooling representation; wait status APIs can still distinguish a signaled process from a process that voluntarily exited with a similar number.

A portable contract should store termination kind and signal number separately whenever the supervisor has access. Never guess a signal solely from an integer once the data source has stripped away status kind.

## 14. Windows process exit codes and service status

Windows exposes process exit codes via process APIs—typically a 32-bit value set by the application or runtime upon exit. Tools may display that number in decimal, hexadecimal, or as a system error name depending on context.

For Windows Services, the Service Control Manager also maintains service state and separate control/status info. Service states such as running, stop pending, or stopped are distinct from the process exit code. A service can report stopped to SCM before the process itself finishes exiting.

When building cross-platform supervisors, separate common abstractions (normal exit, signal/forced termination, exit code) from OS-specific APIs and status structures.

## 15. Process exit APIs and runtimes

Runtimes typically offer an API or mechanism to request process exit with a status code. The value can originate from:

- Return value of the entry point.
- An explicit exit call by the application.
- A runtime-detected fatal error.
- An unhandled exception or panic.
- Native process termination APIs.
- External process termination by the OS or supervisor.

Different exit paths can have different cleanup semantics. Some run cleanup handlers; some skip destructors/finalizers or fail to flush output. Never assume all process-exit APIs behave identically.

Pick one standard exit path for normal/error shutdown and document situations where the runtime or OS can terminate the process unexpectedly.

## 16. Child process exit codes

When a parent process launches child processes, the parent must collect child results using the proper APIs and contracts.

Key decisions:

- Does child exit 0 mean the subtask succeeded or merely launched successfully?
- How does the parent classify a child killed by a signal?
- Does the parent pass the child's exit code straight out?
- Does the child have distinct error codes that need remapping?
- If the child times out, does the parent terminate it and report what code?
- Is child output completely drained before closing pipes?

Do not assume a child's exit code is automatically right for the parent. The parent may need to aggregate multiple children, separate orchestration errors from business errors, and preserve child statuses in diagnostics.

## 17. Aggregating results from multiple workers or children

A process may orchestrate multiple workers, subprocesses, or tasks. When one component fails, the application needs an aggregation policy:

- All mandatory components must succeed.
- One worker failing cancels the entire group.
- Optional worker failure moves the service to degraded.
- Partial results are accepted under a dedicated status.
- Failed workers are retried within limits.
- Failed items are skipped while reporting a partial result.

~~~mermaid
flowchart TD
    A["Coordinator"]
    A --> W1["Worker 1: success"]
    A --> W2["Worker 2: failure"]
    A --> W3["Worker 3: success"]
    W1 --> R["Aggregate outcome"]
    W2 --> R
    W3 --> R
    R --> X["Map to process exit contract"]
~~~

Aggregation rules must be consistent. If a job requires every item to succeed, one failing worker can force a non-zero exit. If partial success is accepted, exit code and diagnostics must clearly report succeeded/failed counts.

## 18. How supervisors use exit status

Supervisors can use termination status to:

- Mark a run succeeded or failed.
- Decide whether to restart or not restart.
- Apply backoff and restart limits.
- Trigger alerts or incidents.
- Mark a rollout succeeded or failed.
- Collect crash reports.
- Detect OOM or signal termination.
- Shift traffic to other instances.
- Mark batches/jobs complete or retryable.

Supervisors should not decide from exit code alone when richer, reliable context exists such as stop intent, deployment state, health events, or OOM events.

For instance, exit 0 after an operator requested stop is a normal termination; an unexpected exit 0 from a required worker may still be an orchestration failure if work was left unfinished.

## 19. Restart policies and avoiding restart loops

Restart policies typically combine:

- Exit code or termination kind.
- Restart count.
- Process uptime.
- Startup/readiness failures.
- Intentional stop state.
- Deployment/maintenance context.
- Backoff windows and restart budgets.

A process repeatedly exiting non-zero can cause a restart loop, hammering dependencies and logs. Use exponential backoff, jitter, restart caps, and crash-loop states requiring operator intervention.

Do not restart when the error is clearly unrecoverable such as invalid configuration. Equally, do not ignore failures merely because exit code is 0 if health/readiness or job outputs indicate incompleteness.

## 20. Container and orchestrator termination reasons

In container environments, monitors can inspect exit code, signal, termination reason, restart count, and container state. The platform may also record OOMKilled or an equivalent reason when terminated by memory enforcement.

These details complement the application's exit code:

- Exit code: value returned by the process or recorded by the platform.
- Reason: termination category assigned by the orchestrator/runtime.
- Signal: signal info if applicable.
- Container state: terminated, running, or waiting.
- Restart count: number of times the container/process was restarted.
- Events: rollouts, evictions, probe failures, or resource enforcement.

Exact field names and semantics depend on the container runtime/orchestrator. Do not assume all platforms expose the same level of detail.

## 21. Exit status vs. business job outcomes

A process can exit cleanly in technical terms while failing its business objective.

Examples:

- A batch skips some bad records yet exits 0.
- An export finishes a file missing data due to a bad filter.
- A worker processes messages without committing offsets.
- A process sends requests successfully yet downstream fails to persist them.
- Some tasks time out yet the coordinator exits normally.

Define job results explicitly: completed, partial, failed, canceled, or timed out. Process exit codes should map to the job contract rather than automatically equaling business success.

## 22. Exit status vs. HTTP/API responses

HTTP status, RPC status, message acknowledgments, and process exit codes belong to different layers.

A request can return HTTP 500 while the service stays healthy and keeps handling other requests. A long-lived process handles many succeeding and failing requests and exits only on shutdown.

Similarly, a message handler can reject/retry one message without killing the worker process. Never turn every request-level error into a non-zero process exit; separate local request errors from errors that render the process incapable of continuing.

## 23. Structured shutdown reasons

Besides the exit code, an application should log a structured reason before normal exit.

Example:

~~~json
{
  "event": "process_terminating",
  "reason": "operator_requested",
  "phase": "graceful_shutdown",
  "outcome": "completed",
  "exit_code": 0,
  "in_flight": 0,
  "pending_work": 0
}
~~~

Useful fields include:

- Reason and source of stop request.
- Shutdown phase.
- Intended exit code.
- Outcome: completed, partial, failed, or forced.
- Component/error domain.
- Retryable classification.
- In-flight and pending work.
- Checkpoint or durable progress reference.
- Correlation ID and process instance identity.

Structured reasons keep log searches, alerts, and dashboards far more reliable than parsing free-form text sentences.

## 24. Recording diagnostic records before exit

A diagnostic record should answer:

- Which process terminated?
- Which build/runtime version?
- Did it end in startup, processing, or shutdown phase?
- What was the direct cause?
- Which error domain/code?
- Was there an exception, crash, or signal?
- Is there unfinished work?
- Which cleanups succeeded or failed?
- Is it retryable?
- Which correlation ID or trace ID applies?

Not every field can be known during a crash or force kill. When the process cannot emit a final record, supervisors must supplement with OS events, crash reporters, cgroup events, or process managers.

## 25. Bounded log and telemetry flushing

Logs or telemetry may be buffered asynchronously. Exiting immediately after enqueueing the final event can lose the record before it is written or sent.

A shutdown path can:

1. Stop generating unnecessary new events.
2. Emit the final status/reason.
3. Flush loggers/telemetry under a bounded timeout.
4. Close exporters and file handles.
5. Exit with the determined status.

Never wait indefinitely on a network exporter. If the telemetry backend is unresponsive, the process must still finish within the grace period. Provide local fallbacks or supervisor-side evidence when final telemetry fails to arrive.

## 26. stdout, stderr, and process logs

For CLIs and batch processes, stdout usually carries pipeable/redirectable output while stderr carries diagnostics. Still, this is a convention rather than a mandatory rule for every application.

Clarify:

- Does machine-readable output live on stdout?
- Are diagnostics routed to stderr?
- On non-zero exit, is an error summary printed?
- Are buffers flushed prior to exit?
- Is the parent reading the pipe or has the pipe closed?
- Do logs contain secrets or sensitive data?

If stdout carries a JSON/CSV stream, do not mix banners or diagnostic text into it. If a pipe fills because the parent stopped reading, the child may block on write and never exit.

## 27. Cleanup failures and choosing the final exit code

Shutdown can involve both a primary error and secondary cleanup errors. For instance, an operation failed on the database and then log flush also failed; or work succeeded yet closing a resource errored.

Define precedence rules:

- Preserve the primary failure and log cleanup failures separately.
- If the operation succeeded yet mandatory cleanup failed, return non-zero.
- If shutdown was requested normally yet a best-effort step failed, exiting success with a warning may be allowed if the contract permits.
- If the process was force-killed, an application-selected final exit code cannot be trusted.

Never overwrite the primary cause with a cleanup error without recording both. Also never return success if critical data was not committed or durability contracts remain unmet.

## 28. Crash dumps and core dumps

Crash dumps/core dumps can preserve stacks, memory, and thread states at crash time. They are supplemental diagnostics, not exit status.

Control:

- Whether dumps are enabled in that environment.
- Size and storage capacity.
- Matching symbols and build identity.
- Sensitive data potentially present in memory.
- Access permissions and retention.
- How dumps correlate with process instances, timestamps, and exit/termination status.

Never assume every crash generates a dump. Resource limits, policies, OS configuration, or force kills can prevent dumps from existing.

## 29. Securing status and diagnostic information

Exit codes rarely leak secrets, yet diagnostics often contain sensitive info:

- Internal paths, endpoints, and topology.
- Queries or payloads.
- User/tenant identifiers.
- Credentials inside error messages.
- Stack traces and source paths.
- Environment/configuration.
- Memory dumps containing process data.

Tier access to info: external callers get appropriate error summaries; operators see structured diagnostics; authorized engineers access dumps. Redact secrets and avoid dumping full environments or command lines.

## 30. Observability and metrics for process termination

Operationally, track:

- Process start/exit counts.
- Exit code distribution.
- Normal exit vs. signal/forced termination counts.
- Restart counts and restart reasons.
- Crash-loop frequency.
- Time between start and exit.
- Shutdown duration.
- Graceful shutdown success/failure.
- Pending work/in-flight counts on exit.
- OOM/resource enforcement events.
- Final diagnostic record delivery success.

Keep metric label cardinality bounded. Do not attach request IDs or arbitrary values as labels. Per-termination details belong in logs/events governed by retention and access policies.

## 31. Testing the exit contract

Test from the caller/supervisor perspective, not just by unit-testing an internal function returning a number.

Scenarios:

- Process completes normally and exits 0.
- Bad input returns the exact contract code.
- Missing or invalid configuration.
- Temporarily unavailable dependency.
- Partial job result.
- Normal stop request.
- Signal termination.
- Forced termination when deadline expires.
- Child process exiting non-zero or killed by signal.
- Cleanup failure.
- Final log flush timeout.
- Process crash before emitting diagnostics.
- Supervisor restart/backoff per policy.
- Exit codes preserving semantics across releases.

Verify the status the parent actually receives, the emitted reason/logs, and whether data was durably persisted before exit.

## 32. Misconceptions to avoid

**"Exit code 0 always proves the whole system is healthy."** No. It only means the process exited successfully under its defined contract.

**"All non-zero exits are the same."** No. Distinct codes can classify config, input, dependency, partial result, or internal failures.

**"A signaled process always has an application-selected exit code."** No. The process may never run normal exit code paths.

**"Shell status is always the raw exit code."** No. Shells may represent signal termination using their own convention.

**"Exit codes can replace logs and diagnostics."** No. Exit codes have tiny value spaces and lack context.

**"Process exit success equals job success."** No. Business outcomes, durability, and acknowledgments need their own contracts.

**"Supervisors only need to restart on non-zero exit."** No. Consider stop intent, signals, health, restart budgets, and deployment context.

**"Final logs are definitely delivered before exit."** No. Buffers and exporters may remain unflushed or time out.

**"Cleanup failures must always overwrite the primary exit code."** No. Preserve the primary cause and follow precedence policies.

**"Every crash produces a core dump."** No. Dumps depend on OS, policies, resources, and termination conditions.

**"Everything can be packed into the exit code."** No. Use status for classification and structured diagnostics for context.

## 33. Key takeaways

Exit codes are part of the contract between a process and its launcher. Termination status shows whether the process exited normally or was signaled/forced; shutdown reasons and diagnostics explain why; supervisors combine these signals to decide on restarts, retries, alerts, or outcome tracking.

Remember:

1. **Define the exit contract:** keep success codes, error categories, retryability, and semantics stable.
2. **Distinguish termination kinds:** normal exit, signal, forced termination, crash, and resource enforcement.
3. **Do not equate health with exit:** a running process can still be unhealthy; exit 0 only reflects that run's contract.
4. **Keep details outside exit codes:** use structured reasons, logs, metrics, and crash diagnostics.
5. **Respect OS differences:** Unix wait status/shell conventions differ from Windows process/service status.
6. **Aggregate children/workers clearly:** define partial success, required components, and orchestration errors.
7. **Design for supervisors:** align restart policies, backoff, stop intent, and rollout context.
8. **Preserve outcomes:** commit/checkpoint, flush output with bounds, and log cleanup failures before exit.
9. **Test from the outside:** verify what the parent actually receives, which diagnostics appear, and how automation reacts.

A reliably terminating process returns more than a single number. It delivers a stable outcome, distinguishes how it ended, and leaves safe, sufficient evidence for supervisors to choose the next action. This contract applies to the runtime of programs and software in general, independent of programming language.
