# Choosing HTTP, TCP, Exec, or gRPC Probes for Your Application

## 1. Why Can a Running Application Still Be Unhealthy?

A container in the `Running` state only tells you its main process has not exited. That **does not guarantee the application is ready to serve**: a web server may still be initializing caches, a worker may be deadlocked, dependency connections may be failing, or a gRPC server may not have registered its services yet. Kubernetes needs a signal to decide **when to admit a Pod into traffic routing** and **when to restart an unrecoverable container**.

Kubernetes supports *probes* (health checks) at the **container** level. Every probe has two independent design choices:

1. **Check purpose:** `startupProbe`, `readinessProbe`, or `livenessProbe`.
2. **Check mechanism:** HTTP GET, TCP socket, command execution (`exec`), or gRPC health check.

Therefore, **"should I pick HTTP, TCP, exec, or gRPC?"** must be answered alongside **"is this for startup, readiness, or liveness?"** Choosing poorly not only misreports health, it can stall Deployment rollouts, leave Services without endpoints, or trigger endless container restarts.

This lesson belongs to the **Health and Lifecycle** chapter in the **DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES** module. Understanding probes connects directly to deploying, updating, monitoring, scheduling, networking, and troubleshooting Kubernetes workloads under **desired state** and **safe operation** principles.

After this lesson, you will be able to:

- Distinguish the effects of startup, readiness, and liveness on containers, Pods, Services, and Deployments.
- Choose the right check type for HTTP apps, TCP services, worker containers, or gRPC services.
- Configure sensible thresholds to minimize false alarms and avoid restart loops.
- Practice on a test cluster, observing readiness changes without container restarts.
- Diagnose probe failures using Events, Pod status, logs, listening ports, and network settings.

## 2. Choose the Purpose First: Startup, Readiness, or Liveness?

### 2.1. `startupProbe` — Has the Application Finished Starting Up?

`startupProbe` is meant for applications with long or variable initialization times, such as loading models, restoring state, or warming caches. **When a startup probe is configured, Kubernetes does not run liveness or readiness probes for that container until the startup probe succeeds.** If the startup probe fails consecutively up to `failureThreshold`, the kubelet terminates and restarts the container per its restart policy.

After its first success, the startup probe stops running for the rest of that container execution. From that point on, liveness and readiness evaluate normally. Do not use a startup probe for ongoing long-term request readiness checks.

### 2.2. `readinessProbe` — Should the Container Receive Traffic Right Now?

When a readiness probe fails, the container is marked **not Ready**, and the Pod can become `Ready=False`. For selector-based Services, this normally removes the Pod from **ready endpoints** receiving new Service traffic. Kubernetes **does not restart a container merely because readiness fails**.

Readiness fits temporary states such as warming up, overload, draining, or loss of request-serving ability. EndpointSlices expose finer fields such as `ready`, `serving`, and `terminating`; actual traffic flow also depends on Services, gateways, ingresses, topology, and routing policies.

In multi-container Pods, Pod readiness also depends on all relevant containers and any declared `readinessGates`. One unready helper container can keep the entire Pod unready.

### 2.3. `livenessProbe` — Can the Container Still Recover on Its Own?

`livenessProbe` checks whether the application process is operating properly enough to keep running or has entered a state requiring a restart. When liveness fails consecutively past its threshold, the kubelet **terminates the container** and applies restarts according to `restartPolicy`.

Liveness **should not hard-depend on external services** like databases, message brokers, or remote APIs if restarting the container cannot fix that dependency's outage. During a shared dependency outage, mass restarts can worsen the incident and cause a `CrashLoopBackOff` loop.

### 2.4. Comparing Outcomes

| Mechanism | Question Checked | When Failures Hit Threshold | Suitable Example |
| --- | --- | --- | --- |
| `startupProbe` | Has initialization finished? | Container terminated, restarted per policy | Java app needing 60–90s warm-up |
| `readinessProbe` | Can it accept new requests? | Container not Ready, affects Service endpoint set | HTTP API waiting to load config |
| `livenessProbe` | Is it hung and needing restart? | Container terminated, restarted per policy | Permanently deadlocked event loop |

```mermaid
flowchart TD
    A["Container starts running"] --> B{"Has startupProbe?"}
    B -->|Yes| C{"Startup succeeded?"}
    C -->|Not yet, retries left| C
    C -->|Failed past threshold| D["Kubelet terminates container; restarts per policy"]
    C -->|Yes| E["Allow liveness and readiness to run"]
    B -->|No| E
    E --> F{"Readiness succeeded?"}
    F -->|No| G["Container not Ready; Service typically withholds new traffic"]
    F -->|Yes| H["Container Ready; eligible for traffic"]
    E --> I{"Liveness failed past threshold?"}
    I -->|Yes| D
    I -->|No| E
    G --> E
    H --> E
```

Each container tracks its own probe state and restart count. `Pod phase: Running` can coexist with `Ready=False`; there is no contradiction.

## 3. Choose HTTP GET Probes When Your App Exposes Meaningful HTTP Endpoints

An HTTP probe tells the kubelet to send an HTTP GET to the configured **Pod address and port**. The probe succeeds when the HTTP status code falls within **200–399**; `4xx`/`5xx` responses, connection failures, or timeouts fail. Kubernetes checks the **status code**, not the response body, to determine success.

Example container config snippet:

```yaml
ports:
  - name: http
    containerPort: 8080
startupProbe:
  httpGet:
    path: /startup
    port: http
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  httpGet:
    path: /ready
    port: http
  periodSeconds: 5
  failureThreshold: 2
  successThreshold: 2
livenessProbe:
  httpGet:
    path: /live
    port: http
  periodSeconds: 10
  failureThreshold: 3
```

This is an **illustrative container spec snippet**; `/startup`, `/ready`, and `/live` only work if **the application actually implements them**. Do not copy those paths onto default nginx or another app lacking them.

Design endpoints by purpose:

- `/startup` succeeds only after essential process initialization completes.
- `/ready` reports **current** request-serving capacity; it may inspect queue state, warm-up, and truly required serving dependencies.
- `/live` checks whether the process remains responsive and able to continue on its own; it should usually stay lightweight and independent of databases or the Internet to prevent cascading restarts.

HTTP probes are the top choice whenever an application already exposes an HTTP API, since they express **service semantics** rather than merely whether a port is open.

### What to Watch With HTTP Probes

| Scenario | What to Understand |
| --- | --- |
| App binds `127.0.0.1` inside Pod | Normal HTTP probes target the **Pod IP**; if no listener exists on the Pod interface, probes fail even though `curl localhost` inside the container works |
| HTTP returns `302` or `301` | 3xx codes count as success; avoid unintended redirects on health endpoints |
| HTTP returns `503` on dependency error | Fits readiness when unable to serve, yet can cause mass restarts if used for liveness |
| Using HTTPS | Set `scheme: HTTPS`; kubelet **does not verify the server certificate** on HTTPS probes, so do not treat probes as TLS validation |
| Using virtual hosts | Keep target as Pod IP; configure the `Host` header via `httpHeaders` if needed by the app |
| Health endpoint requires login | Kubelet does not automatically supply user JWTs/sessions; design an internal low-detail check endpoint with proper network access |

Example HTTP GET with virtual host and numeric port:

```yaml
readinessProbe:
  httpGet:
    path: /health/ready
    port: 8080
    httpHeaders:
      - name: Host
        value: internal.example.test
  timeoutSeconds: 2
  periodSeconds: 5
```

Never embed tokens or secrets in manifest `httpHeaders` just to pass authentication checks. Health endpoints should return small, stable responses without exposing sensitive internal state. Proxies/sidecars may intercept or reroute traffic; distinguish app bugs from proxy issues.

## 4. Choose TCP Socket Probes When Checking Only Open Ports

A TCP probe attempts to **establish a TCP connection** to the target port in the Pod. If the TCP handshake succeeds, the probe passes; it **does not send application-protocol requests** and does not prove SQL queries, HTTP requests, or message transactions will work.

```yaml
readinessProbe:
  tcpSocket:
    port: 6379
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
```

Suited for services offering only a TCP listener or when a basic open-port signal suffices. The snippet above is an **illustrative configuration** for a real application listening on port `6379`; declaring the probe does not spawn a Redis server automatically.

**Limitation:** a process may accept TCP connections while its processing logic is deadlocked, blocked on unresponsive data, or returning application errors. In such cases TCP probes still succeed. When request-handling health matters, prefer proper HTTP/gRPC health checks or a lightweight, accurate `exec` check.

An important networking note: kubelet TCP probes do not run from inside the container; do not try `host: localhost` hoping to hit Pod loopback. Keep the target as the default Pod IP, ensuring the app binds the proper interface and network policies allow probing.

## 5. Choose Exec Probes When Health Signals Live Inside the Container

An `exec` probe runs **a program inside the container** via the kubelet. **Exit code `0` means success; non-zero means failure.** Kubernetes does not evaluate stdout/stderr content as a pass/fail criterion.

Example of a worker writing a marker file after receiving required configuration:

```yaml
readinessProbe:
  exec:
    command:
      - /bin/sh
      - -c
      - test -f /tmp/worker-ready
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

Appropriate when:

- The application **has no HTTP/gRPC health endpoint** and cannot easily add one.
- A lightweight, accurate internal check exists, such as checking a Unix socket, marker file, or child process status.
- Health checks logic that cannot be reduced to simply "port open".

Trade-off: every probe execution spawns a process and consumes CPU/memory. `distroless` or `scratch` images may **lack `/bin/sh`**, `test`, or other tools. On minimal images, package a dedicated health-checker binary or use HTTP/gRPC/TCP probes. Items in `command` pass directly as argv; **no shell is invoked automatically** unless `/bin/sh -c` is specified.

Never use exec probes to run heavy queries, mutate data, download packages, or call external APIs every few seconds. Check commands must be **idempotent, fast, and low side-effect**. The kubelet's ability to run exec probes does not imply every user has `kubectl exec` permission on the Pod.

## 6. Choose gRPC Probes When Apps Implement the gRPC Health Checking Protocol

For gRPC applications, Kubernetes can probe the Pod directly using the **standard `grpc.health.v1.Health` protocol**, typically invoking the `Check` method. The application must genuinely implement the health service and return `SERVING` for the probe to pass. Simply having an open gRPC port **does not automatically make health checks pass**.

Example container spec snippet for a gRPC app listening on port `50051`:

```yaml
ports:
  - name: grpc
    containerPort: 50051
startupProbe:
  grpc:
    port: 50051
    service: app-startup
  periodSeconds: 5
  failureThreshold: 18
readinessProbe:
  grpc:
    port: 50051
    service: app-readiness
  periodSeconds: 5
  failureThreshold: 2
livenessProbe:
  grpc:
    port: 50051
    service: app-liveness
  periodSeconds: 10
  failureThreshold: 3
```

`app-startup`, `app-readiness`, and `app-liveness` are illustrative strings. You must configure the app's gRPC health server to recognize the **matching service names** and return `SERVING` when appropriate. If `service` is omitted, the client sends an empty service name; the server must handle that case per the health protocol.

Unlike HTTP/TCP probes, `grpc.port` **must be a numeric port**, not a named port like `port: grpc`. Built-in gRPC probes **do not support custom TLS or auth credentials** and do not use arbitrary hostnames like a full gRPC client. Design the health listener for reliable checks on the Pod IP under your cluster's networking rules. Check your cluster's Kubernetes version, as older clusters may lack support documented in current releases.

**Key distinction:** gRPC health probes inspect the health signal exposed by the server, not necessarily real business RPCs. If an app opens a gRPC TCP listener without implementing the health protocol, consider adding the standard health service or using a suitable TCP/exec check.

## 7. Probe Mechanism Selection Matrix

| Application Traits / Requirements | Preferred Mechanism | Rationale and Limits |
| --- | --- | --- |
| REST API/web app with `/health` endpoint | **HTTP GET** | Reflects app status; easy to separate `live`/`ready` |
| HTTPS app with health endpoint | **HTTP GET + `scheme: HTTPS`** | Matches protocol; note kubelet skips TLS certificate verification |
| gRPC service implementing `grpc.health.v1.Health` | **gRPC** | Receives standard `SERVING` status; requires numeric port and matching listener |
| Service with TCP port only, no health API | **TCP socket** | Verifies open listener, though does not validate business logic |
| Batch worker/consumer without open ports | **exec** if a light, reliable check exists | Checks internal state; avoid expensive commands |
| Minimal image without a shell | **HTTP/TCP/gRPC** or bundled check binary | `exec` relying on `sh` will fail |
| Slow-starting app | **startup probe** using an available check type | Grants initialization time without premature liveness kills |
| App temporarily unavailable during warm-up/drain | **readiness probe** with matching condition | Pauses new traffic without restarting |
| Deadlocked process needing restart to recover | **liveness probe** with independent signal | Restarts genuinely hung processes; avoid external dependencies |

A practical decision flow:

```mermaid
flowchart TD
    A["Pick purpose: startup / readiness / liveness"] --> B{"Does app have an HTTP health endpoint?"}
    B -->|Yes| C["HTTP GET"]
    B -->|No| D{"Implements gRPC Health protocol?"}
    D -->|Yes| E["gRPC"]
    D -->|No| F{"Has a light, safe internal check command?"}
    F -->|Yes| G["exec"]
    F -->|No| H{"Is an open TCP port meaningful enough?"}
    H -->|Yes| I["TCP"]
    H -->|No| J["Design a proper health signal first"]
```

Not every application needs all three probe purposes. A run-to-completion worker should not be flagged as a "liveness failure" just because it lacks an HTTP listener; `Job` resources also have their own completion lifecycle and Pod `restartPolicy`.

## 8. Tuning Timing and Thresholds to Avoid False Conclusions

Timing parameters strongly influence failure detection speed and check overhead. Common defaults when omitted are `initialDelaySeconds: 0`, `periodSeconds: 10`, `timeoutSeconds: 1`, `failureThreshold: 3`, and `successThreshold: 1`; exact supported fields depend on probe type.

| Field | Meaning | Design Guidance |
| --- | --- | --- |
| `initialDelaySeconds` | Wait after container start before first probe | Useful for fixed simple delays; prefer startup probe for variable startups |
| `periodSeconds` | Scheduled check interval in seconds | Avoid very tiny intervals if the endpoint has cost |
| `timeoutSeconds` | Max wait per single probe attempt | Enough for real network/CPU variance; default 1s is often too short |
| `failureThreshold` | Consecutive failures before declaring probe failed | Raise to tolerate brief blips and avoid noisy restarts |
| `successThreshold` | Consecutive successes to recover after failing | Readiness can exceed 1; startup/liveness must be 1 |
| `terminationGracePeriodSeconds` | Grace period when kubelet stops container; configurable at Pod level or on liveness/startup depending on version | Gives app time to finish requests, yet does not replace readiness/draining |

**Startup budget example:** if `startupProbe.periodSeconds: 5` and `failureThreshold: 24`, there are roughly **120 seconds** for startup attempts before crossing the failure threshold; actual elapsed time also depends on probe timing, timeouts, and kubelet behavior. Never treat this multiplication as a strict timing guarantee.

**Liveness detection example:** with `periodSeconds: 10`, `timeoutSeconds: 2`, and `failureThreshold: 3`, three consecutive failures must occur before the kubelet initiates a restart. If a fault starts right after a passing check, detection time differs from failing right before the next check.

Tuning notes:

1. Use a **startup probe** for slow-starting apps; do not push liveness `initialDelaySeconds` arbitrarily high to mask startup faults.
2. Readiness should reflect **ability to serve new requests**, avoiding failing over dependencies irrelevant to current traffic.
3. Liveness must be **stable and cheap**. Avoid deep integration checks across external services on every probe.
4. Kubelet may run readiness probes more frequently than `periodSeconds` while a container is unready, helping detect recovery faster.
5. Overly sensitive thresholds cause `flapping` (Endpoints rapidly added/removed); overly loose thresholds delay fault detection.
6. Probes check **only one slice** of health. SLOs, metrics, tracing, logs, and external synthetic checks remain essential.

## 9. Hands-On Lab: HTTP Startup/Readiness/Liveness and Exec Readiness

This lab runs on **kind, minikube, or a dedicated test cluster**, needs no cloud integrations, and touches no production apps. One nginx Deployment demonstrates HTTP probes; a separate BusyBox Pod demonstrates `exec` readiness. For TCP/gRPC options, use the snippets from earlier sections when **a target application supports them**.

### 9.1. Verify Context and Permissions

Replace `LAB_CONTEXT` in all examples with your verified context:

```bash
kubectl config get-contexts
kubectl config current-context
kubectl --context LAB_CONTEXT cluster-info
kubectl --context LAB_CONTEXT get namespace probe-lab
```

The final command checks whether `probe-lab` already exists; `NotFound` is expected if it hasn't been created yet. If someone else owns that name, pick a distinct namespace name and update the manifest and commands consistently **before proceeding**. You need permissions to create namespaces, Deployments, Services, Pods, read Events/logs, and `exec` in the lab scope.

### 9.2. Create the Workloads and HTTP Health Probes

Save the following as `probe-demo.yaml` on your lab workstation:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: probe-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: probe-web
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: probe-web
  template:
    metadata:
      labels:
        app: probe-web
    spec:
      containers:
        - name: nginx
          image: nginx:stable-alpine
          ports:
            - name: http
              containerPort: 80
          startupProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 12
          readinessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          livenessProbe:
            httpGet:
              path: /
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          resources:
            requests:
              cpu: 25m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 128Mi
---
apiVersion: v1
kind: Service
metadata:
  name: probe-web
  namespace: probe-lab
spec:
  type: ClusterIP
  selector:
    app: probe-web
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: probe-exec
  namespace: probe-lab
spec:
  restartPolicy: Always
  containers:
    - name: worker
      image: busybox:1.36
      command:
        - /bin/sh
        - -c
      args:
        - |
          touch /tmp/ready
          sleep 36000
      readinessProbe:
        exec:
          command:
            - /bin/sh
            - -c
            - test -f /tmp/ready
        periodSeconds: 5
        timeoutSeconds: 2
        failureThreshold: 1
        successThreshold: 1
      resources:
        requests:
          cpu: 10m
          memory: 16Mi
        limits:
          cpu: 100m
          memory: 64Mi
```

Two points to verify: default nginx serves `/` on port 80, giving the lab HTTP probes a real `200` endpoint; BusyBox creates `/tmp/ready` and sleeps, so `test -f` succeeds. `probe-exec` has no liveness probe, so deleting the readiness marker **will not restart the container**.

Run:

```bash
kubectl --context LAB_CONTEXT apply -f probe-demo.yaml
kubectl --context LAB_CONTEXT -n probe-lab rollout status deployment/probe-web
kubectl --context LAB_CONTEXT -n probe-lab wait --for=condition=Ready pod/probe-exec --timeout=120s
kubectl --context LAB_CONTEXT -n probe-lab get deployments,pods,services -o wide
kubectl --context LAB_CONTEXT -n probe-lab get endpointslices -l kubernetes.io/service-name=probe-web
```

Expected: the Deployment reaches one Ready replica, Pod `probe-exec` is Ready, and Service `probe-web` has one endpoint pointing to the nginx Pod. Right at creation, startup may take a moment; `rollout status` and `describe` show the progression to Ready.

### 9.3. Observe Readiness, Restarts, and Events

```bash
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
kubectl --context LAB_CONTEXT -n probe-lab describe pod probe-exec
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -o jsonpath='{.status.containerStatuses[0].ready}{" restartCount="}{.status.containerStatuses[0].restartCount}{"\n"}'
kubectl --context LAB_CONTEXT -n probe-lab get events --sort-by=.metadata.creationTimestamp
```

The container's `ready` field reflects live readiness; `restartCount` separates **unready** from **restarted**. These JSONPath queries assume `probe-exec` has one container, matching the lab manifest.

To prove readiness failure **does not automatically restart** the container, delete the marker inside the lab cluster:

```bash
kubectl --context LAB_CONTEXT -n probe-lab exec pod/probe-exec -c worker -- rm /tmp/ready
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -w
```

Watch the `-w` terminal until status shows `0/1` Ready; press `Ctrl+C` to stop watching. The Pod stays `Running`, and `restartCount` does not increase from the readiness probe failing.

Restore the marker:

```bash
kubectl --context LAB_CONTEXT -n probe-lab exec pod/probe-exec -c worker -- touch /tmp/ready
kubectl --context LAB_CONTEXT -n probe-lab wait --for=condition=Ready pod/probe-exec --timeout=60s
kubectl --context LAB_CONTEXT -n probe-lab get pod probe-exec -o wide
```

Expected: the Pod becomes Ready again once the file exists. This test intentionally toggles a temp file inside a lab container; **never manually mutate container state as a production operating practice**.

### 9.4. Access HTTP via the Service

In terminal 1:

```bash
kubectl --context LAB_CONTEXT -n probe-lab port-forward service/probe-web 8080:80 --address 127.0.0.1
```

In terminal 2, open `http://127.0.0.1:8080` in a browser or run:

```bash
curl http://127.0.0.1:8080/
```

In PowerShell, `curl` may be aliased to another command depending on version; you can also run `Invoke-WebRequest http://127.0.0.1:8080/`. Expect the nginx welcome HTML page. Stop port-forward with `Ctrl+C`.

`port-forward` opens only a temporary local tunnel. **Service readiness** governs normal endpoint routing, whereas port-forward is a diagnostic tool; never rely on port-forward to prove production traffic flows properly.

### 9.5. Switching HTTP to a TCP Probe: Understanding Limitations

To observe TCP instead of HTTP, update only `nginx`'s `readinessProbe` in `probe-demo.yaml` to:

```yaml
readinessProbe:
  tcpSocket:
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
```

Keep everything else unchanged and run `kubectl apply -f probe-demo.yaml`. This alters the Deployment Pod template, triggering a rollout and creating a **new Pod**; observe with:

```bash
kubectl --context LAB_CONTEXT apply -f probe-demo.yaml
kubectl --context LAB_CONTEXT -n probe-lab rollout status deployment/probe-web
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
```

This shows a TCP probe checks only whether nginx accepts connections on port 80. It **will not detect** if nginx returns HTTP error status codes while still accepting TCP connections. When HTTP serving health matters, an HTTP probe on a meaningful endpoint is more accurate.

### 9.6. gRPC Probe: Applying With a Real Supporting App

The nginx lab has no gRPC Health service, so **do not replace nginx's `readinessProbe` with gRPC**: it would fail from protocol mismatch. To practice gRPC probes, deploy a gRPC app listening on a numeric Pod IP port (e.g., `50051`) that implements `grpc.health.v1.Health/Check`, and add the `grpc` block from section 6 to its Pod template.

Verify the server returns `SERVING` for the declared service name; use logs, Events, and `describe pod` to observe differences between `SERVICE_UNKNOWN`, `NOT_SERVING`, timeouts, and connection failures. Do not confuse the health RPC with business RPCs or plain TCP port checks.

### 9.7. Environment Cleanup

When finished and **sure namespace `probe-lab` holds only this lesson's resources**:

```bash
kubectl --context LAB_CONTEXT delete namespace probe-lab --wait=false
kubectl --context LAB_CONTEXT get namespace probe-lab
```

The namespace may briefly stay in `Terminating` before disappearing. If resources/finalizers remain, read `describe namespace` and remaining objects before intervening. Never delete the entire cluster if other labs remain on it.

## 10. When Probes Fail: Diagnostic Runbook

An `Unhealthy` event only says a probe failed; confirm whether the **root cause lies in the app, listener, network, or configuration**.

### Step 1 — Identify Which Container and Probe Type Failed

```bash
kubectl config get-contexts
kubectl --context LAB_CONTEXT -n probe-lab get pods -o wide
kubectl --context LAB_CONTEXT -n probe-lab describe pod POD_NAME
kubectl --context LAB_CONTEXT -n probe-lab get pod POD_NAME -o yaml
kubectl --context LAB_CONTEXT -n probe-lab get events --sort-by=.metadata.creationTimestamp
```

`POD_NAME` is a placeholder to replace with the real Pod name. In `describe`/Events, check `Readiness probe failed`, `Liveness probe failed`, `Startup probe failed`, and errors such as `connection refused`, `context deadline exceeded`, HTTP codes, or command exit codes. `get pod -o yaml` shows exact config and `containerStatuses`, not just the `STATUS` column.

### Step 2 — Match the Probe Against the Live Process

| Symptom | Common Possibility | Resolution |
| --- | --- | --- |
| HTTP probe returns `404` | Health path does not exist | Fix `path` to match the endpoint implemented by the app |
| HTTP probe returns `503` | App actively signals unready or mandatory dependency failed | Check logs/metrics and readiness vs. liveness design before tweaking thresholds |
| HTTP probe gets `301/302` yet stays Ready | 3xx counts as success | Use an endpoint returning explicit status codes without redirects hiding errors |
| `connection refused` | App not listening, wrong port, bound only `127.0.0.1` | Check port, bind address, and startup timing |
| `timeout` under node/Pod load | Timeout too small, CPU throttling, hung handler, or slow network | Measure real latency, check resources, increase timeout with evidence |
| TCP reports healthy yet users hit HTTP 500 | Port accepts connections while app logic fails | Switch to meaningful HTTP/gRPC health endpoints |
| `exec` returns `exit code 127` or missing binary | Image lacks shell/checker binary | Fix argv for existing binary or use another probe type |
| `exec` frequently runs slowly | Script runs heavy I/O, heavy subprocesses, or hangs | Simplify health command, inspect timeout and CPU |
| gRPC reports `unimplemented`/`SERVICE_UNKNOWN` | Server lacks standard Health check or wrong service name | Implement Health/Check, verify `service` and numeric port |
| Pod unready without restarting | Readiness failing | Investigate serving readiness; this may be working as intended |
| Container restarts repeatedly, `CrashLoopBackOff` | Liveness/startup failing, process exiting, or OOM | Inspect `lastState`, `restartCount`, `logs --previous`, and Events |
| Service lacks ready endpoints | Pod not Ready or selector mismatch | Inspect `get pods --show-labels`, `get endpointslices`, and Service selector |

Commands to inspect logs and statuses (when authorized in that namespace):

```bash
kubectl --context LAB_CONTEXT -n probe-lab logs pod/POD_NAME -c CONTAINER_NAME --tail=100
kubectl --context LAB_CONTEXT -n probe-lab logs pod/POD_NAME -c CONTAINER_NAME --previous --tail=100
kubectl --context LAB_CONTEXT -n probe-lab get endpointslices
kubectl --context LAB_CONTEXT -n probe-lab get deployment probe-web -o yaml
```

`CONTAINER_NAME` is the actual container name. `--previous` works only if a prior container instance existed in the **same Pod** and its logs still remain. If no prior restart happened, that command errors out; that alone proves nothing about whether a probe is good or bad.

### Step 3 — Assess Operational Impact, Then Fix Desired State

When readiness fails, new Service traffic generally avoids the Pod; when liveness fails, the kubelet may restart the container and hurt availability; when startup fails, the app may be killed before initialization finishes. Identify the affected layer before modifying anything.

Fix manifests/Helm/GitOps at the **source of desired state**, review and roll out properly, then observe `rollout status`, Pod conditions, Events, metrics, traffic, and error rates. A hasty `kubectl edit` on a GitOps-managed workload will likely be overwritten on the next reconcile.

Do not "cure" `CrashLoopBackOff` by deleting all probes or setting infinite timeouts. If the endpoint does not exist, fix the health check design; if CPU is throttled, check requests/limits, node resources, and app behavior; if a shared dependency fails, stop using that failure to trigger mass restarts.

## 11. Self-Check Scenarios

1. **HTTP API still returns 200 on `/live` yet must pause accepting new requests.** Make readiness fail during draining while keeping liveness passing to avoid pointless restarts.
2. **JVM app needs 75 seconds to warm up; liveness after 10 seconds causes restarts.** Add a startup probe with enough budget; liveness/readiness begin only after startup succeeds.
3. **TCP service accepts connections yet every business call times out.** TCP probes are too shallow; add a meaningful HTTP/gRPC health endpoint or light exec check.
4. **gRPC server supports Health/Check, yet manifest sets `port: grpc`.** Invalid because gRPC probes require a **numeric port**; use `port: 50051` and a service name matching the server.
5. **BusyBox container opens no ports and signals readiness with a marker file.** Exec readiness with `test -f` is ideal; no need to add a web server solely for probes.
6. **Readiness fails while `restartCount` stays unchanged.** Expected behavior: readiness controls Ready/endpoints and does not directly restart containers.
7. **Liveness queries a database; database disconnect restarts every Pod.** Move transient dependency checks to readiness if truly necessary and keep liveness independent of external dependencies.
8. **Web server binds only `127.0.0.1:8080`; `curl localhost` inside Pod succeeds yet kubelet HTTP probes fail.** Verify the listener on Pod IP; bind the right interface or adjust probe design.
9. **HTTP health endpoint returns a 302 redirect while unready.** 302 falls inside the success range; make the endpoint return 503 or an appropriate failing status when unready.
10. **Distroless image lacks `/bin/sh` while exec probe runs `sh -c`.** The probe cannot execute. Use a bundled health binary or HTTP/TCP/gRPC instead.

### Takeaways

- **Choose purpose before mechanism:** startup waits for initialization; readiness controls traffic admission; liveness restarts genuinely stuck containers.
- **HTTP** for meaningful health endpoints; **gRPC** for servers implementing standard Health/Check; **TCP** for open-port signals; **exec** for light, reliable internal checks.
- Probes **do not check every dependency end-to-end**; rely on logs, metrics, traces, and SLO monitoring to assess overall system health.
- Size `periodSeconds`, `timeoutSeconds`, `failureThreshold`, and `successThreshold` from real measurements; use startup probes when startup times are long and variable.
- When troubleshooting, inspect **Events, container status, bind addresses, paths/ports, EndpointSlices, and logs** before tweaking thresholds.
- Manage **desired state** through manifests/controllers and run labs in isolated contexts/namespaces with least privilege.

A useful probe must drive **an accurate Kubernetes action**: admitting a Pod to traffic, waiting through initialization, or restarting only when truly necessary. Designing health signals around those decisions keeps Deployments steadier during rollouts, scaling, and incident response.
