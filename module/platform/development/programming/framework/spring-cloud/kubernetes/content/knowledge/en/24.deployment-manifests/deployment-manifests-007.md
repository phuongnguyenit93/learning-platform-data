# Probes, Update Strategy, and Termination Grace Period

A good deployment manifest must describe three moments: when the application begins receiving traffic, when new replicas replace old replicas, and when old replicas stop serving. Declaring image, port, and replica count alone is not enough to protect in-flight requests during updates.

This lesson belongs to the **Deployment Manifests** chapter of **SPRING_CLOUD_KUBERNETES**. The context is a Spring application integrating with Kubernetes via DiscoveryClient, potentially using ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher. We will combine Actuator probes, Deployment RollingUpdate, and graceful shutdown into a verifiable lifecycle while identifying what these mechanisms do not automatically guarantee.

## 1. Three contracts of the Pod lifecycle

| Contract | Question to answer | Primary mechanism |
| --- | --- | --- |
| Startup and receiving traffic | When is the application alive, and when is it eligible to serve? | Startup probe, liveness, readiness |
| Version replacement | What conditions must a new replica meet before scaling down an old replica? | RollingUpdate, minReadySeconds, surge/unavailable thresholds |
| Termination | Do in-flight requests have enough time to finish before the process is forcefully stopped? | EndpointSlice, preStop, SIGTERM, graceful shutdown, termination grace period |

The running example is the `orders` API with three replicas. Desired policy:

- A newly created replica that is not yet ready does not receive normal traffic through the Service.
- A new replica must stay stable for a period before the Deployment counts it as available.
- Rollouts do not intentionally drop available replicas below three while the system is healthy.
- Old Pods are given time for routing updates to propagate and for in-flight requests to finish.
- A new release failing readiness halts rollout progression so operators can recover.

This is a policy to measure and verify. No single YAML field guarantees zero downtime across every network, node, application, or dependent-service failure.

## 2. Preparing the Spring Boot application

The example uses Spring Boot 3.5 configuration APIs and Java 17. Choose a Spring Cloud BOM compatible with your project's Spring Boot version; do not mix starters across multiple release trains.

The application needs `spring-boot-starter-web`, `spring-boot-starter-actuator`, and the corresponding Kubernetes discovery starter if actually using DiscoveryClient. Illustrative endpoints for the lab are added in section 8.

`application.yaml` configuration inside the image:

```yaml
server:
  port: 8080
  shutdown: graceful

spring:
  application:
    name: orders
  lifecycle:
    timeout-per-shutdown-phase: 20s

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      show-details: never
      probes:
        enabled: true
        add-additional-paths: true
      group:
        liveness:
          include: livenessState
        readiness:
          include: readinessState

---
spring:
  config:
    activate:
      on-profile: rollout-lab

management:
  endpoint:
    health:
      group:
        readiness:
          include: readinessState,rolloutGate
```

The `rollout-lab` profile adds the `rolloutGate` contributor to deliberately produce an unready replica during practice. When this profile is not active, readiness contains only `readinessState`. Do not reference the lab contributor in production configurations where that bean does not exist.

Paths used in the manifest:

| Path | Purpose |
| --- | --- |
| `/livez` | Liveness on the main application port |
| `/readyz` | Readiness on the main application port |
| `/actuator/health/liveness` | Liveness health group path |
| `/actuator/health/readiness` | Readiness health group path |
| `/actuator/health` | Aggregated health for diagnostics |

Spring Boot supports health groups and additional probe paths on the application port. If Actuator runs on a separate management port, probing on the main serving port avoids situations where the management port is healthy while the application serving path has failed. [Spring Boot: Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

If the project uses Spring Security, allow kubelet to reach the exact probe endpoints per application policy. HTTP 401, 403, or a login redirect does not prove the application is ready to serve. You do not need to open all Actuator endpoints to solve this.

## 3. Choosing probes based on the action Kubernetes will take

### 3.1. Startup probe protects the startup phase

The startup probe answers whether the application has started up sufficiently for regular probes to begin. When a startup probe is configured, kubelet does not run liveness and readiness probes until the startup probe succeeds.

Example:

```yaml
startupProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 2
  timeoutSeconds: 2
  failureThreshold: 60
```

The nominal budget is roughly `60 × 2 = 120` seconds. This is a design estimate, not an exact timer. Measure real cold start under CPU limits, class loading, connection initialization, and configuration loading to choose the budget.

Using `/livez` for startup does not mean all business warm-up has finished. Conditions required before receiving traffic must still be reflected in readiness.

### 3.2. Liveness should only trigger restarts when restarting helps

```yaml
livenessProbe:
  httpGet:
    path: /livez
    port: http
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
```

Do not put checks for the Kubernetes API, databases, or shared services into liveness just because they can fail. If the fault lies outside the process, restarting multiple replicas can make the system worse.

The `livenessState` health group also does not automatically detect every deadlock or business logic flaw. Endpoint design and resources serving probes must fit the failure modes you intend to detect.

### 3.3. Readiness determines eligibility to receive traffic

```yaml
readinessProbe:
  httpGet:
    path: /readyz
    port: http
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 2
  successThreshold: 2
```

Two consecutive failures transition the probe result to failed; two consecutive successes stabilize recovery. These thresholds alter detection time and traffic-resumption delay.

Kubernetes distinguishes the actions of the three probe types: startup or liveness failing up to threshold can trigger a container restart, whereas readiness failure makes the Pod ineligible to receive normal traffic via the Service. [Kubernetes: Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Do not treat `failureThreshold × periodSeconds` as an exact assertion. Next-probe phase, timeouts, scheduling, and route propagation times all contribute to observed timing.

Kubelet sends HTTP probes directly to the Pod, not through the Service. Probe results and when clients via Ingress, service mesh, or DiscoveryClient stop picking the Pod are related observations, not identical ones.

## 4. Designing RollingUpdate deliberately

With three replicas:

```yaml
replicas: 3
minReadySeconds: 10
progressDeadlineSeconds: 300
revisionHistoryLimit: 5
strategy:
  type: RollingUpdate
  rollingUpdate:
    maxSurge: 1
    maxUnavailable: 0
```

Meaning of these choices:

| Field | Meaning in the example |
| --- | --- |
| `replicas: 3` | Desired replica count in the lab |
| `maxSurge: 1` | Allows creating one extra replica during updates |
| `maxUnavailable: 0` | Does not intentionally drop below desired available replicas during rollout |
| `minReadySeconds: 10` | A replica must stay Ready continuously for 10 seconds without crashing before counting as available |
| `progressDeadlineSeconds: 300` | Reports stalled progress if exceeded |
| `revisionHistoryLimit: 5` | Retains old ReplicaSet history for rollbacks within configured limit |

An easily missed detail: **minReadySeconds does not delay the Service from sending traffic to a Ready Pod**. It delays the Deployment from counting the Pod as available to advance rollout progress. If warm-up is required before taking any requests, readiness itself must reflect that warm-up.

An illustrative progression:

```text
Initially: 3 old replicas available.
Create 1 new replica.
New replica becomes Ready, then satisfies minReadySeconds.
Controller can scale down an old replica and continue creating a new replica.
Repeat until 3 new replicas are available.
```

Do not treat this as a strictly synchronous ordering across every event. The controller, kubelet, and routing layers update independently.

When percentages are used, `maxUnavailable` rounds down while `maxSurge` rounds up. For example, three replicas and 25% yield 0 and 1 respectively. Both thresholds cannot be set to 0 simultaneously. [Kubernetes: Updating a Deployment](https://kubernetes.io/docs/tasks/run-application/update-deployment-rolling/).

### Capacity must accommodate surged replicas

With `maxSurge: 1`, the scheduler needs room for at least one new Pod given resource requests and scheduling constraints. If quotas, CPU, memory, volumes, or topology cannot accommodate it, the rollout can stall even with valid YAML.

Terminating Pods can still consume resources. Thus, the total existing Pods or actual consumed resources may exceed `replicas + maxSurge` during a rollout. Do not treat the number four as a hard ceiling for the example's entire footprint. [Kubernetes: Terminating Pods in a Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#terminating-pods).

`maxUnavailable: 0` does not prevent node failures, bugs in old versions, or shared dependencies losing connectivity. When HPA is active, coordinate ownership of `replicas` in deployment tooling to avoid applying a fixed count that overwrites the autoscaler's intent.

### Detecting stalls does not mean automatic rollback

`progressDeadlineSeconds` measures lack of progress, not a total time cap for the entire rollout. It must exceed `minReadySeconds` and accommodate normal initialization steps in real environments.

A Deployment reports condition `Progressing=False` with reason `ProgressDeadlineExceeded` when the deadline is exceeded; Kubernetes does not automatically roll back solely because of this condition. Pipelines or operators must decide to recover. [Deployment: Failed Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/#failed-deployment).

`kubectl rollout status --timeout=...` is the CLI command's wait timeout, distinct from the deadline in the Deployment object.

## 5. Combining preStop, SIGTERM, and graceful shutdown

### 5.1. Progression when a Pod terminates normally

```mermaid
sequenceDiagram
    participant U as Operator/Deployment
    participant API as Kubernetes API
    participant E as EndpointSlice and routes
    participant K as Kubelet
    participant A as Spring Application

    U->>API: Request Pod deletion
    par Update routing
        API->>E: Endpoint terminating, ready=false
        Note over E: Propagation to consumers is not instantaneous
    and Terminate container
        API->>K: Pod receives termination deadline
        K->>A: Run preStop
        Note over A: Wait 10 seconds in the example
        K->>A: Send SIGTERM
        A->>A: Graceful shutdown, complete in-flight requests
        A-->>K: Process exits
    end
    Note over K,A: If deadline expires and still running, SIGKILL may be sent
```

This is a simplified model for a single application container. The endpoint update branch and process termination branch execute asynchronously, with no guarantee every client has stopped choosing the Pod before SIGTERM arrives.

A terminating endpoint has `ready=false`; the endpoint may not be removed from EndpointSlice immediately. The `terminating` and `serving` conditions help draining-aware consumers understand the state. [Kubernetes: Termination of Pods](https://kubernetes.io/docs/concepts/workloads/pods/pod-termination/).

Kubernetes does not wait for a readiness probe failure before beginning to remove a deleted Pod from routing. Still, observed propagation lag and existing connection behavior must be measured.

### 5.2. preStop is not added on top of the grace period

Sample manifest snippet:

```yaml
terminationGracePeriodSeconds: 45
containers:
  - name: orders
    lifecycle:
      preStop:
        exec:
          command: ["/bin/sleep", "10"]
```

The `sleep` command only gives route updates extra time to propagate before the application starts closing its web server. It does not guarantee complete draining by itself and does not alter Spring's readiness.

The grace period covers **both preStop execution and application shutdown time**. Kubelet waits for preStop to finish before sending TERM in this sequence. [Kubernetes: Container Lifecycle Hooks](https://kubernetes.io/docs/concepts/containers/container-lifecycle-hooks/).

Illustrative budget:

```text
10 seconds preStop
+ roughly 20 seconds for web server graceful shutdown phase
+ roughly 15 seconds reserve for other termination steps
= 45 seconds Pod grace period
```

Do not interpret this formula as a guarantee that the application always stops within 30 seconds. `spring.lifecycle.timeout-per-shutdown-phase` is the timeout **per phase**, not for the entire process. Multiple phases, callbacks, background consumers, or resource closing steps can lengthen total time; measure and adjust.

Do not rely on any small grace extension kubelet might grant an overdue hook when designing normal budgets.

### 5.3. Graceful shutdown must receive the signal

Suitable entrypoint example:

```dockerfile
ENTRYPOINT ["java", "-jar", "/app/app.jar"]
```

If using a startup script, forward signals properly, typically via `exec java ...`. Do not assume the JVM receives SIGTERM if an intermediate shell stays PID 1 without forwarding signals.

The sample image in this lesson must have `/bin/sleep`. In distroless images, that binary may not exist; use an image-compatible hook or a kubelet-executed sleep action if your cluster version supports it. Do not add a non-runnable hook to a manifest and validate only against schema.

Spring Boot uses graceful shutdown to give in-flight requests time to complete. How new requests are rejected depends on the web server and connection state: clients do not always receive HTTP 503. [Spring Boot: Graceful Shutdown](https://docs.spring.io/spring-boot/3.5/reference/web/graceful-shutdown.html).

During this phase, availability status and HTTP probe reachability are not identical: the connector may already have stopped accepting connections, so do not require the endpoint to keep returning a specific readiness JSON until the JVM exits.

## 6. Complete sample manifest for the lab

The lesson namespace is `sck-rollout-lab`. The Spring configuration from section 2 is packaged in the image; the lab profile and test values are supplied via environment variables.

Save the resources below as `orders-manifests.yaml`. Replace `registry.example.com/lab/orders-rollout:1.0` with your built image. In deployments requiring exact reproducibility, use digests or appropriate immutable tag policies.

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: orders-runtime-v1
  namespace: sck-rollout-lab
data:
  DEMO_RELEASE: "v1"
  DEMO_ACCEPT_TRAFFIC: "true"
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: sck-rollout-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-read
  namespace: sck-rollout-lab
rules:
  - apiGroups: [""]
    resources: ["pods", "services", "endpoints"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: orders-discovery-read
  namespace: sck-rollout-lab
subjects:
  - kind: ServiceAccount
    name: orders
    namespace: sck-rollout-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-read
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: sck-rollout-lab
spec:
  selector:
    app.kubernetes.io/name: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: sck-rollout-lab
spec:
  replicas: 3
  strategy:
    type: RollingUpdate
    rollingUpdate:
      maxSurge: 1
      maxUnavailable: 0
  revisionHistoryLimit: 5
  minReadySeconds: 10
  progressDeadlineSeconds: 300
  selector:
    matchLabels:
      app.kubernetes.io/name: orders
  template:
    metadata:
      labels:
        app.kubernetes.io/name: orders
    spec:
      serviceAccountName: orders
      terminationGracePeriodSeconds: 45
      containers:
        - name: orders
          image: registry.example.com/lab/orders-rollout:1.0
          ports:
            - name: http
              containerPort: 8080
          envFrom:
            - configMapRef:
                name: orders-runtime-v1
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: rollout-lab
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 768Mi
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 2
            timeoutSeconds: 2
            failureThreshold: 60
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
            successThreshold: 2
          lifecycle:
            preStop:
              exec:
                command: ["/bin/sleep", "10"]
```

Resource requests/limits are illustrative lab figures and must be tuned to the application and measurements. Do not copy them as universal defaults for every Java service.

Key points to read accurately:

- `terminationGracePeriodSeconds` sits in the Pod spec, not next to `strategy`.
- `lifecycle` and probes sit inside the corresponding container.
- The Service uses stable labels rather than selecting `v1` or `v2` separately, so both versions can be served concurrently during a rollout.
- The Role is an example of discovery read permissions within one namespace. Narrow it to the actual implementation; if DiscoveryClient is not used, do not keep this integration and permission just for probes.
- The Role does not grant permissions to read ConfigMaps or Secrets via the API. `envFrom` here is injected by Kubernetes into the container, not fetched by the application via the API.
- The namespace must exist before applying and before running server-side dry-run.

A PDB can be added separately for voluntary evictions such as node drains:

```yaml
apiVersion: policy/v1
kind: PodDisruptionBudget
metadata:
  name: orders
  namespace: sck-rollout-lab
spec:
  minAvailable: 2
  selector:
    matchLabels:
      app.kubernetes.io/name: orders
```

A PDB does not replace a Deployment's `maxUnavailable`; rolling updates by the workload controller are not constrained by PDBs. Directly deleting Pods is also not protected by PDBs the way the Eviction API is. [Kubernetes: Disruptions and PDB](https://kubernetes.io/docs/concepts/workloads/pods/disruptions/).

## 7. Configuration updates in Spring Cloud Kubernetes

Distinguish the following mechanisms so you do not accidentally break your rollout strategy:

| Change or mechanism | Triggers a Deployment rollout? | What to watch out for |
| --- | --- | --- |
| Changing image or env in `spec.template` | Yes | Pod template changes; controller deploys a new revision |
| Editing contents of a ConfigMap supplied via `envFrom` | Does not trigger automatically | Current process does not automatically pick up new env vars |
| Editing a ConfigMap mounted via a regular volume | Does not trigger automatically | Files update via sync; application still needs to re-read them |
| Changing the ConfigMap name referenced in Pod template | Yes | Can be used to tie configuration versions to rollouts |
| Changing a checksum annotation in `spec.template.metadata` | Yes | Build/render tooling must actually compute and write the new checksum |
| Configuration Watcher performs a refresh | Not a rollout | Verify whether beans and configuration actually support refresh |
| Watcher uses shutdown strategy | Not a RollingUpdate-coordinated Pod replacement sequence | May cause multiple instances to shut down simultaneously |

ConfigMaps passed via environment variables do not update automatically inside a running process. Regular volume mounts can receive changes after a delay; `subPath` mounts do not receive ConfigMap updates that way. [Kubernetes: ConfigMaps](https://kubernetes.io/docs/concepts/configuration/configmap/).

For Secrets as well, distinguish consumption method, timing of effect, and rotation mechanism. Do not put sensitive data into ConfigMaps or log Secret values to verify versions.

Configuration Watcher can deliver refresh notifications over HTTP or messaging; that is a different mechanism from a Deployment replacing Pods. Triggering instance shutdowns is not automatically staggered according to `maxSurge` and `maxUnavailable`. [Spring Cloud Kubernetes Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

If you need replica-by-replica controlled updates, choose a rollout for that change. If using refresh, verify compatibility while instances temporarily hold different configurations and protect management endpoints appropriately.

Rolling back a Deployment only restores the Pod template; it does not restore contents of a fixed-name ConfigMap or Secret that was modified. With versioned configs like `orders-runtime-v1`, retain older referenced versions so rollbacks can restore the exact state.

## 8. Creating verification signals for the lab

### 8.1. HealthIndicator controlling readiness of a new replica

Add a bean active only under the lab profile:

```java
package example.rollout;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.context.annotation.Profile;
import org.springframework.stereotype.Component;

@Component("rolloutGate")
@Profile("rollout-lab")
public class RolloutGate implements HealthIndicator {

    private final boolean acceptTraffic;

    public RolloutGate(
            @Value("${demo.accept-traffic:true}") boolean acceptTraffic) {
        this.acceptTraffic = acceptTraffic;
    }

    @Override
    public Health health() {
        return acceptTraffic ? Health.up().build() : Health.down().build();
    }
}
```

When `DEMO_ACCEPT_TRAFFIC=false`, the lab replica's readiness returns 503 under the default mapping while liveness remains independent. This configuration lets you test a stalled rollout without crashing the JVM.

### 8.2. Endpoint with long requests and Pod identification

```java
package example.rollout;

import java.util.Map;
import java.util.UUID;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@RestController
@Profile("rollout-lab")
public class RolloutLabController {

    private static final Logger log =
            LoggerFactory.getLogger(RolloutLabController.class);

    private final String release;
    private final String pod = System.getenv().getOrDefault("HOSTNAME", "local");

    public RolloutLabController(@Value("${demo.release:unknown}") String release) {
        this.release = release;
    }

    @GetMapping("/lab/work")
    public Map<String, Object> work(
            @RequestParam(defaultValue = "0") int delayMs)
            throws InterruptedException {

        int boundedDelay = Math.max(0, Math.min(delayMs, 60000));
        String requestId = UUID.randomUUID().toString();

        log.info("work-start requestId={} pod={} release={} delayMs={}",
                requestId, pod, release, boundedDelay);

        Thread.sleep(boundedDelay);

        log.info("work-end requestId={} pod={} release={}",
                requestId, pod, release);

        return Map.of(
                "requestId", requestId,
                "pod", pod,
                "release", release,
                "delayMs", boundedDelay);
    }
}
```

This endpoint intentionally holds a servlet request to observe shutdown; it is not a production pattern for long-running work. Restrict the profile and lab environment. In real systems, also account for business requests, connection pools, consumers, or transactions that must be protected.

## 9. Validating manifests and establishing a baseline

The commands below use PowerShell and run in the directory where you saved the practice manifest.

```powershell
kubectl create namespace sck-rollout-lab
kubectl apply --dry-run=server -f orders-manifests.yaml
kubectl diff -f orders-manifests.yaml
kubectl apply -f orders-manifests.yaml
kubectl -n sck-rollout-lab rollout status deployment/orders --timeout=360s
```

If the namespace already exists and matches the lab environment, skip the creation command. `kubectl diff` returns exit code 1 when differences exist; that does not mean the manifest is invalid.

Server-side dry-run checks schema, admission, and apply permissions, but does not prove the image can be pulled, `/bin/sleep` exists, probes are accurate, or graceful shutdown works.

Observe the baseline:

```powershell
kubectl -n sck-rollout-lab get deployment/orders
kubectl -n sck-rollout-lab get pods -l app.kubernetes.io/name=orders -o wide
kubectl -n sck-rollout-lab get endpointslices -l kubernetes.io/service-name=orders -o yaml
kubectl -n sck-rollout-lab rollout history deployment/orders
```

Record the release, revision, Pod UIDs, actual image, restart counts, and Ready/Available status. The baseline should have three available replicas and no unexpected restarts.

Create an in-cluster client:

```powershell
kubectl -n sck-rollout-lab run rollout-client --image=curlimages/curl:8.10.1 --restart=Never --command -- sleep 3600
kubectl -n sck-rollout-lab wait --for=condition=Ready pod/rollout-client --timeout=90s
kubectl -n sck-rollout-lab exec rollout-client -- curl --connect-timeout 2 --max-time 5 -sS -i http://orders:8080/lab/work
```

If the environment has NetworkPolicies, ensure the lab client is allowed to reach the Service. A successful probe does not prove every Ingress or service mesh path is permitted.

## 10. Three experiments to run

### 10.1. Healthy rollout while requests are flowing

In one terminal, run a loop sending new requests via the Service:

```powershell
$clientLoop = @'
while true
do
  curl --connect-timeout 2 --max-time 3 -sS --write-out ' code=%{http_code} time=%{time_total}\n' 'http://orders:8080/lab/work?delayMs=100'
  sleep 1
done
'@

kubectl -n sck-rollout-lab exec rollout-client -- sh -c $clientLoop
```

In another terminal, update the Pod template env:

```powershell
kubectl -n sck-rollout-lab set env deployment/orders DEMO_RELEASE=v2
kubectl -n sck-rollout-lab rollout status deployment/orders --timeout=360s
```

Env vars declared directly on the container override same-named keys from `envFrom`. This change triggers a new rollout without building a second image. To test a binary update, use a compatible built v2 image and update the `image` field, but run it as a separate test to keep results easy to interpret.

Observe simultaneously:

```powershell
kubectl -n sck-rollout-lab get pods -l app.kubernetes.io/name=orders -w
kubectl -n sck-rollout-lab get deployment/orders -w
kubectl -n sck-rollout-lab get replicasets -l app.kubernetes.io/name=orders
kubectl -n sck-rollout-lab get endpointslices -l kubernetes.io/service-name=orders -o yaml
```

Expectations:

- Responses gradually shift from `v1` to `v2`, with a period where both versions serve together.
- New replicas are counted available after meeting stability conditions.
- No HTTP or transport errors appear in the test request stream.
- Old ReplicaSet scales down gradually while the new one scales up; no unexpected restarts.
- Old Pod shutdown logs match the termination sequence.

Save the healthy revision for use in the failure test:

```powershell
$healthyDeployment = kubectl -n sck-rollout-lab get deployment/orders -o json | ConvertFrom-Json
$goodRevision = $healthyDeployment.metadata.annotations.'deployment.kubernetes.io/revision'
```

A single client sending sequentially once per second only exercises a small traffic sample. To draw conclusions for production, also test concurrent traffic, keep-alive, Ingress, service mesh, and real discovery clients. Do not add retries during the initial measurement because retries can mask rollout errors.

### 10.2. Long requests must complete while a Pod terminates

Select a Pod that is Ready and not yet being deleted:

```powershell
$podList = kubectl -n sck-rollout-lab get pods -l app.kubernetes.io/name=orders -o json | ConvertFrom-Json

$target = $podList.items | Where-Object {
    -not $_.metadata.deletionTimestamp -and
    ($_.status.conditions | Where-Object { $_.type -eq 'Ready' }).status -eq 'True'
} | Select-Object -First 1

$targetPod = $target.metadata.name
$targetIp = $target.status.podIP
$targetUid = $target.metadata.uid
$targetUrl = 'http://{0}:8080/lab/work?delayMs=15000' -f $targetIp
```

In terminal A, assign the needed variables for the chosen Pod and run:

```powershell
kubectl -n sck-rollout-lab logs $targetPod -c orders -f
```

In terminal B, send a long request directly to the exact Pod IP:

```powershell
kubectl -n sck-rollout-lab exec rollout-client -- curl --connect-timeout 2 --max-time 40 -sS -i $targetUrl
```

Only after seeing `work-start` in the logs, request termination in terminal C:

```powershell
kubectl -n sck-rollout-lab delete pod $targetPod --wait=false
```

Any new terminal must have `$targetPod` assigned to the selected name. Do not use `--force` or `--grace-period=0` in this test.

The request is sent straight to the Pod so we know for sure it is running on the object being terminated; this path intentionally bypasses the Service. This tests in-flight request completion, not routing of new requests.

With a 10-second `preStop` and a 15-second request, the request still has remaining work when SIGTERM arrives, though its remaining time is expected to be less than the 20-second graceful budget. Observe actual behavior rather than relying solely on arithmetic.

Expected evidence:

- The same `requestId` appears in both `work-start` and `work-end`.
- The client receives a complete HTTP 200 response from the selected Pod.
- The Pod's endpoint transitions to terminating state and is no longer picked for normal requests once routes converge.
- The application logs graceful shutdown rather than being cut off by timeout.
- The Deployment creates a replacement replica and returns to full replica count.

Do not use port-forwarding to the Pod as the sole evidence for long requests: forwarding depends on the API server and forwarding session, which can introduce errors distinct from the in-cluster client path.

Exit code 137 may suggest SIGKILL, though it can also relate to OOM. Read reason, events, timestamps, and logs; never conclude the cause from the exit code alone. Quickly deleted Pods may lose status visibility, so capture logs or telemetry during the experiment.

You can separately test a request longer than the shutdown budget in the lab to observe the cutoff, but do not expect every 60-second request to finish within a 20-second phase budget and 45-second grace period.

### 10.3. New replica fails readiness

Ensure the system is healthy after prior tests, then apply a single Pod template change:

```powershell
kubectl -n sck-rollout-lab set env deployment/orders DEMO_RELEASE=bad DEMO_ACCEPT_TRAFFIC=false
kubectl -n sck-rollout-lab rollout status deployment/orders --timeout=360s
```

Observe:

```powershell
kubectl -n sck-rollout-lab describe deployment/orders
kubectl -n sck-rollout-lab get pods -l app.kubernetes.io/name=orders
kubectl -n sck-rollout-lab get replicasets -l app.kubernetes.io/name=orders
kubectl -n sck-rollout-lab get endpointslices -l kubernetes.io/service-name=orders -o yaml
```

Assuming the baseline is healthy and no other failure occurs, the three old replicas are preserved; the new replica passes liveness yet fails readiness. With `maxUnavailable: 0`, the controller does not continue scaling down old replicas to replace them with unavailable ones.

After a sufficiently long stall, check for the `ProgressDeadlineExceeded` condition. Do not confuse the CLI command timing out with proof that this condition has appeared.

Revert to the recorded revision:

```powershell
kubectl -n sck-rollout-lab rollout history deployment/orders
kubectl -n sck-rollout-lab rollout undo deployment/orders --to-revision=$goodRevision
kubectl -n sck-rollout-lab rollout status deployment/orders --timeout=360s
```

Re-verify responses, Ready/Available status, and endpoints. Do not rely solely on the undo command reporting success.

The `set env` and `undo` commands are for hands-on practice. In deployments managed by GitOps or manifest pipelines, update the corresponding configuration source; otherwise, the reconciler may overwrite your manual changes.

## 11. Limits to account for in real systems

### Both versions must coexist safely

RollingUpdate deliberately creates a window where old and new versions coexist. APIs, data schemas, messages, and cache formats must remain compatible during that window.

Do not run a migration that breaks the old schema while old Pods are still serving. Consider phased rollouts that expand compatibility, switch over, and only then drop old parts.

### Graceful web shutdown does not manage all background work

HTTP requests are only one part of the lifecycle. Message consumers must stop polling for new work and complete or nack/requeue in-flight items per acknowledgment semantics. Schedulers, transactions, and background tasks need dedicated stop policies.

Do not put a long, unbounded backup job inside `preStop` and expect Kubernetes to wait indefinitely. Hooks must be bounded and safe if invoked again.

### DiscoveryClient and LoadBalancer may hold stale data

Clients calling instances directly via DiscoveryClient or Spring Cloud LoadBalancer do not necessarily stop selecting a Pod at the exact instant kube-proxy updates a Service. Caches, watches, keep-alive connections, and retries all have an impact.

Measure both paths: clients calling Service DNS and clients using live discovery. Do not assume a 10-second sleep suffices for every cache or load balancer.

### Long-lived connections need dedicated policies

WebSockets, SSE, streaming, or jobs longer than the termination window can be interrupted even when short HTTP requests all succeed. Design protocol-appropriate draining, reconnect notices, checkpointing, or task handoff.

Increasing the grace period reduces interruption risk in some scenarios, while keeping Terminating resources around longer and lengthening maintenance windows.

### Does not apply unchanged to every failure

The procedure above assumes the normal termination path works. Node power loss, OOM kills, runtime crashes, or forced deletions may give the application no chance for graceful shutdown.

Do not turn all-green probes into proof that business requests, data integrity, or the entire Kubernetes configuration chain are safe.

## 12. Fault isolation and acceptance criteria

| Symptom | What to check |
| --- | --- |
| New Pods keep restarting before finishing startup | Startup budget, CPU limits, initialization errors, and startup endpoint |
| Rollout stalls on a Pending Pod | Resource requests, quotas, node capacity, and scheduler constraints |
| Pod Ready yet not available | `minReadySeconds`, flapping readiness, or container crashes |
| 502/reset errors when old Pod stops | Route convergence lag, keep-alive, proxy/mesh, and preStop |
| `preStop` reports an error | Whether `/bin/sleep` exists and runs inside the image |
| No graceful shutdown in logs | Spring config, entrypoint, SIGTERM delivery, and log collection |
| Shutdown cut off mid-way | Combined hook duration, lifecycle phases, background tasks, and grace period |
| Rollout fails yet does not auto-revert | Deployment only reports a condition; no rollback policy at orchestration layer |
| Undo image yet config remains wrong | Fixed-name ConfigMap/Secret was modified outside the Pod template |
| PDB does not stop updates from reducing Pods | Confusing PDB with rollout strategy or using direct delete instead of eviction |

Before accepting a manifest, gather evidence that:

1. Probes target the right application port and reflect the right state type.
2. Normal cold starts are not prematurely killed by liveness.
3. The cluster has enough capacity for surge and resources of terminating Pods.
4. Healthy rollouts are tested under traffic with error/latency metrics.
5. New replicas failing readiness do not remove healthy old replicas outside policy.
6. In-flight requests complete within the published budget.
7. Rollback restores both application version and required configuration.
8. Discovery, watcher, consumer, and long-connection paths have dedicated verification when used.

Finish the lab by restoring the healthy revision, confirming all three replicas are available, stopping the request loop, and deleting the test client:

```powershell
kubectl -n sck-rollout-lab rollout status deployment/orders --timeout=360s
kubectl -n sck-rollout-lab get deployment/orders
kubectl -n sck-rollout-lab delete pod rollout-client --ignore-not-found
```

The trio of probes, rolling updates, and termination grace period only matter when they collectively reflect the application's serving policy. Reading YAML reveals intent; observing requests, endpoints, logs, and controller progress reveals whether that intent holds in reality.
