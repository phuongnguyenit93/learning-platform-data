# Differences Between Interactive Environments, Background Services, and Automation Environments

## Learning objectives

In the **Environment Configuration** chapter of **RUNTIME_FUNDAMENTALS — Understanding runtime independently of programming languages**, this lesson enables you to:

1. Distinguish interactive environments, background services, and automation environments by how programs are launched, receive input, and terminate.
2. Understand how terminals, user sessions, working directories, environment variables, and identities influence runtime behavior.
3. Recognize differences in startup, shutdown, signals, logging, input/output, and observability.
4. Design configuration, secrets, access rights, and resource limits suited to each environment.
5. Understand scheduling, triggers, retries, idempotency, and recovery in automation.
6. Avoid pitfalls when converting an interactive program into a service or automated job.
7. Design core processing logic reusable across multiple deployment environments.

> **Scope:** Runtime in this module means the execution environment of **programs and software in general**, not tied to a single programming language. "Environment" here refers to how a program is launched, granted permissions, configured, interacts with the system, and is managed throughout its lifecycle. The concepts apply to desktop apps, CLI tools, services, workers, scheduled jobs, pipelines, and operational tasks.

## 1. One program can run in many environments

The exact same processing capability can be invoked in several ways:

- A user launches the program from a terminal and types commands.
- A desktop app invokes a processing component when a user clicks a button.
- An OS or service manager starts a service at boot.
- A scheduler runs a job at a defined time.
- An event broker triggers a worker when a new message arrives.
- A CI/CD pipeline runs the program as a build or deploy step.

The core processing code may be identical, yet execution conditions differ dramatically. An interactive program can depend on a terminal, login session, and user answers. A service must run when no user is logged in. An automation job is typically triggered by a schedule or event, must finish within a window, and reports status to an orchestrator.

~~~mermaid
flowchart TD
    C["Core processing logic"] --> I["Interactive environment"]
    C --> S["Background service"]
    C --> A["Automation environment"]
    I --> U["User / terminal / UI"]
    S --> M["Service manager / request / event"]
    A --> T["Scheduler / trigger / pipeline"]
~~~

These three environments are not mutually exclusive. A service can accept requests and dispatch work to an automation worker; an interactive application can submit jobs to a scheduler. What must be distinguished is **who launches it, who supplies input, who monitors it, and who decides when it terminates**.

## 2. Interactive environment

An interactive environment is one where the program exchanges input and output directly with a user while running.

Examples:

- A CLI program receiving commands and arguments from a terminal.
- A desktop application displaying windows, menus, and dialogs.
- An administrative tool letting an operator select choices.
- A shell or REPL reading commands line by line and showing results.

Common characteristics:

- A user or interactive session is attached to the process.
- A terminal, console, window, or input device may be present.
- It can pause to ask the user for input or confirmation.
- It can display progress, warnings, and results immediately.
- Usually exhibits foreground behavior: the user launches and watches directly.

Not every interactive program has a terminal. GUI apps interact via windows and event loops; CLI programs interact via stdin/stdout/stderr.

### Foreground and sessions

A foreground process is normally tied to the shell session or user session that launched it. When the terminal closes, the user logs out, or the session ends, the process may receive signals or be terminated depending on launch flags and configuration.

Therefore, a program should never assume a terminal or user session lives forever. If it needs to run long-term independently of a user session, a proper lifecycle management mechanism is required.

## 3. Background service

A background service is a long-running program or one managed independently of a user's direct interactive session. It typically provides capabilities to clients, applications, or other components.

Examples:

- A service handling HTTP requests.
- A daemon managing devices or system resources.
- A worker process pulling messages from a queue.
- A data synchronization service.
- A monitoring and metrics collection component.

Common characteristics:

- Started by a service manager, OS, container orchestrator, or supervisor.
- Needs no terminal to operate.
- Can run continuously and serve many requests/events.
- Has health checks, logs, metrics, and restart mechanisms.
- Must handle controlled shutdown upon stop requests.

Services can run under a system account or dedicated identity, with permissions tailored to their purpose.

### A service is not a hidden window

Hiding a window or launching a command in the background does not automatically turn a program into a properly managed service. A service requires contracts for startup, readiness, health, logging, restarts, shutdown, and resource cleanup.

## 4. Automation environment

An automation environment runs programs triggered by schedules, events, or an orchestration system, rather than waiting on direct user interaction.

Examples:

- Nightly backup jobs.
- Post-commit test pipelines.
- Scheduled report-aggregation tasks.
- Workers processing messages or webhooks.
- Batch data-sync jobs.
- Deployment tasks invoked by release pipelines.

Common characteristics:

- Explicit triggers: time, events, messages, states, or external system actions.
- Inputs typically provided via arguments, files, messages, APIs, or environment variables.
- Cannot assume a human is available to answer prompts.
- Must return an exit status, job status, or structured result.
- May run in ephemeral environments: process/container created for one run and discarded.
- Needs policies for retries, timeouts, idempotency, and state persistence.

Automation does not have to be short-lived. A long-running automation worker can continuously consume triggers; the defining trait is that work is initiated and orchestrated automatically.

## 5. Comparing the three environments

| Aspect | Interactive | Background Service | Automation |
| --- | --- | --- | --- |
| Who launches | User or application | Service manager, OS, or orchestrator | Scheduler, event source, or pipeline |
| Primary input | User, CLI, UI | Requests, messages, events, configuration | Triggers, arguments, messages, artifacts |
| Terminal/UI | Often available | Usually unnecessary | Usually absent |
| Lifetime | Per user session or task | Usually long-lived | Per job or worker lifecycle |
| Result reporting | Screen, UI, stdout | Responses, events, logs, metrics | Exit status, job result, artifacts |
| Missing input | Can prompt the user | Return error or use explicit defaults | Mark job failed or follow defined policy |
| Restart | User typically re-runs | Supervisor/service manager may restart | Scheduler/orchestrator may retry |
| Shutdown | User exits or closes UI | Receives stop signal and drains requests | Job canceled, deadline hit, or completed |
| Identity | User session | Service identity | Job/service account or workload identity |
| Prominent risks | Lost session, hung prompt | Improper shutdown, restart loops | Duplicate retries, overlap, missing idempotency |

This is a general model, not an absolute law. For instance, an interactive app can invoke a helper service; automation can execute within the same process as a service.

## 6. Terminal, stdin, stdout, and stderr

In interactive CLI environments, programs commonly use three standard streams:

- **stdin:** standard input data.
- **stdout:** normal output results.
- **stderr:** error or diagnostic messages.

These streams can connect to terminals, files, pipes, or other programs. In services and automation, they may have no attached terminal; output may be captured by the service manager, container runtime, or pipeline.

### Never assume stdin has someone answering

An automated program that displays a prompt asking "Continue?" can hang indefinitely because stdin is disconnected from a terminal or provides no data.

Instead:

- Provide an explicit non-interactive mode.
- Accept choices via arguments or configuration.
- If a required choice is missing, return a structured error and non-zero exit code.
- Only prompt users when the program determines it is in interactive mode.

### Separate human-oriented and machine-oriented output

If pipelines parse output, stdout should emit a stable format like JSON or a published schema. Diagnostic logs can go to stderr or a logging system so they do not corrupt machine-readable data.

Never mix progress bars, terminal colors, and prompts into structured output when callers need reliable parsing.

## 7. Working directory and relative paths

Programs can open files via relative paths. Those paths are normally resolved relative to the process's **current working directory (CWD)**, not necessarily the directory containing the executable or source files.

In interactive runs, CWD is usually the shell's current directory when the user runs the command. In services, CWD may be set by the service manager or deployment config. In automation, CWD may be a temporary workspace, checkout directory, or runner-created directory.

### Common pitfall

A program runs on a developer machine yet the service fails to find its config file because the service has a different CWD.

Solutions:

- Use explicit configuration paths.
- Define base directories clearly.
- Do not rely on implicit CWD for required files.
- Log resolved paths at startup.
- For output files, explicitly define storage locations and write permissions.

Do not arbitrarily change process-wide CWD in multithreaded applications; doing so can break other components opening relative paths concurrently.

## 8. Environment variables and runtime configuration

Environment variables are a common configuration source when launching a process. They can carry:

- Execution mode.
- Service addresses.
- Deployment environment names.
- File paths.
- Concurrency limits.
- Feature toggle flags.
- References to secrets or credential providers.

Illustrative example:

~~~text
APP_MODE=non-interactive
APP_LOG_LEVEL=info
APP_CONFIG_PATH=/etc/example/app.conf
APP_MAX_WORKERS=8
~~~

Environment variables are typically inherited from the parent process at process creation time. Changing a variable in a shell after a process has started does not automatically update an existing child process's environment.

### Not every configuration belongs in environment variables

Environment variables fit deployment settings and simple values. Complex configurations often belong in schema-backed files, databases, or configuration services. Secrets should come from a secret manager or workload identity when suitable, avoiding direct exposure in logs or command lines.

Applications must:

- Validate data types and value ranges.
- Distinguish missing variables from empty-valued variables.
- Define precedence across defaults, files, environment, and command-line arguments.
- Never silently accept invalid values.
- Log resolved non-sensitive configuration.

## 9. Configuration precedence order

An application can receive configuration from multiple sources:

1. Default values.
2. Configuration files.
3. Environment variables.
4. Command-line arguments.
5. Parameters passed directly via API or control plane.

Actual precedence must be published. A common convention lets more specific or runtime-passed values override defaults, though no single universal order exists.

~~~mermaid
flowchart TD
    A["Defaults"] --> F["Resolve configuration"]
    B["Config file"] --> F
    C["Environment"] --> F
    D["Command line"] --> F
    E["Explicit API / control plane"] --> F
    F --> V["Validate and normalize"]
    V --> R["Runtime configuration"]
~~~

### Avoiding conflicting configuration

When the same setting appears across multiple sources, the program must:

- Specify which source wins.
- Display final values without leaking secrets.
- Report errors when two values cannot be reconciled.
- Provide a reload mechanism if runtime updates are supported.
- Specify which settings are startup-only and which are dynamically updatable.

Never let precedence depend on the accidental ordering of initialization calls.

## 10. Identity and access permissions

A program executes under an identity. Identity governs which resources it can access:

- Files and directories.
- Sockets, ports, and network destinations.
- Devices and system APIs.
- Databases, queues, and object storage.
- Secrets and credentials.
- Other processes or IPC endpoints.

In interactive environments, identity is typically the logged-in user. Services normally run under service accounts or dedicated accounts. Automation may use job identities, CI runner identities, or short-lived workload identities.

### Least privilege

Grant only the minimum permissions necessary for the function:

- Services read configs without needing permission to modify the entire system.
- Jobs create artifacts in dedicated workspaces without needing access to user home directories.
- Workers read only assigned queues and write only to designated destinations.

Do not conclude deployment permissions are right simply because the program runs under an admin account. Running with excessive privileges amplifies blast radius during bugs or compromises.

## 11. Sessions and login state

Interactive environments usually attach to a user session:

- Credentials may be loaded at login.
- Desktop sessions, display servers, or terminals may exist.
- Per-user keychains or credential caches may be accessible.
- Configurations may come from shell profiles.

Services running outside interactive sessions may lack all of those components. A service must never assume a user is logged in or an interactive keychain UI is unlocked.

Automation may also run under its own identity rather than the identity of the user who created the schedule. If a job needs user-scoped resources, use proper delegation or credentials with explicit lifetimes and scopes.

### Expiring credentials

Tokens or credentials can expire while a long-running service or extended job executes. Clarify:

- Are credentials fetched at startup or per request?
- Can they be refreshed?
- When refresh fails, does the service fail closed?
- Is the job allowed to continue once credentials expire?
- Are secrets ever written into logs, dumps, or environments?

## 12. Startup and readiness

Starting a process does not mean the program is ready to serve work.

A service may need to:

1. Read and validate configuration.
2. Acquire secrets or identities.
3. Open listeners.
4. Connect to databases or dependencies.
5. Start workers.
6. Recover needed state.
7. Register for events.
8. Report readiness.

~~~mermaid
flowchart TD
    A["Process started"] --> B["Load configuration"]
    B --> C["Validate dependencies and permissions"]
    C --> D["Initialize resources"]
    D --> E["Start listeners / workers"]
    E --> F["Readiness check passes"]
    F --> G["Accept work"]
~~~

Service managers or orchestrators must distinguish:

- **Started:** the process has been created.
- **Ready:** the process can accept work.
- **Healthy:** the process is operating within acceptable bounds.

A service can be started yet not ready while warming up or waiting on dependencies. Reporting ready prematurely lets requests arrive before necessary resources are initialized.

### Automation startup

For automated jobs, startup generally validates inputs, triggers, permissions, and dependencies before executing side effects. If inputs are invalid, the job should fail early with clear reasons rather than running halfway.

## 13. Shutdown and stop signal handling

Interactive programs normally exit when the user quits or closes the window. Services must handle stop requests from service managers or orchestrators. Automation jobs must react to cancellations, deadlines, or runner shutdowns.

A controlled shutdown typically:

1. Stops accepting new work.
2. Marks status as stopping.
3. Drains or rejects queued requests/messages per policy.
4. Gives in-flight work a window to finish.
5. Cancels remaining work when the grace period expires.
6. Flushes necessary data and logs.
7. Closes connections, handles, and resources.
8. Returns exit status or termination state.

### Graceful shutdown vs. forced termination

Graceful shutdown lets a program stop orderly. Forced termination kills the process without waiting for cleanup to finish. Systems need timeouts on graceful shutdown because handlers can hang.

Do not assume every signal or stop request allows running complex cleanup directly inside a signal handler. Usually record the stop request and let the main loop or control thread execute safe shutdown.

## 14. Logging and observability

The three environments require different observation mechanisms:

| Environment | Typical Observation Channels |
| --- | --- |
| Interactive | UI, terminal, progress output, stdout/stderr |
| Service | Centralized logs, metrics, traces, health/readiness endpoints |
| Automation | Job logs, exit status, step summaries, artifacts, run history |

A long-running service cannot rely on an operator watching a terminal. An automation job may run unattended; if failures are not persisted, root-cause investigation later becomes difficult.

### What should logs contain?

- Timestamp and severity level.
- Process/service/job identity.
- Request ID, correlation ID, or run ID.
- Environment and deployment version.
- Phase: startup, processing, or shutdown.
- Error codes and involved dependencies.
- Duration, attempt count, and final status.

Never log passwords, tokens, private keys, or sensitive payloads. Logs should be rich enough for debugging without becoming a secret store.

### Exit status and business outcome

A non-zero exit code signals process/job failure per runner conventions, yet does not always describe full business results. A job can complete technically while rejecting specific items; structured outputs help distinguish success, partial success, skipped, and failure.

## 15. Restart and recovery

A service manager can restart a service when the process exits or fails health checks. An automation scheduler can retry a job upon failure. A user can re-run an interactive program.

Different restart mechanisms:

- **Manual restart:** user or operator intentionally re-runs.
- **Automatic restart:** supervisor/service manager restarts the process.
- **Job retry:** orchestrator spawns a new attempt for the same job.
- **Message redelivery:** broker re-delivers unacknowledged messages.
- **Workflow resume:** system resumes from a saved checkpoint.

Restarting merely launches a fresh process; it does not automatically restore business state. If the process produced side effects before crashing, the new run must know which steps already completed.

### Crash loops

If a service immediately fails after startup, aggressive restart policies cause crash loops and continuously waste resources. Use backoff, restart limits, health reporting, and preserve failure causes.

## 16. Scheduling and triggers in automation

Automation can be triggered by:

- Scheduled times.
- System events.
- Messages arriving in a queue.
- Webhooks or callbacks.
- Conditional states being met.
- Completion of an upstream pipeline step.
- Operators manually launching a parameterized run.

The scheduler typically decides timing, instantiates execution, and tracks outcomes. Programs should receive trigger metadata through an explicit contract rather than guessing from machine environment.

### Scheduled time vs. actual start time

A job scheduled at 02:00 is not guaranteed to start at exactly 02:00. Schedulers can lag due to load, concurrency caps, dependencies, or unavailable runners.

Record:

- Scheduled time.
- Actual start time.
- Deadline or execution window.
- Trigger/run ID.
- Completion time.

If work relies on calendar semantics, handle timezones, daylight saving time, and repeated or skipped schedule times.

## 17. Retries, idempotency, and duplicate runs

Automation can be retried after timeouts or crashes. The scheduler may not know how far the job progressed with side effects.

Example:

1. A job sends a report to an external system.
2. The external system receives the report.
3. The runner loses connectivity before receiving acknowledgment.
4. The job is retried.
5. The report may be sent twice.

To handle this:

- Attach a stable run ID or operation ID representing the same intent.
- Use idempotency keys when supported by dependencies.
- Persist checkpoints after critical steps.
- Inspect state before repeating side effects.
- Design processing steps to be safely re-runnable.
- Cap retries and apply backoff.

### At-least-once vs. exactly-once effect

An orchestrator may guarantee at-least-once delivery, meaning duplicate executions can happen. "Exactly once" at the delivery layer does not automatically guarantee side effects in databases, emails, filesystems, and external services happen only once.

Exactly-once effects usually require idempotency, deduplication, or coordinated transactions with the target storing side effects.

## 18. Concurrency and execution limits

A schedule can trigger a new job while the previous job is still running. A service can receive concurrent requests. An interactive app can spawn multiple background actions.

Determine:

- Are multiple concurrent instances allowed?
- Is a single-instance lock or distributed lease needed?
- Is the concurrency limit per process, host, tenant, or system-wide?
- When exceeding limits, do we queue, reject, or skip?
- Are resources shared or does each job get an isolated context?

### Single-instance locks do not solve all races

A lock file may prevent two processes on the same host under certain conditions, yet does not necessarily guard multiple hosts or distributed filesystems. Distributed jobs need leases or proper coordination mechanisms handling expiry and disconnected owners.

Never use an in-memory boolean variable to coordinate work across multiple processes.

## 19. Resource limits and runtime budgets

Each environment carries distinct resource bounds:

| Limit | Interactive | Service | Automation |
| --- | --- | --- | --- |
| Time | User waits or cancels | Request timeouts, service lifetime | Job deadline or execution window |
| Memory | Per session and workload | Per process/container limit | Per runner/job limit |
| CPU | Shared desktop | Must guarantee latency and throughput | May have quotas or minute caps |
| Concurrency | Number of user actions | Request/worker concurrency | Parallel jobs/runs |
| Files/output | User directories | Log/data directories | Workspace and artifact quotas |
| Network | Per user session/rights | Listeners and outbound dependencies | Runner egress policies |

Services usually cap request bodies, connections, queue depth, and worker counts. Automation caps execution duration, retry counts, artifact sizes, and concurrency. Interactive apps must avoid freezing the UI or terminal.

When hitting limits, programs should emit observable errors, shed load, or reject work per policy rather than allocating unboundedly.

## 20. Secrets and credentials

Credentials can be supplied in several ways:

- Direct user input in interactive sessions.
- User session credential stores.
- Secret managers.
- Service accounts or workload identities.
- Short-lived tokens issued by orchestrators.
- Mounted secret files with restricted permissions.

Never hard-code secrets in binaries or committed configuration files. Avoid passing secrets on command lines where process lists or audit logs expose them.

### Differences across environments

- Interactive runs may prompt for login or confirmation, yet automation must never depend on interactive prompts.
- Services need credentials retrievable without user sessions and with rotation workflows.
- Automation should prefer short-lived, job-scoped credentials granted only for the needed duration.

Secret rotation can occur while a service runs. Know whether the app reads secrets once at startup or safely refreshes/reloads them.

## 21. Network and dependency availability

Interactive environments may rely on the user's current network or VPN session. Services usually run inside specific network segments and policies. Automation runners may face restricted outbound egress or reach only selected endpoints.

Never assume:

- DNS and proxies are identical across environments.
- User VPNs exist inside service sessions.
- Runners can access internal networks.
- Certificate stores and trust configs match development machines.
- Endpoints are always reachable when processes start.

Applications should validate dependencies at appropriate points using timeouts and error classification. For services, readiness may depend on mandatory dependencies; avoid marking a service unhealthy simply because an optional dependency temporarily fails if core capabilities remain functional.

## 22. Filesystems, workspaces, and durable data

Automation typically runs in temporary workspaces. Services have managed data directories or volumes. Interactive apps commonly read/write in user directories.

Distinguish:

- **Temporary workspace:** can be wiped after the run.
- **Persistent data directory:** must survive restarts.
- **Configuration directory:** holds configuration, usually not for writing runtime data.
- **Log directory:** managed under retention/rotation policies.
- **Artifact storage:** stores job outputs.
- **Cache directory:** regenerable data with eviction policies.

Never write important data to temp directories assuming it survives job completion. For services, never write critical state to ephemeral filesystems if orchestrators can replace containers.

## 23. Containers and orchestrators

Containers do not automatically define whether a program is a service or automation. A container simply packages a process environment and dependencies; how it runs depends on commands, policies, and orchestrators.

A container can run:

- An interactive CLI attached to a terminal.
- A long-running request-serving service.
- A one-shot job that exits upon completion.
- A long-running queue-consuming worker.

Orchestrators can manage:

- Restart policies.
- Resource requests/limits.
- Secret/config injection.
- Health/readiness/liveness checks.
- Volumes and networks.
- Job completion, retries, and deadlines.

Applications must obey container contracts—such as logging to stdout/stderr when collected that way, handling stop signals, and never assuming local filesystems are persistent.

## 24. Converting an interactive program into a service or automation

A program might initially be designed for human users:

~~~text
start
ask user for configuration
process data
show result
wait for confirmation
exit
~~~

To run automatically, the contract must change:

- Configuration arrives via files/arguments/environment/APIs.
- Never wait for prompts when no terminal exists.
- Outputs provide exit status and structured data.
- Errors include codes and details usable by schedulers.
- Side-effecting steps are idempotent across retries.
- Timeouts, cancellation, and cleanup exist.
- Logs go where runners/service managers collect them.

To convert into a service, additionally add:

- Long-running lifecycle and startup/readiness/shutdown state machines.
- Request/event handling.
- Concurrency caps and backpressure.
- Health/metrics/tracing.
- Restart and recovery.
- Config/credentials independent of user sessions.

Do not just run a CLI program in the background and expect it to automatically behave like a service.

## 25. Separating core logic from environment adapters

A design portable across environments separates:

- **Core logic:** business processing independent of terminals or schedulers.
- **Interactive adapter:** gathers user input and renders output.
- **Service adapter:** accepts requests, manages lifecycle, and returns responses.
- **Automation adapter:** receives triggers, validates job inputs, writes results and exit status.

~~~mermaid
flowchart TD
    I["Interactive adapter"] --> C["Core logic"]
    S["Service adapter"] --> C
    A["Automation adapter"] --> C
    C --> R["Result / status"]
    R --> I
    R --> S
    R --> A
~~~

Core logic should receive dependencies and configuration explicitly. Adapters translate between environmental protocols and core APIs.

For example, core logic accepts a request struct and returns a result. The interactive adapter prompts the user to build the request; the service adapter builds it from HTTP/messages; the automation adapter builds it from a job payload. Thus, the exact same logic can be tested and executed across environments.

## 26. Common errors when running in the wrong environment

| Symptom | Possible Cause | Remediation |
| --- | --- | --- |
| Service hangs at startup | Waiting on prompt or stdin | Run non-interactive and validate configuration |
| Configuration file not found | CWD differs from dev machine | Use explicit config paths and log resolved paths |
| Service cannot access credentials | Relies on user session/keychain | Use service identity or proper secret provider |
| Job running twice duplicates data | Non-idempotent retries or overlap | Operation IDs, deduplication, and concurrency policies |
| Process exits yet job shows success | Exit status or result improperly recorded | Standardize exit codes and job results |
| Service restarts continuously | Startup dependency error or crash loop | Backoff, readiness, health, and failure logging |
| Pipeline cannot parse output | Logs/progress mixed into stdout | Separate structured output and diagnostic logs |
| Job fails to save results | Temp workspace or wrong write permissions | Use artifact/persistent storage and validate permissions |
| Service stops with in-flight requests dropped | Missing graceful shutdown/drain | Stop accepting, drain, deadlines, and cleanup |
| Job times out yet side effects remain | Cancellation did not stop remote dependencies | Idempotency and state querying |
| Runs on dev machine, fails in container | Missing env, network, filesystem, or resource limits | Verify runtime contract and dependencies |

## 27. Pre-deployment verification workflow

Before deploying a program to a new environment, verify:

1. Who launches and monitors the process?
2. Does the program require a terminal or user session?
3. Where do inputs come from and can they be missing?
4. How are working directory and file paths determined?
5. In what order is configuration resolved?
6. Which identity runs the process and what are its least privileges?
7. How are secrets provisioned, refreshed, and rotated?
8. When is startup complete; how is readiness reported?
9. How are shutdown, cancellation, and grace periods handled?
10. Where are logs, metrics, traces, exit statuses, and job results collected?
11. Can restarts/retries duplicate side effects?
12. What CPU, memory, file, network, concurrency, and time limits apply?
13. Are output files temporary or persistent?
14. Which network dependencies must be reachable?
15. Can the same core logic run inside interactive, service, and automation adapters?

## 28. Practical examples

### Example A — Data import tool

In interactive mode, the tool prompts the user to select a file and confirm before importing. In automation mode, file paths and options arrive via arguments or job payloads; if missing, the job returns an error instead of waiting at a prompt.

Core import logic is shared. Adapters decide how input is collected and results are reported.

### Example B — Report processor

Users can run reports on demand from a desktop app. The same capability can run nightly via a scheduler saving artifacts. The scheduled job records run ID, scheduled time, actual start time, and completion status.

### Example C — Message-consuming service

A long-running worker pulls messages from a queue and processes them. It needs a service identity, readiness, bounded concurrency, graceful shutdown, and post-processing acknowledgements per contract. Messages can be redelivered, so handlers need idempotency or deduplication.

### Example D — Deployment pipeline

A pipeline invokes a deployment tool with environment config, short-lived credentials, and a deadline. The tool cannot ask a user for mid-run confirmation; it must validate up front, execute checkpointed steps, and return structured status.

### Example E — Desktop app using a helper service

An interactive app dispatches work to a background service. The UI may close while the service continues running per policy. Define task ownership, cancellation, status tracking, and disconnected-client handling.

## 29. Practical principles

1. **Identify the environment up front:** interactive, service, and automation have distinct input contracts and lifecycles.
2. **Eliminate hidden prompts:** services/jobs must execute without terminals.
3. **Specify CWD and paths:** never depend on accidental launch directories.
4. **Resolve and validate config:** publish precedence, types, and defaults.
5. **Use dedicated identities:** enforce least privilege for services/jobs.
6. **Manage secrets properly:** avoid hard-coding, logging, or exposing via leaky channels.
7. **Distinguish started, ready, and healthy:** accept work only once ready.
8. **Implement graceful shutdown:** stop accepting, drain/cancel, and clean up within deadlines.
9. **Standardize observability:** logs, metrics, traces, exit statuses, and job results.
10. **Design safe retries:** use idempotency, checkpoints, and retry caps.
11. **Manage concurrency:** define overlap, single-instance rules, and resource budgets.
12. **Separate temporary vs. durable data:** store artifacts/state where lifecycles match.
13. **Verify network and permissions:** never assume deployment matches dev machines.
14. **Decouple core from adapters:** reuse logic without carrying terminal or scheduler assumptions.
15. **Test in real target environments:** run under real identities, filesystems, networks, and resource limits.

## 30. Self-check exercises

**Question 1.** What is the primary difference between interactive environments and automation?

**Suggested answer:** Interactive environments converse directly with users; automation receives triggers and inputs from schedulers/events/pipelines and cannot assume someone is present to answer prompts.

**Question 2.** Why shouldn't services depend on a terminal?

**Suggested answer:** Services usually run outside user sessions without stdin/TTY; prompts can cause the service to hang.

**Question 3.** What does the current working directory affect?

**Suggested answer:** It normally serves as the base for resolving relative paths, so services/jobs can look in the wrong place or fail to locate files if CWD differs.

**Question 4.** How does started differ from ready?

**Suggested answer:** Started means the process was created; ready means dependencies and required components are ready to accept work.

**Question 5.** Why does automation require idempotency?

**Suggested answer:** Schedulers may retry or run duplicates after timeouts/crashes; idempotency ensures side effects are not unintentionally repeated.

**Question 6.** Why should services run under dedicated least-privilege identities?

**Suggested answer:** It narrows accessible resources and limits blast radius during bugs or compromises.

**Question 7.** Why might both exit status and structured results be needed?

**Suggested answer:** Exit status tells the runner whether the process succeeded or failed; structured results describe detailed success, partial success, skipped, or business error outcomes.

**Question 8.** Why can retrying a job produce duplicate side effects?

**Suggested answer:** A job may complete side effects yet lose connectivity before acknowledgment reaches the runner; retries need operation IDs, deduplication, or state checks.

**Question 9.** Why separate core logic from interactive/service/automation adapters?

**Suggested answer:** Core logic remains independent of terminals, schedulers, or service lifecycles; each adapter handles I/O translation and lifecycle management suited to its environment.

## 31. Key takeaways

Interactive environments, background services, and automation environments differ in **launch mechanisms, input sources, identities, terminals/sessions, lifecycles, reporting, and recovery mechanisms**. Interactive programs can prompt users; services must operate without login sessions; automation must consume deterministic triggers and inputs, report status to orchestrators, and withstand retries or concurrent overlaps.

When deploying, define working directories, configurations, permissions, secrets, startup/readiness, shutdown, logging, resource limits, and data storage locations. Separating core logic from adapters allows a single capability to serve across environments without carrying bad assumptions about terminals or schedulers. **A program runs reliably only when its execution environment assumptions are explicitly defined and verified.**
