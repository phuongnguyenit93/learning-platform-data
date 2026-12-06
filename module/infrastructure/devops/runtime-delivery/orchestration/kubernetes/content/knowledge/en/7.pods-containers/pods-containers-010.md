# Startup Order, Readiness Checks, and Termination of Init Containers or Sidecars

## 1. Real-World Problem and Objectives

A Pod can contain multiple cooperating containers serving an application: a main container serving HTTP, an initialization container preparing data, and a helper container collecting logs or providing a proxy. Without understanding startup and shutdown ordering properly, an application might open traffic before prerequisites are ready, fail accessing files not yet created, or lose logs when a Pod is deleted.

Kubernetes solves this through **regular init containers**, **native sidecar containers**, **probes**, and Pod lifecycle coordination by **kubelet**. All of these support the goal of module `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES`: deploying and operating workloads according to desired state, with safe observability and troubleshooting.

After this lesson, you will be able to:

- Explain the execution order of regular init containers, native sidecars, and app containers inside a Pod.
- Distinguish `startupProbe`, `readinessProbe`, and `livenessProbe`; explain their impact on containers, Pod `Ready` conditions, and Service endpoints.
- Understand the difference between a sidecar declared in `initContainers` with `restartPolicy: Always` and a "legacy-style sidecar" placed as a regular container in `containers`.
- Observe lifecycle states using `kubectl describe`, `get`, `logs`, and `events`, and test toggling readiness without deleting containers.
- Explain how Kubernetes terminates **main containers before native sidecars**, the effect of `terminationGracePeriodSeconds`, and how Jobs complete despite long-running sidecars.
- Design real dependency ordering without relying on fixed `sleep` commands or assuming containers in `containers` always start in order.

**Scope:** Examples target a test cluster supporting **native sidecar containers**. Native sidecars are available in modern Kubernetes versions; on older clusters, certain versions or feature-gate settings may reject `restartPolicy: Always` inside `initContainers`. Verify cluster version and operational policies before applying.

## 2. Distinguishing Container Types in a Pod

All containers in a Pod share the **Pod network namespace** (typically sharing an IP and port space), can communicate via `localhost`, and can access commonly mounted volumes. They remain distinct processes/containers with separate images, resource requests/limits, probes, logs, and statuses. Do not assume they share filesystems or process namespaces unless configured explicitly.

| Type | Where Declared? | Condition to Continue Startup | Lifecycle and Usage |
| --- | --- | --- | --- |
| **Regular init container** | `spec.initContainers[]`, **without** `restartPolicy: Always` | Must **complete successfully** before kubelet starts the next init step | Preparing files, checking finite preconditions, seeding data; not for running perpetual services |
| **Native sidecar container** | `spec.initContainers[]` with `restartPolicy: Always` on that container | Kubelet marks sidecar **started** once the process launches and, if defined, `startupProbe` passes | Runs concurrently with app containers; supports startup/readiness/liveness probes; stops after app containers on Pod termination |
| **App container** | `spec.containers[]` | Created only after the init phase meets requirements; **no ordering guarantee** among app containers | Executes main workload; follows Pod `spec.restartPolicy` and probes |
| **Legacy-style sidecar (auxiliary app container)** | `spec.containers[]` alongside main app | Kubelet does not guarantee starting before or stopping after the main app | Useful in some architectures; can prevent Jobs from completing if running forever |

Container-level `restartPolicy: Always` **inside a native sidecar definition** is distinct from Pod-level `spec.restartPolicy`. Never copy `restartPolicy: Always` onto regular `spec.containers[]` entries: the API does not allow that field there.

**Distinguish functional sidecar vs. lifecycle mechanism:** A log-agent container may be called a "sidecar" architecturally, yet how kubelet orders it depends on its placement and fields in the manifest. Only native sidecars receive the special startup and termination guarantees covered in this lesson.

### 2.1. Init Order Does Not Mean Every Helper Service Is Ready

Consider this declaration:

```yaml
spec:
  initContainers:
    - name: prepare-config            # regular init
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/config"]
    - name: telemetry-agent            # native sidecar
      image: busybox:1.36
      restartPolicy: Always
      command: ["sh", "-c", "while true; do sleep 5; done"]
    - name: verify-input               # regular init
      image: busybox:1.36
      command: ["sh", "-c", "test -f /work/config"]
  containers:
    - name: application
      image: nginx:stable-alpine
```

This YAML snippet **only illustrates ordering**—it lacks the `/work` volume and is **not an immediately runnable manifest**. Desired timeline:

```mermaid
flowchart TD
    A["Pod bound to node; kubelet prepares Pod"] --> B["Config-prep init: runs to exit 0"]
    B --> C["Native sidecar: starts running"]
    C --> D{"If startupProbe declared: succeeded?"}
    D -->|Not yet| D
    D -->|Yes or no probe| E["Input-check init: runs to exit 0"]
    E --> F["App containers start"]
    F --> G["readinessProbes and Pod Ready conditions"]
    G --> H["Pod can serve traffic via Service if endpoint ready"]
    H --> I["Pod deletion requested"]
    I --> J["Stop app containers, run preStop and send stop signal"]
    J --> K["Stop native sidecars in reverse order"]
    K --> L["Pod terminates"]
```

Steps such as image pulls, sandbox creation, and status updates can happen asynchronously; the diagram models **logical order**, not fixed wall-clock timings. When a sidecar has a `startupProbe`, kubelet waits for that probe to succeed before considering the sidecar started and advancing to the next init step. **Do not confuse this with readiness:** a sidecar can be `started` while its readiness has not yet passed.

## 3. Startup Phase: How Are Init Containers Executed?

### 3.1. Regular Init Containers Run Sequentially

Kubelet executes regular init containers in their order of appearance in `spec.initContainers`. Each regular init **must complete successfully (exit code 0)** before advancing. If an init container runs forever or hangs waiting on a condition that never arrives, app containers cannot start.

Appropriate example: generating a config file or static content in a shared `emptyDir`.

```yaml
initContainers:
  - name: prepare-content
    image: busybox:1.36
    command: ["/bin/sh", "-c"]
    args:
      - 'printf "<h1>ready</h1>\n" > /work/index.html'
    volumeMounts:
      - name: work
        mountPath: /work
```

Once the process exits 0, kubelet starts the next init. Files in `emptyDir` persist for the lifetime of the **existing Pod**, even after the init container exits. If the Pod is deleted and recreated, it gets a fresh `emptyDir`; do not use it as durable storage.

If init fails:

- On typical Pods with `restartPolicy: Always` or `OnFailure`, kubelet retries init per retry/backoff policy; repeated failures may display `CrashLoopBackOff`.
- If the Pod has `restartPolicy: Never`, a failing init container causes the Pod to fail, subject to controller-specific handling.
- Pod sandbox changes, node reboots, or admin actions can cause init to re-run in certain cases; design init steps to be **idempotent**, never assuming strictly "runs once across all failures."

### 3.2. Regular Init Containers Do Not Have App-Style Probes

Regular init containers are meant to **complete**, so they do not support `startupProbe`, `readinessProbe`, and `livenessProbe` the way app containers do. Those fields are not a valid way to turn a regular init into a long-running service.

If you need an auxiliary service to accept traffic and keep running alongside the app, use a native sidecar with startup/readiness probes or split into an appropriate Deployment/Service. Never put an infinite loop inside a regular init container, because downstream app containers will never start.

### 3.3. Native Sidecars Start in the Init Flow Yet Keep Running

A native sidecar looks like:

```yaml
initContainers:
  - name: telemetry-agent
    image: busybox:1.36
    restartPolicy: Always
    command: ["/bin/sh", "-c", "touch /work/agent-ready; sleep 3600"]
    volumeMounts:
      - name: work
        mountPath: /work
    startupProbe:
      exec:
        command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
      periodSeconds: 2
      failureThreshold: 15
```

Here `startupProbe` is the right signal to ensure the agent finished its minimal initialization. Once the startup probe passes, kubelet moves on to the next init or app containers **while the agent keeps running**.

Do not merely check whether a process exists and assume the agent has finished connecting to observability backends: if a real business condition is needed, `startupProbe` must verify that condition—for instance, creating a marker file after loading config or querying the agent's own internal endpoint.

If the sidecar fails after already starting, kubelet can restart it independently; the Pod can turn `NotReady` if the sidecar's readiness probe fails. A sidecar crash does not automatically force kubelet to re-run the whole init and app chain from scratch.

## 4. What Do startup, readiness, and liveness Probes Check?

Probes are checks performed by kubelet on each applicable container. They drive **three distinct decisions**:

| Probe | Question | When Failing Beyond Threshold | When to Use? |
| --- | --- | --- | --- |
| `startupProbe` | Has the container started up enough to begin regular health checks? | Kubelet may terminate the container and handle restarts per policy | Slow startups, cache loading, proxy/agent initialization |
| `readinessProbe` | Can the container handle work/traffic **right now**? | Marks container **not Ready**; Pod may lose Ready status and drop from ready endpoints; **never restarts solely due to readiness failure** | Avoid sending traffic to unready services or during transient dependency issues |
| `livenessProbe` | Is the process healthy enough to keep running? | Kubelet may terminate and restart the container per `restartPolicy` | Deadlocks, unrecoverable hung processes |

When `startupProbe` is defined, kubelet **holds off running** that container's readiness/liveness probes until the startup probe succeeds. That accommodates long startup windows without liveness killing the container prematurely.

Probes can run **HTTP GET**, **TCP socket**, **gRPC** (if supported by the container and cluster version), or **exec command** inside the container. Choose checks reflecting real serving conditions rather than merely checking "port open" while the app is still unable to serve requests.

### 4.1. Example Probe Configuration for an App Container

```yaml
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
      periodSeconds: 2
      failureThreshold: 15
    readinessProbe:
      httpGet:
        path: /
        port: http
      periodSeconds: 3
      failureThreshold: 2
    livenessProbe:
      httpGet:
        path: /
        port: http
      periodSeconds: 10
      failureThreshold: 3
```

These probes are **illustrative** because the demo Nginx serves `/`. In real applications, design dedicated `/readyz` and `/healthz` endpoints where needed. Never make a liveness probe check every remote dependency: a flaky database can trigger restart storms across all Pods, worsening outages.

### 4.2. Choosing Startup Budgets and Failure Thresholds

Common parameters:

- `initialDelaySeconds`: delay before the first probe (interacts with `startupProbe`).
- `periodSeconds`: interval between attempts.
- `timeoutSeconds`: maximum wait per probe attempt.
- `failureThreshold`: consecutive failures required before marking failed.
- `successThreshold`: consecutive successes needed to become Ready again on readiness probes; for liveness/startup, this must be 1.

For example, `startupProbe.periodSeconds: 2` and `failureThreshold: 15` gives **roughly a 30-second** startup check budget, aside from scheduling/timeout nuances. Tune based on measured startup times, real load, and SLO needs rather than copying one set of numbers everywhere.

### 4.3. Sidecar Readiness Can Affect Pod Ready

If a native sidecar defines a `readinessProbe`, its Ready state feeds into overall Pod readiness. A Pod can have **a Ready main app while the Pod itself is not Ready** because the sidecar is unready.

This fits critical traffic-path sidecars like mandatory proxies; for telemetry agents non-essential to serving requests, evaluate whether logging-pipeline failures should mark the Pod not Ready. That is an **architectural design choice**, not just YAML syntax.

Inspect with:

```bash
kubectl get pod lifecycle-web -n pod-lifecycle-lab
kubectl describe pod lifecycle-web -n pod-lifecycle-lab
kubectl get pod lifecycle-web -n pod-lifecycle-lab -o yaml
```

Focus on `status.conditions` (especially `Initialized`, `ContainersReady`, `Ready`), `containerStatuses`, and `initContainerStatuses`. A native sidecar's status appears under **initContainerStatuses** because it is declared in `initContainers`, even while actively running.

## 5. When a Pod Terminates: Ordering and Grace Period

### 5.1. Regular Init Containers Do Not Wait Until Pod Deletion

Regular init containers have already terminated before app containers start. Therefore they **do not** shut down alongside the app on Pod deletion. Any assets init wrote into shared volumes remain usable by the app until the Pod lifecycle ends.

### 5.2. Native Sidecars Stop After App Containers

When Pod deletion is requested, kubelet stops app containers before stopping **native sidecars**. If multiple native sidecars exist, they are asked to stop in **reverse order** of their declaration in `initContainers`. This lets proxies/log agents stay alive while the main app finishes in-flight requests and writes final logs.

```mermaid
sequenceDiagram
    participant API as API server
    participant K as kubelet
    participant APP as App container
    participant S2 as Later-declared sidecar
    participant S1 as Earlier-declared sidecar
    API->>K: Pod receives deletionTimestamp
    K->>APP: preStop (if any), then termination signal
    APP-->>K: Container exits
    K->>S2: Termination requested
    S2-->>K: Sidecar exits
    K->>S1: Termination requested
    S1-->>K: Sidecar exits
    K-->>API: Pod terminates
```

This is the **intended termination sequence** in normal scenarios. There is no infinite grace if applications refuse to exit:

- `spec.terminationGracePeriodSeconds` sets the **time budget** for Pod termination, including `preStop`.
- Kubelet runs `preStop` hooks before sending the termination signal; slow hooks consume the grace period.
- Once the grace period expires, surviving containers may be forcefully killed, including sidecars; therefore do not treat shutdown ordering as an absolute guarantee against data loss.
- Removing the Pod from lists, updating EndpointSlices, and nodes stopping traffic routing happen asynchronously. Apps must support **graceful shutdown**, handle termination signals, and stop accepting new requests appropriately.

**Never drop `sleep 60` into `preStop` as a default habit**. Measure how long draining takes, verify real rollout/Service behavior, and tune grace periods from real measurements.

### 5.3. Legacy-Style Sidecars and Jobs

If a Job has a short-lived main container alongside a "sidecar" declared as an **app container** in `containers[]` running an infinite loop, the Pod cannot reach `Succeeded` because that container stays running.

With a **native sidecar** in `initContainers[]` having `restartPolicy: Always`, Kubernetes manages its lifecycle separately and the **Job can complete once app containers finish successfully**; the native sidecar does not hold the Job open forever. This is a major reason to pick native sidecars for Job helper agents.

## 6. Complete Hands-On: Regular Init + Native Sidecar + Nginx

This lab runs a Pod with nginx and a native sidecar writing periodic logs. A regular init container creates `index.html` in `emptyDir`; the native sidecar signals started/ready via a file; Nginx starts only after the appropriate init steps succeed.

**Requirements:** `kubectl`, a lab cluster supporting native sidecars, permissions to create Namespaces/Pods/Services, and access to image registries. Examples assume context `kind-lab-k8s`; if your lab cluster uses another name, **replace all** context flags before running. Do not run these deletion or readiness tests in production.

### 6.1. Verify Environment and Create a Dedicated Namespace

```bash
kubectl config current-context
kubectl config get-contexts
kubectl --context=kind-lab-k8s cluster-info
kubectl --context=kind-lab-k8s create namespace pod-lifecycle-lab
```

If namespace `pod-lifecycle-lab` already exists, verify ownership and contents before reusing it. Never treat an `AlreadyExists` error as permission to overwrite a namespace used by others.

### 6.2. Save the Manifest as `pod-lifecycle-lab.yaml`

```yaml
apiVersion: v1
kind: Pod
metadata:
  name: lifecycle-web
  namespace: pod-lifecycle-lab
  labels:
    app: lifecycle-web
spec:
  restartPolicy: Always
  terminationGracePeriodSeconds: 45
  volumes:
    - name: work
      emptyDir: {}
  initContainers:
    - name: prepare-content
      image: busybox:1.36
      command: ["/bin/sh", "-c"]
      args:
        - |
          echo "creating homepage"
          printf '<h1>lifecycle lab ready</h1>\n' > /work/index.html
      volumeMounts:
        - name: work
          mountPath: /work
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
    - name: observer
      image: busybox:1.36
      restartPolicy: Always
      command: ["/bin/sh", "-c"]
      args:
        - |
          touch /work/agent-ready
          trap 'echo "observer stopping"; exit 0' TERM INT
          while true; do
            echo "observer heartbeat"
            sleep 5
          done
      volumeMounts:
        - name: work
          mountPath: /work
      startupProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
        periodSeconds: 2
        failureThreshold: 15
      readinessProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /work/agent-ready"]
        periodSeconds: 3
        failureThreshold: 2
      resources:
        requests:
          cpu: "20m"
          memory: "16Mi"
        limits:
          cpu: "100m"
          memory: "64Mi"
  containers:
    - name: nginx
      image: nginx:stable-alpine
      ports:
        - name: http
          containerPort: 80
      volumeMounts:
        - name: work
          mountPath: /usr/share/nginx/html
          readOnly: true
      startupProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 2
        failureThreshold: 15
      readinessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 3
        failureThreshold: 2
      livenessProbe:
        httpGet:
          path: /
          port: http
        periodSeconds: 10
        failureThreshold: 3
      lifecycle:
        preStop:
          exec:
            command: ["/bin/sh", "-c", "sleep 5"]
      resources:
        requests:
          cpu: "50m"
          memory: "32Mi"
        limits:
          cpu: "250m"
          memory: "128Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: lifecycle-web
  namespace: pod-lifecycle-lab
spec:
  type: ClusterIP
  selector:
    app: lifecycle-web
  ports:
    - name: http
      port: 80
      targetPort: http
```

The configuration intentionally uses a **standalone Pod** to observe lifecycle clearly. Real services needing self-healing and rolling updates normally place the Pod template inside a Deployment rather than managing bare Pods.

**Why does this ordering matter?**

1. `prepare-content` writes the default page and exits 0.
2. `observer` starts, creates `/work/agent-ready`, and passes its `startupProbe`.
3. Kubelet starts `nginx`; Nginx serves the page created by init.
4. `readinessProbe` of **both `nginx` and `observer`** contribute to determining whether the Pod is Ready.
5. When the Pod terminates, Nginx is asked to stop first, and `observer` stops afterward.

### 6.3. Validate and Apply on the Lab Cluster

The namespace must exist before running server-side dry-run on a manifest containing namespaced Pods/Services:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f pod-lifecycle-lab.yaml
kubectl --context=kind-lab-k8s apply -f pod-lifecycle-lab.yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=Ready pod/lifecycle-web --timeout=180s
```

Commands use `\` for Bash line continuation; in PowerShell, write on one line or use matching continuation syntax. If server-side dry-run fails because the version/feature does not support native sidecars, **do not simply move `observer` into app containers and assume the lifecycle stays identical**. Check cluster version/feature gates or use a lab environment with support.

After creation, inspect:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pods -o wide
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web -o yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web
```

Expect the Pod to reach `Running` with `Ready=True`, init container `prepare-content` in `Terminated` state with exit code 0, while `observer` remains `Running`. The Service's EndpointSlice shows a ready endpoint when the Pod is Ready; endpoint propagation may have a brief delay.

### 6.4. Inspect Logs per Container

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c prepare-content
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c observer --tail=20
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c nginx --tail=20
```

`prepare-content` logs confirm init ran and finished; `observer` keeps printing heartbeats, and `nginx` records HTTP logs when requests arrive. Do not infer ordering strictly from log stream timestamps when clocks or log collectors have varying delays; cross-check status, events, and kubelet timelines.

If a container restarted and prior logs are retained, run `kubectl logs pod/lifecycle-web -c observer --previous`. `--previous` may report no data if the container never restarted or old logs were lost.

## 7. Testing Sidecar Readiness Without Restarting the App

This exercise intentionally uses `/work/agent-ready` to simulate sidecar readiness. Removing that file leaves the **`observer` process running** while its readiness probe fails—demonstrating readiness failure versus liveness failure.

### 7.1. Triggering a Readiness Failure in the Lab Namespace

First inspect current state:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web
```

Only on a confirmed lab cluster, remove the **test marker** inside `observer`:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  exec pod/lifecycle-web -c observer -- rm -f /work/agent-ready
```

Wait at least a few readiness intervals, then inspect:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get endpointslices \
  -l kubernetes.io/service-name=lifecycle-web -o yaml
```

Expected behavior:

- `observer` remains **Running**; its `exec` readiness probe returns non-zero because the file is missing.
- The Pod transitions to `Ready=False` / `ContainersReady=False` while `nginx` keeps running.
- The EndpointSlice marks the endpoint **not ready** (e.g., `ready: false`), so standard Service traffic stops routing new connections to that Pod; propagation is not instantaneous.
- Neither `nginx` nor `observer` restarts **solely because** readiness failed; inspect `restartCount` to distinguish from crash issues.

### 7.2. Restoring the Ready Condition

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  exec pod/lifecycle-web -c observer -- touch /work/agent-ready
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=Ready pod/lifecycle-web --timeout=90s
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web
```

Once the marker is restored and the readiness probe succeeds per interval, the Pod returns to Ready without recreating the Pod. In real systems, the marker must reflect an actual condition—such as a sidecar proxy having loaded config and opened listening sockets—not a manually created file.

**A common design mistake:** Using `livenessProbe` to test an external dependency can trigger continuous restarts across the system during transient outages. Readiness is usually more appropriate for gating traffic; liveness should answer whether the current container needs a restart to self-heal.

## 8. Practicing Termination and Jobs With Native Sidecars

### 8.1. Observing Termination of a Long-Running Pod

Using Pod `lifecycle-web`, open terminal A to watch:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pods --watch
```

In terminal B, once you have recorded test observations and confirmed this is the lab Pod:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab delete pod lifecycle-web
```

`nginx` has a 5-second `preStop` sleep to illustrate drain time; kubelet then stops `nginx` and afterward stops `observer`. If the Pod disappears quickly, `kubectl logs` can no longer read deleted Pod logs; proving **actual shutdown order** requires events, kubelet logs, or centralized logging with reliable timestamps. `get pods --watch` alone does not prove individual container stop order.

Deleting a bare Pod does not cause a Deployment to recreate it because no controller owns this Pod. The Service remains with no ready endpoints until a Pod is recreated or reconfigured.

### 8.2. Job Completing Despite an Infinite Native Sidecar

Create `native-sidecar-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: native-sidecar-job
  namespace: pod-lifecycle-lab
spec:
  backoffLimit: 0
  template:
    spec:
      restartPolicy: Never
      initContainers:
        - name: audit-agent
          image: busybox:1.36
          restartPolicy: Always
          command: ["/bin/sh", "-c"]
          args:
            - |
              trap 'echo "audit-agent stopping"; exit 0' TERM INT
              echo "audit-agent started"
              while true; do
                sleep 2
              done
      containers:
        - name: report
          image: busybox:1.36
          command: ["/bin/sh", "-c"]
          args:
            - |
              echo "report-success"
              sleep 2
              exit 0
```

Note that Pod-level `restartPolicy: Never` prevents the main job container from restarting inside the same Pod on failure; it **does not** override the native sidecar's own `restartPolicy: Always`.

In the lab cluster and namespace from Section 6:

```bash
kubectl --context=kind-lab-k8s apply --dry-run=server -f native-sidecar-job.yaml
kubectl --context=kind-lab-k8s apply -f native-sidecar-job.yaml
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab \
  wait --for=condition=complete job/native-sidecar-job --timeout=180s
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get jobs,pods
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  job/native-sidecar-job -c report
```

Expected result: the Job reaches condition `Complete` once `report` finishes successfully, even though `audit-agent` runs an infinite loop. Kubernetes terminates the native sidecar properly once the task completes. If this example used a legacy-style sidecar in `containers[]`, the endlessly running auxiliary process would keep the Pod/Job from completing.

### 8.3. Cleanup

In the lab cluster, if namespace `pod-lifecycle-lab` was created solely for this lesson and holds no resources to keep:

```bash
kubectl config current-context
kubectl --context=kind-lab-k8s get namespace pod-lifecycle-lab
kubectl --context=kind-lab-k8s delete namespace pod-lifecycle-lab
```

Deleting a namespace removes **all** namespaced resources inside it. If the namespace was already used for other work, inspect carefully and delete only the objects from this lab.

## 9. Troubleshooting by Container Lifecycle Phase

Before editing workloads, gather evidence in the exact namespace/context:

```bash
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get pod lifecycle-web -o wide
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab describe pod lifecycle-web
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab get events \
  --sort-by=.metadata.creationTimestamp
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c prepare-content
kubectl --context=kind-lab-k8s -n pod-lifecycle-lab logs \
  pod/lifecycle-web -c observer --tail=30
```

These commands apply **before deleting the Pod**. If you already ran step 8.1, recreate the Pod or substitute the name of an active workload instead of `lifecycle-web`.

| Symptom | Common Causes | Verification and Fix |
| --- | --- | --- |
| Pod stays `Init:...` too long | Regular init hasn't exited 0, slow image pull, or sidecar hasn't passed `startupProbe` | `describe pod`, `logs -c prepare-content` or `-c observer`; inspect Events |
| Regular init `CrashLoopBackOff` | Init script exits non-zero, non-idempotent logic, missing file/volume/permissions | Check exit code, container logs, `--previous` if available; fix init script and backoff |
| Sidecar Running yet app not created | Sidecar not yet marked `started` or subsequent regular init unfinished | Check `initContainerStatuses`, startup probe, and logs of later inits |
| `startupProbe` keeps failing | App/sidecar hasn't finished booting or wrong marker/endpoint | Check `describe pod`, probe exit code, path, timeout, and startup budget |
| `livenessProbe` causes continuous restarts | Overly strict probe, checking remote dependency, or app deadlock | Read Events, restart count, logs; adjust thresholds or health logic |
| Pod Running yet `Ready=False` | Main/sidecar readiness failing; custom ReadinessGate | Check conditions and per-container `ready`, verify probes and EndpointSlice |
| App Ready yet Service fails to reach backend | Service selector mismatch with Pod labels, unready endpoint, or network policy | `get svc -o yaml`, `get pods --show-labels`, `get endpointslices` |
| `kubectl logs` reports container not found | Typo in container name, Pod replaced or deleted | `kubectl get pod -o yaml` and check names in `spec.initContainers` / `spec.containers` |
| Apply rejects `restartPolicy` as invalid | Wrong YAML nesting or cluster lacks native sidecar support | Verify it is inside `initContainers[]`, check cluster version/features and dry-run output |
| Job lacks `Complete` though main finished | Legacy-style sidecar in `containers[]` still running or main errored | `describe job/pod`, locate still-Running container; design native sidecar properly |
| Pod force-killed before logs shipped | Grace period expired or sidecar ignores stop signals | Check termination budget, `preStop`, logs/infra; fix graceful shutdown |
| Container `OOMKilled` | Memory limit too low or unbounded memory growth | Check `lastState.terminated.reason`, requests/limits, and memory metrics if available |

### 9.1. Diagnostic Questions in Proper Order

1. **Has the scheduler assigned the Pod to a node?** If not, inspect `FailedScheduling` and resource requests/taints.
2. **Which regular init has not exited 0?** Check `initContainerStatuses`, exit codes, and logs.
3. **Has the native sidecar become `started`?** Check startup probe, running status, and timeout events.
4. **Have app containers been created/started?** Check image pulls, volume mounts, and container logs.
5. **Which container makes the Pod not Ready?** Separate main vs. sidecar readiness, gates, and EndpointSlices.
6. **Why did a container restart?** Identify liveness/startup probes, process crashes, or OOM; readiness failure alone never triggers restarts.
7. **Did the failure occur during shutdown?** Inspect `preStop`, SIGTERM handling, grace period, sidecar stop order, and log flushing.

Do not assume every Pod in `Init:...` means "broken init script"; it could be image pull, CNI, native sidecar startup probe, or node resources.

## 10. Designing Safe Lifecycles for Production Workloads

### 10.1. Separate "Runs Once Before" From "Must Live Alongside the App"

A regular init fits finite tasks such as rendering files from a ConfigMap, preparing short-lived credentials, or validating inputs. A native sidecar fits **continuous** helpers such as proxies, log forwarders, config syncers, or infrastructure access agents. If a component has an independent lifecycle, needs separate scaling, or serves multiple applications, consider a dedicated Deployment/DaemonSet and Service.

**Do not rely on `sleep 10` to enforce dependency ordering.** A service might boot in 1 second or 90 seconds depending on load. Use meaningful startup probes/conditions, and build applications to tolerate transient dependency outages rather than checking once during init.

### 10.2. Sidecar Permissions and Resources

Sidecars share the Pod network and can access commonly mounted volumes, so apply the same privilege constraints as app containers:

- Declare proper `resources.requests` and `limits` so scheduler/QoS account for sidecar consumption. Native sidecars consume resources throughout the Pod's lifetime; do not treat them as brief init jobs measured only at startup.
- Mount only strictly necessary volumes; consider `readOnly` and `securityContext` to minimize exposure/modification of sensitive data.
- Use a least-privilege ServiceAccount if Kubernetes API access is needed; never hand a sidecar a token or `cluster-admin` "just because it's a helper."
- Ensure sidecars catch and handle termination signals, flush logs, and close connections within the allotted grace period.
- For proxies/agents essential to serving requests, configure readiness to reflect that dependency. For non-essential telemetry, weigh the impact of marking Pods NotReady when the agent fails.

### 10.3. Connecting to Deployments, Services, and Desired State

In production, a Deployment manages Pod replicas and rolling updates per `spec`. Each new Pod passes through its own init chain and probes; the Deployment marks replicas `Available` based on readiness and `minReadySeconds` if configured.

- `kubectl apply` succeeding only confirms the API accepted the manifest.
- `kubectl rollout status deployment/<name>` monitors rollout progress, yet alerts, traffic, and real application behavior still require verification.
- Standard Services send traffic to endpoints deemed ready; readiness transitions propagate asynchronously.
- With autoscaling, HPA can add replicas, and each new Pod must traverse init; slow inits or misconfigured probes slow scale-out responsiveness.
- For storage, regular inits can populate `emptyDir`, while data needed beyond Pod lifetimes requires appropriate persistent storage (PVC/PV).

A sound workflow is **declare desired config → observe each lifecycle condition → verify against operational expectations → tune probes and dependencies from measured data**.

## 11. Self-Check Exercises

### Exercise 1 — Reading Startup Order

A Pod has this sequence:

1. Regular `init-A` runs for 3 seconds and exits 0.
2. `sidecar-B` has `restartPolicy: Always`, and its startup probe succeeds only after 20 seconds.
3. Regular `init-C` runs for 2 seconds and exits 0.
4. Two app containers `web` and `worker` sit in `spec.containers`.

Answer: Can `init-C` start right after `sidecar-B` spawns its process before its startup probe passes? Which app container is guaranteed to start first? Does `sidecar-B` remain alive after app containers start?

**Hint:** Kubelet enforces order during the init phase; the two app containers have no guaranteed startup order relative to one another.

### Exercise 2 — Readiness and Liveness

A Pod has container `web` and native sidecar `proxy`. `web` passes readiness; `proxy` fails readiness repeatedly while passing liveness. Which Ready condition will the Pod have? Will `proxy` be automatically restarted solely for readiness failures? How should Services handle the endpoint?

### Exercise 3 — Job Lifecycle

Why can a container in `containers[]` running `while true` keep a Job from reaching Complete, whereas a native sidecar in `initContainers[]` with `restartPolicy: Always` does not block completion? Explain in terms of app container exit conditions.

### Exercise 4 — Controlled Termination

An application needs 15 seconds to finish in-flight requests, and a log sidecar needs another 5 seconds to flush. With `terminationGracePeriodSeconds: 10`, what can happen? Which metrics/logs should you gather to pick an appropriate termination budget?

### Exercise 5 — Probe Design

A service takes 45–70 seconds to boot and occasionally loses database connectivity for 10 seconds. Propose roles for startup/readiness/liveness probes, trial thresholds, and explain why checking the database directly inside `livenessProbe` tends to cause cascading restarts.

## 12. Key Takeaways

- **Regular init containers must complete successfully** and execute sequentially; use them for finite, idempotent preparation tasks.
- **Native sidecars sit in `initContainers` with `restartPolicy: Always`**: they start during the init phase, keep running alongside the app, and support startup/readiness/liveness probes.
- **Sidecar `started` differs from sidecar `Ready`.** Startup probes gate startup progression; readiness governs serving eligibility and affects Pod/Service endpoints.
- **Readiness failures do not restart containers automatically; liveness/startup failures can.** Inspect events and root causes before loosening probes.
- **App containers stop before native sidecars; native sidecars stop in reverse order.** This behavior remains bounded by `terminationGracePeriodSeconds`.
- **Jobs can complete alongside long-running native sidecars**; legacy-style sidecars in `containers` can block completion.
- Every Pod lifecycle change must be verified against desired state, Pod conditions, logs, EndpointSlices, and real operational observations.

### References

- [Kubernetes — Init Containers](https://kubernetes.io/docs/concepts/workloads/pods/init-containers/)
- [Kubernetes — Sidecar Containers](https://kubernetes.io/docs/concepts/workloads/pods/sidecar-containers/)
- [Kubernetes — Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Pod Termination](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-termination)
- [Kubernetes — Jobs](https://kubernetes.io/docs/concepts/workloads/controllers/job/)
- [kubectl logs](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_logs/)
