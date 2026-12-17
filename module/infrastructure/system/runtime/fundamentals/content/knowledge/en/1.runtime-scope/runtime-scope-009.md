# Execution Contracts, Environment Assumptions, and Observable Behavior

A program can run properly in a test environment yet fail when deployed to another machine, even though the program code and input data have not changed. Sometimes the cause is file permissions, timezone, system libraries, memory limits, or how the process is stopped. To analyze such cases, one must distinguish **execution contracts** (the conditions and commitments at the program's running boundary), **environment assumptions** (what the program expects of the environment where it runs), and **observable behavior** (what external observers can verify).

This lesson belongs to **RUNTIME_FUNDAMENTALS**: understanding the runtime of programs and software in general, independent of programming language. The concepts below apply to command-line tools, background services, UI applications, batch jobs, and other software components; specific mechanisms depend on the platform.

## Learning Objectives

After this lesson, learners will be able to:

- Explain execution contracts and distinguish *preconditions*, *commitments*, and *implementation details*.
- Identify assumptions regarding the operating system, resources, configuration, time, data, and external systems.
- Describe program behavior using observable signals at a defined boundary.
- Analyze the impact of errors, resource contention, timing nondeterminism, and environment differences on execution results.
- Write and verify a minimal execution contract for a concrete program.

## 1. Three Concepts and Their Relationships

### 1.1. What Is an Execution Contract?

An **execution contract** is the set of conditions a component requires in order to run, together with the behaviors it commits to providing when those conditions are met. It is a way to describe and verify behavior at the boundary between the program, runtime mechanisms, and surrounding environment; it is not necessarily a document automatically checked by the executing machine.

A useful contract answers four questions:

1. **What may be assumed?** Example: the input path exists, the process has read permission, the protocol used by the caller is supported.
2. **What must be performed?** Example: given valid data, the program produces properly formatted output; given invalid data, the program reports a well-defined error.
3. **Where can outsiders observe it?** Example: output file, network response, process exit status, event messages, or changes recorded in a data store.
4. **What is not promised?** Example: processing order of two independent jobs, memory addresses, or finishing within an exact number of milliseconds when no timing guarantee is stated.

Conceptually, it can be written:

> **If** inputs are valid and environment assumptions are satisfied, **then** every permitted execution progression must honor the stated observable commitments.

This resembles *precondition – invariant – postcondition* thinking, except an execution contract also covers startup, resources, interaction with the environment, errors, and program termination.

### 1.2. What Is an Environment Assumption?

An **environment assumption** is a premise that a program relies on in order to behave as expected. Assumptions may be explicitly documented or exist implicitly in how the program is written, configured, and operated.

For example, "the program can always read `/data/input`" is an implicit assumption about the path, filesystem, and access permissions. Moving the program to a machine lacking that path causes a failure that does not necessarily come from the data-processing algorithm: the execution premise changed.

An assumption **does not become true automatically** just because the program needs it. It can be checked before running, provisioned by deployment tooling, or handled safely when it no longer holds.

### 1.3. What Is Observable Behavior?

**Observable behavior** consists of the signals, outputs, or effects that a specific observer can perceive at the boundary under consideration. For instance:

- A caller sees a success or failure response.
- A user sees the UI update.
- Another system receives messages, network requests, or output files.
- An operator sees process status, logs, operational metrics, or resource consumption.

"Observable" always depends on **who is observing and at which boundary**. An application user may see only displayed content, while an operator sees logs and exit codes. An internal detail like memory allocation order usually does not belong in a user-facing contract, even though specialized debugging tools can still observe it.

### 1.4. Where Does Runtime Fit in This Picture?

**Runtime** is the context and mechanisms that enable a program to actually be loaded, initialized, executed, interact with resources, and terminate. Depending on the software type, runtime may include components such as a loader, process or task management mechanisms, runtime support libraries, a virtual machine or execution engine, and OS services.

The conceptual diagram below illustrates where contracts arise; this is not a mandatory architecture for every platform:

```mermaid
flowchart TB
    U["User / caller program"] -->|"Requests, data"| P["Running program"]
    P -->|"Uses"| R["Runtime mechanisms"]
    R -->|"Requests resources"| E["Execution environment: OS, config, devices, services"]
    E -->|"State and responses"| R
    R -->|"Events, errors, resources"| P
    P -->|"Results, errors, effects"| O["Observer"]
    E -->|"External effects"| O
```

A program can participate in multiple contracts simultaneously: with its caller, with the libraries or runtime mechanisms it uses, and with external services. One layer's contract **does not automatically guarantee** another layer's contract. For instance, a write call returning success does not automatically mean data has been persisted durably across a power outage.

## 2. Elements to Specify in an Execution Contract

| Element | Question to answer | Contract example |
| --- | --- | --- |
| Entry trigger | What triggers execution? | Receiving a request, an event, or a command with defined arguments. |
| Inputs | What are the type, format, limits, and validity conditions? | Accepts only UTF-8 documents not exceeding the published size limit. |
| Preconditions | What must the caller and environment supply? | Read access to the input directory; dependent service is reachable. |
| Invariants | What must remain true during execution? | No two concurrent tasks modify the same resource without coordination. |
| Success outcome | How is success defined and recognized? | Returns success status with a result identifier, or creates a schema-valid file. |
| Error outcome | Which errors are distinguished, and what state remains? | Malformed data is rejected; opened resources are released as far as possible. |
| Side effects | What changes in the filesystem, network, or external state? | Writes one result record after the validation step finishes. |
| Timing and ordering | Do deadline, ordering, or concurrency guarantees exist? | Within one workflow, validation completes before publishing the result. |
| Resources | What are limits or requirements on memory, CPU, disk, connections? | Work is sized for the specified minimum memory; running out of memory is an error case. |
| Lifecycle | How are startup, readiness, stopping, and recovery handled? | Accepts work only after successful initialization; supports graceful stop requests. |
| Versioning and compatibility | How much change in inputs or environment remains supported? | Accepts version 1 of the message format. |

Not every application needs detailed documentation for every row. What matters is that points affecting **correctness, compatibility, and incident handling** are stated clearly enough to be tested.

### Distinguishing Commitments from Implementation Details

Suppose a contract states: "Given a valid request, return a list of results sorted in ascending order of creation time." Callers are entitled to rely on that ordering. Which sorting algorithm the program picks, how many tasks it splits work into, or which internal data structure it holds data in are implementation details, unless the contract discloses more.

One should not infer "always fast," "always single-threaded," or "never fails" from one successful test run. A property becomes a commitment only when defined precisely enough and backed by a responsible party.

## 3. Identifying and Managing Environment Assumptions

An execution environment is more than an operating system name. It includes platform versions and capabilities, configuration, resources, access policies, and the state of services the program needs.

| Assumption group | Easily overlooked examples | Consequences when false |
| --- | --- | --- |
| Platform and system capabilities | Processor architecture, supported APIs, filesystem characteristics, loader or system libraries. | Fails to start, feature errors, or behavioral discrepancies. |
| Files and paths | Path existence, access permissions, case sensitivity, path characters, whether rename is atomic. | Data not found, wrong write target, incomplete output. |
| Configuration | Environment variables, startup flags, config files, default values. | Connects to wrong target, uses wrong mode or parameters. |
| Data formats | Character encoding, delimiters, decimal formatting rules, schemas, and versions. | Misreads or rejects valid data on another environment. |
| Time | Timezone, system clock, timer resolution, clock synchronization. | Miscalculates deadlines, event ordering, or durations. |
| Resources | Available memory, disk space, process limits, connection counts, machine load. | Slowdown, bottlenecks, termination, or write failures. |
| Networking and dependencies | Name resolution, latency, connectivity, authentication, rate limits, protocol versions. | Timeouts, connection errors, duplicate requests on retry. |
| Permissions and security | Execution identity, read/write rights, certificates, access to secrets. | Access denied, or data exposure if permissions are overly broad. |
| Orchestration and lifecycle | Can be restarted, paused, canceled, or run as multiple replicas. | Lost in-flight work, state contention, duplicate runs. |

### 3.1. Classifying Assumptions by Degree of Control

They can be grouped into three practical classes:

- **Mandatory conditions checkable early:** required config, protocol versions, test write access, input formats. Validate at startup or before accepting work, and report clear errors if unmet.
- **Conditions that can change while running:** disk space, network connectivity, altered permissions, dependent services going down. Check at point of use and maintain error-handling paths; one successful check does not guarantee subsequent uses succeed.
- **Conditions not fully controllable:** CPU scheduling, request arrival timing, hardware faults, or power-loss timing. Design the program to tolerate possibilities appropriate to requirements, documenting limits and recovery plans.

A classic example is checking whether a file exists before opening it. Between those two operations, the file may be deleted or have permissions changed. Therefore, **an initial check does not replace error handling on the actual usage operation**.

### 3.2. Turning Implicit Assumptions into Verifiable Conditions

Replace "the environment must be stable" with more concrete conditions, for instance:

> "The application requires at least 512 MiB of available memory at startup; the output path must be specified and writable. If the dependency connection drops, the application returns a temporary error status and does not report the job as succeeded."

The number is illustrative, not a universal requirement for every runtime. A contract is useful only when we know who provides each condition, how it is checked, and what the program does if it is violated.

## 4. Defining Observable Behavior

### 4.1. Observing at Boundaries

Consider a report-generation task:

| Observer | What can be verified | What should not be inferred |
| --- | --- | --- |
| Requester | Request acceptance status, generated report, error messages. | Number of worker threads or internal memory layout. |
| Calling program | Response, messages, error codes, timestamp of result receipt. | Internal methods used to process data. |
| Filesystem / dependent service | File created, data written, request arrived. | Record is durable across all crashes unless a matching commitment exists. |
| Operator | Process status, log events, latency and error metrics. | Business result is right merely because logs show no error messages. |

**Logs and metrics are observation tools**, yet by themselves they are not the entirety of program behavior. Errors can happen without being logged; warning logs can appear while business outcomes remain valid. Identify which signal serves as the authoritative source for each commitment.

### 4.2. Describing Behavior via Event Sequences

Instead of looking solely at a final return value, a run can be described by an *observable trace*: the sequence of externally visible events during execution.

For example, a successful data-import job has the trace:

```text
receive request
→ confirm valid input
→ write result
→ report success
```

A failed run might have the trace:

```text
receive request
→ detect invalid input
→ report validation error
```

A contract can require "do not report success before data has been written at the chosen guarantee level." It need not require every internal event to occur in one rigid sequence.

Abstract notation:

```text
Trace = Observe(Program, Runtime, Environment, Input, Scheduling)
```

Here, `Scheduling` represents variable execution choices such as task scheduling or event arrival timing. **Multiple distinct traces can satisfy the same contract**, provided commitments regarding outputs, ordering, and errors are not violated.

### 4.3. Determinism and Nondeterminism

Giving the same input does not mean two runs always exhibit identical full progressions. Outcomes can also depend on time, storage state, external services, random number generation, event order, and execution schedules.

Distinguish three levels:

1. **Outcomes required to be deterministic:** given the same inputs and specified conditions, output values must match, e.g., deterministic data aggregation rules.
2. **Outcomes allowed to vary within bounds:** independent requests are processed in any order, yet each valid request still receives the right result.
3. **Uncommitted:** order of diagnostic messages or the exact instant a task gets CPU time, if unmentioned by the contract.

When tasks execute concurrently, state explicitly which ordering is mandatory. "A finishes before B reads A's output" is a verifiable condition; "A always runs before B because tests showed that" is not a guarantee.

## 5. Contracts Across Phases of the Execution Lifecycle

| Phase | Points to clarify | Examples of observable behavior |
| --- | --- | --- |
| Loading and startup | Compatibility, config, minimum resources, startup error handling. | Does not report ready before mandatory config is loaded. |
| Initialization | Opening resources, connecting dependencies, validating startup inputs. | Emits readiness signal after mandatory steps finish. |
| Running | Accepting work, processing, resource limits, ordering, and contention. | Every job is confirmed via a defined result or error state. |
| Degradation or errors | Timeouts, dependency disconnects, resource exhaustion, bad input. | Returns matching errors; avoids false success or misleading leftover state. |
| Graceful shutdown | Stopping new work, finishing or canceling in-flight work, releasing resources. | Reports stopped once stop conditions are satisfied. |
| Abrupt stop / restart | Partial state, recoverable data, retry behavior. | Detects incomplete work and handles it per recovery policy. |

### 5.1. Distinguishing Types of Termination

Graceful termination may give a program the chance to close connections and save state; abrupt termination may deny that chance. A contract should not promise that cleanup code **always** runs in every situation, because power loss or forced termination can prevent it.

Likewise, "write succeeded" needs a defined guarantee level:

- **Write request accepted:** the component received the operation and returned a response.
- **Outcome visible:** readers can observe the data under stated consistency rules.
- **Durable across failures:** data survives the failure classes explicitly listed in the contract.

These three levels are not equivalent. Atomicity of file renaming, where supported by a filesystem under concrete conditions, does not automatically guarantee durability across power loss.

### 5.2. Errors Are Also Part of the Contract

Do not merely write "return an error on failure"; answer: which error, which signal, which operations might already have occurred, and how must the caller react.

| Situation | Commitments to define | Risk when ambiguous |
| --- | --- | --- |
| Invalid input | Report validation error; whether any state changed. | Caller thinks the request was accepted. |
| Timeout | Outcome unknown, or guaranteed unprocessed? | Retries cause duplicate actions. |
| Storage full | Which data was written; can cleanup or resumption occur? | Treating a partial file as a complete file. |
| Process terminated | How in-flight jobs are marked; whether recovery occurs. | Jobs lost or executed twice. |
| Dependency returns error | Retry, propagate error, or degrade functionality? | Error hidden and false success reported. |

In particular, **a timeout does not prove the operation did not execute**. The request may have reached the receiver and completed while the response was delayed or lost. When retries exist, contracts need rules preventing duplicate effects, such as request identifiers and safe repeat handling (*idempotency*) if required by the problem.

## 6. Running Example: A Data File Import Program

Suppose a batch program receives a data file path, validates each record, and creates an output file. A loose description often reads: "Read the file, process it, and write out the result." That description omits where the program runs, how it handles errors, and when output data is considered complete.

### 6.1. Sketching an Execution Contract

| Item | Convention for the example program |
| --- | --- |
| Trigger | Caller supplies an input file path and output directory. |
| Valid data | Input conforms to schema v1, UTF-8 encoding, size within configured limit. |
| Required environment | Input readable, output directory writable, enough space for output file; write mechanism has the relied-upon properties. |
| Success | All valid records processed; complete output file published; success status returned. |
| Bad data | Return validation error with record location or ID if possible; never publish a partial file as valid output. |
| Resource errors | Report resource error; remove or isolate temporary files where possible. |
| Ordering | Preserve output record order matching input if business rules require it. |
| Re-runs | Clearly specify overwrite, reject, create new version, or check job ID. |
| Abrupt termination | Subsequent runs can detect incomplete output and handle it per recovery policy. |

These conventions are **the example program's design**, not default properties of every runtime.

### 6.2. Describing the Execution Flow

```mermaid
flowchart TD
    A(["Start"]) --> B["Read config and check mandatory conditions"]
    B --> C{"Conditions met?"}
    C -->|"No"| E["Report environment error"]
    C -->|"Yes"| D["Read and validate data"]
    D --> F{"Data valid?"}
    F -->|"No"| G["Report data error"]
    F -->|"Yes"| H["Process and write to temporary output area"]
    H --> I{"Write complete?"}
    I -->|"No"| J["Report error, isolate partial output"]
    I -->|"Yes"| K["Publish result via verified mechanism"]
    K --> L{"Publish succeeded?"}
    L -->|"No"| J
    L -->|"Yes"| M["Emit success signal"]
    E --> N(["Exit with error"])
    G --> N
    J --> N
    M --> O(["Exit with success"])
```

Language-neutral pseudocode:

```text
start(request):
    config = load_configuration()
    ensure_required_environment(config)

    input = open_input(request.path)
    validate_format_and_limits(input)

    work = create_temporary_output(request.id)
    for each record in input:
        validate(record)
        append_result(work, transform(record))

    finish_output(work)
    publish_complete_output(work, request.id)
    report_success(request.id)

on failure:
    report_failure(category, request.id)
    isolate_or_cleanup_incomplete_output_when_possible()
```

In a real design, `publish_complete_output` must be implemented using a mechanism with appropriate guarantees on the storage system in use. If choosing to rename a temporary file to the official name, verify under which conditions renaming is atomic, and take extra measures if crash durability is required. You cannot deduce these properties from the operation name alone.

### 6.3. Same Program, Different Environments

| Environment change | Possible behavior | What to include in contract or handling |
| --- | --- | --- |
| Output directory lacks write permission. | Cannot create output. | Validate permission and report an actionable error. |
| Disk fills up mid-write. | Temporary file contains only partial data. | Do not report complete; isolate or clean up safely. |
| Filesystem has different rename semantics than expected. | Output publishing may not be atomic. | Constrain supported environments or change publishing mechanism. |
| Default timezone changes. | Timestamps in output are interpreted inconsistently. | Specify standard time, e.g., UTC, and conversion rules. |
| Two runs share the same job ID. | Both write to the same target, conflicting results. | Locks, unique identifiers, or reject/idempotent policy. |
| Process is killed mid-job. | Temporary file remains with no completion state. | Define detection of incomplete jobs and recovery procedure. |

This example shows operational failures cannot be explained solely by "algorithm right or wrong." A program correct under its assumptions can still fail deployment goals if those assumptions are neither declared nor controlled.

## 7. From Contract to Verification

### 7.1. Writing Testable Criteria

Instead of "the program handles errors well," write testable and verifiable cases:

```text
Given: valid input file, writable output directory
When:  run processing to completion
Then:  schema-valid output exists, status is success

Given: input file violates schema
When:  start processing
Then:  receive validation error, no valid output published

Given: unable to write further data due to out-of-space
When:  creating output
Then:  receive resource error, incomplete output is not treated as success
```

The *Given – When – Then* template states preconditions, events, and observable outcomes, separating business goals from runtime implementation details.

### 7.2. Testing from Outside the Boundary

A contract verification suite typically includes:

1. **Happy paths:** valid input, environment satisfies conditions, properly formatted results and expected effects.
2. **Intentional error paths:** bad input, missing config, insufficient permissions, unresponsive dependencies, exhausted resources.
3. **Boundary cases:** empty input, near-limit sizes, special characters, duplicate data, high task volume.
4. **Interaction and contention:** multiple tasks, multiple instances, retries after missing responses.
5. **Lifecycle:** startup failures, stop requests, abrupt stops, and restarts.
6. **Compatibility:** protocol versions, filesystems, or environments within declared support scope.

Tests should compare **inputs, environment conditions, and observable behavior**. Avoid coupling tests to internal call counts or execution orders outside the contract, because valid implementation changes could cause false test failures.

### 7.3. Operational Observability

Observability design should track commitments:

- **Status:** which jobs are queued, running, completed, failed?
- **Failure reason:** input, configuration, resource, or dependency error?
- **Event correlation:** each request carries an identifier linking responses, logs, and related operations.
- **Progress and duration:** start time, end time, duration measured using an appropriate clock source.
- **Privacy:** logs contain only diagnostic data; avoid accidentally logging secrets, credentials, or full sensitive payloads.

If a contract promises a deadline, specify the start and end milestones, measurement method, and timeout handling. Without hard timing promises, measured latency can serve as an **operational metric** without turning one lab observation into a universal guarantee.

## 8. Boundaries to Distinguish

### 8.1. API Contract vs. Execution Contract

An API contract describes how a component is called, its inputs, and return values. An execution contract is broader: it must also answer how the program starts, which environment it depends on, how it may be stopped or run concurrently, and how resource errors surface.

An API with a valid response schema can still misbehave if the runtime fails to load a component, runs out of memory, or cannot reach a required service.

### 8.2. Execution Contract vs. Operational Objectives

**Functional commitments** state which outputs are right. **Operational commitments** may state response times, availability, or load capacity under defined conditions. Operational targets usually require parameters for load, environment, measurement method, and time window. One should not treat a speed measured in a lab as a promise applying to every machine.

### 8.3. Correct Execution vs. Supported Environment

These are two independent questions:

- **Does the program honor its contract when conditions are met?** This is a question of correctness within the defined scope.
- **Does the current deployment environment satisfy those conditions?** This is a question of compatibility and operations.

A program can be correct within its documented environment scope yet not support a new environment. Conversely, an environment meeting all requirements does not guarantee the program has no logic bugs.

## 9. Common Misconceptions

| Misconception | More accurate understanding |
| --- | --- |
| "Running successfully once means all preconditions are fine." | One run tests only the conditions encountered during that run. |
| "Same input means every execution must be identical." | Only outcomes and orderings committed by the contract must remain unchanged under stated conditions. |
| "Seeing a success log means data is definitely durable." | Clarify which step the log represents and what storage guarantee applies. |
| "Timeout means the remote side did not execute." | The remote side may have executed while the response was delayed or lost. |
| "Since permissions were checked beforehand, the write will succeed." | Permissions, disk space, and resource state can change between steps. |
| "Normal program exit means no side effects remain." | External writes can outlive the process; external tasks may still be running. |
| "Runtime is a library of one specific language." | Runtime is a broad concept covering program execution context and mechanisms; some platforms use language-tied runtimes, yet the concept is not limited to them. |

## 10. Self-Check Exercise

**Scenario:** A service accepts payment requests. A caller sends a request, waits until timeout, and retries. Occasionally a customer is charged twice. The service worked fine in testing, yet fails when the network is flaky.

Answer:

1. Which environment assumption may have been violated?
2. Is "timeout" proof that the first transaction failed?
3. What rules should be added to the contract between caller and service?
4. What can be observed to distinguish "request not received," "processed but response not sent," and "processing completed"?

**Comparison hints:** Assuming responses always arrive before the deadline is unsafe; a timeout does not reveal the receiver's processing state. Request identifiers, retry/duplicate handling rules, and status lookup by identifier are needed. Observers need request receipt events, processing decisions, business outcomes, and response signals that can be correlated. Specific guarantee levels must be designed to match the state store and related dependencies.

## Remember

- An **execution contract** links running conditions to commitments on outcomes, errors, side effects, and lifecycle.
- **Environment assumptions** must be stated clearly, validated where possible, and handled when conditions change.
- **Observable behavior** is defined relative to an observer and boundary; it is not identical to internal details.
- **A good contract covers both success and failure**, especially partial states, retry handling, and guarantee limits.
- When diagnosing a program, inspect **inputs, contract, runtime, and actual environment** together before concluding root cause.
