# Safe Application Deployment and Update Lifecycle

## Standalone Healthchecks Do Not Inherently Replace Containers or Restart Applications

A healthcheck indicates whether the application inside a container is passing a defined check. In Docker, healthchecks update a container's status to **starting**, **healthy**, or **unhealthy** and store recent probe results. This mechanism by itself does not replace containers, restart the main process, or automatically restart a container merely because its status transitions to unhealthy.

The key distinction is between **process state** and **health state**. A container can remain running because its main process is still alive, while healthchecks fail consecutively and the status becomes unhealthy. Docker Engine records that signal for operators, monitoring systems, or orchestrators to act on. Achieving recovery actions—such as restarting, recreating, shifting traffic, or rolling back—requires configuring another mechanism responsible for executing those actions.

In the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners explore how containers package and isolate applications via images, layers, runtimes, namespaces, and cgroups, while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. Understanding healthcheck's proper role enables safe deployment design: measuring application health, catching failures early, and executing recovery at the right control layer.

### 1. What does a healthcheck measure?

A healthcheck is a periodic check executed by the container runtime according to image or container configuration. The check command runs inside the container environment and returns an exit code to report the outcome:

| Exit code | Meaning |
|---|---|
| 0 | Probe succeeded; container is considered healthy after passing |
| 1 | Probe failed |
| 2 | Reserved value; should not be used as a regular probe result |

When a container first starts and lacks sufficient results, its health state is **starting**. After a successful probe, the state becomes **healthy**. After consecutive failures matching the configured retries count, the state becomes **unhealthy**. A subsequent passing probe can move the state back to healthy; health status is not a permanently terminal state.

A healthcheck can test:

- Whether the app responds on an internal endpoint.
- Whether a local socket accepts connections.
- Whether an auxiliary process or worker answers a simple check.
- Whether a minimal read/write check on an app component works.
- Whether initialization is complete and the app is ready to serve requests.

Probes should reflect the signal worth observing. Checking an open TCP port only proves a process is listening; it does not guarantee the app processes requests successfully or that required dependencies are ready.

### 2. Distinguishing process state and health state

Docker tracks the container's main process and healthchecks as two separate signals:

| Process/container state | Health state | Interpretation |
|---|---|---|
| running | starting | Main process is running; healthcheck lacks enough data or is in startup period |
| running | healthy | Main process is running and the latest probe passed |
| running | unhealthy | Main process is still running but probe failed enough times |
| exited | Last healthy/unhealthy/starting | Main process terminated; last health state may remain in metadata |
| restarting | Health state may reset after new start | Runtime is restarting process/container per policy after exit or external control |

For example, a deadlocked web server may keep PID 1 alive without exiting. Docker reports the container running, while the healthcheck fails to get an endpoint response and becomes unhealthy after retries. Because the main process has not exited, Docker's restart policy does not trigger on health state alone.

Conversely, the main process can exit with code 1 even though the previous healthcheck succeeded. The container transitions to exited; the restart policy may restart the container depending on configuration. The restart trigger is process termination, not the earlier healthcheck.

### 3. Healthchecks do not replace containers

A failing healthcheck does not cause Docker to create a new container. A healthcheck does not:

- Delete the old container.
- Create a new container from an image.
- Modify the image or writable layer.
- Automatically re-run the entrypoint or PID 1 process.
- Automatically change configuration, mounts, networks, or resource limits.
- Automatically shift traffic to another replica.

Docker Engine records the unhealthy status and emits a health status event. Monitoring can alert; an external controller may decide to restart or recreate; however, that action belongs to the controller, not the probe itself.

This is intentional. A probe may fail briefly due to slow dependencies, CPU throttling, or flaky networks. If every failing probe automatically replaced containers, systems could enter restart loops, amplify load, or disrupt service during transient hiccups.

### 4. Restart policies handle process exits, not health status

Docker restart policies govern how the daemon handles containers when the main process exits. Common policies:

| Policy | General behavior |
|---|---|
| no | Do not auto-restart the container when the process exits |
| on-failure | Restart when process exits with non-zero code; retry limit may be set |
| always | Restart when container stops, subject to daemon rules and manual stops |
| unless-stopped | Like always, but remains stopped if explicitly stopped by an operator |

Example:

~~~bash
docker run -d --name api --restart unless-stopped example/api:1.0
~~~

If the main process stays alive while healthcheck reports unhealthy, the restart policy has no process exit to react to. The container remains running and its health state remains unhealthy.

Inspect restart policy and status:

~~~bash
docker inspect --format \
  'Status={{.State.Status}} Exit={{.State.ExitCode}} OOM={{.State.OOMKilled}} Restarts={{.RestartCount}} Policy={{.HostConfig.RestartPolicy.Name}}' \
  api
~~~

If restarting unhealthy containers is required, a controller or automation must monitor health status and explicitly invoke the appropriate action. Do not describe restart policies as automatically restarting on healthchecks.

### 5. Configuring HEALTHCHECK in a Dockerfile

Dockerfiles support the HEALTHCHECK instruction to declare the probe command and parameters:

~~~dockerfile
FROM example/runtime:1.0
WORKDIR /app
COPY server /app/server
COPY healthcheck /app/healthcheck
RUN chmod 0755 /app/server /app/healthcheck

ENTRYPOINT ["/app/server"]
HEALTHCHECK --interval=30s --timeout=3s --start-period=20s --retries=3 CMD ["/app/healthcheck"]
~~~

This example assumes the image includes /app/healthcheck and that executable tests the app via an internal interface. The healthcheck command must exist, be executable, and match the image's architecture/runtime. Do not use this example if the binary is not packaged into the image.

Key parameters:

| Parameter | Effect |
|---|---|
| --interval | Duration between periodic checks |
| --timeout | Maximum time for one probe before marking it failed |
| --start-period | Startup grace period allowing initialization time |
| --retries | Consecutive failures before transitioning health state to unhealthy |
| CMD | Command executing the probe |
| NONE | Disables any healthcheck inherited from a base image if needed |

Example disabling an inherited healthcheck:

~~~dockerfile
HEALTHCHECK NONE
~~~

Only one HEALTHCHECK instruction takes effect for an image; later instructions override earlier ones. Check the final image after multi-stage builds or when inheriting base images that already define healthchecks.

### 6. CMD and CMD-SHELL

In Docker Compose, healthcheck commands can use exec form or shell form:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD", "/app/healthcheck"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 20s
~~~

CMD runs the executable and arguments directly. This suits probe binaries baked into the image without requiring a shell.

If a shell expression is needed, use CMD-SHELL:

~~~yaml
services:
  api:
    image: example/api:1.0
    healthcheck:
      test: ["CMD-SHELL", "wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1"]
~~~

CMD-SHELL requires the corresponding shell inside the image. Do not use shell form on distroless images lacking a shell. Likewise, do not assume wget/curl exist; verify packages or use an application-provided healthcheck binary.

In Dockerfiles, HEALTHCHECK CMD supports shell form or JSON exec form. Choose the form matching your probe and image capabilities.

### 7. Meaning of interval, timeout, retries, and start_period

Parameters must match the application's startup duration and response profile:

- **interval:** too short adds probe load and risks false alarms from minor jitter; too long delays incident detection.
- **timeout:** should suffice for normal probes without letting a hung check tie up resources too long.
- **retries:** should filter out transient glitches; too low causes false unhealthy flaps, too high slows detection.
- **start_period:** accommodates apps needing time to load config, warm caches, open connections, or run migrations before ready.

For example, an API taking around 15 seconds to initialize might use a 30s start_period, 10s interval, 2s timeout, and 3 retries. This is only a starting point; measure actual startup duration and latency under load.

During start_period, initial failures do not count toward retries. Once a probe succeeds within this period, subsequent failures count normally. Start period is not a fixed sleep before healthchecks begin; probes can still execute during that window.

### 8. Designing probes that reflect the right health type

No single healthcheck fits every purpose. Clarify what the probe needs to measure:

| Check type | Question | Example |
|---|---|---|
| Liveness/process responsiveness | Is the app still responsive internally or deadlocked? | Lightweight endpoint checking event loop or main workers |
| Readiness | Is the app ready to accept traffic? | Check initialization done and required config loaded |
| Dependency health | Are dependent components reachable? | Verify database or queue connectivity |
| Deep health | Does a critical functional path work? | Bounded test operation on dependencies and response handling |

Docker HEALTHCHECK records only one health outcome per container; it does not offer full readiness/liveness semantics like Kubernetes. If a single probe depends on the database for all checks, slow databases can flip all API containers unhealthy simultaneously even though API processes remain alive and able to serve some requests.

For checks deciding whether a process is alive, prefer fast, local checks with minimal dependencies. For readiness, check traffic readiness and mandatory dependencies. Do not lump every optional dependency into one probe if doing so marks the app unhealthy while it can still serve most functions.

### 9. Probes should be lightweight, bounded, and side-effect-free

Healthchecks run repeatedly throughout a container's lifetime. Therefore, probe commands should:

- Finish quickly with clear timeouts.
- Consume low CPU, memory, and I/O.
- Never write business data or mutate system state.
- Never leave uncleaned resources like records, files, or queue messages.
- Never run migrations, repairs, or recovery actions inside each probe.
- Never print tokens, passwords, connection strings, or sensitive responses.
- Return clear exit codes and concise diagnostic output.

Docker stores recent healthcheck outputs in the health log and caps output size per check. Keep output short, diagnostic, and secret-free.

If a probe calls an HTTP endpoint, design that endpoint specifically for health. Avoid business endpoints with side effects or long execution times. If a probe runs SQL, prefer small, time-bounded read-only queries.

### 10. Healthchecks and startup dependencies in Docker Compose

Compose can use health status to order startup of dependent services:

~~~yaml
services:
  database:
    image: postgres:16
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U app"]
      interval: 5s
      timeout: 3s
      retries: 10
      start_period: 15s

  api:
    image: example/api:1.0
    depends_on:
      database:
        condition: service_healthy
~~~

Here, Compose waits for database to become healthy before starting api per declared dependencies. This prevents the API from starting too early while the database is still unready.

The service_healthy condition primarily governs startup coordination. If the database turns unhealthy after both services are running, Compose does not automatically restart the API, recreate the database, or shift traffic. Separate monitoring and recovery mechanisms are needed for runtime failures.

The command:

~~~bash
docker compose up --wait
~~~

can wait for services to reach running/healthy states depending on configuration and Compose version support. Waiting for health results does not turn healthchecks into an automatic container-restarting controller.

### 11. Observing health state with Docker

Inspect overall status:

~~~bash
docker ps
docker ps --filter health=unhealthy
~~~

A running but unhealthy container displays a status like Up ... (unhealthy). Inspect details:

~~~bash
docker inspect --format \
  'Status={{.State.Status}} Running={{.State.Running}} Health={{if .State.Health}}{{.State.Health.Status}}{{else}}not-configured{{end}}' \
  api
~~~

Read probe history:

~~~bash
docker inspect --format \
  '{{if .State.Health}}{{range .State.Health.Log}}{{printf "Start=%s End=%s Exit=%d Output=%s\n" .Start .End .ExitCode .Output}}{{end}}{{end}}' \
  api
~~~

Health logs reveal whether probes failed due to timeouts, missing executables, bad HTTP statuses, or connection errors. If a container lacks a healthcheck, State.Health may be absent; handle that case in templates/scripts.

Watch events:

~~~bash
docker events --filter container=api --filter event=health_status
~~~

Events show when health status changed. They are not an infinite history; event streams must be collected and stored in monitoring systems for long-term investigations.

### 12. Healthcheck unhealthy while container remains running

This scenario often causes confusion:

1. PID 1 keeps running.
2. Docker Engine still records container state as running.
3. Healthcheck fails the configured consecutive times.
4. Health state changes to unhealthy.
5. Docker emits a health status event and displays unhealthy.
6. No restart occurs solely because health status changed.

Example check:

~~~bash
docker inspect --format \
  'Running={{.State.Running}} Exit={{.State.ExitCode}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}' \
  api
~~~

Output may show Running=true, Health=unhealthy, and an unchanged RestartCount. This is not a contradiction; process state and health state are independent signals.

When encountering this, check health logs, app logs, resource metrics, and dependencies. Determine whether the app is deadlocked, a dependency is slow, the probe is misconfigured, or the health endpoint is outdated. Do not restart immediately before understanding impact, especially if the container holds data or active tasks.

### 13. When to restart, recreate, or replace containers?

Health state provides evidence for decisions, while recovery actions depend on root cause:

| Scenario | Possible appropriate action |
|---|---|
| Probe fails due to wrong health endpoint or missing tool | Fix probe/image and deploy new config |
| Temporary dependency outage where app self-recovers | Monitor and retry at app layer; restart not always needed |
| Main process exited | Restart policy or orchestrator can restart container |
| Process alive but permanently deadlocked | Controller can restart after verification with retry limits |
| New image or config needs rollout | Recreate container from new image/config via rollout workflow |
| One unhealthy replica in a multi-replica group | Mark unready, replace replica, or roll out per orchestration policy |

**Restart** usually preserves the container object and re-runs the process per runtime rules. **Recreate** creates a new container object, typically from a chosen image and configuration, changing container ID, writable layer, and runtime state. **Replace/rollout** is an orchestrator or deployment system action replacing instances according to policy.

Healthchecks themselves do not choose any of these actions. Clear policies are required to prevent restarting containers merely because an external dependency is having an outage.

### 14. Orchestrators use health signals in their own ways

Orchestration platforms implement their own controllers with semantics distinct from Docker Engine:

| Platform/mechanism | Effect of probe/health |
|---|---|
| Docker Engine HEALTHCHECK | Updates container health state; does not auto-restart solely for unhealthy |
| Docker Compose depends_on service_healthy | Uses health status to gate startup of dependent services |
| Kubernetes readiness probe | Marks Pod unready for traffic; does not restart container solely on readiness failure |
| Kubernetes liveness probe | After threshold failures, kubelet restarts container per Pod policy |
| Kubernetes startup probe | Allows slow app startup; if exceeded, kubelet restarts container |
| External controller/monitor | May restart, recreate, scale, or shift traffic if explicitly configured |

In Kubernetes, readiness and liveness serve distinct goals. Failing readiness typically removes the Pod from traffic endpoints, whereas failing liveness can restart the container. The Pod object usually persists; kubelet restarts the container inside the Pod per policy. Do not equate Kubernetes liveness probes with Docker HEALTHCHECK.

If using Docker Swarm or another platform, read the semantics of your exact controller/version. Do not infer restart behavior from the Dockerfile healthcheck field name.

### 15. Designing healthchecks for Java applications

A Java application can expose an internal health endpoint, such as /actuator/health if using Spring Boot Actuator appropriately configured. Probes should hit a dedicated health endpoint rather than business endpoints with side effects.

Compose example when curl is in the image:

~~~yaml
services:
  java-api:
    image: example/java-api:1.0
    healthcheck:
      test: ["CMD", "curl", "--fail", "--silent", "--show-error", "http://127.0.0.1:8080/actuator/health"]
      interval: 30s
      timeout: 3s
      retries: 3
      start_period: 40s
~~~

Use this only when curl is packaged in the image, the endpoint is genuinely enabled and bound to an address reachable from inside the container, and it does not require authentication beyond the probe's capabilities. For minimal images, use a small healthcheck binary or app-provided probe mechanism; installing curl into production images is unnecessary.

For Spring Boot, distinguish liveness and readiness groups when configuring Actuator probes. Avoid placing optional dependencies in the liveness endpoint, lest database jitter mark every instance unalive. Readiness can reflect traffic-serving capability; liveness should reflect whether the app can keep making progress internally.

### 16. Causes of false healthcheck failures

| Cause | Symptom | Resolution |
|---|---|---|
| Probe targets wrong port/path | Connection refused or 404 | Cross-check internal port, context path, and endpoint |
| Probe tool missing in image | Exit 127 or executable not found | Use available binary or package required probe |
| Timeout too short | Probe fails under high system load | Measure latency and add timeout headroom |
| Start period too short | App marked unhealthy during startup | Measure init duration and increase grace period |
| Endpoint requires auth without probe credentials | HTTP 401/403 | Expose proper internal health endpoint; avoid hardcoding secrets |
| Probe depends on external services | Many containers flip unhealthy when dependency fails | Decouple liveness from dependencies/readiness |
| Probe too heavy | Probe spikes CPU/I/O and causes cascading failures | Reduce cost, frequency, and check depth |
| Container DNS/network unready | Resolution or connect errors | Verify namespace, service names, and startup timing |
| Probe script has CRLF or wrong permissions | exec format error or permission denied | Check shebang, line endings, and executable bit |

When many containers turn unhealthy together, inspect shared dependencies, host resource pressure, and networking before mass-restarting. Correlated events usually indicate a common cause rather than independent process failures.

### 17. Building a controlled recovery controller

If operational requirements call for restarting unhealthy containers, build an explicit control component:

1. Collect health status or events.
2. Confirm the state persists long enough, not just a single failure.
3. Check whether the container is still running or its process exited.
4. Correlate failures against logs, dependencies, and host metrics.
5. Enforce restart caps, backoff, and cooldowns.
6. Restart/recreate only if policy permits and disruption is tolerable.
7. Log the action, reason, container ID, and outcome.
8. Alert or halt rollout if recovery fails.

Controllers must not restart all replicas simultaneously. For multi-replica services, verify remaining capacity and act one instance at a time following a rolling strategy. If a shared dependency is down, mass restarts create load spikes that worsen outages.

Controllers must also handle deleted/recreated containers, changing IDs, dropped events, and daemon reconnects. Do not blindly monitor a fixed container name and issue restarts.

### 18. Healthchecks and the deployment lifecycle

Within the deployment lifecycle, health signals serve multiple checkpoints:

- **After container creation:** verify healthcheck config is attached to the new container.
- **During startup:** use start periods or dependency conditions to avoid premature evaluation.
- **After receiving traffic:** monitor health trends, probe errors, and app metrics.
- **During rollout:** wait for new replicas to reach readiness/healthy per orchestration rules before scaling down old replicas.
- **During rollback:** determine whether health failures belong to the new image, config, dependencies, or host.
- **During scaling:** ensure healthchecks do not cause excessive load as replicas scale up.

Docker HEALTHCHECK alone does not implement rolling updates or rollbacks. A deployment controller must manage replica counts, waits, failure thresholds, traffic routing, and replacement actions. Healthchecks merely supply one signal for the controller to evaluate.

### 19. Lab exercise: observing unhealthy without auto-restart

Create a test service whose healthcheck always fails while the main process continues running:

~~~bash
docker run -d --name health-lab \
  --health-cmd='exit 1' \
  --health-interval=5s \
  --health-timeout=2s \
  --health-retries=2 \
  alpine:3.20 sleep 600
~~~

After a few cycles, inspect status:

~~~bash
docker ps --filter name=health-lab
docker inspect --format \
  'Running={{.State.Running}} Health={{.State.Health.Status}} RestartCount={{.RestartCount}}' \
  health-lab
~~~

You will see the container remains running, health flips to unhealthy, and restart count does not increment merely from healthcheck failure. Inspect probe history:

~~~bash
docker inspect --format \
  '{{range .State.Health.Log}}{{printf "Exit=%d Output=%s\n" .ExitCode .Output}}{{end}}' \
  health-lab
~~~

Clean up the lab:

~~~bash
docker rm -f health-lab
~~~

This lab demonstrates the independence of health state and process state. Run only in practice environments; never deploy such test containers in production.

### 20. Common misconceptions

| Misconception | Reality |
|---|---|
| When healthcheck fails, Docker auto-restarts the container | Docker Engine only updates health state; restart policies react to process exits |
| Unhealthy container means the process died | The main process may still be running normally at the runtime level |
| Running container means the app is healthy | The process may be alive yet deadlocked or failing to serve requests |
| Restart policy always handles unhealthy containers | Restart policies do not act while the process keeps running |
| Compose service_healthy monitors dependencies continuously | This condition mostly coordinates startup; it does not self-heal running services |
| Readiness and liveness are the same probe | Readiness governs traffic eligibility; liveness can trigger restarts in Kubernetes |
| Healthchecks can replace monitoring | Probes are just one signal; metrics, logs, traces, and alerts are needed for root cause |
| Deeper probes are always better | Heavy or overly coupled probes cause false positives and extra load |

### 21. Healthcheck design and operations checklist

- [ ] Clarify whether a probe measures liveness, readiness, or dependency health.
- [ ] Use commands/executables actually present in the image.
- [ ] Verify probe endpoints or actions have no side effects.
- [ ] Set interval, timeout, retries, and start_period from real measurements.
- [ ] Keep probes lightweight, fast, and bounded.
- [ ] Never print secrets or sensitive data in health output.
- [ ] Track health state separately from process state and exit codes.
- [ ] Use inspect to read State.Health and probe history.
- [ ] Do not expect Docker restart policies to act on unhealthy status.
- [ ] If remediation is needed, define controller, retry caps, backoff, and cooldowns.
- [ ] Do not mass-restart replicas when a shared dependency is down.
- [ ] Use Compose service_healthy for startup dependencies when suitable.
- [ ] Distinguish Docker HEALTHCHECK from Kubernetes readiness/liveness/startup probes.
- [ ] Include health trends in monitoring and deployment gates.
- [ ] Test probe failure, process exit, and dependency outage scenarios separately.

Healthchecks observe application health inside containers. They update health state and supply evidence for monitoring or controllers, but do not replace containers or restart the main process on probe failure. Docker restart policies handle process termination; Compose can use service_healthy to coordinate startup; Kubernetes and other orchestrators apply their own probe semantics. Separating these layers and designing bounded recovery controllers avoids restart loops, reduces disruption, and puts health signals to proper use across the deployment lifecycle.
