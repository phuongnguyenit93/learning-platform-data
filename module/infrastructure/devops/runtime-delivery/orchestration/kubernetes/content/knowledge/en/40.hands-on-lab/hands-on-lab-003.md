# Supplying Configuration and Secrets, Setting Resources, and Configuring Probes

> **Chapter:** Hands-on Lab
>
> **Context:** Deploy a small HTTP application on Kubernetes using a Deployment and Service; provide configuration via ConfigMap, sensitive data via Secret, define CPU/memory/ephemeral-storage requests and limits, and use startup, readiness, and liveness probes to control traffic eligibility and detect broken processes. This lab emphasizes **desired state**, verifiability, RBAC, security, and safe troubleshooting.

## 1. Problem Statement and Target Outcomes

The development team needs to deploy a **checkout-demo** service onto a cluster. The service has three operational requirements:

1. The application name and display message must come from a **ConfigMap**, allowing non-sensitive configuration changes without rebuilding the container image.
2. An illustrative **API_TOKEN** value must be supplied via a **Secret**, never hardcoded into the image or stored in application source code. This lab **does not use real credentials**.
3. Pods only receive traffic once started, reading valid configuration, and holding a token; simultaneously, the scheduler needs resource requirements and kubelet needs limits to prevent unbounded container resource usage.

The app simulates a realistic scenario: **the process is alive but temporarily unready to serve**. We will switch configuration to **mode = blocked**, observe readiness transition to False, watch the Service lose eligible endpoints while containers **do not restart merely because readiness failed**. When configuration returns to **mode = ready**, the Pods resume serving.

### Skills Gained

After this lab, you will be able to:

- Choose appropriately between **ConfigMap/Secret**, **environment variables**, or **projected volumes** for each configuration type.
- Explain why modifying a ConfigMap/Secret **does not necessarily** update environment variables inside already-running containers.
- Configure **startupProbe, readinessProbe, and livenessProbe** for their distinct purposes, avoiding unnecessary restart loops.
- Select requests and limits for **CPU, memory, and ephemeral-storage**, and interpret **Pending, OOMKilled, and DiskPressure** conditions.
- Deploy multiple replicas via a **Deployment**, have a **Service** select Ready Pods, and inspect **EndpointSlices**.
- Verify via **kubectl**, HTTP request flows, and controller status; perform config rollbacks and clean up the lab safely.

### Lab Flow Diagram

~~~mermaid
flowchart LR
    C["ConfigMap lab-settings"] -->|APP_NAME env| D["Deployment lab-api"]
    C -->|app.ini mounted file| D
    S["Secret lab-credentials"] -->|API_TOKEN env| D
    CODE["ConfigMap lab-code<br/>Python HTTP demo"] -->|app.py mounted file| D
    D --> P1["Pod 1: startup / readiness / liveness"]
    D --> P2["Pod 2: startup / readiness / liveness"]
    P1 --> E["EndpointSlice<br/>ready endpoints"]
    P2 --> E
    E --> SV["Service lab-api"]
    CLIENT["Pod lab-client"] --> SV
    SV --> P1
    SV --> P2
~~~

**Key boundary:** ConfigMaps and Secrets supply data to workloads; probes generate signals for kubelet; Kubernetes controllers and Service/EndpointSlice act on that status. No single component handles all of these responsibilities.

## 2. Prerequisites and Safety Boundaries

**Suitable environment:** a lab or staging cluster; an isolated namespace containing no one else's workloads. You need **kubectl** configured to the right context, permissions to create a namespace or an already-assigned dedicated namespace, plus permissions to create ConfigMaps, Secrets, Deployments, Services, and Pods within the lab scope.

Do not apply these configurations directly to production. **The Python HTTP server in the example is purely instructional code** and does not replace a production app server, TLS termination, authentication, or performance testing.

### Verifying Context and Permissions

~~~bash
kubectl config current-context
kubectl get nodes -o wide
kubectl auth can-i create namespaces
kubectl auth can-i create deployments -n config-probe-lab
kubectl auth can-i create configmaps -n config-probe-lab
kubectl auth can-i create secrets -n config-probe-lab
kubectl auth can-i create services -n config-probe-lab
~~~

These **kubectl auth can-i** checks only inspect permissions; results may differ before the namespace exists. If you lack permission to create namespaces, **use only a dedicated namespace provisioned by the platform team** after consistently updating namespace names across manifests and commands; `cluster-admin` is not required for this lab.

### Data Protection Rules

- **API_TOKEN is a dummy placeholder**, such as **LAB_ONLY_NOT_A_REAL_SECRET**. Never put real tokens into templates, shell history, or repositories.
- Do not run **kubectl get secret -o yaml** during demos or paste it into reports; the **data** field is base64-encoded, **not encrypted security**.
- Do not dump all environment variables via **env** or **printenv** because doing so may inadvertently expose tokens.
- Practice readiness toggles **only inside the lab namespace**; never alter ConfigMaps or Secrets of user-facing services.
- Do not attempt to fill disks, force OOMs, or block CNI on shared nodes. Those scenarios are analyzed via signals and examples rather than breaking real infrastructure.

### Required Resources

Helm charts or operators are **not required** for this lab. Standard Kubernetes manifests are used so learners clearly see the underlying mechanics. Each illustrative Python Pod requests **100m CPU, 64Mi memory, 32Mi ephemeral-storage**. Additional capacity is needed for system components, images, the test client Pod, and rollouts with **maxSurge = 1**; do not assume 128Mi RAM total is enough for the whole node.

**Files on the lab machine:** **lab-stack.yaml**, **lab-settings-v2.yaml**, **lab-settings-blocked.yaml**, and **lab-secret-v2.yaml** (the last file is for optional dummy Secret rotation). Only **lab-stack.yaml** contains the full initial stack manifest.

## 3. Choosing ConfigMap, Secret, and Injection Methods

### 3.1. ConfigMap for Non-Sensitive Data

ConfigMaps suit **application names, feature flags, non-secret endpoints, logging settings, and JSON/INI/YAML config files** read by applications.

Two common injection methods exist:

| Method | How it is used | Updates when resource changes |
| --- | --- | --- |
| **configMapKeyRef / envFrom** | Maps one or more keys into environment variables at container creation | **Does not auto-update** values inside running processes; new containers/Pods are required for new values |
| **ConfigMap volume projection** | Mounts keys as files inside the container | Kubelet can refresh files **after a sync delay**; the app must re-read or support reload to see new content |

Notes:

- **Do not use subPath** if you expect ConfigMap/Secret files to update automatically: `subPath` mounts do not receive projected volume updates through the standard mechanism.
- A ConfigMap or Secret marked **immutable: true** cannot have its `data` field edited normally; you must version/replace it and update references rather than relying on hot updates.
- ConfigMaps do not secure sensitive information; data resides in the Kubernetes API/etcd subject to corresponding access controls.
- Updating a projected volume file **does not force an app to reload** if it reads the file only once at startup. In this lab, the HTTP handler reads the file on **every request** for clear observation.
- When a resource is deleted, a key is missing, or a reference is invalid, Pod startup/mount behavior depends on **optional** and the reference type; read Pod Events instead of guessing.

### 3.2. Secret for Data Requiring Protection

Secret is the Kubernetes API resource designed to hold sensitive data such as tokens, passwords, or certificates. **A Secret is not by itself a complete secret management system.**

| Goal | Approach | Risk if done wrong |
| --- | --- | --- |
| Runtime token | **secretKeyRef** or projected Secret volume | Logging values, passing via CLI/shell history |
| Automated credential issuance/rotation | Secret manager + workload identity / secret operator per policy | Long-lived tokens, inability to revoke |
| Restricting readers | Kubernetes RBAC, namespace and ServiceAccount scoping | Overly broad **get/list secrets** permissions |
| Storage protection | Encryption at rest / KMS when configured and verified | Mistaking base64 for encryption |
| Token in active process | App reload support or controlled restart | Secret updated while process still uses old token |

**Secrets injected via environment variables** are read when the container starts. Updating the Secret afterward **does not update environment variables in running containers**. With a projected Secret volume without `subPath`, kubelet can refresh the file, though the app still needs to reload it alongside a compatible credential transition strategy.

**Never place real tokens directly in values files, ConfigMaps, images, `--from-literal` commands, or manifests committed to Git.** Lab manifests use dummy values so they run standalone. In production, use an approved secret management tool and keep plaintext values out of source control.

### 3.3. Why Not Hardcode Configuration into Images?

A built image should remain a relatively immutable **application artifact**: the same digest can move from staging to production while configuration is supplied per environment with proper access controls. This supports release governance, auditing, and rollbacks. However, every configuration item needs a **contract**: key name, data type, default, required/optional status, impact on change, and reload strategy.

Putting **app.py** inside a ConfigMap in this lab merely simplifies the learning setup. **Production apps must be built into tested, digest-pinned images with provenance controls**, not distributed as runtime code in ConfigMaps as a primary release mechanism.

## 4. Requests, Limits, and Conditions for Stable Pods

### 4.1. Requests Guide Scheduling; Limits Constrain Runtime

| Resource | Request | Limit / enforcement mechanism | Operational risk |
| --- | --- | --- | --- |
| **CPU** | Scheduler compares requested CPU against Node Allocatable; sets proportional CPU shares | CPU quota can cause **throttling** above limit via cgroups/runtime | Elevated p95/p99 latency even while Pod stays Ready |
| **Memory** | Scheduler checks memory request; affects QoS/eviction | Memory limit enforced by cgroup; exceeding can trigger **OOMKilled** | Container restarts and lost endpoints |
| **Ephemeral-storage** | Scheduler accounts for local ephemeral-storage requests where supported | Kubelet may **evict the Pod** when measured usage exceeds limits | Pod Failed/Evicted, `emptyDir` data lost |
| **Pod count / other resources** | Node/cluster caps and extended resources | Per respective resource/driver mechanism | Pod Pending despite CPU/memory appearing free |

**The scheduler primarily uses requests, not live CPU/memory usage snapshots.** A node with low live CPU usage can still reject a Pod if existing requests saturate Node Allocatable or if topology/taints/quotas conflict.

### 4.2. Choosing a Starting Point

Example for each Python Pod in the lab:

~~~yaml
resources:
  requests:
    cpu: "100m"
    memory: "64Mi"
    ephemeral-storage: "32Mi"
  limits:
    cpu: "500m"
    memory: "128Mi"
    ephemeral-storage: "128Mi"
~~~

**Explanation:**

- **100m CPU** represents a request for 0.1 CPU core in Kubernetes units.
- **500m CPU** is a quota corresponding to 0.5 core as enforced by the runtime/cgroup; heavy CPU load can cause throttling, and it does not mean "half a dedicated physical core."
- **64Mi memory request** and **128Mi limit** are learning assumptions, not sizing for real business workloads.
- **32Mi ephemeral-storage request** covers local ephemeral data per Kubernetes accounting and does not include the node's shared image cache as part of the Pod's dedicated quota.
- Because memory request is below limit and CPU request is below limit, the Pod generally falls into **QoS Burstable** unless special conditions apply; it is not Guaranteed.

**In production:** derive resources from metrics and benchmarks on the same workload type, separating cold-start from steady-state, and check p95/p99 latency, GC/runtime overhead, memory peaks, HPA signals, and post-node/zone-loss load. Never raise limits indefinitely without understanding the root cause of resource exhaustion.

### 4.3. ResourceQuota, LimitRange, and Node Allocatable

Namespaces with **ResourceQuota** or **LimitRange** may mandate requests/limits, reject Pods exceeding quota, or inject different defaults. Thus, when a Pod is Pending, also check:

~~~bash
kubectl -n config-probe-lab get resourcequota,limitrange
kubectl get nodes -o wide
kubectl describe node NODE_NAME
~~~

Replace **NODE_NAME** with the actual node name. **kubectl top** (when metrics-server is available) shows current CPU/memory usage and does not replace **Allocated resources** in **describe node** or capacity planning during rollouts.

## 5. Three Probe Types: Startup, Readiness, and Liveness

The three probes have different mechanisms and consequences. They should not all blindly test an external dependency in the same way.

| Probe | Question | On failure | How to configure |
| --- | --- | --- | --- |
| **startupProbe** | Has the app **finished starting up** so other probes are meaningful? | Above failure threshold, kubelet may **restart the container** | Allocate enough budget for actual cold start |
| **readinessProbe** | Should the Pod **receive new Service traffic right now**? | Container keeps running; Pod becomes **NotReady** and endpoint is excluded from normal Service routing | Check ability to serve real requests, including critical dependencies if applicable |
| **livenessProbe** | Is the process **wedged or in a state requiring restart**? | Above failure threshold, kubelet **restarts the container** | Avoid restarting on transient external dependency blips |

### Pod Startup Flow

~~~mermaid
flowchart TD
    A["Container process starts"] --> B{"startupProbe succeeds?"}
    B -->|No, retry budget left| B
    B -->|Threshold exceeded| R["Kubelet restarts container"]
    R --> A
    B -->|Yes| C["Enable readiness and liveness evaluation"]
    C --> D{"readinessProbe succeeds?"}
    D -->|Yes| E["Pod Ready; eligible for Service endpoints"]
    D -->|No| F["Pod NotReady; excluded from normal new Service traffic"]
    F --> D
    E --> G{"livenessProbe fails past threshold?"}
    G -->|Yes| R
    G -->|No| D
~~~

This is a logical behavior diagram; kubelet probes periodically and states also depend on EndpointSlice propagation, datapath sync, and other containers in the Pod. Readiness False **does not automatically sever all existing connections** or guarantee every proxy stops sending traffic instantaneously.

### Choosing Sensible Thresholds

In the lab:

~~~yaml
startupProbe:
  httpGet:
    path: /startupz
    port: http
  periodSeconds: 2
  failureThreshold: 15
  timeoutSeconds: 1

readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 2
  timeoutSeconds: 1
  failureThreshold: 2

livenessProbe:
  httpGet:
    path: /healthz
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
~~~

- **Startup budget** is approximately **15 × 2 = 30 seconds** for app startup, aside from scheduling/runtime overhead. The lab simulates a **6-second warm-up**, comfortably fitting within this budget on a normal cluster.
- **Readiness** checks frequently because it governs traffic routing. Liveness runs slower to avoid restarting on brief hiccups.
- **timeoutSeconds** must reflect probe handler latency and should not be set smaller than real I/O behavior.
- Choose **failureThreshold** and **successThreshold** based on load and flapping behavior; liveness/startup have specific threshold rules. Only use fields supported by your API version.
- Do not put side effects, database writes, or long-held locks inside probe handlers.

### Distinguishing Dependency Failures

If an external database is temporarily unavailable, the app may need **readiness=False** to stop receiving new traffic, while **liveness** usually stays True if the process is healthy and retrying connections. Restarting every replica continuously just because the database is slow can make recovery harder.

Conversely, readiness should not automatically turn False just because a non-critical dependency (such as analytics or email delivery) fails if checkout can still operate safely in degraded mode. **The readiness contract must reflect the ability to serve critical endpoints.**

## 6. Preparing the Complete Lab Manifest

Create a file **lab-stack.yaml** on the lab machine with the exact content below. It contains **5 resources**: configuration ConfigMap, dummy Secret, test HTTP code ConfigMap, Deployment, and Service. The Namespace is created in the next step.

### 6.1. File lab-stack.yaml

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab"
  app.ini: |
    [app]
    mode = ready
    message = Hello from ConfigMap v1
---
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: config-probe-lab
type: Opaque
stringData:
  API_TOKEN: "LAB_ONLY_NOT_A_REAL_SECRET"
---
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-code
  namespace: config-probe-lab
data:
  app.py: |
    import os
    import time
    from configparser import ConfigParser
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

    CONFIG_PATH = "/etc/lab-config/app.ini"

    def read_settings():
        parser = ConfigParser()
        try:
            if not parser.read(CONFIG_PATH, encoding="utf-8"):
                return "blocked", "configuration file missing"
            mode = parser.get("app", "mode", fallback="blocked")
            message = parser.get("app", "message", fallback="unset")
            return mode, message
        except Exception:
            return "blocked", "invalid configuration"

    class Handler(BaseHTTPRequestHandler):
        def send_text(self, status, message):
            payload = message.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def do_GET(self):
            if self.path == "/startupz":
                return self.send_text(200, "started\n")
            if self.path == "/healthz":
                return self.send_text(200, "process-alive\n")

            mode, message = read_settings()
            ready = mode == "ready" and bool(os.environ.get("API_TOKEN"))

            if self.path == "/readyz":
                return self.send_text(
                    200 if ready else 503,
                    "ready\n" if ready else "not-ready\n",
                )
            if self.path == "/":
                if not ready:
                    return self.send_text(503, "not ready\n")
                app = os.environ.get("APP_NAME", "unknown")
                return self.send_text(
                    200,
                    f"app={app}; message={message}\n",
                )
            return self.send_text(404, "not found\n")

    print("LAB: simulating startup work", flush=True)
    time.sleep(6)
    server = ThreadingHTTPServer(("0.0.0.0", 8080), Handler)
    print("LAB: listening on port 8080", flush=True)
    server.serve_forever()
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: lab-api
  namespace: config-probe-lab
  labels:
    app: lab-api
spec:
  replicas: 2
  minReadySeconds: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: lab-api
  template:
    metadata:
      labels:
        app: lab-api
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 20
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: api
          image: python:3.12-alpine
          imagePullPolicy: IfNotPresent
          command: ["python", "-B", "-u", "/opt/app/app.py"]
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: APP_NAME
              valueFrom:
                configMapKeyRef:
                  name: lab-settings
                  key: APP_NAME
            - name: API_TOKEN
              valueFrom:
                secretKeyRef:
                  name: lab-credentials
                  key: API_TOKEN
          volumeMounts:
            - name: settings
              mountPath: /etc/lab-config
              readOnly: true
            - name: app-code
              mountPath: /opt/app
              readOnly: true
            - name: tmp
              mountPath: /tmp
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          resources:
            requests:
              cpu: "100m"
              memory: "64Mi"
              ephemeral-storage: "32Mi"
            limits:
              cpu: "500m"
              memory: "128Mi"
              ephemeral-storage: "128Mi"
          startupProbe:
            httpGet:
              path: /startupz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /healthz
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
      volumes:
        - name: settings
          configMap:
            name: lab-settings
            items:
              - key: app.ini
                path: app.ini
        - name: app-code
          configMap:
            name: lab-code
            items:
              - key: app.py
                path: app.py
        - name: tmp
          emptyDir:
            sizeLimit: "32Mi"
---
apiVersion: v1
kind: Service
metadata:
  name: lab-api
  namespace: config-probe-lab
spec:
  type: ClusterIP
  selector:
    app: lab-api
  ports:
    - name: http
      port: 80
      targetPort: http
      protocol: TCP
~~~

### 6.2. Why Were These Settings Chosen?

| Manifest section | Meaning |
| --- | --- |
| **ConfigMap lab-settings.APP_NAME** | Supplies an environment variable at container startup |
| **ConfigMap lab-settings.app.ini** | Mounts a config file; Python re-reads it on every request to show projection updates |
| **Secret lab-credentials.API_TOKEN** | Simulates a secret required for readiness to become True |
| **ConfigMap lab-code.app.py** | Creates an HTTP app with three probe endpoints without needing a custom lab image build |
| **replicas: 2** | Two Pods allow observing Deployment/Service and Pod replacement |
| **minReadySeconds: 5** | Pods must remain Ready long enough before counting as Available for the Deployment |
| **maxSurge: 1, maxUnavailable: 0** | On rollout, creates a new Pod before removing available Pods; requires capacity for the surge Pod |
| **runAsNonRoot / drop ALL / RuntimeDefault** | Reduces privileges of the test process; requires an environment supporting Linux security contexts |
| **readOnlyRootFilesystem: true** | Blocks writes to the container root filesystem; uses a dedicated `emptyDir` for `/tmp` |
| **startupProbe** | Gives Python a 6-second warm-up without premature liveness/readiness checks |
| **readinessProbe** | Only Ready when **mode=ready** and `API_TOKEN` is present |
| **livenessProbe** | Verifies the HTTP server still responds, independent of config `mode` |
| **Service port 80 → Pod port 8080** | Allows clients to call **lab-api** without knowing Pod IPs |

**Why use a ConfigMap for `app.py` only in the lab?** It lets us run endpoints with the Python standard library without building/pushing a custom image. In real deployments, images must have explicit versions/digests, testing, provenance, and a proper release pipeline. A ConfigMap holding Python source code is not a safe default application delivery mechanism.

### 6.3. Gaps Relative to Production-Ready

- The application lacks TLS, authentication, standard structured logging/metrics, tracing, or production graceful shutdown.
- Health handlers are intentionally simple and check no real dependencies. In production, clearly define which dependencies are critical.
- **The dummy Secret** sits in the manifest solely for demonstration. Never use structures containing real plaintext credentials in Git.
- HPA, PDB, Ingress, and NetworkPolicy are omitted to keep focus on ConfigMap/Secret/resources/probes. In production, evaluate each based on SLOs and environment requirements.
- Clusters running incompatible OS or management modes with these `securityContext` settings may reject the Pods. Inspect cluster policies instead of silently stripping security controls.

## 7. Deploying and Inspecting Initial State

### Step 1 — Create a Dedicated Namespace

~~~bash
kubectl create namespace config-probe-lab
kubectl get namespace config-probe-lab
~~~

If the namespace already exists, **do not delete or clean it up** before verifying ownership. When using a platform-provisioned namespace, update **every namespace reference** in files and commands, not just the **-n** flag.

### Step 2 — Validate Before Creating Resources

~~~bash
kubectl apply --dry-run=client -f lab-stack.yaml
kubectl apply --dry-run=server -f lab-stack.yaml
~~~

**Client dry-run** checks syntax/shape within client limits; **server dry-run** validates API schema and admission against the target cluster and requires RBAC permissions. Not every admission webhook supports dry-run; test environments still need proper permissions and safety checks.

### Step 3 — Apply Desired State

~~~bash
kubectl apply -f lab-stack.yaml
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s
kubectl -n config-probe-lab get deployment,service,pods -o wide
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o wide
~~~

**Expected:** The Deployment has two Ready Pods, Available reaches two after `minReadySeconds`, and the EndpointSlice lists matching backends. If the image is not yet cached on nodes, wait for the pull; timing depends on registry speed, node capacity, and cluster permissions.

### Step 4 — Inspect Each Configuration Type Individually

~~~bash
kubectl -n config-probe-lab get configmap lab-settings
kubectl -n config-probe-lab describe secret lab-credentials
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get pods -l app=lab-api -o wide
~~~

**describe Secret** typically displays key names and byte sizes without printing values; this demonstrates Secret existence more safely than dumping raw YAML. Avoid sending sensitive metadata to unauthorized systems.

### Step 5 — Check Pod Status and Probes

~~~bash
kubectl -n config-probe-lab get pods -l app=lab-api
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
kubectl -n config-probe-lab logs deployment/lab-api -c api --tail=40
~~~

During the first six seconds before Python opens the port, `startupProbe` may log transient failures. Once started, **/startupz** returns 200, and readiness/liveness begin operating. If Pods remain unready, check **describe Pod** for probe failures, missing Secret/ConfigMap, scheduling issues, or image pull errors.

**Do not jump to conclusions from a single startupProbe warning line** if the container ultimately stabilizes as Ready; the goal is for probes to operate within thresholds without unnecessary restarts.

## 8. Testing from a Client Pod in the Same Namespace

To avoid depending on host access via NodePort/Ingress, create a tiny client Pod solely inside the lab namespace:

~~~bash
kubectl -n config-probe-lab run lab-client \
  --image=busybox:1.36 \
  --restart=Never \
  --command -- sleep 3600

kubectl -n config-probe-lab wait \
  --for=condition=Ready pod/lab-client --timeout=120s
~~~

If the BusyBox image is blocked by registry policy or the Pod cannot schedule, inspect Events; use an organization-approved debug image instead of weakening cluster security.

### Calling the Service by DNS

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Expected body looks like:

~~~text
app=checkout-lab; message=Hello from ConfigMap v1
~~~

From a Pod in the same namespace, the short name **lab-api** is expanded by the Pod's DNS resolver to locate the Service. You can also call the FQDN **lab-api.config-probe-lab.svc.cluster.local** if the cluster uses **cluster.local**; the cluster domain may be configured differently.

### Cross-Checking Service and Endpoints

~~~bash
kubectl -n config-probe-lab get service lab-api -o yaml
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml
kubectl -n config-probe-lab get pods -l app=lab-api -o wide
~~~

**Having a ClusterIP on a Service does not mean healthy backends exist.** EndpointSlices describe Pod endpoints and their conditions; when readiness fails, those endpoints are excluded from new normal Service traffic.

### Testing a Pod's Probe Endpoints Directly

Grab one Pod IP from **kubectl get pods -o wide**. From the client Pod, run:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/startupz

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/healthz

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/readyz
~~~

**POD_IP** is a placeholder to replace. Calling a Pod IP directly helps isolate issues, though it may be blocked by NetworkPolicies or cluster datapath behavior. If Service DNS works while direct IP fails, inspect network policies and topology before blaming probes.

## 9. Experiment 1 — ConfigMap Volume Updates, Env Vars Do Not

This is the key experiment distinguishing **env injection** from **mounted files**.

### Step 1 — Create `lab-settings-v2.yaml`

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab-v2"
  app.ini: |
    [app]
    mode = ready
    message = Message updated via ConfigMap volume
~~~

Apply:

~~~bash
kubectl apply -f lab-settings-v2.yaml
kubectl -n config-probe-lab get configmap lab-settings
~~~

### Step 2 — Wait for Volume Projection, Then Retry

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

For a short window, responses across Pods may look inconsistent because **kubelet refreshes projected volumes periodically**, subject to cache/sync delays and the two Pods running on different nodes. Repeat the test moderately, watch logs/events, or check the file after updating. Do not assume changes take effect the instant the API server acknowledges the ConfigMap edit.

Once projection reaches the Pods:

~~~text
app=checkout-lab; message=Message updated via ConfigMap volume
~~~

**Explanation:** Python reads **app.ini** from the mounted volume on each request, so it sees the new message. However, **APP_NAME** was injected into the environment when the container started, so the running process retains **checkout-lab**. Editing a ConfigMap **does not automatically create a new Deployment revision** because the Pod template did not change.

### Step 3 — Inspect Non-Sensitive Env Var

On a Pod managed by the Deployment, you can print **only APP_NAME** without dumping the whole environment:

~~~bash
kubectl -n config-probe-lab exec deployment/lab-api -- \
  python -c 'import os; print(os.getenv("APP_NAME"))'
~~~

Running **exec deployment/...** picks one of the Pods; output reflects only that selected Pod. During a rollout or when multiple Pod versions coexist, target a specific Pod name.

**Do not run unfiltered `printenv` or `env`** in this lab because the container also holds **API_TOKEN**.

### Step 4 — Controlled Deployment Restart to Refresh Env

~~~bash
kubectl -n config-probe-lab rollout restart deployment/lab-api
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Expected after rollout finishes:

~~~text
app=checkout-lab-v2; message=Message updated via ConfigMap volume
~~~

**Takeaway:** only a restart/rollout makes containers re-read environment variables from a ConfigMap. In production, trigger rollouts intentionally using **versioned Pod template changes, checksum annotations, or a deliberate GitOps/controller workflow**, rather than relying on someone remembering to run a manual restart. Ensure capacity for **maxSurge=1**, readiness, and `minReadySeconds` during rollouts.

## 10. Experiment 2 — Readiness False While Liveness Remains True

The goal is to prove the difference between **"application is alive"** and **"application is ready to serve requests"**.

### Step 1 — Create `lab-settings-blocked.yaml`

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: lab-settings
  namespace: config-probe-lab
data:
  APP_NAME: "checkout-lab-v2"
  app.ini: |
    [app]
    mode = blocked
    message = Temporarily unavailable in lab
~~~

### Step 2 — Switch Mode to Blocked

~~~bash
kubectl apply -f lab-settings-blocked.yaml
kubectl -n config-probe-lab get pods -l app=lab-api -w
~~~

**Watch and exit `-w`** once you have collected sufficient evidence. Because projected files update with a delay, status does not flip instantaneously. Once both Pods see **mode=blocked**, **/readyz** returns HTTP 503, causing `readinessProbe` to fail past its threshold and Pods to turn NotReady.

### Step 3 — Confirm the Service Has No Ready Backends

~~~bash
kubectl -n config-probe-lab get deployment lab-api
kubectl -n config-probe-lab get pods -l app=lab-api -o wide

kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml

kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
~~~

Test from the client:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

**Expected:** requests via the Service fail when no ready endpoints remain. The error may be connection refused, timeout, or a dataplane/proxy error; **there is no single fixed HTTP status code the Service must return**.

### Step 4 — Contrast with Liveness

Even though Pods are marked **NotReady**, the process's **/healthz** endpoint still returns 200. Using a recorded real Pod IP:

~~~bash
kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://POD_IP:8080/healthz
~~~

Check restart count:

~~~bash
kubectl -n config-probe-lab get pods -l app=lab-api \
  -o custom-columns='POD:.metadata.name,READY:.status.containerStatuses[0].ready,RESTARTS:.status.containerStatuses[0].restartCount'
~~~

Do not expect restart count to increase **merely because mode=blocked**. If restarts increase, inspect container `lastState`, Events, and logs for another cause. Automatically restarting Pods while an external dependency is degraded can amplify load and prolong recovery.

### Step 5 — Restore Ready Configuration

~~~bash
kubectl apply -f lab-settings-v2.yaml

kubectl -n config-probe-lab wait \
  --for=condition=Ready pod -l app=lab-api --timeout=240s

kubectl -n config-probe-lab exec lab-client -- \
  wget -qO- http://lab-api/
~~~

Once the projected volume updates, **mode=ready** takes effect, Pods return to Ready, and the Service regains healthy endpoints. Note that **kubectl rollout status** is not the appropriate check for ConfigMap updates that do not change the Pod template/revision; **kubectl wait Pod Ready** and EndpointSlices are better suited here.

**Takeaway:** readiness controls **serving eligibility**, liveness controls **container restarts**, and startup protects **the initialization phase**. Do not use liveness to "try fixing" dependency errors.

## 11. Experiment 3 — Dummy Secret Rotation and Pod Update Strategy

In real products, Secrets should come from a secret management system supporting rotation, auditing, access separation, and secure distribution. This experiment uses only a **placeholder token**, not a method for creating or storing real credentials.

### Step 1 — Create `lab-secret-v2.yaml`

~~~yaml
apiVersion: v1
kind: Secret
metadata:
  name: lab-credentials
  namespace: config-probe-lab
type: Opaque
stringData:
  API_TOKEN: "LAB_ONLY_FAKE_TOKEN_V2"
~~~

**stringData** is convenient for demos, but it is cleartext input converted into Secret data upon API submission. Never store real credentials this way in repositories, tickets, or terminal logs. With **server-side apply**, **stringData** has interaction/ownership caveats; use your organization's standard secret management workflow.

### Step 2 — Update the Secret in the Lab Namespace

~~~bash
kubectl apply -f lab-secret-v2.yaml
kubectl -n config-probe-lab describe secret lab-credentials
~~~

This modifies the Secret API object. **Running containers still hold the old API_TOKEN value** in their environment. Because the demo app only checks that the token **exists** rather than displaying or using its value, HTTP output before and after the update **cannot prove the token rotated successfully**. Do not add a public endpoint exposing tokens just for testing.

### Step 3 — Refresh Processes via Deployment Rollout

~~~bash
kubectl -n config-probe-lab rollout restart deployment/lab-api
kubectl -n config-probe-lab rollout status deployment/lab-api --timeout=180s

kubectl -n config-probe-lab get pods -l app=lab-api
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api
~~~

Newly created containers read the updated Secret via **secretKeyRef**. Verify via Pod start times, rollout status, and credential checks against an **authorized test service** if available; **do not print tokens to verify**. In production, rotation also requires an overlap window where both old and new credentials remain valid, real readiness checks, rollback plans, and revoking the old credential only after all workloads have transitioned.

### Secret Volumes and subPath

If instead of env vars, a Secret is mounted as a volume without **subPath**, kubelet can refresh the file later. The app must still re-read the file or implement a reload mechanism. If using **subPath**, do not rely on hot projection. In either case, consider consistency, read permissions, rotation windows, and error reporting when the Secret or secret manager is unavailable.

### Why Not Immediately Revoke the Old Token?

With two replicas undergoing a rolling update, there is a period where **old and new Pods** run side by side. If the old token is revoked before old Pods terminate, in-flight requests will fail. To avoid this:

1. Issue the new token and ensure the downstream service accepts it.
2. Update the Secret through a governed channel.
3. Perform a controlled rollout, confirming new Pods are Ready and requests succeed.
4. Ensure all replicas have stopped using the old token.
5. Revoke the old token per policy, verify logs/metrics, and update the audit trail.

If the credential cannot support overlapping validity, rotation design requires a dedicated workflow or an accepted maintenance window; do not assume one **kubectl apply** is sufficient.

## 12. Going Deeper: Sizing Requests/Limits and Probes for Real Workloads

The lab uses small values to save capacity. For real applications, analyze:

### 12.1. Sizing from Load Behavior

Consider three lifecycle phases of a backend:

| Phase | Typical example | Configuration impact |
| --- | --- | --- |
| **Cold start** | Loading classes, warming caches, opening connection pools | Startup budget and readiness after warm-up |
| **Steady state** | Normal traffic; stable CPU/memory | Baseline requests, limits informed by load tests |
| **Burst / failover** | Traffic surge when a replica/node/zone is lost | Headroom, HPA, CPU limits, `maxSurge`, and latency thresholds |

Requests set too low let the scheduler **overcommit** resources relative to real usage, causing contention. Limits set too low trigger CPU throttling or OOMKilled. Requests set too high leave Pods Pending or waste money when utilization is low. Tune using metrics, load tests, and SLOs rather than copying lab numbers into production.

### 12.2. CPU Limits and Throttling

When a process tries to consume more CPU than its quota within a CFS period, the cgroup can experience **CPU throttling**. Pods may remain Running/Ready while request processing slows down, especially for latency-sensitive workloads.

Correlate these metrics:

- CPU usage in cores compared against requests/limits.
- CFS throttling periods/time where runtime/metrics expose them.
- Request queues, p95/p99 latency, timeouts, and 5xx rates.
- HPA metrics and Ready Pod counts.

Do not conclude the entire service is degraded from **a single throttling counter**; correlate with SLIs and sizing guidelines. Some organizations omit CPU limits for certain workloads while keeping requests and other policies; that decision depends on multi-tenancy, fairness, and platform constraints.

### 12.3. Memory Limits and OOMKilled

A memory limit below actual working set/peak usage can trigger a kernel OOM kill in the container cgroup. In that case, `livenessProbe` is not the primary cause. Inspect:

~~~bash
kubectl -n config-probe-lab describe pod POD_NAME
kubectl -n config-probe-lab get pod POD_NAME -o yaml
kubectl -n config-probe-lab logs POD_NAME -c api --previous --tail=100
~~~

If the container shows **lastState.terminated.reason = OOMKilled**, analyze memory usage, leaks, runtime configuration, and peaks. **--previous** is only helpful when a prior container instance existed and its logs are retained; not every restart preserves full history.

### 12.4. Ephemeral-Storage and DiskPressure

Container images, logs, writable layers, and `emptyDir` have distinct lifecycles. In the manifest, **readOnlyRootFilesystem** and a small `emptyDir` bound certain temporary writes, yet logs still consume node-managed storage. When facing **DiskPressure** or Pod **Evicted**, inspect **nodefs/imagefs/containerfs**, bytes/inodes, volume mountpoints, and kubelet events; do not manually delete runtime or volume directories on nodes.

### 12.5. Startup Budgets for Slow Applications

For JVMs, apps loading ML models, or schema migrations, startup can take far longer than the Python demo. If `startupProbe` is too aggressive:

- Kubelet can restart the container before initialization completes.
- The Pod enters a CrashLoopBackOff due to probe failures even though it would have succeeded if given enough time.
- Available replicas drop during rollout, the Service loses backends, and the Deployment stalls.

Measure cold-start under realistic resource constraints and set **failureThreshold × periodSeconds** to a reasonable budget, adding margin for probe latency and runtime variance. Do not increase it indefinitely: genuinely hung startups still need to be detected.

## 13. Troubleshooting Sequence

Instead of changing all probes, requests, and Secrets at once, follow an ordered path to narrow down the root cause.

~~~mermaid
flowchart TD
    A["Workload not serving"] --> B{"Was the Pod scheduled?"}
    B -->|No| C["FailedScheduling: requests, quota, taint, topology"]
    B -->|Yes| D{"Were containers created?"}
    D -->|No| E["ImagePullBackOff / ConfigMap / Secret / volume errors"]
    D -->|Yes| F{"Did startupProbe pass?"}
    F -->|No| G["Cold start, port/bind, timeout, startup budget"]
    F -->|Yes| H{"Did readinessProbe pass?"}
    H -->|No| I["Mode/config/secret/dependency and HTTP response"]
    H -->|Yes| J{"Does Service have endpoints and can clients reach it?"}
    J -->|No| K["Service selector, EndpointSlice, DNS, NetworkPolicy"]
    J -->|Yes| L["Measure HTTP SLI, latency, and throughput"]
    F --> M{"Did container restart?"}
    M -->|Yes| N["lastState, OOMKilled, liveness, process exit"]
~~~

### 13.1. Initial Inspection Commands

~~~bash
kubectl -n config-probe-lab get deploy,svc,pods -o wide
kubectl -n config-probe-lab get events --sort-by=.lastTimestamp
kubectl -n config-probe-lab describe deployment lab-api
kubectl -n config-probe-lab get endpointslices \
  -l kubernetes.io/service-name=lab-api -o yaml
kubectl -n config-probe-lab logs deployment/lab-api --tail=50
~~~

Run commands only against the lab namespace. If an issue occurs on a specific Pod, **specify that exact Pod name and container** when reading logs/events to align timestamps; reading logs from a multi-replica Deployment may hide part of the evidence.

### 13.2. Symptom → Hypothesis Matrix

| Symptom | Top candidate causes | Evidence |
| --- | --- | --- |
| **Pending** | CPU/memory/ephemeral-storage requests, quota, taints, topology | Pod Events, Node Allocatable |
| **CreateContainerConfigError** | Missing or misspelled ConfigMap/Secret key reference | Describe Pod, env refs, namespace/key |
| **Stuck in ContainerCreating** | Image, volume, CNI sandbox, or runtime | Pod Events, node conditions |
| **ImagePullBackOff** | Registry, tag, credentials, DNS/TLS/egress, disk | Events and runtime messages |
| **Startup probe failed** | App not listening, wrong port/path, insufficient budget | Events, logs, start time |
| **Readiness False, container not restarting** | Unmet serving condition; lab `mode=blocked` | `/readyz` response, Pod Ready, EndpointSlice |
| **Liveness failed followed by restart** | Process hung, wrong health path, tight timeout | Events and `restartCount` |
| **OOMKilled** | Memory limit vs. footprint, leak/peak | `lastState`, metrics, kernel/runtime |
| **High CPU, slow p99** | CPU throttling, lack of capacity, hot application | CPU metrics, throttling, HTTP SLI |
| **Service DNS has IP but times out** | No Ready backends or NetworkPolicy/CNI | EndpointSlice, Service selector, direct Pod IP |
| **ConfigMap changed but APP_NAME is stale** | Env vars snapshot values at container creation | New ConfigMap value, Pod start time, env key |
| **Secret changed but app uses old token** | `secretKeyRef` via env without rollout/reload | Secret rotation timeline, Pod recreation, safe auth check |
| **App logs "started" yet returns 503** | `/readyz` returning 503, not necessarily liveness failure | Read config mode and conditions; do not print secrets |

### 13.3. Decision Guidelines

- If **Pods have not started**, fix manifest references, quotas, or images before tuning probes.
- If **startup fails**, verify the server binds **0.0.0.0:8080** and check warm-up duration; do not blindly increase `failureThreshold`.
- If **readiness fails**, inspect application conditions and Service impact. Never change the endpoint to always return 200 just to turn Pods Ready.
- If **liveness fails**, determine whether the process is truly stuck or merely encountering an external dependency outage; avoid mass restarts that mask the real issue.
- On **saturation**, measure metrics and SLOs, and verify requests/limits/HPA/Node Allocatable before scaling.
- When **Secret/ConfigMap updates do not take effect**, distinguish env snapshots from volume projections, app reload logic, and Pod rollouts.

## 14. Security Perspective: ServiceAccount, RBAC, Secrets, and Maintenance

### 14.1. Is a ServiceAccount Token Needed?

The Python demo **does not call the Kubernetes API**, so the Pod specifies:

~~~yaml
automountServiceAccountToken: false
~~~

This prevents automatically mounting a ServiceAccount token into the Pod under this configuration, reducing one credential-exposure vector. It **does not block** other cloud credential mechanisms if configured; also evaluate workload identity, node identity, IAM, and network access at the platform level.

### 14.2. Secret Access Control

Kubernetes RBAC governs the Secret API resource, yet anyone with permission to deploy Pods mounting a Secret in a namespace can access that Secret's data through the created workload. Therefore, **permission to create Pods/Deployments in a namespace holding Secrets** must be evaluated as part of blast radius, not only **get secrets** permissions.

In production:

- Group workloads by namespace and appropriate security boundaries.
- Use secret managers/workload identity with least privilege; avoid sharing tokens across services.
- Never place Secrets into ConfigMaps, logs, image layers, or unprotected Helm values.
- Enable **encryption at rest** where supported by the platform and audit key access.
- Audit Secret reads and modifications according to policy.
- Separate Secret creation/update permissions from application operator permissions if required by your security model.

### 14.3. Rollout and Disruption Safety

The Deployment uses two replicas with **maxUnavailable: 0** and **maxSurge: 1** to prioritize maintaining Available Pods during normal rollouts. However:

- Sudden Node/zone loss can still take out both replicas if placement is not spread properly.
- The cluster must have capacity for the surge Pod; otherwise, rollouts may remain Pending.
- A flawed readiness probe can admit unready Pods into the Service.
- PodDisruptionBudgets help limit certain **voluntary disruptions** via the Eviction API, but do not protect against all Pod deletions or node crashes.
- Long-lived connections, gRPC, or transactions require **graceful termination, connection draining, and retries/idempotency**; the Python lab does not fully implement these.

For stateful workloads holding durable data, backups/PVCs/databases and recovery plans are separate responsibilities and cannot be inferred from having multiple Deployment replicas.

## 15. Expected Results Table for Self-Verification

Record actual observed results rather than merely marking commands as "succeeded."

| Step | Desired state | Expected observation | Technical takeaway |
| --- | --- | --- | --- |
| Apply lab-stack | Deployment 2 replicas | 2 Ready Pods, Service has endpoints | Controllers and probes work |
| Call Service | `/` returns HTTP 200 | `app=checkout-lab; message v1` | DNS/Service/Pod pipeline works |
| Switch to ConfigMap v2 | `APP_NAME` v2, `app.ini` v2 | `message` v2, **`APP_NAME` still v1** before restart | Volume projection differs from env snapshot |
| Rollout restart | Pods recreated from template | `APP_NAME` v2, `message` v2 | Env vars reload when new containers start |
| Switch ConfigMap blocked | `mode=blocked` | Pods NotReady, EndpointSlice has no Ready backends | Readiness controls traffic |
| Direct `/healthz` check | HTTP 200 | Restart count does not increase from readiness alone | Liveness differs from readiness |
| Restore ready | `mode=ready` | Pods Ready, Service returns HTTP 200 | Recovers without restarting |
| Update dummy Secret | New token in Secret object | Old containers do not receive new env automatically | Controlled reload/rollout needed |
| Rollout after Secret change | New containers | Deployment returns Ready | Pod update works; does not by itself prove auth with new token |
| Cleanup | No lab resources left | Namespace deleted if self-created | Other workloads unaffected |

### Evidence Log Template

~~~text
Environment/context:
Namespace:
Test timestamp (timezone):
ConfigMap resourceVersion:
Deployment generation/observedGeneration:
Desired/Ready/Available replicas:
Pod names + node + start time:
EndpointSlice ready endpoints:
Client request -> status/body:
Restart count before/after readiness failure:
Secret rotation timeline (do NOT record token values):
Notable events:
Conclusion and explanation:
~~~

**Never include Secret values in evidence tables.** Request/response logs should likewise contain only non-sensitive lab output; in production, scrub PII and tokens.

## 16. Case Study: Config Update Succeeds Yet Service Loses Backends

A team runs **checkout-api** with three replicas and uses a ConfigMap to control database connection settings. During a configuration release, the operator updates the ConfigMap, resulting in:

- **Readiness** reads a newly mounted file and turns False due to a missing required parameter.
- **Liveness** also checks the database connection, so when the database slows down it fails and triggers mass container restarts.
- Environment variables from the ConfigMap were updated in the API, but older processes still hold prior settings; Pods return inconsistent responses.
- The Service keeps its DNS/ClusterIP, yet Ready endpoints drop to 0, causing HTTP 503s at ingress.

### Layered Investigation

1. Run **kubectl get Deployment/Pod/EndpointSlice**: replicas exist, but Ready count is low.
2. Read **Pod Events**: did readiness fail or liveness fail? Are there OOMKilled or image pull issues?
3. Check injection method: **env snapshot** vs. **volume projection**; does the app reload?
4. Check **kubelet probe budgets**: is startup sufficient, and is liveness coupled to a shared database causing a restart storm?
5. Inspect **kubectl rollout history** and GitOps manifests: did the update create a new Pod template revision or only edit the ConfigMap?
6. Apply proper mitigation: restore valid ConfigMap/Secret keys, decouple inappropriate liveness checks, and perform a controlled rollout to sync env vars; never strip all probes just to fake Ready Pods.
7. Verify **HTTP SLIs, Ready endpoint count, database latency, and restart count** stabilize.

### Postmortem Actions

- Define schemas and validation for required configuration; block malformed files from production.
- Add **checksum/version annotations** to Pod templates or use a tested dedicated reload mechanism.
- Enforce that **liveness does not blindly depend on external dependencies**, while readiness reflects ability to serve.
- Verify resource requests/limits and capacity for rolling updates, HPA, and node failures.
- Add alerts for **Ready endpoints = 0**, HTTP 5xx, Deployment unavailability, and probe failures linked to runbooks.
- Use staging or canary deployments to catch bad configurations before impacting all replicas.

This incident demonstrates that **a valid ConfigMap API update does not mean the application has applied the config properly and is serving successfully**.

## 17. Common Pitfalls

| Pitfall | Consequence | Proper practice |
| --- | --- | --- |
| Putting real tokens in ConfigMaps or Git YAML | Credential exposure, weak access control | Secret manager + Kubernetes Secret refs, RBAC, encryption |
| Assuming base64 in Secrets is encryption | Misjudging data exposure risk | Protect at rest/in transit and restrict read access |
| Using **envFrom** and expecting ConfigMap edits to update env vars | Processes retain stale config | Rollout/restart or switch to volume reload when appropriate |
| Mounting via **subPath** and expecting hot updates | Files never refresh as expected | Mount normal projected volumes with app reload support |
| Skipping checks on required ConfigMap/Secret keys | Pods fail to start or stay unready | Validate schemas, check Events and references |
| Using readiness checks as liveness checks | Continuous restarts on dependency faults | Separate traffic eligibility from process health |
| Omitting `startupProbe` for slow cold-start apps | Liveness kills Pod before startup finishes | Measure startup time and set startup budget |
| Hardcoding readiness to always return 200 | Service routes to broken backends | Base readiness on real request-handling capability |
| Setting liveness timeout too short | Restarts during brief node slowdowns | Size timeouts to realistic latency and conditions |
| Setting memory limit too low | OOMKilled and reduced backend capacity | Measure working set/peak and analyze memory usage |
| Setting CPU limit too tight | CPU throttling degrades latency | Compare CPU throttling with SLIs, sizing, and policy |
| Setting requests too low | Node overcommit and resource contention | Measure and set realistic requests |
| Setting requests too high | Pending Pods despite low node usage | Check Allocatable and existing requests |
| Treating Pod `Running` as sufficient | Pods may be NotReady and absent from EndpointSlice | Check Ready/Available and Service endpoints |
| Only testing HTTP via Service when NotReady | Cannot tell if process is alive vs. Service out of backends | Test direct Pod IP/probes and read EndpointSlice |
| Updating Secret and revoking old token immediately | Running Pods still using old token fail | Overlap window + rollout + verification |
| Restarting all production Pods to test probes | Unnecessary service disruption | Test in an isolated namespace with controlled observation |
| Checking only `kubectl rollout status` | Does not verify SLOs or consistency | Check synthetic HTTP, metrics, and business flows |

## 18. Lab Completion Checklist

**Configuration and Secrets**

- Distinguished **non-sensitive** from **sensitive** data without placing real tokens in source or logs.
- ConfigMap supplied both an env var and a mounted file; verified projected volume updates differ from env updates.
- Secret referenced via **secretKeyRef** so Pods do not need Kubernetes API permissions to fetch Secrets via kubelet.
- Understand when a rollout/reload is required to deliver new Secret values and how to rotate safely.

**Resources and Scheduler**

- Deployment defines sensible lab CPU/memory/ephemeral-storage **requests and limits**.
- Understand how requests affect scheduling while limits govern throttling/OOM/eviction per resource.
- Know how to inspect Node Allocatable, namespace quotas, and `FailedScheduling` before increasing limits.
- Understand why capacity is needed for **two replicas + maxSurge** and the boundaries of autoscaling.

**Probes and Service**

- `startupProbe` prevents restarts during valid warm-up.
- `readinessProbe` transitions Pods to NotReady when `mode=blocked` and back to Ready upon restoration.
- `livenessProbe` continues passing while the process is alive; readiness failure alone does not restart containers.
- Inspected EndpointSlices and sent requests from a client Pod rather than merely checking `Pod Running`.
- Understand that endpoint updates propagate with latency and do not immediately terminate existing connections.

**Safe Operations**

- Collected outputs/evidence for each experiment and explained root causes accurately.
- Practiced changes inside a dedicated namespace without touching others' workloads.
- Verified `API_TOKEN` was never printed to logs or reports.
- Restored readiness and verified successful requests before concluding.
- Noted production practices: immutable images, secret managers, GitOps/versioned config, SLOs, graceful shutdown, RBAC, and backups for durable data.

### Lab Cleanup

Once complete, **delete the namespace only if you created it specifically for this lab and confirmed no needed resources remain**:

~~~bash
kubectl -n config-probe-lab get all
kubectl -n config-probe-lab get configmaps,secrets

# Run only when certain the entire namespace belongs to the lab:
kubectl delete namespace config-probe-lab
~~~

**kubectl get all** does not list every resource type (such as ConfigMaps, Secrets, PVCs, or CRDs/CRs), so the extra command above is included and namespace ownership must be verified before deletion. YAML files on your lab machine are learning artifacts; clean up or store them per internal guidelines, and **never commit real Secrets to a repository**.

**Conclusion:** A reliable Kubernetes workload requires more than just a running container. It must receive **accurate configuration and secure secrets**, define appropriate **requests/limits** for stable scheduling and runtime operation, and use **startup/readiness/liveness probes** to accurately signal initialization, traffic readiness, and genuine restart conditions. By verifying API state, EndpointSlices, HTTP responses, and rollout behavior together, operators can steer applications to desired state safely rather than merely chasing green Pods.
