# Application Continuously Restarts Due to Process Failures or Health Checks

A Pod may be created successfully while the container inside repeatedly exits and restarts. Kubernetes typically displays a Waiting status with reason `CrashLoopBackOff` after multiple container terminations and restart attempts. This status describes the backoff mechanism delaying the next start attempt; it is not the root cause.

An application may restart because the main process exits on its own, encounters a configuration error, lacks a dependency, is OOM killed, receives a termination signal, or is judged unhealthy by a liveness or startup probe. A readiness probe can also fail, but its impact is different: the Pod is removed from traffic-serving endpoints, while the container is not restarted solely for a readiness failure.

To troubleshoot properly, identify which container is restarting, why the previous run exited, which probe failed, what events occurred immediately beforehand, and whether the issue appears across multiple Pods or nodes simultaneously. Only after identifying the cause should you modify configuration, resources, or application code, and then verify recovery via rollout status and health signals.

In the **DevOps Orchestration Fundamentals** module, learners study how Kubernetes manages Pod lifecycles, self-healing, health checks, and desired state. This lesson focuses on applications that continuously restart due to process errors or health checks, establishing a controlled investigation and recovery workflow.

## Learning Objectives

After this lesson, learners will be able to:

- Distinguish container restarts, Pod replacements, and the `CrashLoopBackOff` state.
- Read termination reasons, exit codes, restart counts, and logs from the previous run.
- Distinguish the effects of startup, readiness, and liveness probes.
- Identify application errors, configuration faults, dependency failures, OOM kills, and CPU throttling.
- Evaluate probe paths, ports, timeouts, periods, and failure thresholds.
- Use `kubectl describe`, `logs`, `events`, and resource metrics to isolate faults.
- Choose safe recovery measures that avoid masking errors or triggering new restart loops.
- Verify application stability after changes using readiness, SLIs, and rollout status.

## 1. Understanding the Restart Phenomenon

Kubernetes manages Pods through controllers. With a Deployment, the ReplicaSet controller works to maintain the desired number of Pods. Within a Pod, kubelet manages container lifecycles according to the Pod specification and restart policy.

Two phenomena are easily confused:

**Container restart within the same Pod:** the container exits, and kubelet restarts it according to `restartPolicy`. The Pod UID generally remains unchanged, and the container's restart count increases. The Pod may show `CrashLoopBackOff` in the `STATUS` column while the next startup attempt is delayed.

**Pod replacement:** the old Pod is deleted or its node is lost, and the Deployment/ReplicaSet creates a new Pod. The new Pod gets a different UID and its restart count typically starts back at zero. The restart count of containers in the new Pod does not reflect the full history of the old Pod.

`CrashLoopBackOff` is a waiting state where Kubernetes applies backoff after repeated container starts and exits. Wait times increase up to a cap governed by kubelet mechanics; exact values may depend on version and configuration. Do not simply delete the Pod to fix it: if the underlying cause remains, the new Pod will repeat the same failure.

### Statuses to Distinguish

| Status/Reason | Common meaning | What to check |
|---|---|---|
| `CrashLoopBackOff` | Container repeatedly exits; kubelet is waiting before the next restart | Last termination state, exit code, `logs --previous`, Events |
| `Error` | Container or process exited with an error | Exit code and logs |
| `OOMKilled` | Container was terminated by the system for exceeding memory limits or related memory pressure | Memory limit, usage, OOM events, and node pressure |
| `ImagePullBackOff` | Unable to pull image; container has not started successfully | Image name/tag/digest, registry, credentials, and network |
| `CreateContainerConfigError` | Cannot create container due to invalid or missing referenced configuration | Secrets, ConfigMaps, volumes, and Pod Events |
| `RunContainerError` | Runtime could not create/start container | Kubelet/runtime Events and node health |
| `Completed` | Container exited with code 0; may be expected behavior for a Job | Workload controller and `restartPolicy` |
| `Pod Pending` | Pod is not yet scheduled or preparation is incomplete | Scheduler Events, quotas, node capacity, and volumes |

A container inside a Pod can restart while the Pod phase remains `Running`. Therefore, do not look only at the Pod phase; inspect individual container states and restart counts.

## 2. Initial Investigation Workflow

When receiving a restart alert, first capture the scope and timeline:

1. Does the issue affect a single container, a single Pod, one Deployment, or multiple workloads?
2. Did restarts start after a deployment, ConfigMap/Secret change, node upgrade, or dependency change?
3. Are containers restarting inside the same Pod, or are Pods continuously being replaced?
4. Is the restart count increasing continuously, or did it bump once after a rollout?
5. Is the application dropping traffic, experiencing higher latency, or showing elevated error rates?
6. Are node pressure, evictions, OOM events, or network/storage errors happening at the same time?

Gather status:

~~~bash
kubectl get pods -n shop -o wide
kubectl get pods -n shop -w
kubectl get deployment catalog -n shop
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Inspect container state, last termination, and restart count:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restart="}{.restartCount}{" state="}{.state}{" lastState="}{.lastState}{"\n"}{end}'
~~~

If the Pod has init containers or multiple sidecars, check each container. A restarting sidecar might not cause the main application to restart; conversely, a failing sidecar can prevent the workload from serving traffic.

### Reading Logs from the Previous Run

Standard `logs` commands read the current container instance. When a container has restarted, critical logs may be in the previous instance:

~~~bash
kubectl logs <pod-name> -n shop -c catalog --previous
kubectl logs <pod-name> -n shop -c catalog --timestamps
~~~

The `--previous` flag requests logs from the most recent previous instance if kubelet still retains and can serve them. If the container has restarted many times, logs may only cover the previous run rather than the entire history. Use centralized logging to inspect earlier crashes.

If the container exits too quickly before writing logs, inspect the entrypoint, command/args, file permissions, mounted configuration, and runtime Events. For multi-process applications, determine which process is PID 1 and which process keeps the container alive.

## 3. Interpreting Exit Codes and Termination Reasons

Exit codes help form hypotheses, though they do not prove the root cause on their own. Combine exit codes with reasons, signals, logs, and Events.

| Exit code/reason | Common interpretation | Needs verification |
|---|---|---|
| 0 / `Completed` | Process exited normally | Is the container a one-shot task or a server meant to run continuously? |
| 1 | General application error | Stack trace, configuration, dependencies, and startup validation |
| 2 | Argument or syntax usage error in some programs | Command, args, and entrypoint |
| 126 | Cannot execute command in some shells | Permissions, filesystem mount, and executable bit |
| 127 | Command not found | Image, PATH, command/args, and packages |
| 137 | Process killed by `SIGKILL` | `OOMKilled`, node pressure, force-termination timeout, or manual kill |
| 139 | `SIGSEGV` in many Unix environments | Native libraries, memory corruption, and crash dumps |
| 143 | `SIGTERM` | Rollout, deletion, eviction, shutdown, or graceful termination |

Exit code 137 often appears when a container is OOM killed, but do not conclude OOM from that number alone. Check `lastState.terminated.reason`, `message`, `finishedAt`, Pod Events, and node memory pressure. Exit code 143 usually indicates `SIGTERM`; if seen during a rollout or scale-down, it may represent normal shutdown.

For Pods managed by a Deployment, `restartPolicy` is typically `Always`: even if the process exits with code 0, kubelet restarts the container. For Jobs, `restartPolicy` is typically `OnFailure` or `Never` so the Job controller can record completion or create retries per policy. Thus, exit code 0 does not automatically mean a Deployment container will stay stopped.

Quickly inspect termination state:

~~~bash
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" reason="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{" signal="}{.lastState.terminated.signal}{" finished="}{.lastState.terminated.finishedAt}{"\n"}{end}'
~~~

## 4. Distinguishing the Three Probe Types

Kubernetes provides three primary probes. All three check container health, but they serve different purposes.

### Startup Probe

The startup probe is intended for applications that take a long time to start or have variable initialization times. When a startup probe is configured, Kubernetes holds off running liveness and readiness probes for the container until the startup probe succeeds.

If the startup probe fails consecutively for `failureThreshold` attempts, kubelet considers startup failed and restarts the container. This prevents the liveness probe from evaluating the application too early while a JVM, cache, migration, or initial dataset is still loading.

### Readiness Probe

The readiness probe determines whether a container is ready to receive traffic. When readiness fails, the Pod is marked NotReady and its serving endpoints may be removed from Services. Readiness failure alone does not restart the container.

Readiness is suited to indicate that the application has opened its listener, loaded necessary configuration, and can handle requests under its serving contract. If the application is temporarily overloaded or initializing, readiness may fail while the process stays alive.

### Liveness Probe

The liveness probe determines whether a container is still in a recoverable state. If liveness fails consecutively up to its threshold, kubelet restarts the container. Liveness should detect hung processes, deadlocks, or states where the process cannot make forward progress.

Do not configure liveness probes to directly check every external dependency such as databases, payment APIs, or DNS. If a dependency has a transient outage, liveness probes across all Pods may fail simultaneously and restart the entire fleet, increasing startup load or causing cascading failures. Use readiness probes or in-application dependency handling for those situations.

### Comparing Impacts

| Probe | Question answered | When it fails |
|---|---|---|
| Startup | Has the application finished starting up? | Restarts container if threshold is exceeded |
| Readiness | Should the container receive traffic right now? | Marks Pod NotReady; does not restart for this probe alone |
| Liveness | Is the process still alive and able to recover? | Restarts container if threshold is exceeded |

## 5. Configuring Sensible Probes

Example Deployment for an HTTP API with slow startup:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog
  namespace: shop
spec:
  replicas: 3
  selector:
    matchLabels:
      app: catalog
  template:
    metadata:
      labels:
        app: catalog
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: catalog
          image: registry.example.com/shop/catalog:2.4.1
          ports:
            - name: http
              containerPort: 8080
          startupProbe:
            httpGet:
              path: /health/startup
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 250m
              memory: 256Mi
            limits:
              cpu: "1"
              memory: 512Mi
~~~

With the startup probe in this example, the application gets up to roughly 300 seconds of consecutive failed checks before startup is treated as failed; actual elapsed time also depends on when probing starts and timeouts. Once startup succeeds, readiness and liveness probes begin.

The endpoints in the example must have distinct semantics:

- `/health/startup` returns success once critical initialization has completed.
- `/health/ready` returns success when the instance can accept requests.
- `/health/live` returns success when the process/event loop is responsive and not deadlocked.

Do not create an endpoint that unconditionally returns HTTP 200 if it does not reflect the intended state. Conversely, the liveness endpoint should not perform deep checks against every dependency, because a single dependency outage could restart the entire fleet.

### Probe Parameters

| Parameter | Meaning | Considerations |
|---|---|---|
| `initialDelaySeconds` | Wait before the first probe | Can be used without a startup probe; startup probes are usually clearer for slow-starting apps |
| `periodSeconds` | Interval between probes | Balance detection speed against overhead |
| `timeoutSeconds` | Maximum wait per probe | Must be long enough for the endpoint under expected load |
| `failureThreshold` | Consecutive failures before marking failed | Increase for brief spikes, but note slower detection |
| `successThreshold` | Consecutive successes to transition back to healthy | Must be 1 for liveness/startup; readiness may use a higher value |
| `terminationGracePeriodSeconds` | Time allowed for container shutdown after termination begins | Long enough for graceful shutdown, flushing data, and closing connections |

An HTTP probe succeeds on response status codes in the 200–399 range. A TCP probe succeeds if a connection can be opened to the port. An Exec probe succeeds if the command exits with code 0. Choose the probe type suited to your application; do not treat an open TCP port as sufficient proof that business requests can be processed.

## 6. Process and Application Configuration Causes

If the container exits with a non-zero exit code and probes did not trigger the restart, investigate the process first.

### Command, Args, and Entrypoint

Common errors:

- Command points to a file that does not exist in the image.
- Entrypoint shell script lacks execute permissions.
- Relative paths depend on the working directory.
- Environment arguments are missing or malformed.
- Shell form vs. exec form prevents `SIGTERM` from reaching the right process.
- The process finishes initialization and exits because it runs in one-shot mode while the Deployment expects a long-running server.

Inspect the Pod spec, image metadata, and startup logs. If debug commands are needed, prefer an ephemeral debug container or an approved compatible debug image; do not manually edit a running container's filesystem as a long-term fix.

### ConfigMap, Secret, and File Mounts

Applications may exit immediately when:

- Required environment variables are missing.
- Secret keys or ConfigMap keys do not exist.
- Configuration files contain syntax errors.
- Secrets expired or credentials rotated without the application reloading them.
- Mounted files have ownership/permissions incompatible with a non-root user.
- A volume mount shadows a directory containing default files inside the image.

Check Pod Events, `volumeMounts`, `env`/`envFrom`, and Secret/ConfigMap references. Never print Secret contents to terminals or logs during diagnosis; verify only key names, existence, and access permissions through secure procedures.

### Unready Dependencies

Applications may exit if a database, broker, DNS, or external API is unavailable at startup. Check whether the application retries with backoff or exits immediately. For long-running servers, transient dependency issues are generally better handled with bounded retries, timeouts, circuit breakers, and appropriate readiness rather than endless restarts.

If migrations or data bootstrapping must run only once, separate them into a Job or an init container with explicit conditions. Do not place one-shot tasks in the main Deployment process if process completion is expected behavior.

## 7. Memory and CPU Causes

### OOMKilled

A container may be terminated by the kernel when exceeding its memory limit. Kubernetes typically reports reason `OOMKilled` and exit code 137. Common causes include:

- Memory limit set lower than the actual working set under real load.
- Memory leaks or unbounded caches.
- Increased concurrency causing many requests to retain buffers/objects simultaneously.
- JVM/native memory, buffers, or off-heap memory not accounted for in sizing.
- Production datasets or payloads larger than test data.
- Multiple containers inside the same Pod competing for memory.

Check:

~~~bash
kubectl describe pod <pod-name> -n shop
kubectl top pod <pod-name> -n shop --containers
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{range .status.containerStatuses[*]}{.name}{" restarts="}{.restartCount}{" last="}{.lastState.terminated.reason}{" exit="}{.lastState.terminated.exitCode}{"\n"}{end}'
~~~

`kubectl top` relies on Metrics Server and provides near-real-time usage; it may not capture the peak memory spike right before an OOM. Use time-series metrics, container runtime metrics, node logs, and OOM events to identify usage peaks.

Do not blindly raise memory limits. Compare requests, limits, working set, node allocatable memory, and replica counts. If raising limits causes total memory requests/limits to exceed node capacity, the cluster may face pressure or evictions on other workloads.

### CPU Throttling and Probe Timeouts

An overly low CPU limit can cause the application to be throttled. Health endpoints may respond slower than `timeoutSeconds` even though the process is not hung. The result can be liveness failures and container restarts, adding further startup load while the application is starved of CPU.

Check CPU usage, throttled time, CPU requests/limits, and health endpoint latency. If the application needs CPU bursts or heavy startup computation, review requests/limits and node capacity. Do not raise probe timeouts excessively just to mask persistent CPU starvation.

## 8. Misconfigured Probes

Common mistakes:

- Probes start before the application finishes startup.
- Wrong HTTP path, or the endpoint only listens on `localhost` while kubelet probes the Pod IP.
- Probe port does not match the actual container port.
- `timeoutSeconds` is too short compared to latency under high load.
- `failureThreshold` is too low, letting brief spikes trigger restarts.
- Liveness checks a database or external API outside the cluster.
- Readiness always returns success even when the application is not ready.
- Health endpoints are protected by authentication or unexpected redirects.
- Probe TLS/protocol mismatches the listener configuration.
- Exec probe relies on a binary missing from a minimal image.

Kubelet executes probes from the node to the Pod via Kubernetes mechanisms; an endpoint bound only to loopback may be unreachable by the expected probe path. Check bind addresses and probe types.

### Recognizing Probe-Triggered Restarts

Pod Events may record messages similar to:

- `Liveness probe failed.`
- `Startup probe failed.`
- `Readiness probe failed.`
- `Container will be restarted.`

Readiness probe failures typically accompany a Pod `NotReady` status rather than container restarts. If the restart count increases, look for liveness/startup failures or independent process terminations.

Commands:

~~~bash
kubectl describe pod <pod-name> -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl logs <pod-name> -n shop -c catalog --previous --timestamps
~~~

Compare the timestamps of probe failures against `finishedAt` of the previous container. If the container exited before the probe failed, the process likely exited on its own or was killed by the system. If liveness/startup failures appear before termination, the probe was likely the direct trigger.

## 9. Decision-Tree Investigation

~~~mermaid
flowchart TD
    A[Container restart alert] --> B[Check Pod UID and restart count]
    B --> C{Same Pod UID, restart count increases?}
    C -->|No| D[Investigate Pod replacement: rollout, eviction, node loss]
    C -->|Yes| E[Inspect lastState, reason and exit code]
    E --> F{OOMKilled?}
    F -->|Yes| G[Review memory usage, limit, node pressure and leak]
    F -->|No| H{Startup or liveness probe failed?}
    H -->|Yes| I[Review endpoint, timing, timeout and probe semantics]
    H -->|No| J[Review previous logs, command, config and dependencies]
    G --> K[Apply targeted fix and verify rollout]
    I --> K
    J --> K
    D --> K
    K --> L[Check readiness, SLI and restart trend]
~~~

### Symptom-to-Investigation Matrix

| Symptom | Initial hypothesis | Evidence to look for |
|---|---|---|
| Restarts immediately after start | Command/config/permission error | Previous logs, exit code 1/126/127, Events |
| Restarts after a fixed startup window | Startup/liveness probe or timeout | Probe Events, startup duration, endpoint latency |
| Restarts as traffic increases | CPU throttling, OOM, deadlock, or dependency saturation | CPU/memory time series, p95/p99, thread/connection pools |
| Restarts simultaneously across many Pods | Shared dependency, config/secret rollout, or node pressure | Event timeline, deployment revision, dependency metrics |
| Restarts on only one node | Node/runtime/kernel/disk/memory pressure | Node conditions, kubelet/runtime logs, and node events |
| Readiness fails but restart count does not increase | Application is not ready to receive traffic | Readiness endpoint, dependencies, and queues |
| Exit 137 and `OOMKilled` | Exceeded memory limit or OOM | Last state, peak container memory, node memory |
| Exit 143 during rollout | `SIGTERM` during Pod replacement | Deployment revision, rollout events, shutdown logs |

## 10. Safe Recovery Measures

Once you have an evidence-backed hypothesis, select the smallest verifiable change.

### If the Error Is in the Application or Configuration

- Fix command/args, entrypoint, or permissions in the image.
- Fix ConfigMap or Secret keys/formats via secure secret-management workflows.
- Adjust retries, timeouts, and startup behavior to tolerate slow-starting dependencies.
- Move one-shot tasks into a Job or init container if appropriate.
- Build a new image and deploy through the pipeline/GitOps.

### If the Error Is in Probes

- Add a startup probe for slow-starting applications.
- Fix the path, port, scheme, or bind address.
- Tune `timeoutSeconds`/`periodSeconds`/`failureThreshold` based on observed latency.
- Separate readiness semantics from liveness semantics.
- Remove external dependencies from the liveness endpoint.
- Test endpoints from both kubelet's perspective and the Pod network.

### If the Error Is Resource-Related

- Adjust CPU/memory requests and limits based on measurements.
- Reduce memory footprint or concurrency if the application exceeds capacity.
- Increase node capacity or change instance types if nodes lack resources.
- Optimize connection pools, queues, and database queries.
- Maintain headroom so rollouts and scale-ups do not push all Pods into throttling or OOM together.

### If the Error Occurs on Only One Node

- Check Node `Ready`, `MemoryPressure`, `DiskPressure`, and `PIDPressure`.
- Check kubelet, container runtime, disk, and networking.
- Cordon the node if evidence shows the node is causing spreading failures and the cluster has remaining capacity.
- Drain according to PDBs and runbooks before repairing or replacing the node.
- Verify Pods run stably on other nodes before uncordoning the repaired node.

Do not bulk-delete Pods or scale up replicas before understanding the cause. If the issue lies in a shared database or common config, adding replicas can overload the dependency further.

## 11. Verifying Rollouts and Confirming After Fixes

After updating the Deployment:

~~~bash
kubectl apply -f catalog-deployment.yaml
kubectl rollout status deployment/catalog -n shop --timeout=5m
kubectl get pods -n shop -l app=catalog -o wide
kubectl get deployment catalog -n shop
kubectl get events -n shop --sort-by=.lastTimestamp
~~~

Verify:

- `Available` replicas reach the desired count.
- New Pods are `Ready` and the Service has proper endpoints.
- Restart counts stop increasing over the observation window.
- Logs no longer show startup exceptions or probe timeouts.
- CPU/memory usage stays within expected bounds with no OOMs.
- Latency/error rate and request success return to SLOs.
- Dependencies are not overloaded by retries or scale-out.

A successful rollout only proves the Deployment controller met rollout conditions under its current strategy and state. It does not replace business-level checks or observing long enough to catch recurring restarts.

If a new release introduces errors, you can roll back:

~~~bash
kubectl rollout history deployment/catalog -n shop
kubectl rollout undo deployment/catalog -n shop
kubectl rollout status deployment/catalog -n shop --timeout=5m
~~~

If a GitOps controller is the authoritative source of declarations, revert the version in the deployment repository so the controller does not reconcile over a direct `kubectl` rollback. Rolling back an image/manifest does not automatically roll back database migrations or external state. For schema, secret, and data changes, verify backward compatibility before rolling back.

## 12. Graceful Shutdown and Restart Loops

When kubelet stops a container, the runtime typically sends `SIGTERM` and waits until the termination grace period expires before force-killing. Applications should:

- Catch `SIGTERM` and stop accepting new requests.
- Allow in-flight requests to finish within a bounded window.
- Stop consumers or stop fetching new messages.
- Flush required logs/metrics and close connections.
- Exit before `terminationGracePeriodSeconds` expires.

Readiness can transition to false when shutdown begins so Services stop sending new traffic. Liveness should not repeatedly trigger failures during intentional shutdown. If the process ignores `SIGTERM`, the Pod may terminate with exit 137 after the grace period; distinguish that situation from `OOMKilled`.

A slow-starting application, overly sensitive probes, or unready dependencies can create a restart loop. Every restart leaves caches cold, triggers connection bursts, and prolongs recovery time. Avoid triggering liveness restarts when an application is merely experiencing temporary overload; readiness and overload control are usually more appropriate.

## 13. Reference Commands

~~~bash
# Pod, container, and node placement
kubectl get pods -n shop -o wide
kubectl get pod <pod-name> -n shop -o yaml
kubectl describe pod <pod-name> -n shop

# Logs
kubectl logs <pod-name> -n shop -c catalog --previous --timestamps
kubectl logs <pod-name> -n shop -c catalog --since=30m

# Events and rollout
kubectl get events -n shop --sort-by=.lastTimestamp
kubectl rollout status deployment/catalog -n shop
kubectl rollout history deployment/catalog -n shop

# Resources
kubectl top pod <pod-name> -n shop --containers
kubectl top nodes
kubectl describe node <node-name>

# Probe and container state in manifest
kubectl get deployment catalog -n shop -o yaml
kubectl get pod <pod-name> -n shop \
  -o jsonpath='{.status.containerStatuses}'
~~~

`top` commands require Metrics Server. Events have finite retention; centralized logs and time-series metrics are essential when incidents occurred longer ago than Event or node container-log retention windows.

## 14. Common Misconceptions

**`CrashLoopBackOff` is the root cause.** It is a backoff state after repeated container exits. Look for termination reasons, exit codes, logs, and Events.

**Readiness failures restart containers.** Readiness only governs traffic eligibility; liveness/startup failures or process exits lead to restarts.

**Exit code 137 is always OOM.** 137 typically corresponds to `SIGKILL`; verify the `OOMKilled` reason and events.

**Increasing `failureThreshold` always fixes probes.** A higher threshold only delays failure detection. If the endpoint is broken or the process is deadlocked, fix the underlying cause.

**Liveness should check every dependency.** A dependency outage can restart all Pods simultaneously. Liveness should check whether the process itself can still make progress.

**Deleting the Pod resolves `CrashLoopBackOff`.** New Pods will repeat the failure unless the image, config, dependency, or probe is fixed.

**Pod phase `Running` means the application is healthy.** Containers can be restarting, the Pod can be `NotReady`, or the Service may have no endpoints even while phase is `Running`.

**Rollout success means the business service has recovered.** Verify SLIs/SLOs, live traffic, and actual transactions.

## 15. Incident Troubleshooting Checklist

When containers restart repeatedly, check in order:

1. Record namespace, Pod name, Pod UID, container name, and start time.
2. Distinguish container restarts from Pod replacements.
3. Inspect restart count, current state, and `lastState.terminated`.
4. Read current logs and logs from the previous run.
5. Read Pod Events, especially probe failures, OOMs, mounts, and scheduling.
6. Identify which startup/readiness/liveness probe is failing.
7. Check command, args, image, ConfigMaps, Secrets, volumes, and permissions.
8. Check dependencies, DNS, networking, and databases.
9. Check CPU throttling, peak memory, `OOMKilled`, and node pressure.
10. Compare other Pods on the same revision and across nodes to determine scope.
11. Apply a targeted change or roll back the release if needed.
12. Monitor rollout status, restart trend, readiness, latency, and error rates after recovery.

## 16. Operational Principles

- **Start from evidence:** inspect last termination state, exit code, previous logs, and Events before making changes.
- **Separate probe roles:** startup protects initialization; readiness controls traffic; liveness triggers restarts.
- **Keep liveness simple:** check that the process can recover without depending on all external services.
- **Design startup appropriately:** use a startup probe when startup is long or variable.
- **Base readiness on serving capability:** do not accept traffic before the instance is ready.
- **Measure resources over time:** use historical metrics to catch OOMs, throttling, and saturation.
- **Handle dependencies with backoff:** use timeouts, bounded retries, and circuit breakers to prevent restart storms.
- **Shut down gracefully:** handle `SIGTERM`, drain requests, and close connections before the grace period expires.
- **Make targeted changes:** fix the exact image, config, probe, or resource issue; avoid mass restarts before understanding the cause.
- **Verify post-recovery:** rollout status, readiness, restart trends, and SLIs/SLOs must stabilize.

Repeated application restarts indicate that either the process cannot stay running or Kubernetes is actively restarting it after failed health checks. By distinguishing container restarts from Pod replacements, reading logs from the previous run, checking termination reasons, and understanding the distinct effects of startup, readiness, and liveness probes, operators can pinpoint the true cause. Sustainable recovery requires fixing the process, configuration, dependencies, probes, or capacity based on evidence, and then verifying both Kubernetes state and user-facing behavior.
