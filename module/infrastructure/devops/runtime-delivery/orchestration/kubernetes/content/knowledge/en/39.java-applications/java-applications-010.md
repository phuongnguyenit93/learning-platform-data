# Deploying, Load Testing, and Verifying Resilience of a Sample Java Application

> **Chapter:** Java Applications
>
> **Module scope:** `DEVOPS_RUNTIME_DELIVERY_ORCHESTRATION_KUBERNETES` — Master Kubernetes orchestration from Pods, Deployments, and Services to networking, storage, scheduling, RBAC, and autoscaling. Practice deploying, updating, monitoring, and troubleshooting workloads on a cluster following desired-state and safe-operations principles.

## 1. The Problem: Running Is Not Enough—It Must Handle Load and Recover

A Java app returning HTTP 200 right after `kubectl apply` does not prove it can run safely in Kubernetes. You still must answer: Do Pods have enough CPU/RAM? How does JVM startup time affect readiness? Does the Service stop routing to terminating Pods? When one Pod dies mid-load, do error rates and latency remain acceptable? Do rolling updates keep enough serving replicas alive?

This lesson builds a minimal HTTP Java app **using only the JDK with no external frameworks**, packages it into a container, deploys three replicas, and runs bounded load tests. We then rehearse losing one Pod and performing a rolling restart, measuring recovery time and client-observed behavior. The exercise uses core Kubernetes primitives: Deployment, ReplicaSet, Service, readiness/liveness/startup probes, PodDisruptionBudget (PDB), requests/limits, scheduling, and desired-state reconciliation.

After this lesson, you will be able to:

1. Compile and package Java 21 into an image using a JDK build stage, JRE runtime, and non-root user.
2. Create a Deployment, Service, and PDB with sensible probes, graceful shutdown, resources, and rollout strategy.
3. Distinguish smoke testing via `port-forward` from true load testing across a ClusterIP Service.
4. Execute load tests with clear VUs, throughput, p95, error rate, and PASS/FAIL thresholds.
5. Disrupt **one Pod in a sandbox**, observing ReplicaSet self-healing, EndpointSlices, and client errors.
6. Test rolling updates, analyze capacity headroom, PDB constraints, and node-failure resilience.
7. Write a test report with stop conditions, rollback readiness, and clear boundaries between lab and production.

**Safety:** run build, deploy, load-generation, and Pod-deletion commands only inside an authorized sandbox cluster or test namespace. Never target production endpoints or shared dependencies with load tests. Without a test cluster, you can still study the manifests, load math, and verification steps—never claim unexecuted tests passed.

## 2. Lab Model and Metrics to Measure

```mermaid
flowchart LR
    K["k6 Job in lab namespace"] --> S["ClusterIP Service :80"]
    S --> P1["Java Pod A :8080"]
    S --> P2["Java Pod B :8080"]
    S --> P3["Java Pod C :8080"]
    D["Deployment replicas=3"] -.-> P1
    D -.-> P2
    D -.-> P3
    PDB["PDB minAvailable=2"] -.-> E["Eviction via drain"]
    R["Readiness probe"] -.-> S
```

**Sample application endpoints:**

| Endpoint | Purpose | Expected Status |
|---|---|---|
| `GET /health/live` | JVM/HTTP server still handles requests | `200` while process runs |
| `GET /health/ready` | Pod ready to accept traffic | Initially `503`, `200` after warm-up; switches to `503` on shutdown |
| `GET /api/work` | Simulates fixed-latency work; returns Pod name | `200` with JSON when ready |
| `GET /api/stats` | Simple counters within **one instance** | `200` with completed and in-flight counts |

`/api/work` uses `Thread.sleep` to simulate I/O delay—it is **not** a CPU benchmark or production web stack. Each Pod has a finite thread pool, so higher concurrency queues requests and raises p95. Because there is no database, queue, session, or external dependency, durability findings apply only to this stateless lab app.

### 2.1. Signals to Observe

| Signal | Where to Collect | Question Answered |
|---|---|---|
| Ready/desired replicas, restart count | Deployment/Pod status | Has desired state converged again? |
| EndpointSlice and `ready` condition | Service EndpointSlice | Are requests routed only to Ready Pods? |
| HTTP error rate, p95/p99 duration, RPS | k6 and telemetry | Were clients impacted by load or Pod loss? |
| CPU/RAM usage and throttling/OOM | Metrics Server, Prometheus, container events | Are resources bottlenecking? |
| Scheduling, image pull, startup/readiness time | Pod Events, logs, kubelet metrics | Which phase slowed recovery? |
| Recovery latency | Timestamp from Pod deletion to replacement Ready | How fast did replica count recover? |

**Illustrative test thresholds:** under low-to-moderate load, `http_req_failed < 1%` and `p95 < 400 ms`. These numbers only guide the lab exercise and depend on cluster resources; production services must use business SLOs and representative traffic rather than copying these numbers blindly.

### 2.2. Tooling and Permissions Checklist

- Java 21 JDK and Docker/Podman (or equivalent container builder).
- `kubectl` targeting the right sandbox; permissions to create a Namespace (or use an assigned one), Deployment, Service, PDB, ConfigMap, Job, and read Pod logs/events. Live resource inspection also requires Metrics Server and `kubectl top` rights.
- Images must be reachable from **Kubernetes nodes**, not only your build machine; with `kind` use `kind load docker-image`, while remote clusters require pushing to an accessible registry with pull credentials if needed.
- Capacity headroom for at least 3 app Pods plus 1 load-generator Pod; if Pods sit Pending for lack of nodes/IPs/quotas, fix sandbox capacity before drawing recovery conclusions.

Before any mutating step:

```bash
kubectl config current-context
kubectl cluster-info
kubectl get nodes -o wide
```

If the context is wrong or the lab namespace belongs to someone else, **stop and never overwrite it**. Select an approved cluster and namespace name and update all examples consistently.

## 3. Writing the Sample Java App with JDK HTTP Server

Create a directory tree in your **dedicated practice workspace**:

```text
java-resilience-demo/
├── src/
│   └── RecoveryDemo.java
├── Dockerfile
├── k8s/
│   ├── namespace.yaml
│   ├── workload.yaml
│   └── load-job.yaml
└── load/
    └── load.js
```

### 3.1. Java Source: Readiness, Requests, Stats, Graceful Shutdown

File `src/RecoveryDemo.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicLong;

public final class RecoveryDemo {
    private static final AtomicBoolean READY = new AtomicBoolean(false);
    private static final AtomicLong IN_FLIGHT = new AtomicLong();
    private static final AtomicLong COMPLETED = new AtomicLong();
    private static final String INSTANCE =
            System.getenv().getOrDefault("HOSTNAME", "local");

    public static void main(String[] args) throws IOException {
        int port = boundedEnv("PORT", 8080, 1, 65535);
        int workMs = boundedEnv("WORK_MS", 40, 0, 1000);
        int threads = boundedEnv("WORK_THREADS", 8, 1, 64);

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", port), 128);
        ExecutorService workers = Executors.newFixedThreadPool(threads);
        server.setExecutor(workers);

        server.createContext("/health/live",
                exchange -> respond(exchange, 200, "{\"live\":true}"));

        server.createContext("/health/ready", exchange ->
                respond(exchange, READY.get() ? 200 : 503,
                        "{\"ready\":" + READY.get() + "}"));

        server.createContext("/api/work", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                respond(exchange, 405, "{\"error\":\"method not allowed\"}");
                return;
            }
            if (!READY.get()) {
                respond(exchange, 503, "{\"error\":\"not ready\"}");
                return;
            }
            IN_FLIGHT.incrementAndGet();
            try {
                Thread.sleep(workMs); // Simulates I/O; does not measure CPU.
                long count = COMPLETED.incrementAndGet();
                respond(exchange, 200, "{\"instance\":\"" + INSTANCE
                        + "\",\"completed\":" + count + "}");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
                respond(exchange, 503, "{\"error\":\"interrupted\"}");
            } finally {
                IN_FLIGHT.decrementAndGet();
            }
        });

        server.createContext("/api/stats", exchange ->
                respond(exchange, 200, "{\"instance\":\"" + INSTANCE
                        + "\",\"ready\":" + READY.get()
                        + ",\"inFlight\":" + IN_FLIGHT.get()
                        + ",\"completed\":" + COMPLETED.get() + "}"));

        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            READY.set(false);
            System.out.println("SIGTERM: marking unready and draining");
            try {
                Thread.sleep(3000); // Allow endpoint state to propagate.
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
            server.stop(10); // Wait for in-flight requests, max 10 seconds.
            workers.shutdown();
        }, "shutdown"));

        server.start();
        System.out.println("listening on " + port
                + "; workMs=" + workMs + "; threads=" + threads);
        Thread warmup = new Thread(() -> {
            try {
                Thread.sleep(2000); // Simulate JVM/app warm-up.
                READY.set(true);
                System.out.println("readiness=true");
            } catch (InterruptedException e) {
                Thread.currentThread().interrupt();
            }
        }, "warmup");
        warmup.setDaemon(true);
        warmup.start();
    }

    private static int boundedEnv(
            String name, int fallback, int min, int max) {
        String value = System.getenv(name);
        if (value == null || value.isBlank()) return fallback;
        int parsed = Integer.parseInt(value);
        if (parsed < min || parsed > max) {
            throw new IllegalArgumentException(name + " out of range");
        }
        return parsed;
    }

    private static void respond(
            HttpExchange exchange, int code, String json) throws IOException {
        byte[] body = json.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set(
                "Content-Type", "application/json; charset=utf-8");
        exchange.getResponseHeaders().set("Cache-Control", "no-store");
        exchange.sendResponseHeaders(code, body.length);
        try (OutputStream out = exchange.getResponseBody()) {
            out.write(body);
        }
    }
}
```

At a demo level, `READY` only represents warm-up and shutdown state; it does not check databases or caches. In real Spring Boot, Quarkus, or Micronaut apps, readiness should verify essential request-handling capability, while liveness should check only process health—never external dependencies that could trigger fleet-wide restarts.

**Source boundaries:** `HttpServer` is the JDK's minimal HTTP server (`jdk.httpserver`), lacking TLS, auth, tracing, or production connection tuning. `Thread.sleep(workMs)` simulates I/O blocking so concurrency and thread pools become visible bottlenecks; do not extrapolate raw performance numbers to full Java stacks.

### 3.2. Local Smoke Run

From `java-resilience-demo` with JDK 21:

```bash
mkdir -p out
javac --add-modules jdk.httpserver -d out src/RecoveryDemo.java
java --add-modules jdk.httpserver -cp out RecoveryDemo
```

In another terminal:

```bash
curl -i http://127.0.0.1:8080/health/live
curl -i http://127.0.0.1:8080/health/ready
curl -i http://127.0.0.1:8080/api/work
curl -i http://127.0.0.1:8080/api/stats
```

During the first ~2 seconds `/health/ready` returns `503`, then switches to `200`. `/api/work` returns JSON with `instance=local` (or hostname) and an incrementing `completed` counter. Stop the app with `Ctrl+C` so the shutdown hook executes rather than immediately running `kill -9`.

## 4. Packaging the Java Image for Kubernetes

### 4.1. Multi-Stage Dockerfile

File `Dockerfile`:

```dockerfile
# Compile with JDK; runtime image does not need a compiler.
FROM eclipse-temurin:21-jdk-jammy AS build
WORKDIR /workspace
COPY src/RecoveryDemo.java ./src/RecoveryDemo.java
RUN mkdir -p out \
    && javac --add-modules jdk.httpserver \
       -d out src/RecoveryDemo.java

# Runtime JRE running as non-root UID.
FROM eclipse-temurin:21-jre-jammy
WORKDIR /app
RUN groupadd -g 10001 app \
    && useradd -r -u 10001 -g app app
COPY --from=build /workspace/out/ /app/classes/
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "--add-modules", "jdk.httpserver", "-cp", "/app/classes", "RecoveryDemo"]
```

**Rationale:** Only compiled class files enter the runtime stage; the process runs as UID/GID 10001 on unprivileged port `8080`. The lab intentionally avoids Maven/Gradle or external Java dependencies, though it still pulls base images from a registry. Production builds should pin base image digests, scan for CVEs, generate SBOMs, and record provenance.

To prevent memory pools from exceeding cgroup bounds, the manifest sets `JAVA_TOOL_OPTIONS`. Treat `MaxRAMPercentage` only as a starting point, since Java consumes native memory, direct buffers, thread stacks, code cache, and JVM overhead beyond the heap.

### 4.2. Build and Load Image onto Nodes

```bash
docker build -t java-resilience-demo:1.0.0 .
docker image inspect java-resilience-demo:1.0.0
```

If using a managed **kind** sandbox:

```bash
kind get clusters
kind load docker-image java-resilience-demo:1.0.0 \
  --name your-kind-cluster-name
```

Replace `your-kind-cluster-name` with your real cluster name. `kind load` pushes the image into kind nodes. For remote clusters, tag and push to a **real registry** readable by nodes:

```bash
export IMAGE="registry.example.com/test-team/java-resilience-demo:1.0.0"
docker tag java-resilience-demo:1.0.0 "$IMAGE"
docker push "$IMAGE"
```

The registry address above is a **placeholder**; substitute your organization's registry, configure login/pull secrets, and update `image` in the Deployment. A local `docker build` succeeding does not prove kubelet can pull it. Record the exact image digest/tag in your test report for comparison across runs.

## 5. Manifests: Namespace, Deployment, Service, and PDB

### 5.1. Dedicated Test Namespace

File `k8s/namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: java-resilience-lab
  labels:
    purpose: resilience-lab
```

If you cannot create Namespaces, ask an admin for an assigned test namespace and **update every namespace and DNS name** across the lab to match—never use production namespaces. Creating the Namespace alone deploys no workloads.

### 5.2. Deployment, Service, and PodDisruptionBudget

File `k8s/workload.yaml`:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  replicas: 3
  revisionHistoryLimit: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  selector:
    matchLabels:
      app: java-resilience-demo
  template:
    metadata:
      labels:
        app: java-resilience-demo
    spec:
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        fsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      affinity:
        podAntiAffinity:
          preferredDuringSchedulingIgnoredDuringExecution:
            - weight: 100
              podAffinityTerm:
                labelSelector:
                  matchLabels:
                    app: java-resilience-demo
                topologyKey: kubernetes.io/hostname
      containers:
        - name: java
          image: java-resilience-demo:1.0.0
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: PORT
              value: "8080"
            - name: WORK_MS
              value: "40"
            - name: WORK_THREADS
              value: "8"
            - name: JAVA_TOOL_OPTIONS
              value: "-XX:MaxRAMPercentage=60 -XX:-UsePerfData -XX:+ExitOnOutOfMemoryError"
          startupProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 2
            failureThreshold: 15
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 3
            timeoutSeconds: 2
            failureThreshold: 2
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sh", "-c", "sleep 5"]
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "256Mi"
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop: ["ALL"]
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir:
            sizeLimit: 16Mi
---
apiVersion: v1
kind: Service
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  type: ClusterIP
  selector:
    app: java-resilience-demo
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: java-resilience-demo
  namespace: java-resilience-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app: java-resilience-demo
```

**Reading the manifest operationally:**

| Field | Meaning | Risk When Misconfigured |
|---|---|---|
| `replicas: 3` | ReplicaSet maintains three Pods | Does not guarantee three separate nodes or failure domains |
| `maxSurge: 1`, `maxUnavailable: 0` | RollingUpdate spawns a replacement Pod before removing an old one | Requires **headroom** for one extra Pod on nodes and in quotas |
| `startupProbe` | Gives the JVM boot window before liveness/readiness start | Too short restarts slow-booting apps |
| `readinessProbe` | Pod enters serving endpoints only when ready | Too permissive routes traffic to unready apps |
| `livenessProbe` | Restarts container when process repeatedly stops responding | Tying to external dependencies risks restart storms |
| `preStop` + shutdown hook | Gives time to drain endpoints and in-flight requests | Forced kills still drop active requests |
| `requests/limits` | Scheduler reserves capacity; kubelet enforces cgroup caps | CPU throttling, OOM, or `Pending` when mis-sized |
| `podAntiAffinity` preferred | Prefers spreading Pods across hostnames when possible | **Does not guarantee** Pods won't share one node |
| `PDB minAvailable: 2` | Limits voluntary evictions via the Eviction API | Does not block direct `kubectl delete pod` or node failures |
| `securityContext` | Non-root, no privilege escalation, read-only root FS | Fails if app writes outside mounted volumes |

`PDB` neither forces three replicas, adds nodes, nor protects against sudden node crashes. On a single-worker cluster, all three Pods share one node—losing that node takes down the service despite `replicas: 3`. Testing true failure-domain tolerance requires multiple nodes, strict spread rules, and spare capacity.

`JAVA_TOOL_OPTIONS` sets `-XX:MaxRAMPercentage=60` as a lab baseline so heap does not crowd out the 256Mi limit; still observe RSS, GC, and native memory. `readOnlyRootFilesystem` pairs with `emptyDir` at `/tmp`; this demo stores no persistent state. Stateful apps require PVCs and backups.

### 5.3. Apply and Verify Baseline

Ensure the image is loaded onto nodes (or update `image` and pull secrets) before applying:

```bash
kubectl config current-context
kubectl apply -f k8s/namespace.yaml
kubectl apply -f k8s/workload.yaml

export NS=java-resilience-lab
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get deployment,replicasets,pods,service,pdb -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Proceed only once Deployment shows `READY 3/3` with Ready endpoints. If rollout times out, inspect Events and Pods:

```bash
kubectl -n "$NS" describe deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

Different root causes produce `0/3 Ready`: `ImagePullBackOff` if the image isn't on nodes, `Pending` on insufficient resources, Pod Security/registry failures, or persistent 503 readiness failures. Never inflate replicas to mask underlying errors.

## 6. Properly Scoped Smoke Testing

In one terminal, open a local port forward for quick inspection:

```bash
kubectl -n java-resilience-lab \
  port-forward service/java-resilience-demo 18080:80
```

In another terminal:

```bash
curl -fsS --max-time 5 http://127.0.0.1:18080/health/live
curl -fsS --max-time 5 http://127.0.0.1:18080/health/ready
curl -fsS --max-time 5 http://127.0.0.1:18080/api/work
curl -fsS --max-time 5 http://127.0.0.1:18080/api/stats
```

**Key limitation:** `kubectl port-forward service/...` forwards through the API server to one chosen backend Pod; it is **not** a load-balancing test across three Pods, nor does it represent production ingress/LB paths. Port-forward also drops if its chosen Pod is deleted. Use it only for smoke tests and debugging; subsequent load tests run from an **in-cluster Pod** targeting the ClusterIP Service DNS to exercise real routing.

Inspect logs and live resource usage if supported:

```bash
kubectl -n "$NS" logs deployment/java-resilience-demo --tail=30
kubectl -n "$NS" top pods -l app=java-resilience-demo
```

`kubectl top` requires Metrics Server; if absent, record that metrics are unavailable rather than assuming CPU=0. Stop `port-forward` with `Ctrl+C` before deleting Pods.

## 7. In-Cluster Load Testing with k6

### 7.1. Why Run the Load Generator Inside the Cluster?

A quick `curl` over `port-forward` proves one Pod answers. To test Service routing, multi-replica balancing, and recovery during Pod churn, drive traffic against:

```text
http://java-resilience-demo.java-resilience-lab.svc.cluster.local/api/work
```

That DNS name resolves inside the cluster (e.g., from another Pod), not directly from a laptop. It assumes the standard `cluster.local` domain; if your cluster uses a custom domain, adjust `BASE_URL` or use the short name `http://java-resilience-demo:80` within the same namespace. Running a k6 `Job` in the lab namespace yields three benefits: reproducible virtual user (VU) stages, real Kubernetes Service DNS/dataplane traversal, and preserved Job logs.

Still, an in-cluster generator shares cluster CPU/RAM and network with the app, differs from external Ingress/WAF/LB traffic, and cannot prove internet-scale capacity. Formal load tests should isolate load generators on separate infrastructure.

### 7.2. k6 Script with Explicit Thresholds

File `load/load.js`:

```javascript
import http from 'k6/http';
import { check, sleep } from 'k6';

const baseUrl = __ENV.BASE_URL
  || 'http://java-resilience-demo.java-resilience-lab.svc.cluster.local';

export const options = {
  stages: [
    { duration: '10s', target: 5 },
    { duration: '20s', target: 10 },
    { duration: '10s', target: 0 },
  ],
  thresholds: {
    http_req_failed: ['rate<0.01'],
    http_req_duration: ['p(95)<400'],
    checks: ['rate>0.99'],
  },
};

export default function () {
  const res = http.get(baseUrl + '/api/work', {
    timeout: '3s',
    tags: { scenario: 'java-resilience-lab' },
  });

  check(res, {
    'HTTP 200': (response) => response.status === 200,
    'instance field exists': (response) =>
      response.status === 200
      && response.body.includes('"instance":'),
  });
  sleep(0.2);
}
```

Understanding the metrics:

- **`http_reqs`**: total requests completed and average throughput (req/s). This is observed rate, not the app's **maximum capacity**.
- **`http_req_duration p(95)`**: 95th percentile request latency; excludes the VU's `sleep(0.2)` by default.
- **`http_req_failed`**: HTTP/network failure ratio per k6 rules; HTTP 503 counts as failure.
- **`checks`**: pass rate of `HTTP 200` and JSON body assertions across iterations.
- **`vus`**: concurrent virtual users. 10 VUs does not equal 10 req/s, since each iteration includes request duration plus `sleep`.

Total duration across the three stages is ~**40 seconds**, peaking at **10 VUs**; start light in small sandboxes instead of blasting hundreds of VUs immediately. Abort the run if workloads or shared infrastructure show stress.

### 7.3. Kubernetes Job to Execute k6

File `k8s/load-job.yaml`:

```yaml
apiVersion: batch/v1
kind: Job
metadata:
  name: java-load-baseline
  namespace: java-resilience-lab
spec:
  backoffLimit: 0
  ttlSecondsAfterFinished: 1800
  template:
    spec:
      restartPolicy: Never
      containers:
        - name: k6
          image: grafana/k6:0.54.0
          imagePullPolicy: IfNotPresent
          args:
            - run
            - /scripts/load.js
          env:
            - name: BASE_URL
              value: http://java-resilience-demo.java-resilience-lab.svc.cluster.local
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "512Mi"
          volumeMounts:
            - name: k6-script
              mountPath: /scripts
              readOnly: true
      volumes:
        - name: k6-script
          configMap:
            name: java-load-script
```

`grafana/k6:0.54.0` is an illustrative tag chosen for this lab, not a claim of the latest release. In air-gapped clusters, mirror an approved image into an internal registry, update the reference, and record its digest.

Because `backoffLimit: 0` disables retries, k6 exits non-zero whenever thresholds fail without hiding failures behind retries. `ttlSecondsAfterFinished` cleans up finished Jobs/Pods when the TTL controller is active, so **save logs before TTL expires**.

### 7.4. Run the Baseline and Save Evidence

Confirm the Deployment is `READY 3/3` with zero errors first. Load the script ConfigMap **into the lab namespace**:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" create configmap java-load-script \
  --from-file=load.js=load/load.js \
  --dry-run=client -o yaml | kubectl apply -f -

kubectl apply -f k8s/load-job.yaml
kubectl -n "$NS" get job java-load-baseline
kubectl -n "$NS" get pods -l job-name=java-load-baseline
kubectl -n "$NS" logs -f job/java-load-baseline
```

If `kubectl logs` reports no Pod right after `apply`, wait briefly for Pod creation and re-run—do not mistake Pod scheduling for an app HTTP error. Once finished, inspect the Job:

```bash
kubectl -n "$NS" get job,pods
kubectl -n "$NS" describe job java-load-baseline
kubectl -n "$NS" logs job/java-load-baseline
```

Or wait for completion via:

```bash
kubectl -n "$NS" wait --for=condition=complete \
  job/java-load-baseline --timeout=180s
```

**Interpretation:** `Complete` means k6 exited 0 and all script thresholds passed. `Failed` can mean **thresholds failed under load**, or `ImagePullBackOff`, DNS/CNI issues, unschedulable Pod, ConfigMap errors, or k6 resource exhaustion. Read Pod status/Events/logs to separate infrastructure errors from app failures—never jump to "app overloaded" solely from a failed Job.

In a second terminal during the run:

```bash
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
kubectl -n "$NS" top pods -l app=java-resilience-demo
```

If `top` is unavailable, skip it and note the observability gap. Avoid tight-loop polling `kubectl get` during heavy tests so you do not overload the API server.

### 7.5. Turning Metrics into Capacity Decisions

Suppose an **illustrative (not measured)** run reports:

| Metric | Hypothetical Value | Interpretation |
|---|---|---|
| Peak VUs | 10 | 10 concurrent client loops, not 10 CPUs |
| Throughput | 35 req/s | Observed load emitted by the script |
| p95 | 70 ms | Well under the illustrative 400 ms threshold |
| HTTP error rate | 0.0% | Zero errors during test window |
| Deployment Ready | 3/3 | Zero replica loss during baseline |

Never extrapolate from these illustrative numbers that the app handles 350 req/s or survives losing a full node. To find true headroom, step load up gradually in sandbox, holding each step long enough for JVM, pools, and dependencies to stabilize while watching p95/p99, errors, CPU/RAM, and GC. Stop at safety limits before impacting shared workloads.

**HPA is outside the default lab check:** `Thread.sleep` simulates I/O, keeping CPU low even when thread pools saturate and latency climbs. CPU-driven HPA will not reliably scale under I/O/thread-pool bottlenecks. Scaling on queue depth, concurrency, or RPS requires custom/external metrics pipelines tested independently. Never run `kubectl scale` manually while HPA actively controls `spec.replicas`.

## 8. Rehearsing Losing One Pod Under Active Load

### 8.1. Hypothesis and Stop Conditions

**Hypothesis:** With three Ready Pods and moderate load that two Pods can sustain, deleting one app Pod prompts Deployment to create a replacement while the Service stops routing new connections to the old Pod once EndpointSlice updates. Brief errors or latency bumps can still occur during the transition. The goal is **measuring impact and recovery time**, not promising zero downtime simply because three replicas exist.

Pre-flight checks:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get pdb java-resilience-demo
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Proceed only if `READY 3/3`, sandbox has spare CPU/RAM/Pod slots, and baseline k6 passed. Stop rules: if the Job fails severely, remaining Pods crash-loop, cluster resources tighten, or outside workloads feel impact, **stop load generation, delete no further Pods**, restore baseline, and save evidence.

### 8.2. Start a Fresh Load Run

Archive the baseline log before recreating the Job:

```bash
kubectl -n "$NS" logs job/java-load-baseline > baseline-k6.log
kubectl -n "$NS" delete job java-load-baseline --ignore-not-found=true
kubectl apply -f k8s/load-job.yaml
kubectl -n "$NS" logs -f job/java-load-baseline
```

Logs save to `baseline-k6.log` in your practice workspace and contain no secrets. This Job runs ~40 seconds; keep it streaming and switch to an observation/disruption terminal immediately. If the Job finishes before you delete a Pod, the test **was not under active load**—re-run cleanly.

In an observation terminal:

```bash
kubectl -n "$NS" get pods -l app=java-resilience-demo -w
```

In a disruption terminal while k6 is actively sending traffic, pick **one** Pod and record its name:

```bash
POD=$(kubectl -n "$NS" get pods \
  -l app=java-resilience-demo \
  -o jsonpath='{.items[0].metadata.name}')
echo "$POD"
kubectl -n "$NS" delete pod "$POD" --wait=false
```

**Never pass** `--force --grace-period=0`, never delete multiple Pods, and never touch other namespaces. Note that this is a manual **sandbox** fault injection: direct `kubectl delete pod` **bypasses the Eviction API and therefore is not blocked by PDBs**. PDBs protect voluntary evictions like `kubectl drain`, and do not stop node failures either.

Watch EndpointSlices and Deployment (in a non-`-w` terminal):

```bash
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo -o yaml
kubectl -n "$NS" get deployment java-resilience-demo
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

What to observe:

1. The deleted Pod enters `Terminating`, and EndpointSlice marks it terminating / not Ready. Inspect `conditions.ready`/`terminating` rather than merely counting total endpoints.
2. ReplicaSet creates a replacement Pod converging back to `replicas: 3`, progressing through `Pending`, `ContainerCreating`, `Running`, and `Ready`.
3. Once Ready, Deployment returns to `3/3` and Service endpoints recover. Speed depends on scheduling, image caching, `startupProbe`, and readiness.
4. In k6, latency or errors may blip during handoff. If thresholds stay green, mark **PASS for this test window**—without extrapolating to full node/zone loss or 10x traffic.

Measure recovery time from Pod deletion timestamp to Deployment returning to `3/3 Ready`. Remember this measures **replica count recovery**, not user-facing RTO (which also requires clean request success and SLOs throughout).

### 8.3. Analyzing Different Outcomes

| Outcome | Possible Explanation | Next Verification |
|---|---|---|
| Deployment returns 3/3, k6 sees zero errors | Replacement booted smoothly; remaining two Pods absorbed load cleanly | Inspect request counts, p95/p99; do not assume zero risk |
| Deployment returns 3/3, k6 sees errors/latency spikes | Endpoint propagation lag, dropped in-flight connections, thread pool limits, or tight remaining capacity | Correlate deletion timestamp with Events, latency, and app logs |
| New Pod stays `Pending` | Insufficient node capacity, taints/affinity, Pod slots, IPs, or quota | `describe pod`, scheduler Events, requests/limits |
| New Pod hits `ImagePullBackOff` | Image missing on node, wrong tag, or unreachable registry | Pull credentials, image digest/cache, Events |
| New Pod stays `NotReady` | Slow startup, misconfigured probe, OOM/GC, or HTTP bind issue | Logs, `describe pod`, Java memory, probes |
| k6 Job `Failed` while app stays Ready | k6 image/ConfigMap/Job failure or threshold breach | Separate Job infra error from app request failures |

Sometimes the deleted Pod lived on a different node from k6; other runs place all Pods on one node. Record `kubectl get pods -o wide` in your report: **surviving single-Pod loss does not prove surviving single-node loss**.

## 9. Rehearsing Rolling Restarts and Controlled Scaling

### 9.1. Rolling Updates Require Spare Capacity

The Deployment sets `replicas: 3`, `maxSurge: 1`, `maxUnavailable: 0`. On Pod template updates (new image tag or `kubectl rollout restart`), the controller spawns a new ReplicaSet Pod and waits for Ready before terminating an old Pod. If namespace quota caps Pods at 3 or nodes lack room for a 4th Pod, the rollout **stalls** even while all 3 old Pods stay Ready.

Once the single-Pod disruption test completes and Deployment is steady at `3/3`, rehearse:

```bash
kubectl -n "$NS" rollout restart \
  deployment/java-resilience-demo
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get deployment,replicasets,pods -o wide
kubectl -n "$NS" rollout history \
  deployment/java-resilience-demo
```

`rollout restart` mutates a Pod template annotation to trigger RollingUpdate without upgrading the Java/image version. To test under load, launch the k6 Job from Section 8 and trigger the restart mid-run. Record timestamps to distinguish errors before, during, and after rollout.

Capture at least:

- Total elapsed time from restart command to `rollout status` completion.
- Ready Pod counts, Terminating Pods, and new Pod stage transitions.
- Pod creation, image pull, startup/readiness latencies, and surge CPU/memory usage.
- k6 HTTP error rate and p95/p99 latency across stages.

PDBs do not directly govern Deployment RollingUpdates; `maxSurge`/`maxUnavailable` control that flow. Concurrent node evictions can still shrink spare capacity, so avoid running node drains, aggressive scaling, and rollouts simultaneously unless executing a designed multi-fault test.

### 9.2. Manual Scaling Tests and Limits

If the sandbox has spare capacity after the rollout finishes:

```bash
kubectl -n "$NS" scale \
  deployment/java-resilience-demo --replicas=4
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
kubectl -n "$NS" get pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get endpointslices \
  -l kubernetes.io/service-name=java-resilience-demo
```

Scaling from 3 to 4 Pods does not automatically boost throughput by 33%: when load is light, RPS stays flat; when a database, thread pool, network, or the load generator itself bottlenecks, extra Pods will not improve SLOs. Re-run the exact same k6 scenario while monitoring resources, nodes, and endpoint counts to compare.

Restore lab replica count afterward:

```bash
kubectl -n "$NS" scale \
  deployment/java-resilience-demo --replicas=3
kubectl -n "$NS" rollout status \
  deployment/java-resilience-demo --timeout=180s
```

If HPA is enabled, it overwrites manual replica changes, invalidating manual scale tests. Keep a single scaling controller active per measurement.

### 9.3. PDBs and Node Failures Differ

`PodDisruptionBudget minAvailable: 2` governs voluntary evictions initiated via the Eviction API (such as maintenance drains). Draining a node holding multiple demo Pods still requires another node with enough space and compatible scheduler constraints. Because `preferred` anti-affinity does not guarantee spread, inspect `kubectl get pods -o wide` and **other** co-located workloads before ever planning a node drain.

**Do not run `kubectl drain` in this lab** on shared clusters: it affects Pods in other namespaces, can stall on external PDBs, and can disrupt shared services if safety flags are bypassed. Testing full node/zone outages requires an isolated fault-testing cluster with uncordon/rollback runbooks, admin rights, and dedicated SLO checks.

### 9.4. Rolling Back a Bad Image Deployment

During a real release, if a rollout fails:

1. Freeze concurrent changes and capture image digests and Events.
2. Check whether new Pods are `Pending` or `CrashLoopBackOff`; never confuse bad images with exhausted capacity or registry timeouts.
3. If the prior revision is healthy and permitted, `kubectl rollout undo deployment/java-resilience-demo` reverts to the previous ReplicaSet (if revision history exists). Re-verify desired/ready replicas, HTTP endpoints, and data rather than trusting the undo command alone.
4. Sync source manifests/GitOps back to the approved revision so reconciliation does not redeploy the broken image.

Deployment rollbacks **never roll back database schemas or external state**. This stateless lab avoids DB complexity; production rollbacks must verify compatibility across app images, schema migrations, queue consumers, and sessions.

## 10. Troubleshooting When Load Rises or Recovery Fails

`Job Failed`, `Pod Pending`, and `rollout status timeout` are **symptoms**. Trace end-to-end from client through Service, app, and node instead of blindly bumping CPU or replicas.

| Symptom | First Layer to Inspect | Checks and Remediation |
|---|---|---|
| `ImagePullBackOff` | Registry/image availability | Verify image/tag pushed or loaded to nodes, `imagePullSecret`, registry auth, DNS/egress |
| Pod `Pending: Insufficient cpu/memory` | Scheduler/node allocatable | Inspect requests, Pod slots, quotas, taints, affinity; ensure surge headroom |
| Container `OOMKilled` or exit code 137 | JVM heap + native memory / cgroup | Check RSS/GC/heap, stacks, `MaxRAMPercentage`, limits; never set heap equal to memory limit |
| CPU throttling, p95 climbs | CPU limits vs. workload | Inspect CPU usage/throttling, `WORK_MS`, thread pool, requests/limits, node load |
| Fails Ready / 503 probes | Warm-up, app health, Service port | Inspect startup logs, `startupProbe`, readiness path, timings, dependencies/credentials |
| Liveness restarts under high load | Shared worker starvation | Check thread pool/CPU stalls, timeouts, GC; avoid overly sensitive liveness thresholds |
| k6 cannot resolve Service DNS | CoreDNS, namespace, or NetworkPolicy | Check `*.svc.cluster.local`, Pod DNS, Service existence, egress rules |
| k6 sees 503 after Pod deletion | Pod Terminating, readiness, routing | Check EndpointSlice conditions, grace period, retries/idempotency, in-flight draining |
| k6 p95 high yet CPU low | I/O wait, thread queuing, network/downstream | Check `WORK_THREADS`, `WORK_MS`, concurrency, queuing, connections |
| `rollout status` times out | New Pod not Ready or unschedulable | Inspect Deployment conditions, ReplicaSet events, `maxSurge`/quota, image pulls |
| 3 Service Pods yet 1 instance responds | Client pinning, keep-alive reuse, routing | Separate `port-forward` from ClusterIP; check EndpointSlices and persistent connections |
| PDB shows `DisruptionsAllowed: 0` | Ready/desired Pods vs. `minAvailable` | Do not drain forcefully; restore Ready Pods and capacity before evicting |
| k6 Job Pending/Failed with no HTTP metrics | k6 Job infrastructure | Check `describe job/pod`, k6 image, ConfigMap script, quotas, logs |

### 10.1. Quick Runbook: Deployment Not Reaching 3/3

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get deployment java-resilience-demo -o wide
kubectl -n "$NS" describe deployment java-resilience-demo
kubectl -n "$NS" get replicaset,pods -l app=java-resilience-demo -o wide
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

For a specific failing Pod, substitute its real name:

```bash
POD="pod-name-to-inspect"
kubectl -n "$NS" describe pod "$POD"
kubectl -n "$NS" logs "$POD" -c java --previous
```

`--previous` works only after a container restart; if it has not restarted yet, run `kubectl -n "$NS" logs "$POD" -c java --tail=100`. Never diagnose solely from one Pod if admission or scheduler blocks occurred before Pod creation.

### 10.2. Quick Runbook: HTTP Errors While All Pods Report Ready

1. Confirm k6 targets the exact DNS/namespace and `Service.spec.selector` matches the Pods.
2. Inspect `EndpointSlice` for three Ready endpoints and check for lingering terminating entries.
3. Run authorized smoke checks against `/health/ready` and `/api/work` and compare latency/responses.
4. Separate timeline phases: pre-load, under load, Pod deletion moment, replacement Ready moment, and post-recovery.
5. Inspect CPU/memory, GC pauses, thread pools, and networking; note `/api/stats` reports `inFlight/completed` **per Pod**, not cluster-wide.
6. Confirm the load generator isn't throttled or timing out itself, skewing Service measurements.
7. After each fix, **re-run the exact same scenario** and compare error rates, latency, and throughput—changing one variable at a time.

### 10.3. Caution Regarding Java Lifecycle and Probes

In the sample code, a single `ExecutorService` serves both health endpoints and `/api/work`. Under extreme load, busy worker threads can queue `/health/live` until it times out even though the JVM is healthy. Repeated liveness failures trigger kubelet restarts, compounding the outage. That is a demo simplification, not a production pattern.

Real production apps should:

- Separate or prioritize health endpoints so liveness cannot starve behind business traffic, sizing thresholds for observed startup and GC pauses.
- Report `Ready` only when safe to accept new traffic, flipping unready **before** stopping intake in sync with graceful shutdown.
- Set shutdown grace above `preStop` plus active drain time; align upstream timeouts, keep-alive, connection draining, and retries.
- Pair per-Pod metrics with distributed tracing to isolate JVM, dependency, network, scheduler, and Service issues.
- Treat readiness as **backend eligibility gating**, not an end-to-end business test—a Ready Pod can still emit 5xx errors due to database or config bugs.

## 11. Test Limitations and Sensible Next Steps

| Test Level | Verified | Cannot Conclude Yet |
|---|---|---|
| Local Java + curl | JVM boot, endpoints, JSON responses | Cluster scheduling, CNI, Service routing, distributed load |
| Cluster smoke test | Deployment/Service run in sandbox | Peak throughput or sustained endurance |
| In-cluster k6 baseline | Latency/error rates under one load profile | Public Ingress/TLS/WAF paths or zone failover |
| Deleting one Pod under load | Replica recovery and client impact in sandbox | Full node/zone loss, stateful data, simultaneous faults |
| Rolling restart | Surge headroom and rollout duration at test time | Schema upgrades or multi-dependency rollbacks |
| Scaling 3 -> 4 | Scheduler places extra Pod and Service reaches it | Linear throughput scaling or tuned HPA behavior |

A production rollout still requires:

- **Real data and dependencies:** DBs, queues, caches, and external APIs with timeouts, circuit breakers, backoff, and idempotency. Testing Pod loss alongside dependency faults uncovers double-writes and dropped messages.
- **Security and supply chain:** image digests, SBOMs, CVE scans, secret managers, NetworkPolicies, RBAC, TLS, auth, and admission controls.
- **Failure-domain reliability:** multi-node/zone spreads via `topologySpreadConstraints` or required anti-affinity with sufficient capacity; dedicated node/zone fault drills.
- **Autoscaling:** HPA/KEDA on CPU/queues/concurrency, accounting for metric lag, Pod boot time, and node autoscaler latency.
- **Real observability:** request-correlated logs, tracing, JVM/JFR/GC telemetry, Micrometer/OpenTelemetry/Prometheus metrics, SLOs, and error-budget alerts.
- **Change governance:** canary/blue-green rollouts where warranted, GitOps source of truth, quotas/PDBs/headroom, image rollbacks, and data compatibility.

## 12. Cleaning Up the Sandbox and Stopping Load

After saving logs, metrics tables, and cluster outputs, terminate all `port-forward`, watch, and k6 Job sessions. Check existing resources before deleting:

```bash
export NS=java-resilience-lab
kubectl -n "$NS" get job,pods,deploy,svc,pdb,configmap
kubectl -n "$NS" get events --sort-by=.metadata.creationTimestamp
```

If a k6 Job is still running and needs immediate stopping:

```bash
kubectl -n "$NS" delete job java-load-baseline --ignore-not-found=true
```

**Only after confirming `java-resilience-lab` is your dedicated lab namespace containing nobody else's resources**, delete the namespace and all lab objects:

```bash
kubectl delete namespace java-resilience-lab
```

Never run namespace deletion in shared namespaces or production. This lab creates no PVCs; in stateful labs, deleting a namespace/PVC can wipe underlying data depending on StorageClass/PV reclaim policies.

## 13. Report Template and Completion Criteria

### 13.1. Three-Stage Test Report

| Field to Record | Baseline | One Pod Deleted Under Load | Rolling Restart |
|---|---|---|---|
| Cluster/context and test namespace | ... | ... | ... |
| Git commit/image digest and `WORK_MS`/`WORK_THREADS` | ... | ... | ... |
| Ready replicas before run | ... | ... | ... |
| VU profile and start/end timestamps | ... | ... | ... |
| Total requests and measured RPS | ... | ... | ... |
| `http_req_failed`, `checks`, p95/p99 | ... | ... | ... |
| Pod and node CPU/RAM (if metrics available) | ... | ... | ... |
| Events/EndpointSlice during disruption | N/A | ... | ... |
| Deletion/restart timestamp and recovery duration | N/A | ... | ... |
| Ready Pods once stabilized | ... | ... | ... |
| Decision PASS/FAIL/INCONCLUSIVE and root cause | ... | ... | ... |

**PASS** requires valid execution: the Job collected clean data, latency/errors stayed inside targets, Deployment reconverged to desired replicas, and zero side effects leaked outside the lab. **FAIL** means metrics breached thresholds or recovery stalled past budget. **INCONCLUSIVE** applies when the Job failed from image/network errors, logs/timestamps were missing, or load finished before Pod deletion.

### 13.2. Self-Check Questions

1. Why is `Running` in `kubectl get pods` insufficient to prove a Java API can receive traffic?
2. How do `startupProbe`, `readinessProbe`, and `livenessProbe` differ, and why should liveness avoid direct external database checks?
3. With a `256Mi` container memory limit, why shouldn't you set Java heap to `256Mi`?
4. Why can load testing through `kubectl port-forward service/...` mislead you about multi-Pod load balancing?
5. What distinct aspects do `http_req_duration p95`, `http_req_failed`, `checks`, and VUs measure?
6. A Pod is deleted and Deployment returns to `READY 3/3`, yet HTTP 503s appeared during the deletion window. How do you evaluate recovery?
7. Why does `PDB minAvailable: 2` neither block direct Pod deletion nor guarantee survival if a node fails?
8. Why can a RollingUpdate with `maxSurge: 1` stall when namespace quota caps Pods at three?
9. k6 measures rising latency while Java CPU stays low. How do thread pools, `WORK_MS`, and CPU-based autoscaling relate?
10. If a new image rollout fails and you run `rollout undo`, what external state beyond Deployment still needs checking before reopening traffic?

**Expected outcome:** learners deploy the sample Java app following desired-state principles, test load **through the real Service path**, understand how probes and graceful shutdown govern routing, measure single-Pod recovery, and recognize the limits of PDBs, rollouts, and HPA. Resilience claims must rest on **client, cluster, and timing evidence**, never solely on counting `Running` Pods.
