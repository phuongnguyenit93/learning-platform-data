# Early Process Exit, Restart Loops, or Not Ready States

After deploying a new version, a workload may fail to behave as expected: the main process exits right after launch, containers repeatedly restart, or the application stays running without ever becoming ready to receive traffic. These three symptoms may look alike on a dashboard, yet their causes and remedies differ. Simply raising restart limits or extending timeouts without pinpointing the true issue can keep the rollout failing and widen the blast radius.

To resolve the incident, trace the lifecycle from when the platform creates the workload, pulls the artifact, starts the process, loads configuration, and connects to dependencies through readiness confirmation. Logs, exit codes, container events, probe results, and per-release telemetry clarify whether the process stopped due to an application bug, was terminated by the platform, or simply has not met serving conditions yet. Within DEVOPS_DEPLOYMENT_FUNDAMENTALS, distinguishing these states is the basis for deciding whether to fix config, adjust resources, pause rollout, or recover the prior version.

## 1. Distinguishing the three primary symptoms

**Early process exit:** the main process starts running and terminates before completing startup or performing its intended function. The process may exit with an error code, exit normally from running the wrong command, or be terminated by the OS/container runtime.

**Restart loop:** the platform continuously recreates or restarts the container/process because the previous run terminated or failed health evaluations. In Kubernetes, a familiar manifestation is `CrashLoopBackOff`; this state describes the runtime increasing the wait backoff between restarts, not the root cause.

**Not ready:** the process continues running yet fails to meet traffic-serving conditions. The application may still be initializing, a dependency may be unavailable, the readiness endpoint may be returning errors, or probes may be misconfigured. Not ready does not mean the process crashed.

| Symptom | Process | Platform behavior | Common impact |
|---|---|---|---|
| Early exit | Terminated | May mark workload failed or restart per policy | Instance cannot stay up |
| Restart loop | Terminated or killed repeatedly | Restarts with backoff per restart policy | No stable capacity; logs fragmented across runs |
| Not ready | Still running | Usually keeps instance alive but omits from serving endpoints | Replica exists yet receives no traffic |

A workload can experience multiple symptoms sequentially. For example, a slow-starting app hasn't passed readiness yet, while an overly short liveness probe repeatedly kills the process, ultimately creating a restart loop. Establish event order instead of looking solely at the final state.

## 2. Understanding the startup lifecycle

An application typically progresses through these steps before serving requests:

1. Platform selects the target, pulls the image/package, and prepares filesystems or volumes.
2. Runtime creates the container/process with declared command, arguments, environment, and identity.
3. Main process launches, initializes runtime, reads configuration and secrets.
4. Application initializes threads, caches, connection pools, and internal resources.
5. Application connects to mandatory dependencies such as databases, queues, service discovery, or internal APIs.
6. Application loads required schemas/configuration and completes startup tasks.
7. Startup/readiness checks verify serving conditions.
8. Platform adds the instance to endpoints or load balancers to receive traffic.

Failure at any step can prevent startup from completing. For instance, the image pulls fine yet the command is wrong; the process runs yet cannot read a secret; database connection fails; or the app returns readiness success before it can actually serve requests.

During investigation, identify the last completed step and the first failing step. This narrows scope from the entire system down to the exact layer: artifact, runtime, configuration, permissions, resources, dependencies, or probes.

## 3. Reading exit codes and termination reasons

Exit codes are valuable clues, yet must be read alongside termination reasons, signals, events, and logs from the exact run. Exit code conventions vary across runtimes, shells, and applications.

| Common indicator | Interpretation to verify |
|---|---|
| Exit code `0` | Process exited cleanly on its own; for long-running services, the command may have completed or the entrypoint failed to start the server as expected |
| Non-zero exit code | Process reported an error; inspect tail logs, exceptions, and command/arguments |
| `1` or app-specific code | General error or app-defined code; insufficient alone to conclude root cause |
| `126` | On many shells, the command exists but cannot be executed, e.g., missing execute permissions |
| `127` | On many shells, the command or executable was not found |
| `137` | Typically corresponds to process killed via SIGKILL; may involve OOM or forced kill—check reason/events |
| `143` | Typically corresponds to SIGTERM; may be intentional shutdown from rollout, scale-in, or pre-kill timeout |

Do not assume `137` is always OOMKilled. The process may have been killed by an administrative operation or a timeout. Likewise, `143` does not automatically prove clean shutdown. Check runtime state, OOM events, node conditions, deployment events, and termination timestamps.

For restarting workloads, check logs from the previous container run if the platform retains them. Current logs may only contain startup banners and lack the stack trace that caused the previous failure.

## 4. Command, entrypoint, and main process

A frequent cause of early exit is an incorrect command or entrypoint. The artifact builds cleanly, yet the runtime invokes the wrong file, arguments, or working directory.

Inspect the following factors:

- Does the image/package contain the referenced executable or script?
- Are `ENTRYPOINT`, `CMD`, command, and arguments overridden by the manifest?
- Does the working directory match relative paths used by the application?
- Does the file have execute permissions, proper line endings, and a valid interpreter?
- Are runtime and binary architectures compatible?
- Are environment variables properly expanded by the shell or process?
- Is the command a continuous server process or merely a one-shot task?

For example, a container runs a migration script and exits with code `0`. If the Deployment expects an API server, a clean exit still prevents the container from staying alive. Verify the main command launches the intended service and keeps the process in the foreground as expected by the runtime.

With containers, understand the difference between exec form and shell form of entrypoints. An intermediate shell may fail to forward signals properly if the script does not `exec` the main process. When PID 1 fails to receive or handle SIGTERM properly, graceful shutdown fails and the process gets killed after the grace period.

## 5. Configuration, environment, and secrets

A process may exit right while loading config if required variables are missing, values are malformed, or secret references do not exist. Failures often surface in only one environment because staging and production hold different configs.

Points to verify:

- Are required variables passed to the right container/process?
- Are variable names spelled accurately with proper runtime case sensitivity?
- Are boolean, numeric, URL, duration, and enum values formatted correctly?
- Are config files mounted at the right path with read permissions?
- Do secret references point to the right secret/version for the environment?
- Are credentials expired, revoked, or missing scopes?
- Is the new config compatible with the running application version?
- Are there dangerous defaults causing the process to boot against the wrong endpoint or mode?

Do not print secrets or the entire environment into logs for investigation. Log config names, reference sources, and presence/absence status; redact sensitive values. If contents must be verified, use managed tools and access controls.

An application should validate configuration early and emit clear error messages containing no secrets. If a required variable is missing, the message should name the field or config group so operators can fix the right place.

## 6. Permissions and filesystem

A process may exit when unable to read config files, write temporary directories, access certificates, or run under a user lacking required privileges.

Check:

- Does the process user/group have permissions to read executables, configs, certificates, and mounted volumes?
- Do working, cache, log, and temp directories exist and allow writes?
- Are volumes mounted at the right paths, with proper modes, without masking required files in the image?
- Did file ownership or permissions shift between environments?
- Are security contexts, read-only root filesystems, or sandbox policies blocking operations?
- Are certificates/keys in valid format, complete chain, and within validity dates?

Do not resolve permission errors by granting broad access like root or `chmod 777` across the filesystem. Identify the specific operation needing permission and grant least-privilege access to the corresponding user, group, or volume.

## 7. Unavailable dependencies

An application may start yet exit when unable to connect to dependencies—for example, database not accepting connections, unresolved DNS, invalid TLS certificates, queue broker without listeners, or dependent API under maintenance.

Distinguish mandatory vs. optional dependencies:

- **Mandatory to serve:** the app cannot safely process requests while the dependency is down. Readiness should reflect this state.
- **Recoverable later:** the app can start and serve partial functionality; requires degraded mode and clear boundaries on affected routes.
- **Background-only dependency:** failure may grow queue backlog without necessarily making the frontend API not ready.

Do not let every dependency error exit the process immediately. For transient errors, the app can retry with limits, exponential backoff, and jitter while reporting appropriate readiness. Unbounded or synchronized retries can trigger a connection storm when the dependency recovers.

Check DNS, network policies, firewalls, TLS, authentication, connection quotas, and timeouts. A "connection refused" differs from "authentication failed" or "name resolution failed"; each points to a different remediation path.

## 8. Startup, readiness, and liveness probes

Probes are signals the platform uses to understand application state. Misconfiguration can turn a slow-starting app into a restart loop.

**Startup probe** indicates whether the app has finished initialization. While startup has not succeeded, the platform can defer liveness/readiness checks according to platform semantics.

**Readiness probe** indicates whether an instance can accept traffic. When readiness fails, the platform typically removes the instance from serving endpoints without necessarily restarting the process.

**Liveness probe** indicates whether the process remains healthy per defined criteria. If liveness fails repeatedly, the platform may restart the container/process.

| Probe | Purpose | Repeated failure typically leads to |
|---|---|---|
| Startup | Gives app adequate time to complete bootstrap | Defers subsequent probes per platform config |
| Readiness | Prevents unready instances from receiving traffic | Marked not ready or removed from endpoints |
| Liveness | Detects deadlocked or unrecoverable processes | Restarts process/container after configured failure threshold |

Probes should test what they actually represent. Liveness should not depend heavily on external databases or APIs; otherwise a brief dependency hiccup can restart all instances simultaneously. Readiness can check mandatory dependencies to keep traffic off instances unable to serve.

## 9. Probe configuration and startup duration

Overly sensitive probes trigger unnecessary restarts; overly lax probes keep broken instances in the pool too long.

Parameters to evaluate:

- Initial delay or startup allowance tailored to measured startup times.
- Timeout sufficient for the health endpoint under normal load.
- Period tuned to catch failures without generating excessive probe traffic.
- Failure and success thresholds aligned with platform semantics.
- Grace period for shutdown and termination.
- Lightweight, stable health endpoints that create no side effects.

Measure startup duration under production-like conditions: cold caches, image pulls, migration checks, and dependency connections. Never set timeouts based on the fastest launch on a developer laptop.

If startup drags due to migrations or warm-up, consider separating them into a job/init step with dedicated deadlines and status. Do not stretch probes indefinitely to mask a hung initialization step.

## 10. Resource exhaustion and platform termination

Processes can be killed when exceeding memory limits, under node pressure, or when the runtime lacks resources. CPU throttling often slows startup and request processing, causing probe timeouts; memory pressure can trigger OOM kills.

Signals to inspect:

- Memory working set and peak vs. limit.
- `OOMKilled`/termination reason, kernel events, or node memory pressure.
- CPU usage, throttling, and CPU wait time.
- Disk/ephemeral storage, inodes, and I/O latency.
- Thread counts, file descriptors, sockets, and connection pools.
- Resource requests/limits vs. actual node/cluster capacity.
- Whether init containers or sidecars consume unexpected resources.

Raising memory limits when nodes lack capacity can leave workloads Pending or keep nodes under pressure. If CPU limits are too low, startup drags and probes fail even without an app bug. Identify the exact bottleneck before tuning.

## 11. Init containers, migrations, and startup tasks

A workload may not even start its main process because an init container or startup task has not completed. If an init step fails, the app container may never be created or reach readiness.

Check:

- Has the init container finished or is it looping?
- Does the migration have permissions and connect to the right environment's database?
- Is the initialization job idempotent on retries?
- Do startup tasks have deadlines and checkpoints?
- Are two replicas running an exclusive migration concurrently?
- Is the migration compatible with the old version still serving traffic?
- Do init step logs capture errors separately from main process logs?

Avoid running destructive migrations on every process restart. If a container crashes and the restart policy re-runs the entrypoint, initialization tasks may repeat. Use dedicated migration jobs or explicit locking/versioning for one-time operations.

## 12. Graceful shutdown and termination signals

Restart loops sometimes stem not from startup errors, but from incomplete shutdowns. During rolling updates, the platform sends SIGTERM or an equivalent signal so the process stops accepting new requests, finishes in-flight requests/jobs, and closes connections. If the process ignores the signal or the grace period is too short, the runtime may send SIGKILL.

An application with clean shutdown should:

- Stop accepting new work and transition readiness to not ready.
- Drain in-flight requests within the time limit.
- Complete or checkpoint in-progress jobs/messages.
- Close connection pools, listeners, and resources in proper order.
- Emit structured shutdown logs without secrets.
- Exit before the platform deadline.

Inspect PID 1, signal forwarding, shell wrappers, and `terminationGracePeriod` or equivalent configuration. If child processes never receive SIGTERM, fix the entrypoint/supervisor instead of merely raising wait timers.

## 13. Ordered investigation workflow

When a workload exits early, restarts, or stays not ready, execute these steps:

1. **Determine scope:** service, release ID, artifact digest, environment, region, and number of affected instances.
2. **Build timeline:** deploy time, container creation, startup, probe failures, termination, and restarts.
3. **Check prior run state:** exit code, signal, termination reason, OOM events, and platform events.
4. **Read exact run logs:** startup logs, last exceptions, init container logs, and previous container logs if available.
5. **Inspect command/artifact:** entrypoint, args, executable, working directory, architecture, and image digest.
6. **Inspect config/permissions:** environment, config mounts, secret references, user/group, filesystem, and certificates.
7. **Inspect dependencies:** DNS, network, TLS, authentication, connection quotas, and dependency health.
8. **Inspect resources:** memory, CPU throttling, disk, file descriptors, node pressure, and requests/limits.
9. **Inspect probes:** startup/readiness/liveness endpoints, timeouts, thresholds, and startup duration.
10. **Compare versions:** compare against the stable release to isolate whether the failure comes from artifact, config, or environment.
11. **Choose action:** fix config, reduce load, pause rollout, roll back, or roll forward based on evidence and data compatibility.
12. **Verify recovery:** process stable, readiness passing, smoke tests green, traffic hitting right backends, and metrics back within thresholds.

Avoid changing multiple parameters simultaneously during investigation unless necessary. Controlled, single-factor changes clarify root causes and avoid introducing new variables.

## 14. Mitigating impact during investigation

When a new version is unstable, prioritize stopping error propagation:

- Pause rollout or stop adding replicas/regions/cohorts.
- Keep traffic on the stable version if stable remains healthy.
- Remove not-ready instances from endpoints and confirm routers stop sending requests.
- Lower concurrency or pause workers if dependencies are overloaded.
- Disable problematic feature flags if safely isolatable.
- Preserve logs/events and deployment metadata before deleting workloads.
- Choose rollback if the old artifact remains compatible; choose roll-forward if data/schemas prevent reverting.

Avoid restarting continuously without saving logs from failing runs; that can wipe critical traces. If you must restart to recover, capture state, reasons, and timestamps beforehand.

## 15. Example: Orders API restart loop after release

Suppose `orders-api` version `4.3.0` deploys to staging. Containers launch and restart repeatedly, while older `4.2.1` instances continue serving.

Checking deployment events reveals new containers exit with code `1`. Previous container logs show the app cannot read config `PAYMENT_ENDPOINT`. Inspecting the manifest reveals the staging overlay renamed the variable to `PAYMENT_PROVIDER_URL`, whereas `4.3.0` code still requires the old name. This is a configuration/contract mismatch between artifact and environment, not a CPU shortage or database outage.

The team pauses the rollout, keeps traffic on stable, fixes the configuration to honor the contract—or creates a code fix if the rename was intentional. After verifying secret references and endpoints, the team redeploys the same artifact if only config was wrong, runs smoke tests, and monitors readiness. If new code cannot work with managed config, they build a new artifact and re-run required gates.

In another scenario, if a process terminates with reason `OOMKilled` and peak memory exceeds the limit, inspect memory profiles, startup caches, and requests/limits. Adding replicas will not fix every instance breaching its memory limit; adjust memory demand or resource config after checking capacity.

## 16. Common mistakes when handling startup and readiness

**Looking only at restart state:** ignoring exit codes and previous instance logs. Capture termination reasons and timelines for each run.

**Treating CrashLoopBackOff as the root cause:** it is merely a backoff state after repeated failures. Trace the underlying process, config, dependency, or resource error.

**Checking every dependency in liveness:** slow databases trigger simultaneous restarts across all instances. Keep liveness lightweight; use readiness to reflect traffic-serving ability.

**Returning readiness success too early:** traffic arrives before caches, schemas, or dependencies are ready. Report ready only when core functionality can respond.

**Increasing probe timeouts indefinitely:** hides hung startups or unrecovering dependencies. Set deadlines, measure startup, and investigate slow steps.

**Printing the full environment to debug:** risks leaking tokens and secrets. Log variable names/presence states and redact sensitive values.

**Repeated restarts wiping evidence:** logs from prior failing runs get overwritten or harder to access. Collect logs/events before deleting or replacing workloads.

**Granting excessive permissions to fix permission errors:** expands blast radius if compromised. Identify the exact least-privilege access needed.

**Unbounded dependency retries:** causes connection storms and hinders dependency recovery. Use backoff, jitter, timeouts, and concurrency limits.

**Rolling back without checking schemas:** old code fails to read new data. Verify compatibility before shifting traffic.

## 17. Pre- and post-deployment checklist

Before release:

- Artifact has accurate command, entrypoint, executable, and runtime architecture.
- Environment/config schema validated and compatible with the version.
- Secret references, certificates, and filesystem permissions verified.
- Dependency endpoints, DNS, TLS, credentials, and network policies valid.
- Startup duration measured; startup/readiness/liveness probes tuned appropriately.
- Resource requests/limits cover startup peaks and normal load.
- Init tasks/migrations include timeouts, locking/versioning, and idempotency.
- Graceful shutdown and signal handling fit within termination deadlines.
- Prior artifact/config and rollback/roll-forward criteria clearly defined.

During and after deployment:

- Monitor exit codes, termination reasons, restart counts, and platform events.
- Read logs from the exact container attempt, including previous instances and init steps.
- Segment metrics by service version, release ID, and target.
- Confirm startup finishes before readiness reports healthy.
- Verify not-ready instances receive no traffic.
- Monitor OOMs, CPU throttling, disk, connections, and dependency health.
- Pause rollout if restart loops or critical readiness failures breach guardrails.
- Run smoke tests against the exact release and verify routing to new backends.
- Record root cause, corrective actions, and recovery results in the deployment record.

Early process exit, restart loops, and not-ready states are three distinct conditions to differentiate before picking a remedy. When teams inspect the exact run, read termination reasons, trace the startup sequence, and cross-check config, dependencies, resources, and probes, causes are isolated far faster. Combining structured investigation with rollout pauses, stable traffic preservation, and post-fix verification prevents incidents from spreading during releases.
