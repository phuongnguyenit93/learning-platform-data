# Init Containers Running to Completion Before the Application Is Ready

## Learning Objectives

In Kubernetes, a Pod may need to **prepare runtime prerequisites** before the main application starts: generate configuration files, verify dependent resources, load initialization data, or confirm that an external service is reachable. **Regular init containers** perform that preparatory work and must **terminate successfully** before Kubernetes starts the application containers.

This lesson belongs to the **Pods and Containers** section, connecting knowledge of Pods, Deployments, Services, networking, storage, and desired state with deploying, updating, monitoring, and troubleshooting workloads on a cluster.

After this lesson, you will be able to:

1. Explain the role, execution order, and completion criteria of regular init containers.
2. Distinguish init containers, application containers, co-located supporting containers, and restartable-init sidecars.
3. Author Pod/Deployment manifests with multiple init containers and pass results to the app via shared volumes.
4. Understand retry behavior, resource limits, scheduling, and the impact of init container failures.
5. Inspect `status.initContainerStatuses`, the `Initialized` condition, Events, and logs to diagnose `Init:...` states.
6. Choose appropriate use cases, design safe, repeatable initialization steps, and avoid retaining unnecessary administrative privileges.

## 1. What Problem Do Init Containers Solve?

An application container should have a clear startup contract: when it starts running, the prerequisites **required to run** are already prepared. Init containers let you package preparation into one or more containers independent from the application image.

~~~mermaid
flowchart LR
    P["Pod created"]
    I1["Init 1: prepare config"]
    I2["Init 2: check preconditions"]
    A["App container starts"]
    R["Readiness achieved<br/>Pod can serve"]
    P --> I1
    I1 -->|"exit code 0"| I2
    I2 -->|"exit code 0"| A
    A -->|"probes and Ready condition"| R
    I1 -.->|"failure: retry per policy"| I1
    I2 -.->|"failure: retry per policy"| I2
~~~

A Pod can declare `spec.initContainers` alongside `spec.containers`:

~~~yaml
apiVersion: v1
kind: Pod
metadata:
  name: example
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command:
        - sh
        - -c
        - 'echo "Preparing environment"'
  containers:
    - name: app
      image: nginx:stable
~~~

For the **regular** init container above:

- Kubelet runs `prepare` before starting `app`.
- The `echo` command succeeds and exits with code `0`, so the init container is considered completed.
- Kubelet proceeds to start the application according to the Pod spec.
- If an init container fails, retry behavior depends on the Pod's `restartPolicy`, the actual error, and backoff mechanics.

Init containers fit when preparation work can **finish in finite time** and the application should not start until that work is done. They do not automatically solve dependency lifecycle issues throughout the entire time the application runs.

### Init Containers and Readiness Are Different

**Init completion** only states that preparation finished. **Application readiness (`Ready`)** is a separate condition typically checked after the application container starts.

For example, an init container generates a config file, yet Nginx can still fail due to an occupied port, invalid configuration syntax, or insufficient resources. In that case init succeeded, while the Pod remains not Ready.

Conversely, an application might retry database connections on its own and only report Ready once connected. Such cases do not necessarily need an init container waiting on the database upfront.

## 2. Lifecycle of Init Containers Inside a Pod

### 2.1. Sequential Execution, One Step at a Time

With **regular init containers**, Kubernetes executes entries in `initContainers` **strictly in declared order**:

1. Kubelet prepares the network sandbox, volumes, and prerequisites for running the Pod on the assigned node.
2. Kubelet creates and runs the first init container.
3. Only after the first init container exits successfully does kubelet run the second init container.
4. This repeats until **all regular init containers** complete successfully.
5. Kubelet starts containers in `containers`; application containers have no sequential startup guarantee like the init list.

For example, `initContainers: [check-config, prepare-data]` means `prepare-data` does not run before `check-config` finishes. This is convenient for multi-step dependencies, though overly long init chains also lengthen Pod startup times.

### 2.2. Exit Codes, `restartPolicy`, and Retries

A regular init container must exit successfully (typically exit code `0`). If the program exits non-zero, kubelet handles it according to the Pod's restart policy and retry mechanics:

| `Pod.spec.restartPolicy` | When a Regular Init Container Fails |
|---|---|
| `Always` | Kubelet continues retrying with backoff when eligible; Deployments normally use this policy. |
| `OnFailure` | Kubelet retries the failed container per policy. |
| `Never` | When an init container fails during initialization, the Pod is marked Failed instead of continuing to later steps. |

On repeated failures, restart wait intervals grow via **backoff**; thus a Pod can sit in `Init:CrashLoopBackOff` without ever starting application containers.

**Do not treat init containers as "run strictly once forever" operations.** Kubernetes may have to re-run initialization when a Pod is recreated, replaced during a rollout, or during certain Pod-level restarts/recoveries. Therefore, initialization logic should be **idempotent**: re-running must not corrupt data or produce unintended side effects.

### 2.3. Pod Status During Initialization

You may see `kubectl get pods` display recognizable statuses:

~~~text
NAME         READY   STATUS                 RESTARTS   AGE
web-abc123   0/1     Init:0/2               0          10s
web-def456   0/1     Init:1/2               0          12s
web-ghi789   0/1     Init:CrashLoopBackOff  3          1m
web-jkl012   1/1     Running                0          2m
~~~

This is **illustrative output**, not output from a live cluster. `Init:0/2` means zero regular init containers have completed out of two that must finish. `Init:1/2` means one step is done. `Init:CrashLoopBackOff` shows an init container is repeatedly failing and waiting between retries.

Do not equate the `STATUS` column in `kubectl get pods` with `status.phase` in the Kubernetes API. The STATUS column can show a specific *reason* such as `Init:ImagePullBackOff` while the Pod phase is still `Pending`.

### 2.4. Pod Initialized Does Not Mean Pod Ready

Kubernetes exposes separate conditions and container statuses:

| Field / Condition | Role |
|---|---|
| `status.conditions[type=Initialized]` | Indicates Pod initialization satisfies kubelet's criteria. |
| `status.initContainerStatuses` | Per-init-container state: Waiting, Running, Terminated, `lastState`, `restartCount`, etc. |
| `status.containerStatuses` | Status of application containers once started. |
| `status.conditions[type=ContainersReady]` | Whether application containers are considered Ready. |
| `status.conditions[type=Ready]` | Whether the Pod is ready per conditions, readiness gates, and probes. |

For Pods using only regular init containers, `Initialized=True` means the init containers completed successfully. Even so, application containers still must start; readiness probes and other conditions must pass before the Pod is Ready.

> **Important exception:** Kubernetes supports **sidecar containers** declared in `initContainers` with container-level `restartPolicy: Always`. This is a *restartable init container*: it starts in the init sequence yet keeps running alongside application containers. Therefore, the statement "every entry in `initContainers` must exit" **is false** for this kind of sidecar; see Section 6.

## 3. Which Data and Resources Are Shared?

### 3.1. Volumes Are Shared; Image Filesystems Are Not

Init containers and application containers belong to the **same Pod** and can mount the **same volume** to exchange data. Each container still has its own image filesystem; writing a file to the init container's own layer does not make it appear in the application's filesystem.

Example:

~~~yaml
spec:
  initContainers:
    - name: prepare
      image: busybox:1.36
      command: ["sh", "-c", "echo ready > /work/state.txt"]
      volumeMounts:
        - name: work
          mountPath: /work
  containers:
    - name: app
      image: busybox:1.36
      command: ["sh", "-c", "cat /data/state.txt; sleep 3600"]
      volumeMounts:
        - name: work
          mountPath: /data
  volumes:
    - name: work
      emptyDir: {}
~~~

Here `/work/state.txt` and `/data/state.txt` are the **exact same file on the volume** despite different mount paths. Removing those two `volumeMounts` would prevent the app from seeing the file created by the init container.

`emptyDir` is created when the Pod is bound to a node and persists for the **Pod's** lifetime on that node. It survives application container restarts, yet is deleted when the Pod leaves the node. Do not use `emptyDir` to store data that must survive Pod replacement.

### 3.2. Networking, Identity, and Environment

Containers in a Pod share the **network namespace** and typically the same Pod IP address. An init container can call other Services via cluster DNS, yet application containers **are not running yet** while a regular init container executes; waiting on the app at `localhost` inside an init container easily causes a deadlock.

Init containers can have separate images, commands, environments, volume mounts, security contexts, and resource limits from the application. Each container's fields must be declared explicitly; environment variables do not automatically copy from init to app. To pass results, use a shared volume or an explicitly designed mechanism.

The Pod's ServiceAccount can provide an identity to containers if its token is mounted. If an init container needs to call the Kubernetes API, apply least-privilege RBAC and avoid granting broad permissions to the whole Pod just for a small initialization step. Never print tokens or passwords to an init container's stdout.

### 3.3. Init Container Resources Affect Scheduling

The scheduler must account for sufficient resources for the initialization phase, **even when that phase lasts only briefly**.

For **regular init containers** (excluding restartable sidecars), considering each resource like CPU or memory:

- **Effective init request:** the **maximum** request among sequential init containers.
- **Application request:** the **sum** of requests of application containers expected to run concurrently.
- **Effective Pod request** used in scheduling is essentially the **greater** of the two, plus Pod overhead if configured.

Example:

| Container | CPU Request | Memory Request |
|---|---:|---:|
| Init `prepare-data` | 500m | 512Mi |
| Init `check-config` | 100m | 64Mi |
| App `web` | 200m | 128Mi |
| App `metrics` | 100m | 64Mi |
| **Effective Pod request** | **500m** | **512Mi** |

Combined application containers only need 300m CPU and 192Mi RAM, yet the Pod requires at least 500m CPU and 512Mi RAM to accommodate the largest init step. If nodes lack that capacity, the Pod can stay `Pending` with `FailedScheduling` before the init container even runs.

`limits` and actual scheduling formulas are also influenced by container types inside the Pod. **Restartable sidecars** can run concurrently with subsequent containers, so do not mechanically apply the simple `max(init, sum(app))` formula to Pods containing `initContainers`-based sidecars.

**Safe practice:** size requests/limits to real needs; avoid giving init containers needlessly inflated requests just because they run briefly. Conversely, requests lower than actual consumption can lead to OOM kills or node overload during simultaneous startups.

## 4. Practical Example: Init Generates Content for Nginx to Serve

Suppose you want Nginx to serve an HTML file generated when the Pod starts. The Nginx image does not need file-generation scripts; we use BusyBox in an init container and share the result via `emptyDir`.

~~~mermaid
flowchart LR
    P["Pod web"]
    I["initContainer: prepare-site<br/>writes /work/index.html"]
    V[("emptyDir: site-files")]
    N["container: nginx<br/>reads /usr/share/nginx/html/index.html"]
    S["Service web<br/>ClusterIP:80"]
    P --> I
    I -->|"writes file"| V
    V -->|"mounted at HTML dir"| N
    S -->|"routes to backend"| N
~~~

### Deployment and Service Manifest

Save the following as `web.yaml` when practicing on a test cluster:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: init-lab
  labels:
    app: web
spec:
  replicas: 2
  selector:
    matchLabels:
      app: web
  template:
    metadata:
      labels:
        app: web
    spec:
      initContainers:
        - name: prepare-site
          image: busybox:1.36
          command:
            - sh
            - -c
            - |
              set -eu
              printf '%s\n' 'Hello from a Kubernetes init container' > /work/index.html
              test -s /work/index.html
          resources:
            requests:
              cpu: 50m
              memory: 32Mi
            limits:
              cpu: 200m
              memory: 64Mi
          volumeMounts:
            - name: site-files
              mountPath: /work
      containers:
        - name: nginx
          image: nginx:stable
          ports:
            - name: http
              containerPort: 80
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 5
          resources:
            requests:
              cpu: 100m
              memory: 64Mi
            limits:
              cpu: 500m
              memory: 256Mi
          volumeMounts:
            - name: site-files
              mountPath: /usr/share/nginx/html
      volumes:
        - name: site-files
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: init-lab
spec:
  type: ClusterIP
  selector:
    app: web
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

**What happens when a Pod starts?**

1. The scheduler binds the Pod to a node with sufficient resources and matching constraints.
2. Kubelet prepares the `site-files` volume and runs init container `prepare-site`.
3. BusyBox creates `/work/index.html`, verifies it is non-empty, and exits with code `0`.
4. Kubelet starts container `nginx`, mounting the same volume at `/usr/share/nginx/html`.
5. Nginx serves the file at `/`; the readiness probe checks HTTP and returns success.
6. Once the Pod is Ready and selected by the Service, traffic to the Service can route to that Pod.

The two Pods from the Deployment **each have their own `emptyDir`** and their own init container. Init **does not run once across the whole Deployment**. Thus, the file-writing script here operates only on each Pod's local volume without competing for shared external resources.

Image tags `nginx:stable` and `busybox:1.36` are illustrative; production environments require image version/digest controls and provenance for reproducibility. The example uses internal HTTP and does not configure NetworkPolicies or infrastructure permissions beyond the lab scope.

## 5. When Should and Shouldn't You Use Init Containers?

### Appropriate Use Cases

| Need | What Init Container Does | Benefit |
|---|---|---|
| Generate config from available inputs | Renders templates to shared volume, validates format | Keeps app image lean, isolates prep tools. |
| Prepare local files | Creates directories, copies seed data, checks files | App needs neither those tools nor long-lived permissions. |
| Verify mandatory preconditions | Checks config, verifies access to stable dependencies | Blocks startup if minimal conditions are unmet. |
| Fetch small, controlled assets | Verifies hash, downloads asset into Pod volume | Data ready before app starts; needs timeouts, retries, source verification. |
| Run helper tooling once **per Pod** | Produces helper files for app then exits | Decouples prep logic from app image. |

### Cases Requiring Alternatives

**1. Waiting on another service forever.** If used merely to "wait until the database is ready," init containers can leave many Pods stuck whenever a dependency glitches. Applications also normally need connection retry logic **after startup** because a database can drop connections at any time.

Instead of always blocking startup, consider client retries with backoff, appropriate readiness/startup probes, and Service traffic control. Init can verify conditions **truly required only at startup**, not guarantee dependency health for the entire Pod lifetime.

**2. Database migrations meant to run once per release.** If placed in a Deployment with three replicas, **every Pod** can run the migration. Recreated or rolled-out Pods can re-run it too, risking race conditions, schema conflicts, or long locks.

For release-wide migrations, use a **dedicated Job**, deployment pipeline, or migration tooling with proper locking/concurrency control. Evaluate rollback and schema compatibility before deploying new application versions.

**3. Running long-lived services.** If you need a continuously running log shipper, proxy, or sidecar, a regular init container does not fit because it **must exit** before the app starts. Use a sidecar container with an appropriate lifecycle, or a restartable init container when your runtime/cluster version supports it.

**4. Making risky infrastructure changes.** Do not give an init container root/privileged access to alter host firewalls, host filesystems, or cluster RBAC when the task only needs local file preparation. Apply least privilege and clear separation of responsibilities.

## 6. Distinguishing Regular Init From Restartable Init Sidecar Containers

In modern Kubernetes, sidecars can be declared under `spec.initContainers` with **container-level `restartPolicy: Always`**. This is a **restartable init container**. It starts in init order, yet kubelet proceeds to subsequent containers once the sidecar is confirmed started via startup mechanics, **without requiring the sidecar to exit**.

Illustrative structural example (image `registry.example.com/helper:1.0` is a placeholder; do not deploy verbatim):

~~~yaml
spec:
  initContainers:
    - name: helper-sidecar
      image: registry.example.com/helper:1.0
      restartPolicy: Always
      startupProbe:
        exec:
          command: ["/bin/sh", "-c", "test -f /run/ready"]
        periodSeconds: 2
  containers:
    - name: app
      image: nginx:stable
~~~

With this structure, the sidecar keeps running while container `app` runs. The sidecar's startup condition gates when later steps begin. If the sidecar has a readiness probe, its readiness also contributes to Pod Ready status.

| Criterion | Regular Init Container | Restartable Init / Sidecar |
|---|---|---|
| Where declared | `spec.initContainers` | `spec.initContainers` |
| Container-level `restartPolicy` | Not set to `Always` as a sidecar | `restartPolicy: Always` |
| Exits before app starts | **Yes**, must exit successfully | **No**, continues running |
| Typical workload | One-time prep per Pod | Proxy, helper/agent running concurrently |
| Probes on container | Regular init does not use app-style liveness/readiness/startup probes | Supports probes appropriate for sidecars |
| Resource calculation | Peak across sequential inits | Must account for sidecar running concurrently with other containers |

Common misconception: `Initialized=True` on a Pod with a restartable init container **does not mean** all items in `initContainers` have exited; the sidecar can stay running until the Pod terminates.

Do not set `restartPolicy: Always` on an init container just to "work around an init that won't exit": switching to a sidecar fundamentally changes lifecycle and resource accounting. Choose based on actual functional requirements.

## 7. Diagnosing a Pod Stuck in the Init Phase

### 7.1. Start From the Pod and Events

For a Pod whose application is not running yet:

~~~bash
kubectl -n init-lab get pods -o wide
kubectl -n init-lab describe pod POD_NAME
kubectl -n init-lab get pod POD_NAME -o yaml
kubectl -n init-lab get events --sort-by=.lastTimestamp
~~~

Replace `POD_NAME` with the name from `get pods`. In YAML output, inspect:

~~~yaml
status:
  conditions:
    - type: Initialized
      status: "False"
  initContainerStatuses:
    - name: prepare-site
      restartCount: 2
      state:
        waiting:
          reason: CrashLoopBackOff
~~~

This is an **illustrative excerpt**. `Initialized=False` shows the Pod has not passed initialization per kubelet conditions; `restartCount: 2` shows the init container has restarted multiple times, and `state.waiting.reason` gives a direct diagnostic clue.

### 7.2. View Logs of the Right Init Container

~~~bash
# Logs from the most recent or current init container run if available
kubectl -n init-lab logs POD_NAME -c prepare-site

# Previous logs if the init container restarted and logs are still available
kubectl -n init-lab logs POD_NAME -c prepare-site --previous
~~~

Do not blindly run `kubectl logs POD_NAME` on multi-container Pods, as it may pick a default container other than the failing init container. If the init container has never been created or started (e.g., image pull failure), there may be **no logs at all**; read Events/`describe` instead.

### 7.3. Mapping Symptoms to Causes

| Symptom | Likely Areas | What to Check |
|---|---|---|
| `Pending` and `FailedScheduling` | Init requests too large, taints/tolerations, affinity, quota, or unbound storage | Pod Events, resource requests, node allocatable, PVCs. |
| `Init:ImagePullBackOff` | Wrong image/tag, registry error, DNS, TLS, or `imagePullSecrets` | `describe pod`, image name, registry permissions, node network. |
| `Init:CrashLoopBackOff` | Script returns non-zero exit code, bad config, volume write permissions, unready dependency | `logs -c init-name`, `--previous`, command/env/volumeMounts. |
| Prolonged `Init:0/2` | First init step hasn't exited or is hanging on external wait | Logs of first init, timeouts, dependencies, network policies. |
| Prolonged `Init:1/2` | Second init step hasn't completed | Identify second init name via spec/statuses, read its logs. |
| Init succeeded yet Pod not Ready | App container error, readiness/startup, image/volume, or networking | `status.containerStatuses`, readiness probe, app logs. |
| Pod recreated and re-runs init | Deployment rollout, eviction, node replacement, Pod replacement | Events, ReplicaSet, ownerReferences, rollout history. |

### 7.4. File and Volume Errors

If the init script writes to a path outside the shared volume, the application will not see the output. If the mount path is right yet lacks write permission, init may fail with `Permission denied`. If a file is partially written and the script still exits `0`, the app may start with corrupt data.

For critical files, write safely: write to a temporary file on the **same filesystem**, verify contents/checksum, and rename atomically before exiting. Avoid letting init exit `0` before output has been validated.

## 8. Hands-On Lab: Observing Init and the Nginx App

**Prerequisites:** a test cluster (e.g., kind or minikube), valid kubeconfig, `kubectl`, and permissions to create namespaces, Deployments, and Services. Never test in production. Steps below create and delete only the `init-lab` namespace you own.

### Step 1 — Confirm Context and Permissions

~~~bash
kubectl config current-context
kubectl cluster-info
kubectl auth can-i create namespaces
~~~

If `current-context` does not point to your lab cluster, stop write operations and switch to the right context. If you lack permission to create namespaces, ask an admin for a lab namespace and update the namespace name in the manifest to match your allowed scope.

~~~bash
kubectl create namespace init-lab
~~~

### Step 2 — Preview and Deploy

Save the YAML from Section 4 into `web.yaml` on your lab machine, then:

~~~bash
kubectl apply --dry-run=server -f web.yaml
kubectl diff -f web.yaml
kubectl apply -f web.yaml
~~~

`kubectl diff` returns exit code `1` when expected differences exist; that is not automatically an error. A successful `kubectl apply` only confirms the create/update request was accepted, not that Pods are Ready.

### Step 3 — Watch Pods Transition From Init to Running

~~~bash
kubectl -n init-lab get pods -l app=web --watch
~~~

Open a second terminal:

~~~bash
kubectl -n init-lab get deployment web
kubectl -n init-lab get replicasets
kubectl -n init-lab get pods -l app=web -o wide
kubectl -n init-lab rollout status deployment/web --timeout=180s
~~~

If init finishes very quickly, `--watch` might miss showing `Init:0/1`. That does not mean init was skipped: inspect `initContainerStatuses` and logs to confirm it ran.

### Step 4 — Read Init Container Status and Logs

Get a Pod name from `kubectl get pods`, then run:

~~~bash
kubectl -n init-lab describe pod POD_NAME
kubectl -n init-lab get pod POD_NAME -o jsonpath='{.status.initContainerStatuses}'
kubectl -n init-lab logs POD_NAME -c prepare-site
~~~

In the Pod YAML, look for `status.initContainerStatuses` showing `state.terminated.reason: Completed` and `exitCode: 0`. Once updated, the `Initialized` condition will show `status: "True"`. `logs` may output nothing if the init container wrote the file successfully without printing messages; that is normal.

The JSONPath command above uses single quotes for Bash/zsh. In PowerShell/CMD, adjust quoting syntax for your shell.

### Step 5 — Verify the File Served by the Application

~~~bash
# Reach the app container in a Ready Pod of the Deployment
kubectl -n init-lab exec deployment/web -c nginx -- \
  cat /usr/share/nginx/html/index.html
~~~

Expected output:

~~~text
Hello from a Kubernetes init container
~~~

Next, test accessing content via the Service with local port-forwarding:

~~~bash
# Terminal 1: keep this running
kubectl -n init-lab port-forward service/web 8080:80

# Terminal 2: once port-forward is ready
curl http://127.0.0.1:8080/
~~~

If port `8080` is occupied, choose another local port. `port-forward` is primarily for lab/diagnostics, not a replacement for production service exposure. Backend Pods must be running and the API server must permit the required connection.

### Step 6 — Observe Init Re-Running When Pods Are Replaced

In the lab cluster, when you want to observe a fresh startup cycle:

~~~bash
kubectl -n init-lab rollout restart deployment/web
kubectl -n init-lab rollout status deployment/web --timeout=180s
kubectl -n init-lab get pods -l app=web -o wide
~~~

`rollout restart` updates the Pod template to create new Pods per the Deployment's rollout strategy. **Each new Pod** runs its own init container again; old app containers can continue serving during the rollout depending on strategy and readiness. Do not run this on production workloads without evaluating disruption impact.

### Step 7 — Cleanup

Stop `--watch` and `port-forward` with `Ctrl+C`. Confirm the namespace is the lab environment you created and holds no one else's resources:

~~~bash
kubectl config current-context
kubectl -n init-lab get deployments,services,pods
kubectl delete namespace init-lab
~~~

Deleting a namespace requests deletion of all namespaced resources inside it; this is why you should only use a dedicated namespace name for practice.

## 9. Designing Safe Init Containers for Real Workloads

### 9.1. Idempotency and Error Handling

Good preparation logic should be:

- **Safe to re-run:** write/overwrite output cleanly without duplicating entries or corrupting state on kubelet retries.
- **Clear success condition:** exit `0` only after verifying all required output exists.
- **Reasonable timeouts:** network calls must not hang forever. Use timeouts, bounded attempts, and limited backoff in commands; if preconditions aren't met, exit non-zero so kubelet handles retries.
- **Concise diagnostic logs:** log failure reasons without printing secrets, private keys, or sensitive data.
- **Recovery/rollback aware:** for shared external state, know before/after states across retries.

Example external dependency polling loop in BusyBox (illustrative only; tune endpoint and retry policy for your app):

~~~sh
#!/bin/sh
set -eu
i=0
while [ "$i" -lt 30 ]; do
  if wget -q -T 3 -O /dev/null http://dependency:8080/health; then
    echo "Dependency reachable"
    exit 0
  fi
  i=$((i + 1))
  sleep 2
done
echo "Dependency did not become reachable" >&2
exit 1
~~~

If the dependency being waited on is the Pod's own app container, it will not have started yet, causing a deadlock. For dependencies outside the Pod, one successful check at startup does not guarantee the dependency stays healthy later: the app must still handle disconnections and manage readiness accordingly.

### 9.2. Permissions and Secrets

Do not default to running init containers in `privileged` mode or as root just to write files. Configure `securityContext`, `runAsUser`, volume ownership, `fsGroup`, `readOnlyRootFilesystem`, and network policies per actual requirements.

When secrets are strictly required:

- Mount secrets / read configs via supported mechanisms; never hard-code credentials in manifests or log them in scripts.
- Grant only minimal RBAC/ServiceAccount and filesystem permissions needed for the step.
- Do not copy secrets into image layers or unnecessarily broad volumes.
- When workloads use Secrets that rotate, design how updates happen; a completed init container **will not automatically** regenerate config files when a Secret changes.

### 9.3. Resource Planning and Scalability

A Deployment with `replicas: 10` can spin up ten init containers preparing data simultaneously. If each init downloads a large file from an external source, that source can get overloaded. Set appropriate requests/limits and avoid repeating heavy initialization per Pod; consider caching, a separate init Job, or pre-building artifacts in pipelines.

When HPA scales replicas up, **new Pods must also pass through the init phase** before becoming Ready. Slow initialization can delay responding to traffic spikes; monitor Pod-creation-to-Ready latency and causes of init delays.

### 9.4. Do Not Turn Init Containers Into Brittle Dependencies

Some checks belong **before startup**, such as validating config file syntax; others belong in the application's runtime lifecycle, such as network connections that can drop and recover. If an init container blocks on an unstable dependency, kubelet cannot "skip" init to start the app: the Pod remains stuck with no ready endpoints.

Good design typically combines:

1. Init to generate or validate baseline data needed at startup.
2. Startup/readiness probes on the app container to reflect serving readiness.
3. Retries/circuit breakers inside the app for external dependencies throughout its lifetime.
4. Observability via metrics, logs, and Events to distinguish init-phase from runtime-phase failures.

## 10. Common Misconceptions

| Misconception | Correct Understanding |
|---|---|
| "Init containers finished means the Pod is Ready." | Init success only finishes prep; the app still has to start and pass readiness. |
| "Init containers run in parallel." | Regular init containers run **sequentially in declared order**. |
| "Init runs only once for the entire Deployment." | **Each Pod** runs its own init; new Pods or retries can run it again. |
| "Writing a file inside the init image makes it readable by the app." | You must use a shared volume or explicit data-transfer mechanism. |
| "`Init:ImagePullBackOff` means a script bug." | The container could not run because its image failed to pull; check Events and registry/network. |
| "To make the app run, just turn init into a `restartPolicy: Always` sidecar." | Sidecars have different lifecycles, probes, and resource demands; use only when functionally appropriate. |
| "Pods in the same Deployment share `emptyDir`." | `emptyDir` belongs to **each Pod**, never shared across Pods. |
| "Init guarantees the database stays available." | Checking at startup does not prevent dependencies from failing later. |
| "Running a DB migration in a Pod's init guarantees once-per-system execution." | Multiple replicas/retries/rollouts can re-run migrations; use dedicated coordination. |

## 11. Self-Check Questions

1. A Pod has three regular init containers; the second step fails. Will the third step and the app container start? What happens next with `restartPolicy: Always`?
2. Why isn't `Init:CrashLoopBackOff` always visible in the application container's logs?
3. You want init to generate a config file and Nginx to read it. Why are `volumeMounts` required on both containers?
4. A Pod has one init container requesting 700m CPU and one app container requesting 100m CPU. What is the minimum CPU request the scheduler must consider (ignoring Pod overhead and sidecars)?
5. What is the difference between `Initialized=True` and `Ready=True`? When a Pod uses a restartable sidecar, how should `Initialized` be interpreted?
6. A Deployment has five replicas, each with an init container updating the same database schema. What concurrency and retry risks arise? What deployment option fits better?
7. Why might an init container waiting on an HTTP endpoint of the Pod's own app never finish?
8. When a rollout gets stuck at `Init:ImagePullBackOff`, what should you inspect before editing the init script?
9. Does `emptyDir` retain data when the Nginx container restarts? What happens when the Pod is deleted and a replacement Pod is created?
10. When HPA scales from two to ten Pods, how can init duration and cost affect responsiveness to load?

**Takeaway:** a regular init container is an **ordered initialization gate**: once it completes successfully, application containers are allowed to start. It cleanly separates setup from application code, yet does not replace readiness checks, in-app retries, or shared-data coordination. When designing and operating workloads, track init statuses, manage volumes/resources properly, write idempotent tasks, and clearly distinguish restartable sidecars to run Kubernetes safely, observably, and debuggably.
