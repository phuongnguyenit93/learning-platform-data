# Reproducing Bugs and Identifying Relevant Environmental Conditions

## Learning Objectives

In the **Debugging** chapter of **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime**, this lesson helps you:

1. Distinguish between observing a bug, reproducing a bug, and identifying the root cause.
2. Identify environmental conditions that can alter program behavior.
3. Collect sufficient evidence so someone else can repeat the failure scenario.
4. Design controlled experiments to distinguish relevant variables from coincidental factors.
5. Create a reproduction environment close to the failing environment while remaining safe and repeatable.
6. Handle intermittent failures, time-dependent bugs, load, concurrency, and accumulated state.
7. Minimize the failure scenario into a simple reproducer while preserving the trigger conditions.
8. Document results, artifacts, configurations, and limitations of the investigation's conclusions.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, independent of any specific programming language. Relevant environments may include executables, runtimes, operating systems, hardware, configurations, permissions, data, filesystems, networks, time, load, and dependencies. The principles below apply to desktop applications, CLIs, services, workers, automated jobs, embedded applications, and software deployed across multiple platforms.

## 1. Observing a Bug Does Not Mean Reproducing It

When users report "the program has a bug," initial information usually describes only an outcome:

- The application exits abnormally.
- A request returns an error.
- The calculation result is incorrect.
- The service hangs or loses connection.
- A job runs longer than usual.
- The bug appears only on one machine or one version.

This is a **symptom**. A symptom helps identify what needs investigation, but it does not fully describe the conditions that produced it.

Three levels must be distinguished:

| Level | Meaning | Example |
| --- | --- | --- |
| **Observation** | There is evidence the failure occurred | Logs record a request timeout |
| **Reproduction** | The failure can be recreated using a described sequence of steps and conditions | The same artifact, input, and configuration repeatedly cause the request timeout |
| **Root-cause explanation** | Identifies the mechanism causing those conditions to produce the failure | The connection pool is exhausted because an error branch fails to release the connection |

A bug can be reproducible while its root cause remains unclear. Conversely, a root-cause hypothesis may sound plausible but remain unconfirmed by testing.

The initial goal of debugging is to turn a vague report into an observable, repeatable, and controllable scenario.

## 2. What Should a Reproducer Describe?

A reproducible report should answer:

1. Which program or component failed?
2. Which binary/package/version was running?
3. On which operating system, architecture, and runtime did it run?
4. Which configurations and feature flags were in effect?
5. Under which identity and permissions did the process run?
6. What were the working directory, filesystem, and input data?
7. What were the versions and states of external dependencies?
8. What exact steps or triggers led to the failure?
9. At which step did the failure appear and by what signs was it recognized?
10. What is the reproduction rate (failures out of total attempts)?
11. What logs, traces, dumps, request IDs, or artifacts are related?
12. What conditions changed between a successful run and a failing run?

You will not always have all answers from the start. Clearly record what is known, what is unknown, and how to collect the missing parts; do not fill in values by guessing.

## 3. Execution Environment Consists of Multiple Layers

A program does not run in a vacuum. Results can depend on multiple layers:

~~~mermaid
flowchart TD
    A["Program / artifact"] --> B["Runtime and libraries"]
    B --> C["Operating system and kernel"]
    C --> D["Hardware / devices / hypervisor"]
    A --> E["Configuration and feature flags"]
    A --> F["Identity and permissions"]
    A --> G["Data and state"]
    A --> H["Filesystem and working directory"]
    A --> I["Network and external dependencies"]
    A --> J["Time, locale, and timezone"]
    A --> K["Load, concurrency, and execution schedule"]
~~~

These layers interact with one another. For example, a bug that appears only under high load might stem from an operating system file handle limit, while the direct trigger is an overly large worker count configuration. Do not look at just one layer and jump to a conclusion.

## 4. Program Artifacts and Versions

First, you must know exactly what ran:

- Executable or package name.
- Display version and release channel.
- Commit/source revision if available.
- Build ID, UUID, or corresponding identifier.
- Checksum of the binary or package.
- Target architecture and ABI.
- Bundled runtime and library versions.
- Build configuration such as optimization, LTO, PGO, or feature flags.

Two machines reporting version 3.2.0 can still run different artifacts if a package, hotfix, or dependency has changed.

When a crash or failure occurs only in production, keep the exact artifact that actually ran. Rebuilding from the same source does not automatically guarantee an identical binary.

### Distinguishing Code Bugs from Artifact Deployment Errors

If only one machine fails, verify:

- Is the binary on that machine the right release?
- Are shared libraries/plugins the same version as elsewhere?
- Are there stale files in the deployment directory or cache?
- Are there different post-processing steps, patches, or configurations?
- Did the process actually load the module the investigation team thinks it loaded?

Do not conclude "this machine has a problem" before cross-checking artifacts.

## 5. Operating System, Kernel, Architecture, and Runtime

Underlying platform conditions can affect:

- System calls and error codes.
- Scheduler, threads, and timers.
- Filesystem semantics.
- Sockets, DNS, TLS, and network stack.
- Memory mapping, page size, and memory limits.
- Signals, exceptions, and process lifecycle.
- ABI, alignment, instruction set, and atomic operations.
- Drivers, devices, and firmware.

When recording the environment, save:

| Component | Information to Record |
| --- | --- |
| Operating system | Name, version, edition, or distribution |
| Kernel | Version and relevant configuration if needed |
| Architecture | x86-64, ARM64, or specific target |
| Runtime | Runtime/VM name and version |
| CPU | Model, core count, and relevant features |
| Memory | RAM, memory limit, or container limit |
| Filesystem | Filesystem type, mount options, and available space |
| Devices | Model, driver, and firmware if relevant |
| Virtualization | VM/container/hypervisor and applied limits |

Only collect details relevant to the hypothesis being tested. A report does not need to list all hardware if the bug clearly depends only on an input parser.

## 6. Configuration, Environment Variables, and Feature Flags

Configuration is one of the most common reasons the same program behaves differently.

Values that can have an effect:

- Timeouts.
- Worker count and concurrency limits.
- Buffer or batch sizes.
- Cache size and eviction policy.
- Endpoints, proxies, and TLS options.
- Retry counts and backoff.
- Compatibility modes.
- Feature flags.
- File paths and data directories.
- Log levels and instrumentation.

Record the **effective values after configuration resolution**, not just the config file names. Final values can be overridden by environment variables, command-line arguments, remote configuration, or feature flags.

### Recording Configuration Without Exposing Secrets

You can record setting names, enabled/disabled states, value domains, and configuration sources. For passwords, tokens, private keys, or sensitive data:

- Do not record raw values in logs or bug reports.
- You can note that a secret was provided and the type of credential/provider.
- If cross-checking is needed, use a policy-approved identifier or fingerprint.
- Restrict who can view configurations and investigation artifacts.

Do not send entire production configuration files if they contain credentials or personal data.

## 7. Identity, Permissions, and Sessions

A program can run differently depending on identity:

- Interactive user.
- Service account.
- Container/workload identity.
- Job runner identity.
- Administrative account.

Identity affects file read/write permissions, network access, opening ports, reading secrets, using devices, and calling system APIs.

A "permission denied" bug may not reproduce when run under an administrative account because the test environment bypassed actual permission constraints.

Reproduce under an identity close to the failing process and record:

- User/service account or workload identity type.
- Relevant groups/privileges.
- File and directory permissions.
- Required network/device permissions.
- Whether the session or credential exists.
- Whether the token is expired or refresh failed.

Do not solve bugs by always running with elevated privileges. First determine which operation was denied and what minimum permissions are required.

## 8. Working Directory, Filesystem, and Data

Relative paths are resolved against the process's current working directory in many environments. CWD can differ across a terminal, service manager, container, and scheduler.

Besides CWD, examine:

- Does the file exist and is it the right version?
- Are read/write permissions the same?
- Does a symlink point elsewhere?
- Is the volume mounted properly?
- Is the disk full or are inodes exhausted?
- Is the file locked by another process?
- Do case sensitivity and path separators differ?
- Was the data created by a different version of the program?

### Input Data Must Be Controlled

If the failure depends on data, keep a minimal reproducible sample and record:

- Size and format.
- Encoding.
- Number of records/elements.
- Boundary values or unusual structures.
- Schema version.
- Data generation source and transformation steps.

Do not use sensitive production data in shared environments without authorization. You can generate synthetic data that preserves the failure-inducing characteristics such as size, encoding, or relationships between records.

## 9. Network and External Dependencies

A program may depend on a database, API, DNS, proxy, queue, object storage, identity provider, or other service.

Record:

- Endpoint and environment (test/staging/production).
- DNS resolution or service discovery results when relevant.
- Proxies and routes.
- TLS/certificate chain and expiration.
- Timeout, retry, and connection pool settings.
- Protocol/API version.
- Dependency latency, error rate, and status at the time of failure.
- Rate limits, quotas, and circuit breaker state.

### "Dependency Is Up" Is Not Enough

An endpoint might respond to ping while the required API still fails. A database might be reachable while its connection pool is exhausted. DNS might resolve while one address in the returned set is failing.

Test the exact operation the program performs: opening a connection, authenticating, querying, sending a payload, or receiving a response.

Do not test by inducing load or disrupting production dependencies. Use test environments or authorized read-only measurements.

## 10. Time, Timezone, and Locale

Some bugs appear only at a specific time or under a specific regional format:

- Jobs running right at a day/month boundary.
- Expired tokens or certificates.
- Daylight saving time causing local time to jump or repeat.
- Delayed execution schedules.
- Locales using a comma instead of a dot in decimal numbers.
- Different collation or case-folding rules.
- Different encoding or Unicode normalization.
- System clock skew between machines.

Record:

- Timestamps with timezone or UTC offset.
- System clock and time synchronization status if relevant.
- Process/container timezone.
- Locale and encoding.
- Scheduled time versus actual start time.
- Deadlines, timeouts, and remaining time.

### Distinguishing Wall Clock from Monotonic Clock

A wall clock represents calendar time. It can be adjusted by time synchronization or configuration changes. A monotonic clock measures elapsed duration and should not be interpreted as a calendar timestamp.

If a bug involves timeouts or durations, know which clock type the program uses. If it involves dates or schedules, record the timezone and calendar rules.

## 11. Load, Concurrency, and Accumulated State

A bug may appear only when:

- Many requests arrive concurrently.
- A queue reaches a certain size.
- A thread holds a lock for too long.
- A worker pool runs out of capacity.
- Memory or file handles approach quota.
- A cache reaches its eviction threshold.
- A long-running task executes concurrently with shutdown.
- Multiple jobs overlap.

Do not simply write "bug occurs under high load." Record measurable load:

- Requests/second.
- Number of concurrent requests.
- Queue depth.
- Active/idle workers.
- CPU and memory utilization.
- Connection pool in-use/idle.
- Lock wait or operation latency.
- Retry and timeout counts.

### Bugs Depending on Accumulated State

A bug might not appear on the first run but only after thousands of cycles due to:

- Resource leaks.
- Counter overflow.
- Unbounded cache growth.
- Stuck state machines.
- Repeatedly registered timers or subscriptions.
- Queues accumulating stale work.

For this type of bug, the reproducer must describe the loop count, operation order, and initial state, not just a single input.

## 12. Collecting Evidence Before Altering the Environment

When a failure has just occurred, collect information before restarting, redeploying, or deleting diagnostic data if doing so is safe and permitted.

Evidence may include:

- Timestamp and timezone.
- Release/artifact identity.
- Process ID, thread ID, and host/container identity.
- Logs with correlation/request/job IDs.
- Stack traces, exceptions, or error codes.
- Crash dumps/core dumps/minidumps.
- Module lists and build IDs.
- Runtime/OS/config metadata.
- Resource metrics and dependency health.
- Minimal input or input hash/identifier.
- Operational steps leading to the failure.

Some evidence is short-lived. Crash dumps may be rotated; logs may be overwritten; ephemeral containers may be deleted after a job finishes.

### Avoid Accidentally Altering the Scene

Restarting a process can wipe memory state and worker state. Clearing a cache can make the bug vanish. Adding heavy logging can alter timing and mask a race condition.

If a restart is required to restore service, collect feasible evidence first and log the time and actions taken. Prioritize safe recovery when an outage impacts users.

## 13. Determining the Reproduction Rate

Not every bug appears on every run. Record the number of successful and failing attempts:

~~~text
Attempts: 20
Failures: 7
Observed reproduction rate: 7/20 = 35%
~~~

This rate only describes attempts under the recorded conditions. It is not the universal probability of the bug.

Also record:

- Duration of each attempt.
- Interval between attempts.
- Number of participating processes/hosts.
- Inputs and seeds.
- Background load.
- Cache/pool state.
- Execution order.

If a bug appears only once in 100 runs, more attempts or better trigger conditions are needed before concluding that a change fixed the bug.

## 14. Changing One Variable in a Controlled Manner

When multiple differences exist between a failing machine and a healthy machine, do not change everything at once. Select one hypothesis and change the relevant variable while holding other factors constant.

For example, if CWD is suspected:

1. Use the same binary, identity, config, and input.
2. Run with the CWD from the failing environment.
3. Run again with a CWD known to work.
4. Compare resolved paths and outcomes.

If the result changes consistently, CWD is a relevant factor. You still need to identify the exact mechanism, such as which file was found or missed.

### Hypothesis Table

| Hypothesis | Variable to Test | Supporting Evidence | Refuting Evidence |
| --- | --- | --- | --- |
| Wrong CWD | Working directory | Resolved paths differ | Same resolved paths and results in both CWDs |
| Insufficient permissions | Identity/permissions | Operation receives a permission error | Same identity/permissions still produce the same error |
| Timeout too low | Timeout/latency | Failure correlates with duration exceeding threshold | Increasing timeout does not change the result |
| Resource leak | Outstanding handles | Count grows across cycles | Count stays stable and cleanup is balanced |
| Race condition | Concurrency/timing | Failures increase under concurrent execution | Failure reproduces identically in single-threaded runs |

Changing just one variable is not always sufficient. Variables may interact; in that case, design a small test matrix or deliberate factorial experiments.

## 15. Comparing Environments with a Matrix

When a bug appears only in one environment, build a matrix to make differences visible:

| Condition | Dev Machine | Staging | Production |
| --- | --- | --- | --- |
| Artifact identity | Record specifics | Record specifics | Record specifics |
| OS/runtime | Version | Version | Version |
| Identity | User | Service account | Service account |
| CWD | Workspace | Deploy directory | Deploy directory |
| Config | Dev config | Staging config | Production config |
| Dependency | Test endpoint | Staging endpoint | Production endpoint |
| Data | Synthetic | Representative | Actual workload |
| Concurrency | Low | Controlled | Observed |
| Resource limits | Local | Staging quota | Production quota |

You do not need to fill in every row if irrelevant. The goal is to spot which differences could influence the bug and prioritize testing.

### Avoid Concluding from a Single Pair of Machines

If machine A fails and machine B succeeds, yet the two machines differ in 15 conditions, you cannot tell which condition caused the failure. Recreating a control environment or changing one variable at a time in a controlled way provides stronger evidence.

## 16. Creating a Safe Reproduction Environment

You can use a VM, container, test environment, or lab device to reproduce part of the production environment.

Components to pin:

- Exact artifact or verified equivalent artifact.
- Runtime and dependency versions.
- Config without production secrets.
- Identity with appropriate yet restricted permissions.
- Sanitized dataset or synthetic data.
- Mock/staging network.
- Resource limits close to the target environment.
- Timezone/locale and clock behavior needing testing.

### Containers Do Not Recreate the Entire System

Containers can pin user space, packages, and process configuration, but they still share the kernel with the host. Drivers, CPUs, filesystem mounts, network policies, and resource limits can differ.

If a bug depends on the kernel, drivers, hardware, or scheduler, a container alone may fail to reproduce it. In that case, use a VM, physical device, or test environment closer to the actual platform.

### Do Not Copy Production Unsafely

Do not place raw secrets, personal data, or sensitive data into shared environments. Generate synthetic or de-identified data, restrict access permissions, and delete temporary artifacts per policy.

## 17. Minimal Reproducer

A **minimal reproducer** is the smallest example that still reproduces the bug while preserving the necessary trigger conditions.

Minimization process:

1. Start from the full sequence of steps that triggered the bug.
2. Remove one non-suspect step or component.
3. Re-run enough times as needed.
4. If the bug persists, keep the change and continue minimizing.
5. If the bug disappears, restore the removed step and note the dependency.
6. Replace large inputs with smaller ones while keeping the triggering characteristics.
7. Reduce concurrency or duration if the bug still reproduces.
8. Repeat with pinned artifacts and environment.

### Do Not Minimize Away the Trigger Condition

A race bug may vanish if logging is added or a debugger is attached. A memory bug may vanish when memory layout changes. A timeout bug may vanish if load is reduced.

When minimizing, preserve:

- Operation order.
- Minimum concurrency level causing the failure.
- Relevant timing or deadlines.
- Initial state.
- Required artifacts and config.

If a stable reproducer cannot be created, save a replay bundle containing inputs, event timelines, logs, and environment snapshots for further investigation.

## 18. Intermittent Failures

An intermittent failure is a bug that does not appear on every run even though the steps look identical.

Possible causes include:

- Race conditions.
- Scheduling or timing.
- Network jitter.
- Temporary resource exhaustion.
- Unstable dependencies.
- Changing background data or state.
- Retries and overlap.
- Clock drift or expiration.

For this class of bugs:

- Record the failure rate and attempt count.
- Collect timestamps and correlation IDs.
- Monitor concurrency, queues, locks, and resource metrics.
- Use a deterministic seed if randomness is involved.
- Record an event timeline instead of logging only a final message.
- Apply controlled load and deliberately vary timing.

Do not conclude "fixed" simply because the bug did not appear in a few runs after a change.

## 19. Race- and Timing-Dependent Bugs

Race conditions can depend on execution order between threads or processes. Adding logging, breakpoints, or slowing execution can alter scheduling and cause the bug to disappear.

Investigation techniques:

- Log timestamps/sequence numbers for key events.
- Record thread IDs and operation IDs.
- Monitor lock waits, queue depth, and active operation counts.
- Use concurrency sanitizers or race detectors where appropriate.
- Create barrier-based tests to force a specific ordering.
- Repeat across multiple concurrency levels.
- Collect dumps when state becomes stuck.

### Do Not Use Sleep as Proof of Fixing a Race

Adding a sleep duration may make a bug appear less often, but it does not guarantee correct synchronization semantics. You must identify the true invariants and synchronization primitives required.

## 20. Load- and Limit-Dependent Bugs

A program might work fine with 10 requests but fail at 1,000 requests due to:

- Full queues.
- Exhausted pools.
- File descriptors hitting quota.
- Continuously growing memory.
- CPU saturation causing timeouts.
- Rate limits from dependencies.
- Lock contention or thread starvation.

Increase load incrementally and record:

- Offered load and completed throughput.
- Latency distribution.
- Error/timeout rate.
- Resource utilization.
- Queue/pool state.
- Retry counts.
- Recovery time after load drops.

If the bug appears only after a long run, check for leaks and accumulated state, not just peak utilization at one point in time.

## 21. Using Logging, Tracing, and Metrics Properly

### Logging

Logs should record events specific enough to show what the program did:

- Startup/resolved config.
- Dependency connections.
- Resource acquire/release.
- Request/job start and finish.
- Retries/cancellations.
- State transitions.
- Error codes and context.
- Shutdown phase.

Do not log secrets or sensitive payloads. Use correlation IDs to link logs across multiple components.

### Distributed Tracing

Traces help follow a request/job across multiple processes or services. Spans can record dependencies, duration, status, and retries. This helps when failures stem from latency or interactions across multiple components.

### Metrics

Metrics help identify trends and trigger conditions:

- CPU/memory.
- Request rate and error rate.
- Queue depth.
- Connection pool utilization.
- Active workers.
- Retry/timeout counts.
- Resource counts.

Logs show specific events; traces connect the path; metrics show trends. Combining all three reconstructs context better.

## 22. Debuggers and Instrumentation Can Alter the Bug

Debuggers, profilers, sanitizers, and logging can alter:

- Timing and thread scheduling.
- Memory layout.
- Register allocation.
- Optimization decisions.
- I/O buffering.
- Process lifetime.

This phenomenon is often called a **Heisenbug**: a bug that changes or disappears when observed with tools.

If a bug appears only in production:

- Keep the release artifact and corresponding symbols.
- Use low-overhead sampling or telemetry where appropriate.
- Collect post-incident dumps rather than always attaching a debugger.
- Use controlled instrumentation in staging.
- Compare behavior before and after enabling tools.

Do not ban debuggers or sanitizers from all testing; simply note that tooling can alter conditions and use complementary observation methods.

## 23. Using Seeds, Clocks, and Mocked Dependencies

Some bugs are easier to reproduce if sources of variation are controlled:

- Random seeds.
- Clock/time providers.
- Network responses.
- Retry delays.
- Scheduler/event ordering.
- Input generators.

In tests, you can inject clocks or random generators to produce the same event sequence. You can use mock servers or fake dependencies to recreate specific responses.

However, mocks do not always reproduce the latency, failure modes, or semantics of real dependencies. After confirming logic with mocks, you still need to test in staging or an equivalent environment if the bug depends on network/protocol behavior.

## 24. Distinguishing Correlation from Causation

Two conditions appearing together do not prove one causes the other.

For example:

- A bug appears only on hosts with low memory.
- Those hosts simultaneously run an older runtime and handle higher load.

You cannot yet conclude low memory is the root cause. The older runtime might increase memory usage, or high load might produce both symptoms.

A good hypothesis must:

1. State a mechanism that can explain the symptom.
2. Point to observable variables.
3. Predict outcomes if the hypothesis is true.
4. State a test that can falsify the hypothesis.
5. Be tested under controlled conditions.

### Controlled Experimentation

If a configuration variable is suspected:

- Keep the artifact, input, and environment fixed.
- Test the current value.
- Test a justified alternative value.
- Repeat multiple times.
- Measure quantitative outcomes.
- Verify no other variable changed at the same time.

If multiple variables interact, record an experimental matrix and analyze the results rather than interpreting a single run.

## 25. Investigation Workflow from Report to Reproducer

~~~mermaid
flowchart TD
    A["Receive bug report"] --> B["Record symptom and impact"]
    B --> C["Collect artifact and environment"]
    C --> D["Collect logs / dumps / input / timeline"]
    D --> E["Create control run"]
    E --> F{"Reproducible?"}
    F -->|Not yet| G["Add variables and increase observability"]
    G --> E
    F -->|Yes| H["Form root-cause hypothesis"]
    H --> I["Controlled experiment"]
    I --> J{"Evidence supports?"}
    J -->|No| H
    J -->|Yes| K["Minimize reproducer"]
    K --> L["Save evidence and reproduction conditions"]
~~~

The actual sequence can iterate between collecting evidence, reproducing, and testing hypotheses. You do not need to know every detail before starting a safe experiment, but you must record the conditions of every run.

## 26. Bug Report Template

A template you can use:

~~~text
Summary:
  Brief description of the symptom.

Impact:
  Affected components/users.

Artifact:
  Version, build ID, checksum, architecture.

Environment:
  OS, kernel, runtime, host/container.

Identity and permissions:
  User/service account, relevant permissions.

Configuration:
  Effective values, feature flags, timeouts, limits.
  Secrets redacted or safely referenced.

Dependencies:
  Endpoint/service versions, status, and latency.

Input and initial state:
  Dataset/seed/record ID, initial state.

Steps to reproduce:
  1. ...
  2. ...
  3. ...

Expected result:
  Expected behavior.

Actual result:
  Observed behavior, error code, and timestamp.

Reproduction rate:
  Failures / total attempts.

Evidence:
  Logs, traces, dumps, metrics, module identities.

Known differences:
  Differences between failing environment and control environment.

Hypotheses and experiments:
  Hypotheses, variables, results, and unknowns.
~~~

Not every bug needs every field. Keep the relevant fields and clearly mark unknown fields.

## 27. When Reproduction Is Not Yet Possible

Not every production bug can be reproduced immediately. You might lack:

- The original input.
- System state at the time of failure.
- Dependencies that have since changed.
- Exact timing or concurrency.
- The old artifact.
- Access permissions to the host or dumps.
- Specific hardware/driver conditions.

In this case:

1. Record what was observed and the confidence level.
2. Preserve remaining artifacts, logs, and metadata.
3. Add targeted telemetry for the next occurrence.
4. Determine what data can be safely collected.
5. Create staging tests for primary hypotheses.
6. Do not claim to have found the root cause if only correlation exists.

An unreproducible bug can still be investigated systematically. The proper outcome at this stage is to state evidence limits clearly and improve observability.

## 28. Practical Examples

### Example A — Service Cannot Find Configuration File

In a terminal, the program runs from the project directory, so it finds `config/app.conf`. When started by a service manager, CWD is a different system directory, so the relative path no longer points to that file.

Reproducer: keep binary, identity, and config the same; change only CWD. Log the resolved path and file-open result. The fix direction is to use an explicit configuration path or define a clear base directory.

### Example B — Bug Appears Only Under High Load

A service runs normally at low load but times out when there are many concurrent requests. Metrics show the connection pool is always full and acquire time rises. Logs show an error-handling branch does not release the connection.

Reproducer: generate controlled load, monitor pool utilization, and repeat the failing request cycle. When outstanding connections grow alongside error count, the resource leak hypothesis gains strong evidence.

### Example C — Automated Job Runs Twice

A job is retried after the runner times out. The first attempt already wrote data to the target system without recording completion. The second attempt creates a duplicate record.

Reproducer: simulate connection loss after the side effect and let the scheduler retry. Inspect the operation ID and deduplication. Conditions to preserve are the timing of disconnection and the state of the target system.

### Example D — Bug Appears Only in One Timezone

A report is generated by local date. The job runs near midnight and uses different timezones across hosts. Some records land on the previous or next day.

Reproducer: pin dataset, timezone, timestamp, and clock provider; compare UTC against deployment timezone. Clearly record scheduled time and actual start time.

### Example E — Race Disappears When Debugger Is Enabled

Two threads update shared state. When a debugger is attached, threads run slower and the bug disappears. Sequence logs show one thread can free an object before the other thread reads it.

Reproducer: use a barrier in tests to force ordering, add sequence numbers, and run a race detector where appropriate. Arbitrary sleeps do not prove the race is fixed.

### Example F — Bug Does Not Reproduce in a Container

The application crashes on machines with a specific device driver but runs fine inside a container on a developer machine. The container uses the host's different kernel and drivers, so it does not recreate the device conditions.

The reproducer needs a VM or lab device with the same driver/firmware, or a mock at the device boundary if testing hardware-independent logic.

## 29. Practical Principles

1. **Separate symptoms from causes:** record observations before explanations.
2. **Record artifact identity:** display version is not enough; save build ID/checksum and module versions.
3. **Record relevant environment:** OS, runtime, identity, CWD, config, dependencies, time, and load.
4. **Collect evidence early:** logs, traces, dumps, module lists, and inputs before state is lost if safe.
5. **Protect secrets:** strip secrets and sensitive data from bug reports/reproducers.
6. **Measure reproduction rate:** record attempts, timing, and background conditions.
7. **Test one controlled variable:** state a hypothesis and prediction before running.
8. **Use an environment matrix:** distinguish real differences instead of guessing by machine name.
9. **Build an environment close to target:** choose containers, VMs, or devices based on dependent layers.
10. **Minimize while keeping triggers:** do not strip away required timing, concurrency, or accumulated state.
11. **Use appropriate observability:** logs for events, traces for paths, metrics for trends.
12. **Recognize Heisenbugs:** instrumentation can alter timing and layout.
13. **Test falsifiable hypotheses:** correlation alone does not prove causation.
14. **Document unknowns:** do not claim certainty when evidence is missing.
15. **Preserve reproducers and immutable artifacts:** so others can verify the results.

## 30. Self-Check Exercises

**Question 1.** How does observing a bug differ from reproducing a bug?

**Suggested Answer:** Observation only confirms a symptom occurred; reproduction requires a repeatable sequence of steps and conditions that recreate the same symptom.

**Question 2.** Why is the same display version insufficient to conclude two machines run the same artifact?

**Suggested Answer:** Binaries, plugins, dependencies, hotfixes, or post-processing steps may differ; build identity or checksum is required.

**Question 3.** Why is it necessary to record the current working directory?

**Suggested Answer:** Relative paths are often resolved against CWD; terminals, services, and schedulers may launch processes from different directories.

**Question 4.** Why should raw secrets not be recorded in bug reports?

**Suggested Answer:** Bug reports and investigation artifacts may be widely shared; secrets could leak or persist beyond the credential's lifecycle.

**Question 5.** When a bug appears only under high load, what should be measured?

**Suggested Answer:** Request rate, concurrency, queue depth, pool utilization, CPU/memory, latency, retries, and resource counts.

**Question 6.** Why is adding sleep not proof of fixing a race condition?

**Suggested Answer:** Sleep only alters timing and may make the race occur less often; it does not guarantee invariants or proper synchronization.

**Question 7.** Does a container recreate every condition of a production machine?

**Suggested Answer:** No. Containers typically share the host kernel and depend on host drivers, filesystem mounts, network policies, and hardware.

**Question 8.** What must a minimal reproducer preserve?

**Suggested Answer:** Artifacts, inputs, initial state, operation order, and timing/concurrency conditions necessary for the bug to still appear.

**Question 9.** If a bug cannot yet be reproduced, what should the investigation report record?

**Suggested Answer:** Symptoms, available evidence, unknown conditions, limitations of conclusions, and telemetry to add for the next occurrence.

## 31. Key Takeaways

To debug systematically, turn a symptom report into a repeatable scenario. That scenario must specify **artifact, runtime, operating system, configuration, identity, data, dependencies, time, load, and operation order** sufficiently to explain the behavior.

Collect logs, traces, dumps, and metadata before altering the scene if safe; then formulate testable hypotheses, vary parameters under control, and minimize into a minimal reproducer. Intermittent bugs must be measured by reproduction rate and event timelines; unreproducible bugs must clearly document evidence boundaries. **Never equate correlation with causation, and never declare a bug fixed simply because it temporarily disappeared.**
