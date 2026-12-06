# Declaring HEALTHCHECK and the Limits of Health Status

In the **Writing Dockerfiles and Startup Configuration** chapter, the **HEALTHCHECK** instruction declares how Docker periodically checks the condition of a container. Check results are recorded by Docker as the container's health status so operators and orchestration systems can observe it.

For the **DEVOPS_CONTAINERIZATION_FUNDAMENTALS** module, learners need to understand how containers package and isolate applications through images, layers, runtimes, namespaces, and cgroups; while practicing building, distributing, and running images, managing networking, storage, resources, security, and the deployment lifecycle. This lesson focuses on how to declare appropriate health checks, interpret health status, and understand the limitations of this signal when assessing an application's ability to serve traffic.

After this lesson, learners will be able to:

- Explain the purpose and syntax of **HEALTHCHECK** in a Dockerfile.
- Distinguish container **running** status from **healthy** or **unhealthy** health status.
- Configure check interval, timeout, start period, and failure retries.
- Write health check commands suited to the application's runtime and endpoints.
- Inspect health status and check history using the Docker CLI and `docker inspect`.
- Distinguish Docker health checks from orchestrator readiness, liveness, and startup probes.
- Avoid treating a health check as a guarantee that the application is always ready, secure, or error-free.

## 1. What problem does HEALTHCHECK solve?

A container in the **running** state indicates that its main process is still alive from Docker's perspective. That state alone is not enough to conclude that the application inside can actually serve requests.

Examples:

- A web server is still running yet no longer responds to HTTP requests.
- An application finished starting yet has not connected to its database.
- The main process remains alive while worker threads are deadlocked.
- The application returns errors for every request even though PID 1 has not exited.
- A service depending on configuration or resources has entered a broken state.

The **HEALTHCHECK** instruction lets an image specify a periodic check. Docker runs the check command inside the container and interprets its exit code to update the health status.

A health check typically verifies a meaningful application condition, such as:

- An internal HTTP endpoint returns a success status code.
- The process can execute a lightweight check against a core component.
- A local socket or service responds.
- A worker can complete a small sanity check.

A health check should be fast, time-bounded, and lightweight. It is a periodic operational signal, not absolute proof that every application feature works.

## 2. HEALTHCHECK syntax in a Dockerfile

General syntax:

~~~dockerfile
HEALTHCHECK [OPTIONS] CMD command
~~~

Or disable a health check inherited from a base image:

~~~dockerfile
HEALTHCHECK NONE
~~~

Components:

- **HEALTHCHECK** declares a health check for the image.
- **OPTIONS** configure timing and retry thresholds.
- **CMD** specifies the program and parameters executed inside the container.
- **NONE** disables any health check inherited from the base image.

A Dockerfile has only one effective HEALTHCHECK instruction. If multiple HEALTHCHECK instructions appear, the last one overrides previous configurations.

Simple example:

~~~dockerfile
FROM nginx:alpine
HEALTHCHECK CMD wget -q -O /dev/null http://127.0.0.1/
~~~

The `wget` command sends a request to the web server inside the same container. If the request succeeds and exits with 0, the check passes. If the command returns a non-zero exit code, the check fails.

The check command executes inside the container, so the required executable and libraries must exist inside the image. You cannot assume every image includes `curl`, `wget`, a shell, or admin utilities.

## 3. Health states

Docker tracks health status separately from container lifecycle state. The main health states are:

| Health status | Meaning |
|---|---|
| **starting** | Container is waiting for its first passing check or is still within the configured start period |
| **healthy** | The most recent check succeeded |
| **unhealthy** | Consecutive check failures have reached the retries threshold |

When a container with HEALTHCHECK starts running, its initial health status is **starting**. Once a check succeeds, the status transitions to **healthy**. If subsequent checks fail consecutively enough times to hit the configured threshold, the status becomes **unhealthy**.

A single failed check does not immediately mark the container unhealthy unless the failure streak reaches the threshold. A single passing check returns the status to healthy and resets the failure streak.

~~~mermaid
stateDiagram-v2
    [*] --> starting
    starting --> healthy: Check passes
    starting --> unhealthy: Retries failures reached
    healthy --> unhealthy: Consecutive retries failures reached
    unhealthy --> healthy: Single check passes
~~~

This diagram shows the basic state transitions. Containers can stop or restart due to separate lifecycle events; health status does not replace `running`, `exited`, or `restarting` states.

### Check command exit codes

Docker interprets health check exit codes as follows:

- **0**: check succeeded.
- **1**: check failed.
- **2**: reserved code, do not use for health checks.

The check command must return an accurate exit code. If a script always exits 0 even when the request failed, Docker marks the check as passing and health status fails to reflect the error.

## 4. Timing and retry options

HEALTHCHECK supports these key options:

| Option | Meaning | Default value |
|---|---|---|
| **--interval** | Time between checks | 30 seconds |
| **--timeout** | Maximum duration for a single check | 30 seconds |
| **--start-period** | Initial grace window allowing the app to start before failures count toward retries | 0 seconds |
| **--start-interval** | Interval between checks during the start period | 5 seconds on supporting engines |
| **--retries** | Consecutive failures required to transition to unhealthy | 3 |

Example:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 CMD wget -q -O /dev/null http://127.0.0.1/health
~~~

Meaning:

- Docker checks every 30 seconds.
- Each check has at most 5 seconds to complete.
- During the first 20 seconds, failures follow start-period rules.
- After the startup window, three consecutive failures transition the container to unhealthy.

Timing values must be long enough to match actual startup characteristics and load. Too short a timeout can trigger false negatives/positives under load; too short an interval increases check traffic and overhead.

### Start period is not a fixed sleep window

**--start-period** is meant for applications needing startup time. During this window, failed checks do not increment the retry failure streak. However, if a check succeeds during the start period, the container is considered started; any subsequent failures count normally, even if the start period timer has not elapsed yet.

Start period does not mean Docker skips running health checks during that window. Docker still executes checks while applying special failure counting rules.

**--start-interval** sets a custom check cadence during the start period on Docker Engine versions supporting this option. Confirm engine version support before relying on it in shared Dockerfiles across environments.

## 5. CMD and CMD-SHELL in health checks

In a Dockerfile, HEALTHCHECK's **CMD** supports either shell form or exec form:

- **Shell form**: command executes via the image's default shell, allowing pipes, shell variables, conditional operators, and shell expressions.
- **Exec form**: program is called directly with its arguments, without automatically invoking a shell.

Exec-form example:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
~~~

Python calls the local endpoint. If the connection fails or the server returns an HTTP error, the program raises an exception and exits non-zero.

Shell-form example:

~~~dockerfile
HEALTHCHECK --interval=30s --timeout=3s CMD wget -q -O /dev/null http://127.0.0.1:8080/health || exit 1
~~~

The shell handles the `||` operator. When `wget` fails, `exit 1` ensures the health check returns failure code 1.

**CMD-SHELL** is a notation commonly seen in Docker Compose health check configuration, such as the `test` field. In a Dockerfile, use `CMD` with shell form when shell expressions are needed.

If you write:

~~~dockerfile
HEALTHCHECK CMD ["wget", "-q", "-O", "/dev/null", "http://127.0.0.1/health"]
~~~

Docker calls `wget` directly. This avoids shell dependencies, though the executable must exist at the expected path.

For distroless or scratch images, never assume a shell or HTTP client is present. Include a tiny health check binary in the image, or rely on external monitoring suited to the application's architecture.

## 6. Designing meaningful health endpoints

A good health check reflects the condition operators care about. If the application exposes an HTTP endpoint, design it to be clear, lightweight, and side-effect free.

Example endpoint:

~~~text
GET /health
200 OK
~~~

The endpoint can confirm:

- The HTTP server is accepting requests.
- The event loop or request-handling threads remain responsive.
- A core internal component can pass a lightweight check.

However, the endpoint must not run heavy work on every invocation. If every health check runs large queries, full table scans, or fans out across many downstream services, the check itself adds load and can worsen outages.

### Local check vs. dependency check

Two common patterns exist:

1. **Process and local functionality check:** confirms the application is responsive and core components work.
2. **Dependency check:** confirms databases, brokers, or external services are reachable.

Checking dependencies can be useful, yet its blast radius requires care. If a shared database briefly drops connections, every application replica could turn unhealthy simultaneously even though the application processes are healthy. This can trigger unnecessary orchestration actions or make recovery harder.

Define clearly what purpose a health endpoint serves. Consider separating liveness and readiness endpoints at the application or orchestrator layer instead of overloading a single signal.

## 7. Example Dockerfile with HEALTHCHECK

Suppose a Python application exposes a `/health` endpoint on port 8080. The base image provides Python and the app is copied into `/app`.

~~~dockerfile
FROM python:3.12-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY . .

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=3s --start-period=15s --retries=3 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]

CMD ["python", "app.py"]
~~~

In this example:

- **FROM** selects the Python environment.
- **WORKDIR** sets the working directory.
- **COPY** and **RUN** prepare the application.
- **EXPOSE** documents the port the application expects to use.
- **HEALTHCHECK** periodically calls the internal endpoint.
- **CMD** launches the main application process.

The health check does not replace CMD. CMD starts the application; HEALTHCHECK is a separate periodic check managed by Docker.

The address `127.0.0.1` here is the loopback inside the container's network namespace. It tests the service inside the container itself, not reachability from the host or the Internet.

If the application listens on a different address or port, adjust the URL accordingly. If the application binds only to `127.0.0.1` while deployment requires accepting traffic over the container network interface, configure the application to listen on the right address before evaluating health.

## 8. Running containers and reading health status

Build the image:

~~~bash
docker build -t health-demo:1.0 .
~~~

Start the container:

~~~bash
docker run -d --name health-demo -p 8080:8080 health-demo:1.0
~~~

View container status:

~~~bash
docker ps
~~~

In the STATUS column, Docker may show `Up ... (health: starting)`, `Up ... (healthy)`, or `Up ... (unhealthy)`. This gives a quick combined view of lifecycle and health states.

Inspect health status alone:

~~~bash
docker inspect --format '{{.State.Health.Status}}' health-demo
~~~

Inspect full health details:

~~~bash
docker inspect --format '{{json .State.Health}}' health-demo
~~~

Health details include:

- **Status**: `starting`, `healthy`, or `unhealthy`.
- **FailingStreak**: current count of consecutive failures.
- **Log**: history of several recent checks, including start time, end time, exit code, and output.

Docker retains health check output for diagnostics. Output should be brief and never contain tokens, passwords, personal data, or sensitive secrets. Docker stores only a bounded output snippet per check; never use this field for general application logging.

Watch related events:

~~~bash
docker events --filter container=health-demo
~~~

When done checking:

~~~bash
docker logs health-demo
docker inspect health-demo
~~~

Health output and application logs serve distinct purposes. Health output shows how the check command behaved; application logs provide runtime operational context.

## 9. What are the limitations of HEALTHCHECK?

Health status is a signal produced by one specific check. It does not fully describe system quality or service availability.

### Healthy does not mean every feature works

A `/health` endpoint can return 200 while another business capability is broken. For instance, an API responds yet payment processing or report generation fails. The health check only verifies the conditions coded into that endpoint.

### Unhealthy does not automatically stop or restart a container

Docker records the `unhealthy` status, yet the HEALTHCHECK instruction alone does not stop the container, restart the main process, or fix application bugs.

Docker restart policies primarily react to the container process exiting. A container can stay `running` yet `unhealthy` indefinitely unless an external mechanism acts on that status.

If you want workloads automatically replaced or restarted based on health, configure appropriate behavior in your orchestrator or operational tooling. Never assume merely declaring HEALTHCHECK causes Docker to restart an unhealthy container.

### Healthy does not mean externally reachable

The health check calls `127.0.0.1` inside the container. It can pass even when:

- The port is not published to the host.
- Firewalls block external connections.
- DNS or a load balancer is misconfigured.
- Inter-service networking is broken.
- The application only binds an internal interface.

Therefore, verify networking, port mappings, DNS, TLS, and end-to-end client-to-service paths separately.

### A single check does not replace monitoring

HEALTHCHECK does not measure full latency, throughput, error rates, queue depth, CPU/memory pressure, or business correctness. Those metrics require dedicated metrics, logs, traces, and alerting systems.

Health checks can also suffer false positives or false negatives from timeouts, traffic spikes, transient DNS hiccups, or external dependencies. Tune interval, timeout, and retries appropriately to avoid status flapping.

## 10. Distinguishing health from readiness, liveness, and startup probes

Readiness, liveness, and startup are three concepts commonly used in container orchestration systems. They serve different purposes:

| Concept | Question answered | Action typically tied to the signal |
|---|---|---|
| Liveness | Is the process still functioning properly or deadlocked and needing a restart? | Restart the container or process per platform policy |
| Readiness | Is this instance currently ready to receive traffic? | Add or remove the instance from traffic-serving endpoints |
| Startup | Has the application finished its initial startup? | Delay liveness/readiness evaluation during startup |
| Docker HEALTHCHECK | What did the check command declared in the image return? | Docker updates health status; follow-up action depends on external tools |

Docker HEALTHCHECK provides a single general health status. It does not define three independent probes like Kubernetes.

In Kubernetes, readiness, liveness, and startup probes are configured separately in the Pod spec. Kubernetes does not automatically translate an image's Docker HEALTHCHECK instruction into those probes. When deploying to Kubernetes, declare appropriate probes in your manifests or platform config.

With Docker Compose, health status can be referenced in dependency conditions such as `depends_on: condition: service_healthy` to wait until a dependency is marked healthy before starting dependent services, depending on Compose version and settings. Even then, this does not turn HEALTHCHECK into full monitoring or guarantee the service stays healthy after startup.

## 11. Customizing health checks when running containers

The Docker CLI lets you configure health checks at container creation time, for example:

~~~bash
docker run -d \
  --name web \
  --health-cmd='wget -q -O /dev/null http://127.0.0.1/health' \
  --health-interval=20s \
  --health-timeout=4s \
  --health-start-period=15s \
  --health-retries=4 \
  nginx:alpine
~~~

CLI flags allow overriding the image's health check configuration for a specific container. This is useful when the same image runs in environments with different startup timings or verification needs.

To disable health checks at runtime:

~~~bash
docker run --no-healthcheck nginx:alpine
~~~

Do not use overrides to mask a broken health check or persistent application defect. If an image defines an unsuitable health check, fix the image definition or update deployment configuration deliberately and document why.

## 12. Designing reliable health checks

A useful health check follows these principles:

- **Test the right condition:** the endpoint or command reflects what operators actually want to observe.
- **Bound with a timeout:** never let a check hang indefinitely.
- **Minimal impact:** avoid heavy load, business writes, or long downstream dependency chains.
- **Appropriate start period:** give the application enough startup time without masking prolonged failures.
- **Sensible retries:** absorb brief network blips or transient load spikes.
- **No missing tools:** verify required executables and libraries exist in the final image.
- **Safe output:** never print secrets, tokens, or sensitive data.
- **Diagnosable:** logs and exit codes distinguish timeouts, connection errors, HTTP errors, and application errors.

If a health endpoint checks a database, use a lightweight operation with its own timeout. If the database fails, decide the intended policy: should the instance stop receiving traffic, keep serving database-independent endpoints, or be replaced? No single answer fits every architecture.

Avoid having a health check call its own public port through a load balancer. That can accidentally check another instance or create circular dependencies. Local checks should generally target loopback or a dedicated internal interface.

## 13. Lab: creating and observing health status

The following example uses a local HTTP endpoint. Assume the image includes Python and the application exposes `/health` on port 8080.

### Step 1: Add HEALTHCHECK to the Dockerfile

~~~dockerfile
FROM python:3.12-slim
WORKDIR /app
COPY . .
EXPOSE 8080
HEALTHCHECK --interval=10s --timeout=3s --start-period=15s --retries=2 CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health', timeout=2)"]
CMD ["python", "app.py"]
~~~

### Step 2: Build and run

~~~bash
docker build -t health-lab:1.0 .
docker run -d --name health-lab -p 8080:8080 health-lab:1.0
~~~

### Step 3: Observe status

~~~bash
docker ps
docker inspect --format '{{.State.Health.Status}}' health-lab
docker inspect --format '{{json .State.Health.Log}}' health-lab
~~~

Initially, the status may show **starting**. Once the endpoint returns success, status transitions to **healthy**.

### Step 4: Trigger a failing check

If the application provides a test endpoint to simulate errors, enable error mode and watch health status transition after enough failed checks. Do not intentionally kill the main process if the goal is observing the difference between `running` and `unhealthy`.

Inspect:

~~~bash
docker inspect --format '{{.State.Status}}' health-lab
docker inspect --format '{{.State.Health.Status}}' health-lab
docker ps
~~~

A container can remain in the **running** state while its health status is **unhealthy**. This is a core takeaway of this lesson.

### Step 5: Recover and clean up

Restore the endpoint to a healthy state and observe health status return to **healthy**. Afterward:

~~~bash
docker rm -f health-lab
~~~

## 14. Common misconceptions

**"Container running means the application is healthy."** Running only indicates the main process is alive. Health checks can report unhealthy when the application fails to respond properly.

**"An unhealthy container automatically restarts."** HEALTHCHECK only updates health status. Standard restart policies do not restart a container merely because its health status changed to unhealthy.

**"Healthy guarantees the application is reachable from the Internet."** Health checks usually run inside the container. They do not verify port publishing, firewalls, DNS, TLS, or load balancers.

**"One endpoint returning 200 proves the whole system is fine."** The endpoint only tests the conditions programmed into it. Other business functions may still be failing.

**"Start period means Docker stops running health checks."** Docker can still execute checks during this window; start period changes how failures are counted.

**"You can use curl in every image."** Minimal images may lack `curl`, `wget`, or a shell. Health check commands must use tools actually present inside the image.

**"Docker HEALTHCHECK equals Kubernetes probes."** HEALTHCHECK provides a single general health status. Kubernetes readiness, liveness, and startup probes must be declared separately.

**"The more frequent the health check, the better."** Too short an interval increases load and causes state flapping. Pick intervals based on response times and failure detection goals.

## 15. Check your understanding

Explain or work through the following scenarios:

1. A container has status **running** yet health status **unhealthy**. Do these two states contradict each other? Why or why not?
2. An application takes 45 seconds to start. How should you think about configuring **--start-period**, **--interval**, and **--retries**?
3. A health check returns exit code 1 once and then exit code 0 on the next run. How does health status change?
4. Why can a health endpoint checking a shared database cause multiple replicas to become unhealthy together when the database briefly loses connectivity?
5. HEALTHCHECK marks a container unhealthy, yet the container keeps running. Why doesn't Docker automatically restart the container based solely on this status?
6. A distroless image has no shell or `curl`. Propose a way to implement health checking without assuming those tools exist.
7. Why does a passing internal health check not prove external clients can connect through DNS and a load balancer?
8. When migrating an application from Docker Compose to Kubernetes, what must be done regarding readiness, liveness, and startup probes?

## 16. Key takeaways

- **HEALTHCHECK** declares a periodic check executed inside the container to update its health status.
- Health status values are **starting**, **healthy**, and **unhealthy**; they are independent of lifecycle states like **running** or **exited**.
- **--interval**, **--timeout**, **--start-period**, **--start-interval**, and **--retries** tune check cadence and failure counting.
- The check command must exist inside the image and exit 0 on success or 1 on failure; exit code 2 is reserved.
- HEALTHCHECK does not automatically stop or restart containers, publish ports, or guarantee all business functionality works.
- Readiness, liveness, and startup are distinct signals at the orchestration layer and must be configured per deployment platform.
- A good health check is lightweight, time-bounded, tests the intended target, avoids leaking sensitive data, and provides useful diagnostics on failure.
