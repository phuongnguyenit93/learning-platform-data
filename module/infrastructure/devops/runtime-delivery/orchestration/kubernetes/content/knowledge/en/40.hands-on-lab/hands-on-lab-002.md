# Deploying a Java Application with a Deployment and Internal Service

In this hands-on lab, you will build a small HTTP application in **Java 21**, package it into a container image, run **three Pods** managed by a **Deployment**, and access them through a **ClusterIP Service**. You will verify the setup from multiple angles: does the image run, does Kubernetes maintain the desired replica count, does the Service discover Ready Pods, and what happens when you update configuration or delete a Pod?

The key point is not merely getting `kubectl apply` to report success. You must observe **desired state** (`spec.replicas`), **actual state** (`availableReplicas`, Pod Ready, EndpointSlice), the **in-cluster client → Service → Pod** network path, as well as how Deployments self-heal and perform rolling updates. All changes are performed on a **lab cluster**, requiring no public Ingress, LoadBalancer, or external database.

## 1. Learning Outcomes and Final Deliverables

After completing this lab, you will be able to:

1. Compile a Java HTTP application without external frameworks, exposing business endpoints and health checks.
2. Build a multi-stage image with JDK at build time and JRE at runtime; run the application as a non-root user.
3. Write Kubernetes manifests including a Namespace, ConfigMap, Deployment, and internal Service.
4. Explain the relationship between `Deployment`, `ReplicaSet`, `Pod`, readiness/liveness/startup probes, and container resource requests/limits.
5. Demonstrate that `Service.type: ClusterIP` selects the right Pods via labels and EndpointSlices, and distinguish internal access from port-forwarding for testing.
6. Perform scaling, Pod template updates, inspect rollout history, and perform controlled rollbacks.
7. Diagnose `ImagePullBackOff`, Pending Pods, `CrashLoopBackOff`, readiness failures, and Services without endpoints.
8. Clean up safely after the lab without deleting shared resources.

**Expected deliverables** include a directory containing the Java source code, Dockerfile, and standalone manifests, along with evidence that the application returns responses through the internal Service. The lab is designed to run on **kind + Docker** or another Kubernetes cluster able to access the image.

## 2. Architecture Diagram You Will Deploy

```mermaid
flowchart TD
    Client["HTTP test Pod<br/>in namespace java-lab"] --> DNS["CoreDNS<br/>java-http.java-lab.svc"]
    DNS --> SVC["Service/java-http<br/>ClusterIP:80"]
    SVC --> ES["EndpointSlice<br/>Ready endpoints"]
    subgraph Cluster["Kubernetes cluster"]
        CM["ConfigMap/java-http-config"]
        DEP["Deployment/java-http<br/>replicas: 3"]
        DEP --> RS["ReplicaSet"]
        RS --> P1["Java Pod 1<br/>container:8080"]
        RS --> P2["Java Pod 2<br/>container:8080"]
        RS --> P3["Java Pod 3<br/>container:8080"]
        CM -.-> P1
        CM -.-> P2
        CM -.-> P3
        ES --> P1
        ES --> P2
        ES --> P3
    end
```

In-cluster clients call the **Service DNS**. The Service has a ClusterIP address and `port: 80`, while the Java application listens on port `8080` inside the container. The `targetPort` field maps between the two ports. A Service does not directly manage replica counts; the **Deployment** manages Pods, while the Service selects Pods via a **label selector**.

Components in this lab:

| Component | Sample value | Purpose |
|---|---|---|
 Namespace | `java-lab` | Isolates lab resources |
 Java | JDK/JRE 21 | Compiles and runs the HTTP server |
 Image | `java-http-demo:v1` | Local image to load into kind |
 Deployment | `java-http` | Maintains three Java Pods |
 Pod label | `app: java-http` | Links Deployment and Service |
 ConfigMap | `java-http-config` | Supplies greeting via environment variable |
 Container port | `8080` / name `http` | Port the application listens on |
 ClusterIP Service | `java-http`, port `80` | Stable access point inside the cluster |
 Health endpoints | `/health/live`, `/health/ready` | Probes for kubelet |
 Demo API | `/api/hello` | Observes version and handling Pod |

**Intentionally limited scope:** No database, PVC, public Ingress, HPA, or cluster-admin privileges for the application. Those are extension paths at the end of the lab, not prerequisites for completing it.

## 3. Prerequisites

You need a lab environment with:

- **JDK 21** if you want to run Java directly on your machine; if building only via Docker, the compile step uses the JDK in the build stage.
- **Docker** and a running Docker daemon to build images. Equivalent container tools may be used if your cluster supports them, though example commands use Docker.
- **kubectl** compatible with the Kubernetes API Server under supported version skew.
- **kind** if creating a local cluster on your machine. If you already have a test cluster, skip kind creation and ensure the cluster can pull images from your registry.
- Permissions to create Namespaces, ConfigMaps, Deployments, Services, and Pods in the learning environment.
- Connectivity to pull base images `eclipse-temurin:21-jdk` / `eclipse-temurin:21-jre` and the test image `curlimages/curl`, or organization-approved mirrors.

Initial checks (read-only):

```bash
java -version
docker version
kubectl version --client
kind version
kubectl config get-contexts
```

If `kind` is unavailable, you can still perform the lab on an existing Kubernetes cluster; adjust the **loading the image into the cluster** section in Section 7. Do not deploy to a production cluster just because `kubectl config current-context` points to it.

### Avoiding Wrong-Context Operations

```bash
kubectl config current-context
```

Before every state-changing command, verify the context and namespace. Examples use **`java-lab`** and image **`java-http-demo:v1`**; if your organization has naming conflicts, pick a distinct lab name and update all references consistently.

## 4. Lab Directory Structure

Create the following structure on your development machine:

```text
java-k8s-lab/
├── Main.java
├── Dockerfile
├── .dockerignore
└── k8s/
    ├── 01-namespace.yaml
    └── 02-app.yaml
```

In the steps below, all `docker build` and `kubectl apply -f k8s/...` commands assume you are inside **`java-k8s-lab/`**. If running from another directory, adjust paths accordingly.

The Java code uses `com.sun.net.httpserver.HttpServer` from the JDK, requiring no Spring Boot, Maven, or third-party libraries. This keeps Kubernetes mechanics clear without framework distractions. When moving to Spring Boot or Quarkus, Deployment and Service patterns remain largely similar, though health check paths, images, and resource requirements must be adjusted to match the real application.

## 5. Writing the Java 21 Application

Create `Main.java`:

```java
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;

import java.io.IOException;
import java.io.OutputStream;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class Main {
    private static String env(String key, String fallback) {
        String value = System.getenv(key);
        return value == null || value.isBlank() ? fallback : value;
    }

    private static void respond(HttpExchange exchange, int status, String body)
            throws IOException {
        byte[] data = body.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders()
                .set("Content-Type", "text/plain; charset=utf-8");
        exchange.sendResponseHeaders(status, data.length);
        try (OutputStream output = exchange.getResponseBody()) {
            output.write(data);
        }
    }

    public static void main(String[] args) throws IOException {
        int port = Integer.parseInt(env("PORT", "8080"));
        String version = env("APP_VERSION", "v1");
        String greeting = env("APP_GREETING", "Xin chao");
        String podName = env("POD_NAME", "local");

        HttpServer server = HttpServer.create(
                new InetSocketAddress("0.0.0.0", port), 0);

        server.createContext("/health/live",
                exchange -> respond(exchange, 200, "live\n"));
        server.createContext("/health/ready",
                exchange -> respond(exchange, 200, "ready\n"));
        server.createContext("/api/hello", exchange -> {
            if (!"GET".equals(exchange.getRequestMethod())) {
                exchange.getResponseHeaders().set("Allow", "GET");
                respond(exchange, 405, "Only GET is supported\n");
                return;
            }
            respond(exchange, 200,
                    greeting + " | version=" + version
                            + " | pod=" + podName + "\n");
        });

        ExecutorService workers = Executors.newFixedThreadPool(4);
        server.setExecutor(workers);
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            server.stop(1);
            workers.shutdown();
        }));

        server.start();
        System.out.println("Java HTTP server listening on port " + port);
    }
}
```

### Technical Details to Understand

- `HttpServer` binds to `0.0.0.0`, not just `127.0.0.1`. Listening only on loopback prevents other Pods or Services from connecting to the Pod IP.
- `PORT` is read from the environment and defaults to `8080`. This port must match `containerPort`, `targetPort`, and health probes.
- `/api/hello` returns the greeting, configured version, and Pod name, helping identify where requests are being handled.
- `POD_NAME` is injected via Kubernetes Downward API in the manifest; the app does not need to call the Kubernetes API to learn its Pod name.
- `/health/live` and `/health/ready` currently return 200 whenever the HTTP server process can respond. They **do not check databases or dependencies** because the lab has no external dependencies.
- The shutdown hook stops the HTTP server and thread pool when the JVM receives a normal termination signal. Production apps need additional handling for in-flight connections, draining, and shutdown timeouts.

**Demo limitations:** Both liveness and readiness are simple, lacking graceful readiness draining, JSON serialization, authentication, or advanced observability. Do not use this HTTP server code as a template for production applications handling sensitive data.

### Running Directly with JDK (Optional)

```bash
javac --release 21 Main.java
java Main
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/health/live
curl -fsS http://127.0.0.1:8080/health/ready
```

Example output:

```text
Xin chao | version=v1 | pod=local
live
ready
```

Stop the Java process with `Ctrl+C` before running a container on the same port. If compile reports missing module `jdk.httpserver`, verify you are using a **full JDK distribution containing the HTTP server module**, rather than a jlink-trimmed Java runtime.

## 6. Packaging the Application into a Container Image

Create `Dockerfile`:

```dockerfile
# Stage 1: compile with JDK 21.
FROM eclipse-temurin:21-jdk AS build
WORKDIR /src
COPY Main.java .
RUN mkdir -p /out && javac --release 21 -d /out Main.java

# Stage 2: runtime using only JRE 21.
FROM eclipse-temurin:21-jre
WORKDIR /app
COPY --from=build /out/Main.class /app/Main.class

# Non-privileged UID/GID; container listens only on port 8080.
USER 10001:10001
EXPOSE 8080
ENTRYPOINT ["java", "-cp", "/app", "Main"]
```

Create `.dockerignore` to avoid sending unnecessary files into the build context:

```text
.git/
.idea/
*.class
k8s/
README*
```

The image is built with the JDK but runs on the JRE to reduce runtime components compared to shipping the full JDK image. This illustrates a **multi-stage build**, not a guarantee that the image is secure: production requires pinning **image digests**, controlling base image sources, vulnerability scanning, SBOMs, and appropriate image signing/verification policies.

Run:

```bash
docker build -t java-http-demo:v1 .
docker image ls java-http-demo
```

Test the container locally (unrelated to Kubernetes):

```bash
docker run --rm -p 8080:8080 \
  -e APP_VERSION=v1 \
  -e APP_GREETING="Chao tu Docker" \
  java-http-demo:v1
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
```

Expect `Chao tu Docker | version=v1 | pod=local`. If the container fails to run, fix Java/image/port issues **before** deploying to Kubernetes. Stop the container with `Ctrl+C`.

## 7. Creating a Test Cluster and Loading the Image onto Nodes

### Option A — kind on Your Local Machine

If you do not already have a dedicated lab cluster, create one with kind:

```bash
kind create cluster --name java-demo --wait 120s

# Verify context, Nodes, and permissions before applying.
kubectl config current-context
kubectl get nodes -o wide
```

The context is typically created as `kind-java-demo`. If a cluster named `java-demo` already exists, do not create a duplicate; verify the existing cluster belongs to you. Never run `kind delete cluster` on a cluster you did not create.

Load the newly built local image into kind Nodes:

```bash
kind load docker-image java-http-demo:v1 --name java-demo
```

Now kind's kubelet can locate the image by tag `java-http-demo:v1` once loaded onto the relevant Nodes. `imagePullPolicy: IfNotPresent` in the Deployment prefers the local image instead of always trying to pull from a registry that lacks it.

### Option B — Another Kubernetes Cluster

With a managed or remote cluster, running `docker build` on your laptop **does not make the image appear on Nodes**. You must tag/push the image to a registry Nodes are permitted to pull from, for example:

```bash
# Placeholder registry name example; do not copy verbatim into production.
docker tag java-http-demo:v1 registry.example.com/team/java-http-demo:v1
docker push registry.example.com/team/java-http-demo:v1
```

Then update `spec.template.spec.containers[].image` in the Deployment to the valid tag/digest and configure `imagePullSecrets` or workload identity if the private registry requires authentication. In production, pin images by digest to prevent a tag from being reassigned to different content.

**Do not set `imagePullPolicy: Never` out of habit**: it causes Pods to fail on Nodes without the image, especially when an autoscaler adds new Nodes. In a kind lab, `IfNotPresent` is appropriate once the image is loaded.

## 8. Creating the Lab Namespace

File `k8s/01-namespace.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: java-lab
  labels:
    app.kubernetes.io/part-of: java-k8s-hands-on
```

Create the namespace first to clearly separate learning resources:

```bash
kubectl apply -f k8s/01-namespace.yaml
kubectl get namespace java-lab
```

Namespaces group resources, quotas, policies, and RBAC by scope, but are **not** an absolute network/runtime security boundary unless the cluster enforces additional policies. This lab explicitly sets `metadata.namespace: java-lab` on the ConfigMap, Deployment, and Service.

## 9. Creating ConfigMap, Deployment, and Service Manifests

Create `k8s/02-app.yaml` containing **three YAML documents** separated by `---`:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: java-http-config
  namespace: java-lab
  labels:
    app: java-http
data:
  APP_GREETING: "Xin chao tu Java tren Kubernetes"
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-http
  namespace: java-lab
  labels:
    app: java-http
spec:
  replicas: 3
  revisionHistoryLimit: 5
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 1
  selector:
    matchLabels:
      app: java-http
  template:
    metadata:
      labels:
        app: java-http
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 30
      securityContext:
        runAsNonRoot: true
        runAsUser: 10001
        runAsGroup: 10001
        seccompProfile:
          type: RuntimeDefault
      containers:
        - name: java-http
          image: java-http-demo:v1
          imagePullPolicy: IfNotPresent
          ports:
            - name: http
              containerPort: 8080
              protocol: TCP
          env:
            - name: PORT
              value: "8080"
            - name: APP_VERSION
              value: "v1"
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: APP_GREETING
              valueFrom:
                configMapKeyRef:
                  name: java-http-config
                  key: APP_GREETING
          resources:
            requests:
              cpu: "100m"
              memory: "128Mi"
            limits:
              cpu: "500m"
              memory: "384Mi"
          startupProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /health/ready
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            httpGet:
              path: /health/live
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          securityContext:
            allowPrivilegeEscalation: false
            readOnlyRootFilesystem: true
            capabilities:
              drop:
                - ALL
          volumeMounts:
            - name: tmp
              mountPath: /tmp
      volumes:
        - name: tmp
          emptyDir: {}
---
apiVersion: v1
kind: Service
metadata:
  name: java-http
  namespace: java-lab
  labels:
    app: java-http
spec:
  type: ClusterIP
  selector:
    app: java-http
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

This is a deployable example for clusters supporting common Kubernetes features. If your environment enforces Pod Security policies, quotas, admission controls, or image rules, adjust the manifest according to actual policies.

### Reading Deployment Fields

| Field | Meaning and impact |
|---|---|
 `replicas: 3` | Desired state: Deployment wants three matching Pods |
 `selector.matchLabels.app` | Controller selects Pods/ReplicaSets belonging to the Deployment; keep stable since Deployment selectors are generally immutable in place |
 `template.metadata.labels.app` | Actual label on Pods; must match Deployment selector and Service selector |
 `image` | Built and loaded/pushed Java image; tag `v1` must exist in the right registry/Node |
 `requests` | Basis for the scheduler to choose Nodes with sufficient resources |
 `limits` | Container resource cap; too low a memory limit can trigger OOMKilled |
 `startupProbe` | Gives the application time to start before liveness/readiness probes run per startup probe rules |
 `readinessProbe` | Pod only becomes a ready endpoint when HTTP `/health/ready` succeeds and other conditions are met |
 `livenessProbe` | Kubelet may restart the container if this probe fails persistently |
 `runAsNonRoot` / `capabilities.drop` | Reduces process privileges; do not grant apps cluster-admin privileges |
 `automountServiceAccountToken: false` | Does not auto-mount an API token into the Pod since the app does not call the Kubernetes API |
 `readOnlyRootFilesystem: true` | Disallows writes to the image filesystem; `emptyDir` at `/tmp` provides scratch space if needed |

**Resource requests/limits in the lab** are a starting point to test scheduling, not production load measurements. For larger Java frameworks, heap, metaspace, native memory, and overhead must be measured and tuned. Very small Nodes may require adjusting requests/limits after checking capacity.

### Why Does the Service Use a Named targetPort?

The Service declares:

```yaml
ports:
  - name: http
    port: 80
    targetPort: http
```

In the Pod, the container declares `name: http`, `containerPort: 8080`. Kubernetes maps **Service port 80 → container port named `http` (8080)**. Writing `targetPort: 8080` also works, but using named ports keeps things consistent if port numbers change across Pod versions.

`containerPort` is useful metadata about the port the app uses; it does not make the Java process open the port. It is `HttpServer.create(... port)` that makes Java listen on 8080. Changing `containerPort` while forgetting to update `PORT` or the Service target will break probes or networking.

### Why Doesn't the Service Use NodePort or Ingress?

`type: ClusterIP` creates an endpoint **inside the cluster network** without publishing ports to the internet. It is suitable for internal microservices such as APIs, backend workers, or services called by an in-cluster gateway. External access in the lab via `kubectl port-forward` is a testing tunnel and **does not** turn the Service into a public LoadBalancer.

## 10. Validating and Deploying the Manifest

Before creating resources, verify the context, Namespace, and image status:

```bash
kubectl config current-context
kubectl get namespace java-lab
docker image ls java-http-demo
```

With kind, verify you ran `kind load docker-image` for the right cluster name. With a remote cluster, make sure `image` in YAML points to the pushed registry path.

Run a server-side dry-run to check schema/admission compatibility:

```bash
kubectl apply --dry-run=server -f k8s/02-app.yaml
```

Once free of errors:

```bash
kubectl apply -f k8s/02-app.yaml

kubectl -n java-lab rollout status \
  deployment/java-http --timeout=180s
```

Expected output is similar to:

```text
configmap/java-http-config created
deployment.apps/java-http created
service/java-http created
deployment "java-http" successfully rolled out
```

If objects already existed, `kubectl apply` may report `configured` or `unchanged` instead of `created`. This is normal **declarative apply** behavior: the command reconciles resources toward the manifest rather than recreating them from scratch.

## 11. Verifying the Deployment Reached Desired State

Run:

```bash
kubectl -n java-lab get deployment java-http -o wide
kubectl -n java-lab get replicasets -l app=java-http
kubectl -n java-lab get pods -l app=java-http -o wide
kubectl -n java-lab describe deployment java-http
```

Once all Pods stabilize:

```text
NAME        READY   UP-TO-DATE   AVAILABLE   AGE
java-http   3/3     3            3           ...
```

Meaning:

- `READY 3/3`: three desired replicas satisfy the Ready condition.
- `UP-TO-DATE 3`: three replicas belong to the latest Pod template.
- `AVAILABLE 3`: three Pods meet the Deployment's availability criteria.
- `age` is not application response time.

The Pod count can **temporarily exceed three** during a rolling update because of `maxSurge: 1`, or drop below three when the cluster lacks resources or Pods are not Ready. Do not diagnose a failure from a single mid-rollout snapshot; check controller status and Events.

### Reading Fields with JSONPath

```bash
kubectl -n java-lab get deployment java-http \
  -o jsonpath='{.spec.replicas}{" desired, "}{.status.readyReplicas}{" ready, "}{.status.availableReplicas}{" available\n"}'
```

While no Pods are Ready yet, some `status.*Replicas` fields may be empty. That is a signal to inspect details, not evidence that the app reached desired state.

## 12. Inspecting Service, EndpointSlice, and Label Selector

A healthy Service requires:

1. The Service has a `selector` that actually matches **Pod labels**.
2. Pods have been created, exist, and satisfy the Ready condition.
3. The EndpointSlice contains corresponding Pod addresses/ports.
4. Cluster networking and DNS are not blocked by policies.
5. The process inside the container listens on the right `targetPort`.

Verify:

```bash
kubectl -n java-lab get service java-http -o wide
kubectl -n java-lab describe service java-http
kubectl -n java-lab get pods -l app=java-http --show-labels

# EndpointSlice is the modern API for inspecting Service backends.
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http

kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http -o yaml
```

Expect the Service to have a **ClusterIP** and port `80/TCP`; the EndpointSlice reflects the application's Pods. If a Pod is not Ready, the EndpointSlice may still list it with `conditions.ready: false`, and standard load balancing avoids selecting unready endpoints. Check both addresses and the Ready condition rather than just counting lines.

### How Selectors Work

```mermaid
flowchart LR
    SVC["Service/java-http<br/>selector: app=java-http"] -->|match labels| P1["Pod A<br/>app=java-http"]
    SVC -->|match labels| P2["Pod B<br/>app=java-http"]
    SVC -->|match labels| P3["Pod C<br/>app=java-http"]
    SVC -.- X["Other Pod<br/>app=worker"]
```

A Service **does not select a Deployment by name**. It selects Pods matching its label selector, even Pods created by another controller if they share the same labels. Therefore, in production use sufficiently specific label sets so a Service selector cannot accidentally pick up Pods from unrelated versions or apps.

## 13. Sending HTTP Requests from an In-Cluster Pod

This proves the Service genuinely works **internally**. From an HTTP client Pod in namespace `java-lab`, call:

```text
http://java-http.java-lab.svc:80/api/hello
```

Kubernetes DNS resolves Service names from inside the cluster. The full name can be `java-http.java-lab.svc.cluster.local`, though **the cluster domain is not guaranteed to always be `cluster.local`**, so using the shorter `java-http.java-lab.svc` works well for the lab.

Example creating a temporary test Pod with `curlimages/curl`:

```bash
kubectl -n java-lab run curl-check \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --rm -i --command -- \
  curl -fsS --max-time 10 \
  http://java-http.java-lab.svc:80/api/hello
```

When successful, output resembles:

```text
Xin chao tu Java tren Kubernetes | version=v1 | pod=java-http-...-...
```

`--rm` cleans up the test Pod when the command finishes per `kubectl run` behavior; if the session disconnects abnormally, check and clean up `Pod/curl-check` before rerunning. In restricted-registry environments, you may need an organization-approved internal client image. If creating a client Pod is unauthorized, ask the lab administrator for appropriate permissions rather than escalating to cluster-admin.

### Testing Multiple Connections

You can send multiple requests from within a single Pod:

```bash
kubectl -n java-lab run curl-loop \
  --image=curlimages/curl:8.12.1 \
  --restart=Never \
  --rm -i --command -- \
  sh -c 'for i in 1 2 3 4 5; do curl -fsS --max-time 5 http://java-http.java-lab.svc/api/hello; done'
```

You **may** see different Pod names across calls, but **do not treat that as a mandatory pass criterion**: endpoint distribution depends on the Service mechanism, TCP/HTTP keep-alive, session affinity, and network path. Use EndpointSlice, Pod Ready state, and request observations to evaluate routing; do not assume the Service is "broken" simply because several consecutive requests hit the same Pod.

## 14. Port-Forward Only for Local Development Testing

A ClusterIP Service does not expose a public IP. When you want to inspect responses from your laptop, use port-forward:

```bash
kubectl -n java-lab port-forward service/java-http 8080:80
```

In another terminal:

```bash
curl -fsS http://127.0.0.1:8080/api/hello
curl -fsS http://127.0.0.1:8080/health/ready
```

**Important note:** `kubectl port-forward service/java-http` typically selects one matching Pod to establish a tunnel and **is not a test of ClusterIP load balancing**. It also requires an active `kubectl` session connected to the API Server. Stop with `Ctrl+C`. If local port 8080 is already in use, use e.g. `18080:80` and access `localhost:18080`.

Do not deploy an Ingress/LoadBalancer merely to test an internal Service; doing so opens additional network paths and costs outside the scope of this lab.

## 15. Practicing Replica Scaling

A Deployment is a controller maintaining Pod count per **desired state**. To test scaling, temporarily scale up to four replicas:

```bash
kubectl -n java-lab scale deployment/java-http --replicas=4
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
kubectl -n java-lab get deployment java-http
kubectl -n java-lab get pods -l app=java-http -o wide
```

Observe `4/4` Ready if Nodes have sufficient capacity. If the fourth Pod is Pending, read Events to see whether CPU/memory, quotas, node affinity, or image errors are the cause. **Do not blindly raise quotas or delete other Pods** just to force the lab to pass.

### Imperative Scale vs. Declarative State

In `k8s/02-app.yaml`, `replicas` is still **3**. Running `kubectl scale --replicas=4` changes live state on the API, not the manifest file. A subsequent `kubectl apply -f k8s/02-app.yaml` or GitOps reconcile may revert replicas back to 3, depending on field ownership and apply behavior.

Return the lab to its initial state:

```bash
kubectl -n java-lab scale deployment/java-http --replicas=3
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

In long-term operations, update the source manifest/GitOps repository to change desired replicas in a controlled manner. HPA (if used) adjusts `scale` based on metrics, so avoid multiple systems fighting to overwrite replica counts.

## 16. Practicing Deployment Self-Healing

The Deployment/ReplicaSet controller continuously reconciles desired vs. actual Pod counts. If a Pod is deleted, the controller creates a replacement Pod.

**Perform this only in the lab namespace** and only select Pods labeled `app=java-http`:

```bash
kubectl -n java-lab get pods -l app=java-http
```

Pick the exact name of one Pod you own:

```bash
# Replace <pod-name> with an actual name from the output above.
kubectl -n java-lab delete pod <pod-name>
```

Observe:

```bash
kubectl -n java-lab get pods -l app=java-http -w
```

Stop watching with `Ctrl+C`; then:

```bash
kubectl -n java-lab get deployment java-http
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http
```

Expect a new Pod to be created, returning to three Ready replicas after startup. While the new Pod is not yet Ready, the Service routes only to endpoints meeting readiness. On a single-Node cluster, this lab demonstrates **Pod recovery**, **not high availability upon Node or AZ failure**. Testing failure domains requires multiple Nodes/zones, topology spread, and spare capacity.

## 17. Practicing Rolling Updates by Changing the Pod Template

In `k8s/02-app.yaml`, edit:

```yaml
# Excerpt of env inside Deployment.
- name: APP_VERSION
  value: "v2"
```

**Only** change `APP_VERSION` from `v1` to `v2` in the Deployment; do not change the name or selector of the Deployment or Service. The app reads environment variables at process startup, so new Pods will return `version=v2`.

Review the diff and apply:

```bash
kubectl diff -f k8s/02-app.yaml
kubectl apply -f k8s/02-app.yaml
kubectl -n java-lab rollout status deployment/java-http --timeout=180s

kubectl -n java-lab rollout history deployment/java-http
kubectl -n java-lab get replicasets -l app=java-http
```

When using `kubectl diff`, exit code **1** simply means there is a diff, not an execution error. Inspect the diff output and handle exit codes properly in CI pipelines.

### What Happens Under the Hood?

```mermaid
sequenceDiagram
    participant Dev as Operator / GitOps
    participant API as Kubernetes API
    participant Deploy as Deployment controller
    participant RS as ReplicaSets
    participant Svc as Service / EndpointSlice
    Dev->>API: Apply Deployment APP_VERSION=v2
    API-->>Deploy: New generation Pod template
    Deploy->>RS: Create ReplicaSet v2, scale per strategy
    RS-->>Svc: Ready v2 Pods become endpoints
    Deploy->>RS: Scale down old replicas based on readiness
    Svc-->>Dev: Service maintains Ready endpoints
```

With `maxSurge: 1`, the Deployment may temporarily create **at most one Pod above desired replicas** during rollout; with `maxUnavailable: 1`, it may tolerate temporarily having one fewer Available Pod. These are rollout scheduling bounds, **not an absolute zero-error guarantee**: readiness may be overly simplistic, the app may hold long-lived requests, Nodes may lack capacity, or external dependencies may fail.

Call the Service again from the curl Pod or port-forward to observe `version=v2`. Mid-rollout, both v1 and v2 may appear depending on Ready endpoints; once the rollout finishes, Pods from the new template return v2.

### Rolling Back to the Previous Version

If only the Pod template changed and the prior revision remains in history:

```bash
kubectl -n java-lab rollout undo deployment/java-http
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

This reverts the live Deployment Pod template to the previous revision. **The file `k8s/02-app.yaml` still contains `APP_VERSION: "v2"`**, so you must revert it back to v1 or update Git so the declarative source matches desired state; otherwise, the next apply will reintroduce v2.

`rollout undo` does not roll back database data, deleted ConfigMaps/Secrets, or resources outside the Deployment. Do not treat it as a general disaster recovery mechanism.

## 18. Practicing ConfigMap Updates and Observing Env Var Limits

Change:

```yaml
data:
  APP_GREETING: "Cau chao moi"
```

in the ConfigMap inside `k8s/02-app.yaml`, then apply:

```bash
kubectl apply -f k8s/02-app.yaml
kubectl -n java-lab get configmap java-http-config -o yaml
```

**What to observe:** The ConfigMap `data` changed, but running Pods injected `APP_GREETING` via an **environment variable**, so existing Java processes **do not automatically pick up the new value**. Because the Deployment Pod template did not change, a rollout does not happen automatically.

In the lab, to verify new Pods pick up the updated ConfigMap, you can trigger a deliberate rollout:

```bash
kubectl -n java-lab rollout restart deployment/java-http
kubectl -n java-lab rollout status deployment/java-http --timeout=180s
```

Call `/api/hello` to see `Cau chao moi`. Note that `rollout restart` mutates the live object; GitOps systems may handle annotations/field ownership differently. In production, use a **checksum/config hash in the Pod template**, hash-suffixed generators, or a deliberate reload controller so Git history explains why a restart occurred.

**Comparison:** When a ConfigMap is mounted via a normal volume, kubelet refreshes the file after a sync delay, though the app must still re-read it. When mounted using `subPath`, standard automatic ConfigMap volume updates do not occur. When using environment variables, new Pods are required.

## 19. How Do Readiness, Liveness, and Startup Probes Differ?

| Probe | On failure | Role in the lab |
|---|---|---|
 **Startup** | While startup is pending, kubelet holds off liveness/readiness; if failure threshold is exceeded, the container may be restarted | Gives the Java app reasonable startup time |
 **Readiness** | Pod is no longer considered a ready endpoint for Service routing per Ready condition | Prevents sending requests to an unready app |
 **Liveness** | After sufficient consecutive failures, kubelet may restart the container | Detects an unresponsive process per the configured check |

In the current lab, `/health/ready` always returns 200 if the HTTP server is up. For applications with databases or queues, readiness should verify conditions **truly affecting ability to serve**, while avoiding overly heavy probes or request storms against dependencies. Liveness should not restart the entire application merely because an external service is temporarily slow.

Probes must align **HTTP path**, **named port**, **startup time**, and resource limits. If `readinessProbe.path` is wrong, Pods may be Running yet `0/1 Ready`; the Service lacks Ready endpoints even though Java is listening.

## 20. Security, RBAC, and ServiceAccount in the Lab

This HTTP application **does not call the Kubernetes API**. The manifest sets `automountServiceAccountToken: false` so API tokens are not mounted into the container filesystem. It runs as UID/GID 10001, drops capabilities, disallows privilege escalation, uses RuntimeDefault seccomp, and mounts a read-only root filesystem.

These measures reduce risk, but do not replace:

- Controlling image sources and digests, vulnerability scanning, and base-image patching cycles.
- NetworkPolicies to restrict traffic sources if required by the namespace/cluster.
- TLS/mTLS or authentication when an internal Service carries sensitive data.
- Least-privilege RBAC for humans/CI applying Namespaces, ConfigMaps, Deployments, and Services.
- ResourceQuota/LimitRange, Pod Security Admission, and environment audit/change management.
- Keeping passwords/API tokens out of ConfigMaps: use Secrets and appropriate secret stores.

**A ClusterIP Service does not mean "only Pods of this app can call it"**: other Pods in the cluster can connect if networking/policies permit. Sensitive internal APIs still need network boundaries and authentication.

### Permissions Needed by the Learner

If the `java-lab` namespace was pre-created by an administrator, the learner may only need namespaced permissions to manage `configmaps`, `deployments`, `services`, and `pods` within that namespace. Creating a Namespace is a cluster-scoped permission that not everyone has by default.

```bash
kubectl auth can-i create namespace
kubectl auth can-i create deployments.apps -n java-lab
kubectl auth can-i create services -n java-lab
kubectl auth can-i create configmaps -n java-lab
kubectl auth can-i create pods -n java-lab
```

`kubectl auth can-i` checks authorization; it does not verify that images can be pulled, quotas are sufficient, admission policies allow the Pod, or the app works. Do not escalate permissions to `cluster-admin` just to avoid analyzing a `Forbidden` error.

## 21. Lab Troubleshooting Matrix

| Symptom | Common causes | Where to check |
|---|---|---|
 `ImagePullBackOff` / `ErrImagePull` | Image not loaded into kind, wrong tag, unreachable registry, missing imagePullSecret | `kubectl describe pod`, Events, image/tag, and registry config |
 `CrashLoopBackOff` | JVM runtime error, invalid `PORT` config, process exit, or liveness failure | `kubectl logs --previous`, `describe pod`, probes, and limits |
 Pod `Pending` | Insufficient CPU/memory, quota, taints/affinity, or Node not Ready | `kubectl describe pod`, scheduler Events, `kubectl get nodes` |
 Pod `Running` but `0/1 Ready` | Wrong readiness URL/port, HTTP server not ready yet, timeout | `describe pod`, logs, `/health/ready` |
 Service has no Ready endpoints | Service selector mismatches Pod labels, or Pods are not Ready | `get svc -o yaml`, `get pods --show-labels`, EndpointSlice |
 Curl to Service gets `Connection refused` | App not listening on 8080, wrong Service `targetPort`, Pod restarting | Logs, port mapping, `describe svc`, Pod Ready |
 DNS does not resolve | Wrong namespace/Service name, CoreDNS/network error, wrong assumed cluster domain | `kubectl get svc`, test `java-http.java-lab.svc`, DNS logs if permitted |
 Laptop cannot reach ClusterIP directly | ClusterIP is not published as a public endpoint | Curl from an in-cluster Pod or use `kubectl port-forward` |
 Curl returns `403` / `401` from another app | Application auth, proxy, or policy in path | Identify which layer responded; do not confuse with Kubernetes RBAC |
 `kubectl apply` returns `Forbidden` | Missing RBAC permissions for user/CI, or blocked by admission policy | Error body, `kubectl auth can-i`, policy/audit |
 `CreateContainerConfigError` | Missing ConfigMap, missing key, bad Secret ref | `describe pod`, ConfigMap/Secret in same namespace |
 `OOMKilled` | Memory limit too low or app consumes too much memory | `describe pod`, memory metrics, JVM heap/native memory |
 New Pods fail during v2 rollout | Broken Pod template/config, readiness failing, missing image | `rollout status`, `describe deployment`, Events, and logs |
 `kubectl get endpointslices` returns empty | Service missing, missing permissions, or selector mismatch | `get svc`, `describe svc`, API permissions, and Pod labels |

### Short Runbook for Rollout Failures

```bash
kubectl -n java-lab get deployments,replicasets,pods
kubectl -n java-lab describe deployment java-http
kubectl -n java-lab get events --sort-by=.lastTimestamp

# Logs from one Pod chosen from the Deployment (or specify exact Pod).
kubectl -n java-lab logs deployment/java-http --tail=100

# After multiple restarts, inspect logs of the previous container instance.
kubectl -n java-lab logs <pod-name> --previous --tail=100

kubectl -n java-lab get service java-http -o yaml
kubectl -n java-lab get endpointslices \
  -l kubernetes.io/service-name=java-http -o yaml
```

Read in order: **Was the Pod scheduled? → Did the image run? → Did probes pass? → Does EndpointSlice have Ready Pods? → Does DNS/network reach the process on the right port? → Does the app return the expected response?** Avoid endlessly raising replicas or deleting Pods when the root cause is a bad image, missing ConfigMap, or wrong probe path.

## 22. Safe Failure Experiments You Can Run in the Lab

Perform only when you have time to observe, can reapply the valid manifest, and `java-lab` is an isolated environment:

| Experiment | Controlled action | Expected observation | Recovery |
|---|---|---|---|
 Wrong ConfigMap reference | Change `configMapKeyRef.name` to a non-existent name in lab manifest | New Pods may hit `CreateContainerConfigError`; Deployment lacks Ready replicas | Restore `java-http-config` and reapply |
 Wrong readiness path | Change `/health/ready` to `/wrong-path` | Pods Running but NotReady; endpoints drop | Fix path and reapply |
 Wrong image tag | Change tag to one absent from the lab environment | `ErrImagePull`/`ImagePullBackOff` on new Pods | Provide valid image/tag on Nodes/registry |
 Change replica count | From 3 to 4 then back to 3 | Deployment creates/deletes Pods to match desired count | Restore replicas in manifest |
 Delete one Pod | Delete a single lab-owned Pod | ReplicaSet creates a replacement Pod | Wait until Ready; do not touch controller |

**Do not intentionally delete shared Namespaces, Nodes, CNI, or control-plane components to experiment.** This lab illustrates reconciliation and Service networking; infrastructure failures require a separate environment and runbook.

## 23. Verification: When Is the Lab Complete?

Mark the lab complete only when you have evidence for each criterion:

| Criterion | How to prove |
|---|---|
 Java container runs standalone | `docker run` and curl `/api/hello` succeed |
 Deployment has desired replicas = 3 | `kubectl get deployment` shows `3/3` Ready/Available once stable |
 Pods belong to expected ReplicaSet/Deployment | `get replicasets,pods -l app=java-http` and `describe deployment` |
 Pod health probes work | Pods Ready, Events show no persistent liveness/readiness failures |
 Service is type ClusterIP | `get service java-http -o wide` shows `ClusterIP` and `80/TCP` |
 Selector/endpoints match | Pod label `app=java-http`, EndpointSlice lists Ready backends |
 Internal HTTP works | Curl from an in-cluster Pod to `http://java-http.java-lab.svc/api/hello` succeeds |
 Pod self-heals | Deleting a lab Pod triggers Deployment replacement |
 Rolling update works | Editing `APP_VERSION` in Pod template rolls out v2 cleanly |
 Rollback/source state consistent | Rollback works and source YAML is updated to match desired version |
 No unintended public exposure | No NodePort/LoadBalancer/Ingress created for the app |
 Controlled lab cleanup | Only lab-owned resources deleted |

If any criterion fails, record **command output, timestamp, context, impact, and hypothesis**. Do not rely solely on a screenshot of Pods `Running`: a Pod can be Running while NotReady or with a broken Service selector.

## 24. Cleaning Up After the Lab

Before cleaning up:

```bash
kubectl config current-context
kubectl -n java-lab get deployments,services,configmaps,pods
```

If namespace `java-lab` **is exclusively for this lab**, you can delete the resources in the app manifest:

```bash
kubectl delete -f k8s/02-app.yaml
```

Then delete the Namespace only if you **created it specifically for this lab and verified no one else's resources reside in it**:

```bash
kubectl delete -f k8s/01-namespace.yaml
```

Deleting a Namespace deletes all namespaced resources inside it per Kubernetes lifecycle rules and can destroy data if PVCs exist; **never apply this on a shared namespace**. For a dedicated kind cluster you created, you may delete the whole cluster if no other labs depend on it:

```bash
# Only when certain the java-demo kind cluster was created solely for this lab.
kind delete cluster --name java-demo
```

If you want to keep the environment for repeated practice, remove only temporary curl Pods or specific Deployment/Service/ConfigMap objects as needed. Local Docker images are not automatically removed when Kubernetes objects are deleted; manage local disk/image caches with container tools per your workflow.

## 25. Self-Check Questions

**1.** Why do we need both a Deployment and a Service instead of just creating three Java Pods?  
**Answer:** A Deployment maintains desired replica counts, rolling updates, and Pod recovery; a Service provides a stable DNS name and ClusterIP so clients do not need to track changing Pod IPs.

**2.** Service declares `port: 80`, `targetPort: http`; Pod declares `name: http` and `containerPort: 8080`. Which port do in-cluster clients call?  
**Answer:** Clients call Service port **80**; Kubernetes forwards traffic to container port **8080** via the named `targetPort`.

**3.** If `Service.selector.app: java-api` while all Pods have `app: java-http`, what happens?  
**Answer:** The Service selects none of those Pods; the EndpointSlice has no Ready endpoints for the app, so Service requests fail.

**4.** Why doesn't `kubectl port-forward service/java-http` prove the Service load-balances across all three Pods?  
**Answer:** Port-forward typically establishes a tunnel to a single selected Pod rather than going through the ClusterIP load-balancing path used by internal clients.

**5.** You edited the ConfigMap of the same name, yet Java still returns the old greeting. What is the likely cause?  
**Answer:** `APP_GREETING` is loaded into the **environment** at container startup; running Pods do not refresh env vars automatically. A new Pod/rollout or a reload-capable architecture is required.

**6.** Scaling replicas from 3 to 4 leaves the fourth Pod Pending with `Insufficient memory`. Is this a Service or DNS error?  
**Answer:** No. The scheduler could not find a Node with enough memory for the Pod's requests; inspect capacity, quotas, requests, and Nodes instead of modifying DNS/Service.

**7.** Readiness probe fails while liveness probe continues succeeding. Will the Service select the Pod?  
**Answer:** Unready Pods are normally excluded from serving new Service traffic; the process is not automatically restarted solely due to readiness failures.

**8.** Why shouldn't you run `kubectl rollout undo` and forget to update Git/YAML?  
**Answer:** Rollback updates the live Deployment, whereas the source manifest still declares the new version; the next reconcile/apply may redeploy the broken version.

**9.** Does running the image as UID 10001 with `automountServiceAccountToken: false` break ClusterIP Services?  
**Answer:** No. The app only serves HTTP and does not call the Kubernetes API; Service routing is handled by Kubernetes infrastructure. You just need to ensure the image does not require root-filesystem writes or elevated privileges.

**10.** A kind cluster has only one Node with three Ready Pods. Does that prove Node failure tolerance?  
**Answer:** No. All three Pods sit on the same Node, so losing that Node takes down the entire application. Discussing infrastructure HA requires multiple Nodes/failure domains, placement rules, and headroom.

## 26. Next Steps Beyond the Lab

Once the basics are complete, you can progress in increasing order of complexity:

1. **Kustomize base/overlay:** separate `dev` and `staging` environments, generating hashed ConfigMaps so configuration changes automatically trigger Deployment rollouts.
2. **NetworkPolicy:** restrict access so only Pods with matching client labels can call the Service; verify whether your CNI enforces NetworkPolicy.
3. **ResourceQuota and LimitRange:** apply to a dedicated namespace to observe how the scheduler and admission respond when quotas are exhausted.
4. **Topology spread / Pod anti-affinity:** run a multi-Node kind cluster, spread Pods across Nodes to avoid co-location on one host, and observe behavior when a Node lacks capacity.
5. **HPA:** install a lab-compatible Metrics Server and autoscale the Deployment on CPU; understand that HPA and Node capacity are separate concerns.
6. **Prometheus/metrics:** monitor HTTP latency, error rate, and JVM memory; do not rely on Pod Ready as the sole SLO indicator.
7. **Ingress/Gateway and TLS:** only when external access is needed and exposure policies, DNS, authentication, and certificates are understood.
8. **Spring Boot or Quarkus:** replace the sample server with a real Java application, configure appropriate health/readiness endpoints, and measure actual resource consumption.

## 27. Summary

- **Deployment** governs desired Pod count and manages updates. **ReplicaSet** creates/maintains Pods; **kubelet** runs containers on scheduler-assigned Nodes.
- **ClusterIP Service** gives a Java app a stable internal DNS name and address. It does **not** expose the app to the internet and does **not** select Pods by Deployment name.
- **Pod Ready** is critical for Service endpoint selection. Probes must reflect application state; a trivial HTTP 200 server is not full production readiness.
- **Images must exist on Nodes or be pullable from a registry.** A Docker image sitting only on a laptop will not magically appear on a managed cluster.
- **Environment-based configuration does not auto-refresh** inside running Pods. Changes require Pod template updates, checksums, or explicit reload controllers.
- **Desired state differs from actual state:** check Deployment replicas, ReplicaSet, Pods, EndpointSlices, HTTP requests, and logs before declaring a rollout successful.
- **Rollbacks and cleanup need clear boundaries:** align source manifests after rollback, delete only lab-owned resources, and never treat a single-node cluster as HA.

### Official References

- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Service](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Define a Command and Arguments for a Container](https://kubernetes.io/docs/tasks/inject-data-application/define-command-argument-container/)
- [Kubernetes — ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/)
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Kubernetes — Namespaces](https://kubernetes.io/docs/concepts/overview/working-with-objects/namespaces/)
- [kind — Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)
- [Eclipse Temurin — Official container images](https://hub.docker.com/_/eclipse-temurin)
