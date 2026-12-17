# Drawing Lifecycle Diagrams and Defining Responsibilities at Each Stage

A program may already have an OS process created yet not be ready to process work. It may also stop accepting requests while still completing unfinished tasks. Describing only "launch → run → terminate" easily misses critical state transitions—especially on errors, task cancellation, resource exhaustion, or restarts.

In the **Program Lifecycle** chapter of **RUNTIME_FUNDAMENTALS**, this lesson guides **drawing lifecycle diagrams and defining responsibilities at each stage**. The scope is the runtime of programs and software in general, **not tied to any single programming language**. Examples cover command-line programs, long-running services, and components managed by another environment. The states below are **analytical models**, not a mandatory state set applied verbatim to every system.

## Learning Objectives

After studying, learners can:

1. Select the right **lifecycle subject**: process, thread, work item, service, application, or module.
2. Draw state diagrams with start points, transition conditions, terminal states, and error branches.
3. Distinguish **preparation, loading, initialization, readiness, active operation, degradation, stopping, and termination**.
4. Assign concrete responsibilities to the launcher, OS or host, loader, support runtime, application, and dependencies.
5. Describe controlled stop, forced stop, failure, and recovery paths without promising guarantees that do not exist.
6. Turn diagrams into usable observability criteria, tests, and operational documentation.

## 1. Choose the Right Subject Before Drawing

A **lifecycle** is the sequence of states an entity passes through from creation or launch request until termination, along with events and conditions enabling state transitions. The "entity" can be many different kinds of objects.

| Subject | Common Start Point | Common End Point | Points to Note |
| --- | --- | --- | --- |
| **Process** | System creates execution context and begins launching program image. | Process exits or is killed by the system. | Process may stay alive while app is not yet ready. |
| **Thread/task** | Runtime or OS creates and schedules it. | Handler returns, task cancelled, or errors. | One process can contain many threads/tasks with separate lifecycles. |
| **Work item** | A request, message, or scheduled trigger is received. | Recorded as succeeded, failed, cancelled, or awaiting retry. | Work may outlive a single process run. |
| **Service** | Manager requests starting the service. | Service removed, stopped, or replaced. | May span multiple process creations and restarts. |
| **Module/plugin** | Loaded or activated by host. | Unloaded or deactivated by host. | Need not have its own process. |
| **UI application** | User or system opens application. | User closes, app suspended, or killed. | "Visible," "background," and "ready" differ across platforms. |

**First rule:** explicitly write `Diagram subject: ...` and `Observation boundary: ...`. Drawing a service lifecycle while placing a thread's `Blocked` state as a service phase easily makes the diagram inconsistent.

### 1.1. Distinguish Lifecycle States from Scheduling States

An OS may manage processes or threads with states like *ready to run*, *running*, *waiting/blocked*. Those are **scheduling** states: who gets CPU resources and who waits on what condition.

By contrast, `Initializing`, `Ready`, `Serving`, `Draining` typically describe **an application/service's level of operational completeness**. A service logically `Serving` may have threads temporarily waiting on I/O; that does not turn the whole service into `Stopped`.

| Question | Lifecycle State | Scheduling State |
| --- | --- | --- |
| Has the entity finished initializing configuration? | May be `Initializing` or `Ready`. | Not answered directly by `Runnable`/`Blocked`. |
| Is the entity accepting new requests? | May be `Serving` or `Draining`. | Not determined solely from CPU time. |
| Is the thread executing on CPU right now? | Not the focus. | Directly within scheduling-state scope. |
| Has the process terminated? | `Terminated` is the process's final state. | Systems have specific rules for managing exited processes. |

Hence, high-level lifecycle diagrams should avoid turning every brief CPU preemption or lock wait into a new launch/termination stage.

## 2. A Reference Lifecycle Diagram

The diagram below is a good starting point for analyzing **one program execution under a managed environment**. It adds error and stop branches; if a platform lacks a specific step, merge or omit that step.

```mermaid
flowchart TD
    A(["Launch requested"]) --> B["Check conditions and create context"]
    B --> C{"Permitted to load/run?"}
    C -->|No| F0["Failed to launch"]
    C -->|Yes| D["Load code, data, and required dependencies"]
    D --> E{"Load succeeded?"}
    E -->|No| F1["Load / link error"]
    E -->|Yes| G["Initialize runtime and app components"]
    G --> H{"Init succeeded?"}
    H -->|No| F2["Initialization error"]
    H -->|Yes| I["Ready"]
    I --> J["Processing work"]
    J -->|More work arrives| J
    J -->|Stop requested| K["Stop taking new work; handle in-flight work"]
    I -->|Stop requested| K
    K --> L{"Stop completed?"}
    L -->|Yes| M["Release where possible; terminate"]
    L -->|Timed out or force-stopped| X["Forced termination"]
    J -->|Unrecoverable runtime fault| Z["Runtime failure path"]
    F0 --> T(["Unsuccessful run"])
    F1 --> T
    F2 --> T
    Z --> T
    X --> T
    M --> U(["Run terminated"])
```

**How to read:** each rectangle describes a state or activity, each arrow is a **transition**, and arrow labels show events or transition conditions. Diamonds represent decisions that can succeed or fail. A detailed design diagram can use strict state-machine notation separating states and actions; the diagram above prioritizes clarity for conceptual learning.

The `Check`, `Load`, and `Initialize` steps may overlap or be performed by multiple components. On bare-metal, firmware may prepare hardware and jump straight to startup code; in host-managed environments, the host may load modules before any work request arrives.

### 2.1. States Should Have Observable Entry Criteria

A good state name helps readers determine **when the entity entered the state and when it may leave**.

| State | Entry Criteria | Condition to Advance Next |
| --- | --- | --- |
| `Requested` | A launch request or trigger event arrived. | Environment decides to process the request. |
| `Preparing` | Creating/preparing context, checking config and permissions. | Minimum conditions valid. |
| `Loading` | Preparing code, data, and required dependencies. | Required parts usable. |
| `Initializing` | Startup or app code creating necessary state. | Mandatory init steps succeed. |
| `Ready` | Component meets published **readiness** criteria. | Suitable work or event arrives. |
| `Active` | Accepting or processing work per component model. | Work finishes, returns to wait, or stop event arrives. |
| `Draining/Stopping` | Stop requested; reclaiming/finishing in-flight work. | Stop conditions met or timed out. |
| `Terminated` | Execution ended; no longer executes code in that context. | Usually the final state of a **run**. |
| `Failed` | Run failed success criteria or cannot continue. | Report error; a **new run** may occur per recovery policy. |

A batch program may not need a sustained `Ready` state; after init it moves straight to processing. Conversely, a service can stay in `Ready` for long stretches waiting for work.

## 3. Formula for Recording a State Transition

To make a diagram useful for testing and operations, every important transition should answer five questions:

1. **Source → target:** which state is the entity in and which state does it move to?
2. **Trigger/event:** who or what triggers the change?
3. **Guard condition:** what condition must hold before transitioning?
4. **Effect/action:** what work must the system do during the transition?
5. **Evidence:** which signal confirms the transition happened?

Language-neutral description format:

```text
Transition:
  from: Initializing
  to: Ready
  trigger: initialization_complete
  guard: required_dependencies_available
  actor: application_runtime
  effect: publish_readiness
  observable: readiness = true
  failure_path: InitializationFailed
```

From there, build a state transition table:

| Transition | Trigger and Condition | Responsible Actor | Observable Evidence |
| --- | --- | --- | --- |
| `Requested → Preparing` | Launch request accepted. | Launch environment. | Request record or context-creation notice. |
| `Preparing → Loading` | Permissions, format, and environment conditions valid. | Process manager / host. | No validation errors; loading begins. |
| `Loading → Initializing` | Code context and needed data present. | Loader, runtime, host depending on platform. | Startup code runs or init callback invoked. |
| `Initializing → Ready` | Mandatory init steps succeed. | App runtime and init components. | Readiness signal matches contract. |
| `Ready → Active` | Work or event needs handling. | Orchestrator/host and app logic. | Work accepted or processing started. |
| `Active → Stopping` | Handleable stop signal received. | Lifecycle manager and app. | New work rejected; stopping state active. |
| `Stopping → Terminated` | Stop complete and exit status handed off. | App, runtime, and system. | Exit status / execution session ended. |
| `Active → Failed` | Error preventing continuation per contract. | App, runtime, or system depending on fault source. | Error event, failed completion status. |

**Not every transition has a single actor:** the OS provides mechanisms, the runtime assists ordering, and the app defines when business results are valid. When multiple parties participate, note the **decision maker**, **mechanism executor**, and **observer**.

## 4. Who Is Responsible at Each Stage?

A responsibility matrix avoids vague statements like "the runtime handles everything automatically."

| Stage | Typical Primary Owner | Specific Responsibilities | Contract with Other Parties |
| --- | --- | --- | --- |
| **Launch request** | User, orchestration system, or host app. | Supply run command, arguments, config, and goal. | Adhere to request interface and privileges. |
| **Check/prepare** | OS, host, firmware, or manager. | Check permissions, compatibility, quotas; prepare execution space. | Report rejections clearly. |
| **Load and link** | Loader, dynamic linker, or host. | Map code/data, resolve dependencies, set entry point. | Image must match ABI, ISA, format, and dependencies. |
| **Runtime init** | Startup code, support libraries, or platform runtime. | Set up mechanisms needed before main logic. | Provide valid state or raise init failure. |
| **App init** | Application logic and its dependencies. | Read config, create resources, establish needed connections. | Advertise ready only when conditions hold. |
| **Ready/accept work** | App coordinating with host/orchestrator. | Publish intake capacity, respect load limits. | Provide meaningful readiness signal. |
| **Processing** | Application logic; runtime and OS supply mechanisms. | Execute work, handle errors, manage resources. | Return results and job status per contract. |
| **Stop request** | User, orchestrator, OS, or host. | Issue request, deadline, and stop policy. | Deliver signal receivable by app if platform supports. |
| **Controlled stop** | App and supporting runtime. | Stop intake, handle in-flight work, sync state, release. | Confirm final status once stop criteria met. |
| **Termination & reclaim** | OS, host, or firmware; app finishes its part. | Reclaim resources matching that lifecycle scope. | Record outcome solely from actual signals. |
| **Recovery/restart** | Supervisor, host app, or operations actor. | Decide whether to rerun, provide fresh context, handle backlog. | Avoid duplicating unintended effects on retry. |

The matrix describes **a system with separated roles**. In bare-metal firmware, many roles collapse into one program; in VMs or managed platforms, some responsibilities belong to the host. Avoid inferring from the table that every system must have an OS process, dynamic linker, or memory-management library.

### 4.1. Responsibility Does Not Equal Absolute Control

An application is responsible for releasing resources on controlled shutdown, yet cannot guarantee running cleanup code after power loss. The OS can reclaim a dead process's memory, yet does not automatically roll back transactions already sent to another service.

A good responsibility description also notes **guarantee limits**:

- App stops accepting new work when receiving a handleable stop signal.
- System may forcibly kill the process after a deadline.
- Externally sent data may persist after the process exits.
- In-flight tasks may need recovery or compensation on a later run.

### 4.2. Who Owns Failure in a Step?

Separate **detector**, **handler**, **notifier**, and **recovery decider**.

Example: a system library reports connection loss while the app writes data. The OS or driver may detect the transport fault; the library propagates the error via API; the app decides to retry or fail; the orchestrator may restart upon receiving a failed status. No party can be assumed to have "fully handled it" without a contract on the work's outcome.

## 5. Drawing Responsibility Layers with Swimlanes

State diagrams show **where the entity is**; swimlane or sequence diagrams show **who executes each step**. Using both clarifies responsibilities.

### 5.1. Sequence Diagram: Launch to Ready

```mermaid
sequenceDiagram
    participant O as Requester / orchestrator
    participant H as OS / host
    participant L as Loader
    participant R as Support runtime
    participant A as Application
    O->>H: Launch request (config, args)
    H->>H: Check permissions and conditions
    H->>L: Prepare executable image
    L->>L: Map code, data, dependencies
    L->>R: Transfer control to startup code
    R->>R: Initialize required state
    R->>A: Trigger init logic
    A->>A: Read config and prepare dependencies
    A-->>O: Publish ready if conditions hold
```

The diagram illustrates **conceptual roles**: in real systems, the loader may be part of the OS or host; loader and runtime code are also executed by the CPU. Some platforms pass control through a dynamic loader before reaching application startup code. The goal is finding the right responsibility contract, not describing internal function call order inside one specific OS.

### 5.2. Which Diagram Type Should You Use When?

| Diagram Type | Best Answers | Pitfalls to Avoid |
| --- | --- | --- |
| **State diagram** | Which state is the entity in, and what events move it to another? | Avoid cramming every internal call into a "state." |
| **Flowchart** | How does flow pass through decisions and error branches? | Do not assume sequential boxes are always long-lived states. |
| **Sequence diagram** | Who sends requests, calls whom, and in what order? | Do not mistake a single call duration for the whole service's state. |
| **Swimlane** | Which role owns each piece of work? | Do not confuse the decision maker with the mechanism provider. |
| **State transition table** | What are trigger, guard, effect, evidence, and error path? | Helps catch arrows missing conditions or verification. |

One diagram should have a clear job. When a figure gets cluttered, keep an overview diagram and split out sub-diagrams for initialization, work processing, or shutdown.

## 6. Two Frequently Mixed Lifecycles: Program vs. Work Item

A long-lived service can process thousands of requests. **The service's lifecycle** differs from **each request's lifecycle**.

```mermaid
flowchart TB
    subgraph S["One Service Run"]
        S1["Starting"] --> S2["Ready / Serving"]
        S2 --> S3["Draining / Stopping"]
        S3 --> S4["Terminated"]
    end
    subgraph W["One Work Item Handled by Service"]
        W1["Received"] --> W2["Validated"]
        W2 --> W3["Processing"]
        W3 --> W4["Succeeded"]
        W3 --> W5["Failed / Retryable"]
    end
    S2 -.->|"Accepts and processes"| W1
```

A request may end in failure while the service remains ready for other requests. Conversely, when the service terminates, unfinished work may remain stored in a queue and be picked up by another run.

### 6.1. Local Errors vs. Run-Breaking Errors

| Event | Possible Impact Scope | How to Represent on Diagram |
| --- | --- | --- |
| One request has invalid input | Usually only that request. | `Rejected` branch in **work item** diagram, not pushing service to `Failed`. |
| Brief dependency disconnect | Many requests or service features. | Transient error branch, `Degraded`, or await recovery if designed. |
| Error breaking process invariants | Entire run. | Transition `Active → Failed/Stopping` per policy. |
| One thread waits on I/O | That specific thread. | Belongs in scheduler/thread diagram; does not create service `Stopped`. |
| System restarts process | Old run ends, new run begins. | Show two `run id`s or a higher supervision loop. |

Clearly define the **failure state's scope** before drawing arrows. Not every `Failed` means the entire software stops running.

## 7. Controlled Stop and Forced Stop Paths

This is one of the parts most easily omitted when drawing lifecycles. If an app has long work or external effects, both paths must be shown.

### 7.1. Controlled Stop (*Graceful Shutdown*)

A typical sequence may be:

1. Receive stop request from user, host, or orchestrator.
2. **Stop accepting new work** or remove from traffic-routing targets as platform supports.
3. Notify running tasks to finish or cancel per policy.
4. Wait for tasks to reach a safe milestone; sync/return confirmed state per contract.
5. Close connections, free releasable resources, emit exit status.
6. Environment reclaims resources tied to that lifecycle.

```mermaid
flowchart TD
    A["Serving"] -->|Handleable stop request| B["Stop accepting more work"]
    B --> C["Wait to finish or cancel in-flight work"]
    C --> D{"Stop criteria met?"}
    D -->|Yes| E["Clean up and terminate"]
    D -->|Not yet, within deadline| C
    D -->|Deadline exceeded| F["Force-stop policy"]
    F --> G["Forced termination"]
```

Ordering and deadlines depend on app characteristics. For example, a service can stop accepting new connections while keeping existing connections running. For a batch program, "stop taking new work" may be unneeded if there is only one job.

### 7.2. Forced Stop and Limits

When a process is forcibly killed, suffers a fatal system fault, or loses power, **never assume** the app receives callbacks or runs cleanup routines.

Possible outcomes include:

- Process memory is reclaimed by the OS while the system still runs, yet data written outside the process is not auto-deleted.
- Temp files, in-flight records, sent network requests, or peer-acknowledged jobs may remain.
- Callers may see dropped connections or timeouts without knowing how far work side effects went.
- A later run must reconcile durable state to recover safely.

Therefore, diagrams must separate `GracefulStopped`, `ForcedTerminated`, and `Failed` whenever subsequent handling depends on cause. Avoid collapsing all of them into one `Done` box if this affects restart decisions.

## 8. Recovery and Restart Are a Different Lifecycle Layer

A terminated process **does not transition itself back to running**. If a restart policy exists, a supervisor or external actor typically creates a **new execution run**.

```mermaid
flowchart LR
    A["Run #1: Started"] --> B["Run #1: Failed / Terminated"]
    B --> C{"Restart policy?"}
    C -->|Yes and conditions met| D["Run #2: Started"]
    C -->|No| E["Await intervention / end service"]
    D --> F["Recover or process backlog"]
    F --> G["Run #2: Ready"]
```

Distinguish three concepts:

- **Restart:** creating a new run after the old run ended. This is an orchestration action, not an action of the dead process.
- **Recovery:** rebuilding or reconciling state to continue work validly.
- **Retry:** re-executing a failed or indeterminate operation, potentially causing duplicate effects without rules.

A program may support restarts yet lack sufficient recovery mechanisms. Then it comes back up yet loses unsaved work. Conversely, a job can be recovered by another process without "resurrecting" the old process.

### 8.1. Responsibility for Unfinished Data

| Question | Examples Requiring Specification |
| --- | --- |
| Where was state saved? | Files, database, event log, or queue. |
| Which milestone confirms work completed? | Output published per specified durability guarantee. |
| How is unfinished work detected? | Stale `in_progress` status, expired lease, temp files. |
| How is it handled on restart? | Resume, safely redo, flag for intervention, or compensate. |
| Who decides? | Application, queue manager, or orchestrator per contract. |

If a request was processed by a peer yet the reply was lost, `timeout` **does not prove** the request was not executed. For operations with external effects, recovery design may need request IDs and safe-repeat rules (*idempotency*).

## 9. Example 1: Command-Line Program Processing a File

Suppose a CLI tool takes a data path, validates records, and writes a report. We choose **one tool invocation** as the subject.

### 9.1. Suitable Diagram

```mermaid
flowchart TD
    A(["Command received"]) --> B["System checks and loads artifact"]
    B --> C{"Load succeeded?"}
    C -->|No| E0["Report launch / load error"]
    C -->|Yes| D["Initialize runtime and app"]
    D --> E{"Init succeeded?"}
    E -->|No| E2["Report init error"]
    E -->|Yes| F{"Arguments and processing conditions valid?"}
    F -->|No| E1["Report input / environment error"]
    F -->|Yes| G["Read and process data"]
    G --> H{"Processing succeeded?"}
    H -->|No| E3["Report processing error"]
    H -->|Yes| I["Publish complete report"]
    I --> J{"Publish succeeded?"}
    J -->|No| E3
    J -->|Yes| L["Report success; exit"]
    E0 --> K(["Exit with error"])
    E1 --> K(["Exit with error"])
    E2 --> K
    E3 --> K
    L --> M(["Exit with success"])
```

### 9.2. Responsibility Matrix

| Milestone | Primary Owner | Conditions / Observables |
| --- | --- | --- |
| Receive command | Shell, orchestrator, or calling app. | Command and arguments passed per interface. |
| Create context/load | OS, loader, or host. | Executable and environment compatible. |
| Validate & init | Startup code and app. | Valid arguments, accessible resources. |
| Processing | App, libraries, and needed system services. | Correct result or defined error. |
| Publish report | App coordinating with storage system. | Never publish partial file as final file. |
| Termination | App/runtime and managing environment. | Exit status follows system rules. |

**Order note:** the system must load and hand over control properly before app code can validate business arguments. Some conditions like launch permissions are checked early by the environment; input-data conditions are checked after corresponding logic starts. In concrete systems, loading and init steps may overlap or be host-managed differently.

### 9.3. Conditions for Observing Success

An exit code of `0` (if platform convention) signals program success, yet one must clarify whether it promises the report file **is durably stored** or merely that write calls completed per API. If the task demands power-loss durability, explicitly define the guarantee level and storage mechanisms meeting it.

Likewise, "closed file" is insufficient to conclude data survives all crashes; guarantees depend on buffers, filesystem, and hardware.

## 10. Example 2: Service Receiving and Processing Requests

A long-lived service typically must clearly represent **readiness, active operation, degradation, stopping, and restarts**.

### 10.1. Service State Diagram

```mermaid
stateDiagram-v2
    [*] --> Starting
    Starting --> Ready: init succeeded
    Starting --> Failed: init failed
    Ready --> Serving: begin taking work
    Serving --> Ready: temporarily out of work
    Serving --> Degraded: essential dependency degraded
    Degraded --> Serving: recovered enough to meet conditions
    Degraded --> Stopping: unrecoverable or stop requested
    Serving --> Stopping: stop requested
    Ready --> Stopping: stop requested
    Stopping --> Stopped: controlled stop
    Stopping --> Terminated: force stopped
    Serving --> Failed: unrecoverable fault
    Failed --> [*]
    Stopped --> [*]
    Terminated --> [*]
```

This is **one example design**. There is no rule that every service must have `Degraded` or split `Ready` from `Serving`. Some services treat `Ready` as a boolean condition independent of processing state, or keep accepting requests with restricted features while degraded.

### 10.2. Liveness and Readiness

Two observability signals answer different questions:

- **Liveness:** is the context still operating per system-defined criteria? It does not necessarily prove the service is ready for every request.
- **Readiness:** does the service currently meet conditions to **accept new work**? This is usually an orchestrator condition, not merely process existence.

There is no single health-check rule for every runtime. For instance, an app may be ready to return cached data even if backend analytics are paused, provided the contract permits degraded functionality. What matters is defining "ready for what?".

### 10.3. Handling Stop Mid-Request

Suppose a service receives a request and then a stop signal arrives. Three policies typically need consideration:

1. **Finish running request** if within deadline and resources suffice.
2. **Controlled cancellation** and report appropriate status if operation supports cancelling.
3. **Transition to recovery mechanism** if work must be processed in another run.

Never implicitly assume sending a cancel signal undid all effects. A request may have written records or sent messages before cancellation. Cancellation and recovery policies must align with the app's data contract.

## 11. Stages Can Overlap or Not Appear

Diagrams are **abstractions** to reason about systems, not snapshots of exact CPU execution order.

### 11.1. On-Demand Loading and Lazy Initialization

Some environments load modules or link partial dependencies as needed. A service may declare readiness for job set A before initializing components serving only job set B. Then `Loading` is not a single stage appearing once before `Ready`.

If lazy loading matters operationally, represent it with a sub-diagram or per-feature readiness conditions. Do not draw unrealistic lifecycle arrows just to keep a model linear.

### 11.2. Externally Managed Lifecycles

On host-managed platforms, an app might never see process creation; the host merely invokes init, process, and destroy callbacks. Embedded systems lack OS-style processes. Devices with sleep/wake states need pause states if they affect system requirements.

The right way to draw is **marking observation boundaries**: steps outside the component's visibility can be represented by a `host_started` event, while app-controlled steps are detailed further.

## 12. How to Build an Accurate Lifecycle Diagram Yourself

Follow a seven-step process; the example uses a request-processing service, though the method fits other programs.

### Step 1. Lock Down Subject, Boundary, and Goal

Write three lines before drawing:

```text
Subject: one run of the request-processing service.
Boundary: from when environment accepts launch request until run terminates.
Goal: know when to accept new requests, when to reject, and when recovery is possible.
```

Do not mix the work-queue diagram with the process diagram if the goal is solely deciding request intake.

### Step 2. List Meaningful States

A minimal list may be `Starting`, `Ready`, `Serving`, `Stopping`, `Stopped`, `Failed`. Add `Degraded`, `Paused`, `Restarting` only when they alter behavior, responsibilities, or responses.

For each state, write **entry criteria** and **permitted operations**.

### Step 3. Draw Transition Events

Use recognizable labels: `init_succeeded`, `init_failed`, `request_received`, `shutdown_requested`, `grace_period_expired`. Avoid vague labels like "problem happened" or "done" if they hide concrete conditions.

### Step 4. Add Error Branches and Stop Paths

Ask: what if loading fails, init fails, dependency drops mid-run, or shutdown times out? Diagrams need not show every system error, yet must show branches **affecting the lifecycle contract**.

### Step 5. Assign Owners

Use a matrix: who signals, who handles, who updates state, who recovers on error? If too many cells say "runtime," dig deeper into whether that is the **OS**, **host**, **support library**, or **application logic**.

### Step 6. Define Observable Signals

Each major stage should have verifiable signs: startup events, health responses, job statuses, error codes, process exit results, or recovery records. One random log line cannot verify all transitions.

### Step 7. Walk Through Nominal and Failure Paths

Trace journeys: success, bad config, lost dependency, stop request, forced kill, restart. If a journey cannot travel from start to a clear terminal state, the diagram may be missing transitions or policies.

## 13. Checklist to Review Diagrams Before Use

| Check Question | Sign of Completion |
| --- | --- |
| Is the subject clearly defined? | States process, service, work item, thread, or module. |
| Are start/end boundaries clear? | Reasonable entry points and terminal states exist. |
| Do states carry verifiable meaning? | Entry/exit conditions and observable signs exist. |
| Do arrows have trigger/guard labels where needed? | Does not rely on reader guesswork. |
| Are critical error branches present? | Separates pre-init errors from runtime errors. |
| Are stop and stop-timeout paths present? | Does not assume cleanup code always runs. |
| Are process, service, and work item separated? | Does not treat one request error as whole-system failure. |
| Are owners/mechanisms clear? | Identifies host/OS, loader, runtime, app, orchestrator. |
| Does restart create a new run? | Does not draw a dead process jumping back to running as if never stopped. |
| Are recovery criteria for unfinished work present? | No blind retries when outcome is undetermined. |
| Does detail fit the audience? | Overview diagram brief; complex cases split into sub-diagrams. |

**Practical tip:** if a state exists solely for a brief action with no observable meaning or decision value, consider moving that action onto a transition label. Conversely, if "stopping" can take noticeable time and affects routing decisions, it deserves its own state.

## 14. From Diagram to Testing

A lifecycle diagram is most valuable when translated into test scenarios where operators and developers agree on expected results.

| Scenario | Setup | What to Observe |
| --- | --- | --- |
| Successful launch | Valid config, dependencies, and resources. | Passes init, publishes readiness at right time. |
| Misconfiguration | Missing mandatory config. | Reports init failure; never falsely claims ready. |
| Missing library/incompatible image | Environment fails load conditions. | Error from loader or host before app logic runs. |
| Normal task | Valid work arrives. | Receives, processes, and confirms outcome per contract. |
| One bad-input task | Send invalid input. | Task rejected; service not terminated if error is local. |
| Dependency outage | Cut backing service mid-run. | Degrades, reports error, or transitions per design. |
| Controlled stop | Send stop request with active work. | Stops intake, handles in-flight work per policy. |
| Timed-out stop | Intentionally run task past deadline. | Orchestrator applies published timeout action. |
| Abrupt stop | Simulate crash in suitable test environment. | New run detects and handles backlog per policy. |
| Restart | Configure restart mechanism. | New run ID, re-init, recover or classify unfinished work. |

### 14.1. Checking Lifecycle Invariants

Beyond individual paths, check **invariants** required by the contract, for example:

- When readiness is `true`, all mandatory work-intake conditions hold.
- After entering `Draining`, no new work is accepted outside published exceptions.
- A job is declared `Succeeded` only once needed effects finished per specified durability.
- A `Terminated` run is never still reported as serving.
- On restart, the system can distinguish old-run state from new-run state.

These invariants must be tailored to the specific system. For instance, a degraded service might still accept certain request classes if the contract specifies supported features.

### 14.2. Logging by State Transition

A readable event structure:

```text
run_id=R17 state=STARTING event=run_requested
run_id=R17 state=INITIALIZING event=image_loaded
run_id=R17 state=READY event=init_succeeded
run_id=R17 state=SERVING event=first_request_accepted
run_id=R17 state=DRAINING event=shutdown_requested
run_id=R17 state=TERMINATED event=graceful_exit
```

This is an example log format, not a universal standard. In real systems, events need proper timestamps, scope, and correlation IDs; logs should omit sensitive data. Absence of a `TERMINATED` line does not prove the process is alive, because forced kills can prevent final logs from being written.

## 15. Common Mistakes When Drawing Lifecycle Diagrams

**Mistake 1 — Drawing a straight line and forgetting failures.** `Start → Running → Done` hides what happens on load failure, bad config, out-of-memory, or forced stops. Add branches affecting operational decisions.

**Mistake 2 — Confusing "process created" with "app ready."** PID/handle existence does not mean init succeeded. Keep separate readiness criteria if needed.

**Mistake 3 — Treating every request error as a process failure.** A valid error response can be normal service behavior. Separate work-item lifecycle from service lifecycle.

**Mistake 4 — Treating stopping as instantaneous.** Controlled stops can take time to finish or cancel work. Add stopping states and timeout paths where applicable.

**Mistake 5 — Assuming cleanup always runs.** Power loss and forced kills can bypass application code. Recovery responsibilities belong where code still operates after the fault.

**Mistake 6 — Writing "runtime responsible" on every row.** Clarify whether ownership lies in CPU, OS, host, loader, support libraries, or application. These layers distribute differently across platforms.

**Mistake 7 — Treating restart as returning to a dead process.** A new run usually has different state and identity; retained data must be persisted properly.

**Mistake 8 — Cramming all technical detail into one figure.** Launch, request handling, and scheduling diagrams become unreadable when merged into one picture. Split along boundaries.

**Mistake 9 — Labeling states by intuition without evidence.** `Ready`, `Failed`, or `Recovered` need clear criteria others can verify.

**Mistake 10 — Equating process termination with effect termination.** Written data or sent requests can outlive process death. Explicitly define **work** end states.

## 16. Applied Exercises

### Exercise A — File-Processing Program Diagram

A tool is invoked nightly to read a data file and produce a report. Format errors, missing write permissions, or power loss while writing the file can occur.

Requirements:

1. Choose the diagram subject: one tool run or one generated report?
2. Draw main states, at least one success path, and three error branches.
3. Identify responsibilities of scheduler, OS/loader, application, and storage system.
4. State criteria for publishing a report as complete.
5. Specify how the next run identifies incomplete data.

**Reference hint:** if choosing "one run," draw `Requested → Loading → Initializing → Processing → Publishing → Terminated`, adding error states at loading, processing, and publishing. If choosing "report," model the output artifact lifecycle like `Pending → Building → Published/Failed`. The two diagrams answer different questions and can share one responsibility table.

### Exercise B — Service Stopping Mid-Requests

A service has 20 active requests. The orchestrator commands a stop and grants a grace period before forced termination.

Requirements:

1. Represent `Serving`, `Draining`, `Terminated`, and `Failed` if needed.
2. Define the condition for stopping new request intake.
3. Identify who decides timeout and who executes forced termination.
4. Describe the state of partially executed requests.
5. Choose which signal proved the service was ready **before** the stop request.

**Reference hint:** readiness and liveness need not match. `Draining` can keep finishing old requests while rejecting new ones. Exceeding the shutdown deadline can forfeit cleanup; correctness of in-flight requests must rely on state persistence and recovery rules.

### Exercise C — Identifying Roles on Startup Failure

An application produces no business logs after a launch request. The manager reports "unable to locate a required library."

Answer: which stage is the diagram stopping at, who holds direct responsibility, should the app report `Ready`, and which evidence should be checked first?

**Reference hint:** failure likely lies in loading/dynamic linking before the app's main point receives control. Inspect the artifact, dependencies, and environment library-search rules; never use missing app logs as proof the app reached `Ready`.

## Key Takeaways

- To draw an accurate lifecycle, first define the diagram's **subject and boundaries**.
- Every state must carry meaning; every key transition needs **trigger, guard, effect, actor, and evidence**.
- **Launch, loading, initialization, readiness, and processing** are distinct responsibility stages even if they overlap in real systems.
- **Processes, services, and work items** can have nested lifecycles; lower-level errors do not necessarily terminate upper levels.
- **Controlled stops** must describe intake stop, in-flight work resolution, and deadlines; **forced stops** do not guarantee cleanup code runs.
- **Restarts** typically create a new run; **state recovery** needs its own mechanisms and contracts.
- Responsibility tables separate roles of **requester, OS/host, loader, support runtime, application, orchestrator, and dependencies**.
- A useful diagram supports **design communication, incident diagnosis, and testing observable behavior** in software runtimes in general.