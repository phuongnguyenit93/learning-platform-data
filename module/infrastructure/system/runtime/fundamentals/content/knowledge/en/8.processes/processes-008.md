# Waiting for Child Processes, Collecting Results, and Reclaiming Termination Info

## 1. Why must a program wait for and collect results from child processes?

A program may spawn another process to perform a separate job: running a file conversion tool, invoking a data-processing program, executing a background task, or starting a supporting component. When the child process terminates, the process that created it usually needs to know **whether the job completed, what the outcome was, and whether process-management resources can be reclaimed**.

In the **RUNTIME_FUNDAMENTALS** module, runtime refers to the mechanisms and services supporting the execution lifecycle of **programs and software in general**, not tied to a single programming language. This lesson focuses on the process model and responsibilities across the application, runtime, operating system, and operational environment. Specific APIs vary by platform.

For example, a backup manager spawns a child process to compress a directory. The parent program needs to:

1. Launch the child job with appropriate inputs and permissions.
2. Continue doing other work or wait for the job to complete.
3. Collect the exit code and required information to know whether compression succeeded or failed.
4. Reclaim handles or status entries retained by the operating system.
5. Decide whether to continue the backup workflow, retry, or report an error.

If the program merely spawns a process and ignores the outcome, it might report backup success even though compression failed. If it waits incorrectly, the parent process can hang or fill up I/O buffers. If it fails to collect termination status per platform mechanisms, process-management resources can remain held longer than necessary.

### Learning objectives

After this lesson, learners will be able to:

- Explain why a process spawning child processes typically needs to collect termination status.
- Distinguish synchronous waiting, non-blocking polling, and asynchronous waiting.
- Interpret exit codes and process stop causes per platform contracts.
- Explain zombie and reaping concepts in certain systems, and distinguish them from closing handles on other platforms.
- Design multi-process waiting, pipe reading, and resource reclamation without deadlocks.

## 2. Child process lifecycle and termination metadata

A child process is typically created by a running process. The parent-child relationship and its lifetime depend on the operating system. In many systems, the parent can wait on the child and retrieve results when the child terminates; some environments also provide mechanisms to track processes via handles or management objects.

Conceptual model:

~~~text
Parent process
     |
     | requests child process creation
     v
Child process launched
     |
     +---- executes work ----------+
     |                             |
     v                             v
Child process still running   Child process terminates
     |                             |
     |                             v
     |                      System stores result
     |                      and termination info
     |                             |
     +------- wait / receive event +
                                   |
                                   v
                         Parent process collects
                         termination status
                                   |
                                   v
                         Reclaim management resources
~~~

The diagram simplifies differences across platforms. Some systems retain a minimal termination record until the parent collects it; some require the parent to close a handle after reading status; some environments manage process lifecycles through another object or service.

### 2.1. Process termination and result collection are two distinct milestones

When a child process stops executing, the CPU no longer runs that process's code. However, termination metadata may still be retained by the system for the parent process to read. **Ending execution does not mean all management metadata has been reclaimed immediately.**

The parent process may need to wait or receive an event to learn that the result is ready. It then reads status, releases handles, or executes the collection operation per the platform API.

### 2.2. Not every program has a living parent process

A parent process may terminate before its child process. The operating system may transfer management of an orphaned process to a system process or another supervision mechanism. Therefore, do not assume the program that spawned a child will always stay alive long enough to collect the result.

If work needs long-lived tracking, you may need a service manager, job queue, or orchestration system whose lifecycle is independent of the original launcher process.

## 3. What is waiting for a child process?

**Waiting for a child process** is an operation where the parent pauses or registers a wait until the child reaches a defined state, typically termination. This mechanism helps the parent synchronize with the child's work and collect results at the right time.

Depending on the platform, waiting can be:

- **Blocking:** the call does not return until an eligible process terminates or the awaited event occurs.
- **Non-blocking:** checks current status; if no result is available yet, returns immediately.
- **Timed wait:** waits up to a maximum duration, returning a timeout status if the child is still running.
- **Asynchronous:** registers a callback, future, promise, or event so the program continues other work while waiting.

### 3.1. Waiting for a specific child process

If the parent only needs the result of one specific child, it can wait on that process:

~~~text
child = startProcess(task)

result = waitFor(child)

if result.exitStatus indicates success:
    continueWorkflow()
else:
    reportTaskFailure(result)

releaseProcessReference(child)
~~~

This is pseudocode. Operation names and result representations are illustrative only. A real API may return an exit code, a result object, or a status indicating timeout.

### 3.2. Checking without blocking

Sometimes the parent needs to keep updating a UI, handling other requests, or monitoring multiple jobs:

~~~text
state = pollProcess(child)

if state is STILL_RUNNING:
    doOtherWork()
else if state is TERMINATED:
    result = collectTerminationInfo(child)
    handleResult(result)
    releaseProcessReference(child)
~~~

Do not poll in a tight busy loop without sleeping or awaiting events. Doing so can burn CPU even when no process has changed state. If the platform provides event-based waits or timed waits, prefer a mechanism suited to the load and responsiveness requirements.

### 3.3. Asynchronous waiting

In systems with many concurrent jobs, asynchronous waiting lets the parent process continue serving other work:

~~~text
childTask = startProcessAsync(task)

registerCompletionHandler(childTask, function(result):
    handleResult(result)
    releaseProcessReference(childTask)
)

continueServingOtherRequests()
~~~

Callbacks or handlers must have clear rules for error handling, cancellation, and resource lifecycles. If the parent exits before the handler runs, results may need to be handed off to another management component.

## 4. Wait for one child, any child, or all children?

A parent program may manage one or many child processes. The wait strategy should match the relationship between jobs.

| Need | Common waiting pattern | When appropriate |
| --- | --- | --- |
| Wait for a specific job | Wait on that process's handle or identifier | That child's outcome determines the next step. |
| Receive whichever finishes first | Wait for any child process with a result | Multiple independent jobs; need to process immediately when one completes. |
| Wait for all jobs | Track each child and finish once all have results | An aggregation step requires results from the entire group. |
| Wait for a group with a time limit | Wait until a deadline, then apply fallback policy | Workflow must finish within a time budget. |
| Event-driven wait | Use notifications or callbacks | Application must remain responsive while child jobs run. |

### 4.1. Do not assume exit order equals launch order

If the parent launches A before B, B can still finish before A. Execution time depends on CPU load, I/O, scheduling, resources, and job behavior.

If using an API that waits on a specific process, the parent may block for a long time on A even after B has already finished. If you need the earliest result, use a mechanism that waits for any child to finish or monitors events from multiple processes.

### 4.2. Collect results individually to avoid retaining state too long

For a large group of processes, waiting for all to finish before collecting results can keep more management records alive than needed. If the API allows, collect each process as soon as it terminates, record needed results, and release the corresponding reference.

However, early collection must preserve the data needed by the aggregation step. Store exit codes, job identifiers, and completion timestamps in a separate result structure before closing handles.

## 5. Collecting termination status

When a child process terminates, the parent typically needs to read one or more pieces of information:

- **Exit status/code:** outcome announced by the child upon completion.
- **Termination cause:** normal exit, stop request, system termination, or fatal exception/error per platform mechanisms.
- **Identity info:** which process or job just finished.
- **Timing info:** completion time or duration, if provided by the platform and application.
- **Auxiliary output:** data on stdout/stderr, output files, or storage state produced by the job.

Not every API returns all of this information in one structure. Some platforms expose exit codes via the wait operation and stop causes via another field or event. Stdout/stderr are also typically separate channels, not automatically embedded into the exit code.

### 5.1. An exit code is not a complete business result

An exit code is a compact signal telling the parent whether the child reported success or failure per its conventions. A common convention is 0 for success and non-zero for errors or special states. Yet exact meanings are defined by the child program and platform.

A success code does not prove output data is business-valid if the child program defined its contract poorly. Conversely, a process may finish useful partial work yet return non-zero to indicate some records failed. The parent must understand each tool's output contract rather than looking solely at the number.

### 5.2. Distinguishing normal exit from abnormal termination

A process can end in several ways:

| Termination mode | Meaning | What the parent must consider |
| --- | --- | --- |
| **Normal completion** | Process reached a designed exit path and returned status | Read exit code and verify required outputs. |
| **Self-reported error exit** | Process detected an error and exited per convention | Use exit code and diagnostics to identify the cause. |
| **Requested stop** | Process received a termination request from parent or manager | Check whether the request was handled cleanly. |
| **System termination** | Operating system or platform terminated the process | Application-level cleanup may not have run; evaluate partial work. |
| **Fatal error/unhandled exception** | Execution mechanism stopped the process due to unrecoverable failure | Collect diagnostics if provided by platform; do not treat as normal exit. |

Some platforms represent forced stops via signals, exception codes, or dedicated status fields. Do not assume every cause is encoded into the same ordinary exit code.

## 6. Reclaiming termination info and process-management resources

After a child terminates, the system may retain metadata for the parent or management component to read the outcome. **Collecting termination status** and **releasing references to the process** are related operations yet not always a single operation.

The goals are:

1. Read the termination outcome while the system still provides it.
2. Avoid letting process-management metadata linger longer than needed.
3. Release handles or objects opened by the parent process.
4. Persist business data needed after system resources are reclaimed.

### 6.1. Zombies and reaping in some Unix-style systems

In Unix-like systems using the traditional wait/reap model, a child process that has terminated yet not had its status collected by the parent can exist as a **zombie**:

- The child's code is no longer executing.
- Most execution resources such as address space and open descriptors were freed when the process terminated.
- A minimal entry remains in the process table so the parent can retrieve the exit code and related info.
- When the parent performs the appropriate wait operation, this entry is reclaimed; that step is commonly called **reaping**.

A zombie is not a background-running process and does not consume CPU like an active process. Still, if a program spawns very many processes without collecting termination status, zombie entries can accumulate and tie up process identifiers until handled.

Illustration:

~~~text
Child running
     |
     v
Child terminates
     |
     v
System retains termination record
     |
     +---- parent has not waited ----> zombie (in applicable models)
     |
     +---- parent waits/reaps -------> record reclaimed
~~~

This behavior is tied to certain operating system models, not a universal state of every runtime or platform. Configuration for orphaned children or auto-reaping can also alter detailed behavior.

### 6.2. Handles and process objects on other platforms

Some platforms, such as Windows, provide a **process object** and handles to reference a process. When the process terminates, the object may continue existing while handles remain open; a program can wait on the handle to become signaled, read termination info, and then close the handle.

In this model, closing a handle releases the program's reference to a system object. It is not synonymous with "reaping a zombie" in the Unix sense. Distinguish:

- **Process has terminated:** code is no longer running.
- **Object/handle still referenced:** the system retains required metadata per platform rules.
- **Handle closed:** the program's reference is released; the system can reclaim the object once no needed references remain.

Therefore, when building cross-platform software, use the general concept of **collecting results and releasing process-management resources**, then map it to wait/reap, wait/close handle, or the corresponding mechanism.

### 6.3. Who is responsible for collection?

If the application creates child processes directly, it usually must have a monitoring and collection policy. If a runtime, library, or job manager creates processes on the application's behalf, responsibility may belong to that component. Avoid situations where both the application and library try to collect the same result, or neither takes responsibility.

A process-management contract should define:

- Which component owns the process handle or identifier.
- Who waits and reads termination status.
- Who closes handles or reaps termination records.
- What happens if the owner terminates before the child process.
- Which results must be persisted for subsequent steps.

## 7. Waiting for child processes and pipe I/O: deadlock risk

A common bug is **waiting for a child process to terminate without reading the data it is writing to a pipe**.

Pipes typically have bounded buffer capacity. If the child writes more to stdout or stderr than the remaining buffer capacity, it can block until the parent reads some data. If the parent waits for the child to exit before reading, neither side can make progress.

### 7.1. A typical deadlock scenario

~~~text
Parent process                         Child process
     |                                      |
     | start child                          |
     |------------------------------------->|
     |                                      |
     | wait for child exit                  | writes large data
     | (does not read pipe)                 |
     |                                      v
     |                               pipe buffer full
     |                                      |
     |                               write blocks
     |                                      |
     |<---------- mutual wait ------------->|
~~~

The child cannot exit because it is blocked writing; the parent does not read data because it is waiting for the child to exit. This is a deadlock caused by the coordination order of I/O and wait.

### 7.2. Proper coordination

Ways to handle this:

- Read stdout and stderr while the child is running, e.g., using two reader threads or an I/O multiplexing mechanism.
- Redirect output to files if direct in-memory processing is not needed.
- If only partial information is needed, bound output or design a protocol so the child does not write unboundedly.
- When using separate pipes for stdout and stderr, ensure both are consumed; reading only one pipe can still let the other fill up.

Pseudocode:

~~~text
child = startProcess(
    command,
    stdout = PIPE,
    stderr = PIPE
)

startReader(child.stdout, collectStandardOutput)
startReader(child.stderr, collectDiagnostics)

result = waitFor(child)
joinReaderTasks()
saveExitStatus(result)
releaseProcessReference(child)
~~~

Readers need memory caps or file-spill policies if output is large. Do not accumulate unbounded bytes into an in-memory list just to avoid deadlocks.

### 7.3. Closing unused pipe ends

When the parent creates pipes, read/write ends may be inherited or duplicated into other processes. If a duplicate of the write end remains open, the reader may fail to receive EOF even after the expected writer terminates. If a read end remains open with nobody consuming it, the writer can block when the buffer fills.

Therefore, close pipe ends unused by each process and clearly define who owns the read/write ends. This is part of resource lifecycle management, not merely an I/O syntax detail.

## 8. Canceling child processes and controlled termination

Sometimes the parent cannot or does not want to wait indefinitely. The child job may run past a deadline, become unnecessary, or need to stop when the parent application closes.

A controlled shutdown sequence typically includes:

1. Send a stop request or cancellation signal per a protocol the child supports.
2. Give the child a finite grace period to finish work and release resources.
3. Continue reading necessary output and waiting for termination status.
4. If the deadline expires, apply forced termination supported by the platform.
5. Collect the termination outcome and release the process handle/record.

Not every platform shares the same graceful shutdown concept or signal types. Some provide only a terminate operation; some allow application messages, signals, or cancellation requests that may be ignored or rejected.

### 8.1. Requesting a stop does not mean the process has stopped

A cancellation request is usually only a **request or command sent to the system**. The child process may need time to handle it; it may also fail to respond if stuck, buggy, or unsupported by that stop mechanism.

After sending the request, the parent must still wait or check status to confirm termination. Do not close all references and assume work has stopped if the system still reports the process running.

### 8.2. Cancellation can leave work partially completed

If the child is writing files, updating data, or sending remote requests, stopping mid-way can leave incomplete results. The parent needs to know:

- Does the task create temporary data or intermediate state?
- Can it be safely rerun?
- Which resources need deletion or recovery?
- Were any external operations already accepted and irreversible?

Forced termination does not always allow cleanup inside the child process to run. Important guarantees must be designed upfront, such as writing temporary files and publishing only after completion, atomic transactions, or deduplication locks at receiving services.

## 9. Managing multiple child processes

A parent process can spawn a group of children to handle multiple chunks of work. Beyond waiting, it must manage concurrency count, resource limits, per-child results, and policies when one child fails.

Example:

~~~text
children = startTasks(inputPartitions)
results = []

while children is not empty:
    completed = waitForAny(children)
    result = collectTerminationInfo(completed)
    results.add(result)
    releaseProcessReference(completed)

    if result indicates fatal failure:
        requestCancellationOfRemaining(children)

for child in children:
    waitWithinShutdownDeadline(child)
    collectIfTerminated(child)
    releaseProcessReference(child)

return aggregate(results)
~~~

This is pseudocode for a specific policy: collecting each child as it finishes, and requesting cancellation of remaining children upon a fatal failure. Another application might let independent tasks continue, or collect all results before declaring overall failure.

### 9.1. Limiting active child processes

Spawning too many processes simultaneously can cause:

- CPU and memory contention.
- Exhaustion of handles, descriptors, or other system resources.
- Increased context-switch time.
- Overloading storage, network, or services accessed by all children.
- Too many termination results needing collection.

A job manager should cap concurrent children based on resources and job characteristics. Never assume more processes automatically shorten total runtime.

### 9.2. Partial results and failure policies

When managing multiple children, define:

- Does one child failing fail the entire group?
- Are partial results acceptable?
- Are failed child jobs retried, and are retries safe?
- Should still-running children finish or be canceled?
- Which exit codes, error reasons, and outputs must the aggregated result keep?

If tasks have side effects, uncontrolled retries can create duplicate outcomes. Use stable job identifiers or idempotency mechanisms suitable for the receiving system.

## 10. Parent-child relationship, orphan processes, and manager lifecycle

The parent-child relationship describes process creation origin in the OS or runtime. Yet that relationship does not guarantee the parent will always outlive the child or remain the component responsible for managing it until the end.

### 10.1. Parent terminates before child

When the parent exits, the system may:

- Reassign the child to another managing process.
- Let the child continue running as an independent job.
- Terminate the child per platform or service-manager policy.
- Require an out-of-process supervision mechanism to take over tracking.

Behavior depends on OS, how the process was created, process groups, job objects, sessions, or manager policy. Do not assume "when the parent dies, all children automatically die" or "children always keep running".

### 10.2. Jobs that must outlive the launcher process

If a job must survive closing a terminal, restarting a UI, or exiting the requesting process, use a management mechanism with its own lifecycle:

- Service manager or orchestrator.
- Job queue and independent workers.
- Background service that accepts requests and tracks state itself.
- A supervisor process responsible for monitoring and reaping child processes.

In this model, the initial launcher program may simply submit a request and receive a job identifier. Outcomes are retrieved via an API or state store rather than waiting directly on a child process.

## 11. End-to-end example: parent runs a compression tool

Suppose a backup application spawns a child process to compress a directory. The application needs to know whether the resulting file is usable.

### 11.1. Contract between parent and child

| Item | Example convention |
| --- | --- |
| Input | Source path and temporary output path supplied by parent |
| Primary output | Compressed file written to the temporary location |
| Diagnostics | stdout/stderr or logs per tool interface |
| Outcome | Exit code; success code only if archive completed per contract |
| Deadline | Parent enforces a deadline for the whole job |
| Cancellation | Parent requests controlled stop, then may force-terminate on timeout |
| Result publication | Parent verifies before renaming or marking backup complete |

### 11.2. Parent's sequence managing the child process

~~~text
Validate backup configuration
        |
        v
Create temporary file path
        |
        v
Launch compression tool
        |
        v
Read stdout/stderr while child runs
        |
        v
Wait for child exit or deadline
        |
        v
Collect exit code and stop cause
        |
        +---- failed / timed out ----> log error, clean temp file
        |
        v
Verify output file
        |
        v
Publish backup as complete
        |
        v
Close handles and persist job result
~~~

Notable point: the parent does not publish the backup merely because the child process stopped. It must check both the exit code and output conditions per contract. If the compression tool returns a success code yet the file is missing or invalid, the application must still treat the job as unsuccessful.

### 11.3. What happens if the parent is stopped?

If the backup application is the sole parent process and gets terminated, whether the child keeps running or stops depends on platform and launch method. If the requirement is that the job must continue independently, delegate responsibility to a supervisor or management service with its own lifecycle and persistent job state.

## 12. Designing a clean process-management API

A process-management layer in an application should explicitly represent lifecycle and resource ownership. For example, a job object might have states:

~~~text
CREATED
   |
   v
STARTING
   |
   v
RUNNING
   |
   +------> CANCELLING
   |            |
   v            v
EXITED <--------+
   |
   v
RESULT_COLLECTED
   |
   v
RELEASED
~~~

This is an illustrative state model. A platform may merge some states or emit different events. Still, distinguishing milestones helps avoid bugs such as:

- Waiting on a process not yet created successfully.
- Reading an exit code before the process actually exits.
- Collecting results twice when the API only permits once.
- Closing a handle while another task is still waiting on that handle.
- Forgetting to release the reference after collecting results.

A good API must also specify clearly:

- Indefinite wait vs. deadline.
- Soft cancellation request vs. forced termination.
- Who reads stdout/stderr and who closes pipes.
- Whether results can be retrieved once or multiple times.
- On launch failure, which resources were allocated and who frees them.
- When the owner exits, who takes over still-running jobs.

## 13. Common design mistakes

| Mistake | Consequence | Prevention |
| --- | --- | --- |
| Spawning child without tracking result | Unknown success/failure; termination records may be retained | Assign a single owner responsible for waiting and collecting. |
| Waiting indefinitely without timeout policy | Parent may hang forever if child is unresponsive | Set deadlines or wait policies per business requirements. |
| Waiting for child before reading pipes | Deadlock when pipes fill up | Read concurrently or redirect output to files. |
| Reading stdout only, ignoring stderr | Child can block when stderr fills | Consume both channels or redirect explicitly. |
| Closing handle too early | Cannot read status or breaks pending waits | Close after all required waits/collections complete. |
| Multiple components collecting together | One component may lose results or fail due to prior collection | Define single ownership or a safe result-sharing API. |
| Not reaping zombies on wait/reap systems | Termination process entries accumulate | Use proper waits or intentional auto-reap mechanisms. |
| Canceling child without confirming exit | Job may keep running and holding resources | Wait to confirm termination, then collect and release. |
| Retrying jobs with side effects without deduplication | Duplicate data or transactions created | Design idempotency and incomplete-job recovery. |
| Assuming child dies automatically on parent death | Jobs may linger unexpectedly or be lost unintentionally | Specify explicit lifecycle policy and use a supervisor when needed. |

## 14. Testing wait and collection behavior

A process-management test suite should cover multiple termination paths, not just happy-path child completion:

1. Child exits immediately with success code.
2. Child exits with failure code and diagnostic output.
3. Child is stopped by a cancellation request.
4. Child is terminated abnormally by the system.
5. Child runs past the deadline.
6. Multiple children finish in a different order than launch order.
7. Child writes large amounts of data to stdout and stderr.
8. Consumer closes pipe before child finishes writing.
9. Parent closes or exits while child is still running.
10. Many consecutive launches and collections to detect leaked handles or termination records.
11. A job retried after failure to verify no duplicate side effects occur.
12. Child fails to launch, e.g., due to missing permissions or incompatible binary.

When testing, observe **business results**, **exit codes**, **stop causes**, **output streams**, **wait durations**, and **remaining management resources**. Merely asserting that the wait function returned is not enough.

## 15. Core takeaways

When a program spawns child processes, it typically needs a mechanism to **wait for or receive termination events, collect results, and release process-management metadata**.

- Waiting can be blocking, non-blocking, timed, or asynchronous.
- Exit codes and stop causes indicate how a job ended; interpret them per the program and platform contracts.
- In some Unix-like systems, a terminated child not yet waited on can remain a zombie until reaped; other platforms use process handles/objects and reference release.
- When using pipes, read output while the child runs to avoid deadlocks from full buffers.
- Canceling a process requires confirming exit, collecting results, and handling side effects that may already have happened.
- With multiple child processes, bound concurrency, collect each result, and define clear failure policies.

These principles describe how programs and execution environments coordinate process lifecycles, **independent of any specific programming language**.
