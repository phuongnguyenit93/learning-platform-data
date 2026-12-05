# Testing Probes During API Server or Dependency Outages

A healthy Spring application can temporarily lose connectivity to the Kubernetes API server and still process requests. Conversely, the Java process may still be running while a business feature stops working because a dependency failed. If both scenarios make liveness fail, Kubernetes can restart containers en masse without fixing the root cause.

This lesson belongs to the **Actuator and Health** chapter of **SPRING_CLOUD_KUBERNETES**. The goal is to verify controlled degradation and self-recovery for a Kubernetes-integrated application—from DiscoveryClient to ConfigMap, Secret, Spring Cloud LoadBalancer, and Configuration Watcher when actually needed.

## 1. Define the Policy Before Injecting Faults

After this lesson, you can distinguish process liveness, traffic-receiving readiness, and control-plane connectivity; design a test matrix; gather evidence from HTTP, Pods, EndpointSlices, and logs; and prove the application recovers automatically after external failures.

Suppose the `orders` service runs two replicas, calls a mandatory service named `inventory`, and uses Kubernetes DiscoveryClient. Sample policy:

| Scenario | Expected Liveness | Expected Readiness | Required Evidence |
| --- | --- | --- | --- |
| Normal, startup complete | HTTP 200 | HTTP 200 | Requests succeed, restarts remain stable |
| Only Pod-to-API connection lost, existing data still usable | HTTP 200 | HTTP 200 | Discovery/config updates may lag; no liveness restarts |
| Mandatory `inventory` fails | HTTP 200 | HTTP 503 | Pod transitions to unready; container stays running |
| Optional dependency fails and fallback exists | HTTP 200 | HTTP 200 | Corresponding feature degrades with separate metric or health check |
| Dependency recovers | HTTP 200 | Automatically returns to HTTP 200 | Accepts traffic again without rollout |
| Internal fault prevents process from continuing to serve | May fail | Usually fails | Restart makes sense only when it can fix the internal fault |

This is the **example's policy**, not guaranteed behavior for every Spring Cloud Kubernetes application. If every business request must call the Kubernetes API and has no fallback, evaluate readiness against that actual capability.

## 2. Understand the Probe Path

Kubelet sends HTTP probes directly to the Pod IP and configured port. Probes do not go through the Kubernetes Service before reaching the application.

```mermaid
flowchart LR
    K[Kubelet on node] -->|GET /livez and /readyz| A[orders application]
    A -->|Read local state| H[Actuator health groups]
    A -->|Discovery and config watch| API[Kubernetes API server]
    A -->|Business request| I[inventory service]
    C[Client] --> S[Kubernetes Service]
    S -->|Eligible endpoints| A
```

Startup probes protect the startup window; liveness can trigger container restarts; readiness governs normal traffic eligibility. When a startup probe is configured, liveness and readiness begin only after startup succeeds. [Kubernetes: Probe Types](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Failing readiness does not stop the process. Direct requests to the Pod may still receive answers. Status updates and load-balancer convergence take time; existing connections can also continue being reused. Test with new connections rather than treating readiness as an instantaneous cut-off on all sockets.

Separate three groups of information:

1. **Availability:** whether the application is alive and ready to accept requests.
2. **Business serving capability:** whether mandatory dependencies respond within budget.
3. **Kubernetes integration:** whether discovery or config watches can still refresh data.

A Pod can remain capable of serving business traffic while temporarily unable to refresh Kubernetes data.

Spring Cloud Kubernetes' Pod Health Indicator exposes Pod and Kubernetes environment metadata; it can be disabled via `management.health.kubernetes.enabled=false`. Do not treat `UP` from this contributor alone as proof that all API operations are still succeeding. [Pod Health Indicator](https://docs.spring.io/spring-cloud-kubernetes/reference/pod-health-indicator.html).

By default, Spring Cloud Commons has `DiscoveryClientHealthIndicator` call `getServices()`. `spring.cloud.discovery.client.health-indicator.use-services-query=false` switches to `probe()`; this does not create an end-to-end network check to the API server by itself. Understand the implementation and caches in use. [Spring Cloud Commons: Health Indicators](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html#_health_indicators).

## 3. Prepare the Application and Lab Scope

The Actuator and Java examples below use Spring Boot 3.5 APIs and Java 17. Use a Spring Cloud BOM compatible with your project's Spring Boot version rather than mixing starter versions arbitrarily.

The application requires:

- `spring-boot-starter-web`.
- `spring-boot-starter-actuator`.
- One Kubernetes discovery starter, such as `spring-cloud-starter-kubernetes-fabric8`.
- `@EnableScheduling` on a configuration or application class to run background dependency checks.

If using the Kubernetes Java Client or HTTP DiscoveryClient via DiscoveryServer, the fault-injection target differs. Identify the exact implementation before testing. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The lab uses a dedicated namespace `probe-lab`, Deployment `orders`, Service `orders` on port 8080, and a mock `inventory` service. You build the `orders` image from the sample code below. Filenames in the commands are names to save the corresponding examples during practice.

Do not enable API-based Secret reads, Configuration Watcher, or Spring Cloud LoadBalancer just to use Actuator. If your real application uses them, add the scenarios in section 10.

## 4. Separate Liveness and Readiness with Health Groups

Application configuration:

```yaml
server:
  port: 8080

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
          include: readinessState,inventory

probe:
  inventory-uri: http://inventory:8080/health
```

`inventory` is the `HealthIndicator` bean name defined in the next section. `/livez` and `/readyz` are additional paths on the main application port. Both groups are also reachable at `/actuator/health/liveness` and `/actuator/health/readiness`.

Spring Boot supports assigning contributors per health group and exposing additional probe paths on the application port. If a group references a non-existent contributor, startup fails by default; fix the name or configuration rather than disabling membership validation. [Spring Boot: Health Groups and Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

Choices in this example:

- Liveness reflects only `livenessState`; it does not call the database, discovery, or `inventory`.
- Readiness combines Spring Boot's readiness state with the mandatory `inventory` dependency.
- `/actuator/health` is the aggregated diagnostic health; the manifest does not point liveness at it.
- `DOWN` status returns HTTP 503 under default mapping. If your project customizes mappings, verify the actual HTTP status code.
- `show-details: never` avoids returning infrastructure details in probes. Spring Security must still let kubelet reach the exact probe endpoints.

Availability probes need no RBAC permissions. The ServiceAccount is for the application's Kubernetes API calls.

## 5. HealthIndicator Reading Background Check Results

A readiness endpoint calling multiple services synchronously on every kubelet poll can create heavy load when dependencies slow down. In this lab, a background task checks `inventory`; the `HealthIndicator` only reads an in-memory snapshot.

```java
package example.probes;

import java.net.URI;
import java.net.http.HttpClient;
import java.net.http.HttpRequest;
import java.net.http.HttpResponse;
import java.time.Duration;
import java.util.concurrent.CompletableFuture;
import java.util.concurrent.TimeUnit;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.actuate.health.Health;
import org.springframework.boot.actuate.health.HealthIndicator;
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component("inventory")
public class InventoryCheck implements HealthIndicator {

    private record Snapshot(boolean reachable, long checkedAtNanos) {}

    private final HttpClient client = HttpClient.newBuilder()
            .connectTimeout(Duration.ofMillis(300))
            .followRedirects(HttpClient.Redirect.NEVER)
            .build();

    private final HttpRequest request;
    private volatile Snapshot snapshot =
            new Snapshot(false, System.nanoTime());

    public InventoryCheck(@Value("${probe.inventory-uri}") String uri) {
        this.request = HttpRequest.newBuilder(URI.create(uri))
                .timeout(Duration.ofMillis(600))
                .GET()
                .build();
    }

    public boolean checkNow() {
        CompletableFuture<HttpResponse<Void>> pending =
                client.sendAsync(request, HttpResponse.BodyHandlers.discarding());
        try {
            int status = pending.get(800, TimeUnit.MILLISECONDS).statusCode();
            return status >= 200 && status < 300;
        }
        catch (InterruptedException ex) {
            Thread.currentThread().interrupt();
            return false;
        }
        catch (Exception ex) {
            return false;
        }
        finally {
            // Underlying I/O cancellation depends on implementation.
            pending.cancel(true);
        }
    }

    @Scheduled(fixedDelay = 2000)
    public void sample() {
        snapshot = new Snapshot(checkNow(), System.nanoTime());
    }

    @Override
    public Health health() {
        Snapshot current = snapshot;
        long ageMillis = TimeUnit.NANOSECONDS.toMillis(
                System.nanoTime() - current.checkedAtNanos());

        if (ageMillis > 6000) {
            return Health.down().withDetail("reason", "sample-expired").build();
        }

        return current.reachable()
                ? Health.up().build()
                : Health.down().withDetail("reason", "inventory-unavailable").build();
    }
}
```

Key design traits:

- Before the first successful sample, readiness is not yet ready.
- Each background check wait has an 800 ms budget with no retries inside the check loop.
- The `HealthIndicator` performs no I/O, so probes never block on upstream.
- Snapshots older than 6 seconds are considered expired, preventing indefinite `UP` if the background task stalls.
- Failure detection latency equals sampling period plus check time plus readiness threshold.
- In production, monitor sampling errors, client resources, concurrency limits, and request cancellation. Timeouts do not replace I/O lifecycle management.

Add two illustrative endpoints:

```java
package example.probes;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class ProbeDemoController {

    private final InventoryCheck inventory;

    public ProbeDemoController(InventoryCheck inventory) {
        this.inventory = inventory;
    }

    @GetMapping("/ping")
    public String ping() {
        return "orders-alive";
    }

    @GetMapping("/api/stock")
    public ResponseEntity<String> stock() {
        return inventory.checkNow()
                ? ResponseEntity.ok("inventory-reachable")
                : ResponseEntity.status(503).body("inventory-unavailable");
    }
}
```

`/api/stock` only illustrates a dependency call; it does not verify data or transactions. Real systems need synthetic requests covering critical business flows; a dependency health endpoint returning 200 does not prove all read/write operations succeed.

## 6. Declare Kubernetes Resources

### 6.1. Mock Inventory

Save as `inventory-lab.yaml`:

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: probe-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: probe-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: inventory
  template:
    metadata:
      labels:
        app: inventory
    spec:
      containers:
        - name: inventory
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              mkdir -p /www
              printf 'ok\n' > /www/health
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /health
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: probe-lab
spec:
  selector:
    app: inventory
  ports:
    - port: 8080
      targetPort: http
```

### 6.2. ServiceAccount, RBAC, and orders

Save as `orders-lab.yaml`. Replace `registry.example.com/lab/orders-probe:1.0` with the application image you built and pushed to a registry accessible by the cluster.

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: orders
  namespace: probe-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: orders-discovery-read
  namespace: probe-lab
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
  namespace: probe-lab
subjects:
  - kind: ServiceAccount
    name: orders
    namespace: probe-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: orders-discovery-read
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: probe-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      serviceAccountName: orders
      containers:
        - name: orders
          image: registry.example.com/lab/orders-probe:1.0
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_CLOUD_KUBERNETES_DISCOVERY_ALL_NAMESPACES
              value: "false"
            - name: SPRING_CLOUD_KUBERNETES_CLIENT_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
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
---
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: probe-lab
spec:
  selector:
    app: orders
  ports:
    - port: 8080
      targetPort: http
```

The Role reads only discovery resources in the lab namespace. Narrow it further to match your implementation and used features; for example, do not grant Secret or ConfigMap read permissions, and do not enable cluster-wide discovery.

The startup probe has a nominal budget of `60 × 2 = 120` seconds. Because it checks `/livez`, it only confirms the application is alive; readiness continues governing traffic acceptance while `inventory` is unhealthy.

`failureThreshold × periodSeconds` is a design estimate, not an exact deadline. Next-probe phase, timeouts, execution scheduling, and status propagation time all affect observed behavior.

## 7. Gather Baseline Evidence

Commands use PowerShell. Fully restore each experiment before starting the next.

```powershell
kubectl apply -f inventory-lab.yaml
kubectl apply -f orders-lab.yaml
kubectl -n probe-lab rollout status deployment/inventory --timeout=120s
kubectl -n probe-lab rollout status deployment/orders --timeout=180s

$ordersPods = kubectl -n probe-lab get pods -l app=orders -o json | ConvertFrom-Json
$targetPod = $ordersPods.items[0].metadata.name
kubectl -n probe-lab label pod $targetPod fault-case=sck-probe --overwrite

$baseline = kubectl -n probe-lab get pod $targetPod -o json | ConvertFrom-Json
$baselineUid = $baseline.metadata.uid
$baselineRestart = ($baseline.status.containerStatuses |
    Where-Object { $_.name -eq 'orders' }).restartCount
$baselineContainerId = ($baseline.status.containerStatuses |
    Where-Object { $_.name -eq 'orders' }).containerID
```

Open another terminal, assign `$targetPod` to the chosen Pod name, and keep port-forward running:

```powershell
kubectl -n probe-lab port-forward "pod/$targetPod" 18080:8080
```

From a third terminal, test:

```powershell
curl.exe --max-time 3 -i http://127.0.0.1:18080/livez
curl.exe --max-time 3 -i http://127.0.0.1:18080/readyz
curl.exe --max-time 3 -i http://127.0.0.1:18080/actuator/health/inventory
curl.exe --max-time 3 -i http://127.0.0.1:18080/ping
curl.exe --max-time 3 -i http://127.0.0.1:18080/api/stock
```

All five endpoints must match the healthy baseline. Record timestamps, HTTP status codes, and latency; do not inject faults until the baseline passes.

Verify the Service path using a fresh connection:

```powershell
kubectl -n probe-lab run probe-client --image=busybox:1.36 --restart=Never --command -- sleep 3600
kubectl -n probe-lab wait --for=condition=Ready pod/probe-client --timeout=90s
kubectl -n probe-lab exec probe-client -- wget -T 3 -q -O - http://orders:8080/ping
```

Port-forwarding to a Pod and requesting through a Service test two different paths. Do not use port-forward success to conclude Service clients are still being served.

Evidence sources to collect:

```powershell
kubectl -n probe-lab get pods -l app=orders -w
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=orders -o yaml
kubectl -n probe-lab logs $targetPod -c orders --since=5m
kubectl -n probe-lab describe pod $targetPod
```

Long-running watch commands need their own terminal. In EndpointSlice, pay attention to addresses and `conditions.ready`. An endpoint may still be listed in the resource while ineligible to receive normal traffic.

## 8. Experiment A: Pod Loses Kubernetes API Connectivity

### 8.1. Scope Isolation and Verify Fault Injection

Do not stop the cluster's API server. Isolate egress only for the Pod labeled `fault-case=sck-probe`.

Before applying the NetworkPolicy, confirm:

- Your CNI enforces egress NetworkPolicies.
- No other policy simultaneously permits all egress from the test Pod.
- You identified the exact API target your client uses.
- DNS and `inventory` have permitted paths.
- A service mesh or proxy does not alter connection paths unexpectedly.

NetworkPolicies are additive; a new policy does not override another policy permitting the same traffic. CNIs can handle existing connections and post-NAT Service addresses differently. Therefore, `kubectl apply` succeeding does not prove the API is blocked. [Kubernetes Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

You can use an ephemeral container inside the Pod's network namespace to verify without requiring `curl` in the application image:

```powershell
kubectl -n probe-lab debug "pod/$targetPod" --container=netcheck --image=curlimages/curl:8.10.1 -- sleep 3600

kubectl -n probe-lab exec $targetPod -c netcheck -- curl --insecure --connect-timeout 1 --max-time 2 -sS -o /dev/null -w "%{http_code}" https://kubernetes.default.svc:443/version
```

Your lab account needs permission to create ephemeral containers; wait until the container runs before calling `exec`. Without that permission, use another diagnostic tool inside the same network namespace supported by your lab.

HTTP 200, 401, or 403 in this check all prove HTTP reached the API; 401/403 does not verify application ServiceAccount permissions. `--insecure` is used strictly for lab transport diagnostics; the application itself must still verify TLS against the proper CA. If the application uses another API endpoint, point curl to that endpoint instead.

### 8.2. Block the API While Keeping DNS and inventory

Save as `orders-api-cut.yaml`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-cut
  namespace: probe-lab
spec:
  podSelector:
    matchLabels:
      app: orders
      fault-case: sck-probe
  policyTypes:
    - Egress
  egress:
    - to:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: kube-system
          podSelector:
            matchLabels:
              k8s-app: kube-dns
      ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - podSelector:
            matchLabels:
              app: inventory
      ports:
        - protocol: TCP
          port: 8080
```

The `inventory` rule selects Pods in the same namespace. The DNS rule assumes cluster DNS carries those labels; with NodeLocal DNSCache or different DNS layouts, adjust accordingly.

```powershell
kubectl apply -f orders-api-cut.yaml

kubectl -n probe-lab exec $targetPod -c netcheck -- curl --insecure --connect-timeout 1 --max-time 2 -sS -o /dev/null -w "%{http_code}" https://kubernetes.default.svc:443/version

kubectl -n probe-lab exec $targetPod -c netcheck -- curl --connect-timeout 1 --max-time 2 -i http://inventory:8080/health
```

Each curl invocation opens a new connection. You should see the API fail at the transport layer while `inventory` returns 200. Receiving 403 from the API means transport was not blocked; `inventory` also failing means you have not isolated the intended cause cleanly.

API servers running on nodes or accessed via special network paths might bypass this policy. If you cannot verify fault injection took effect, mark the experiment invalid and use Pod-level isolation supported by your CNI or a test proxy. Do not conclude the app survived API loss just because the policy exists.

Pre-existing watches may remain open. Beyond new connections, observe reconnects or API operations by the application client; do not assume the policy immediately tears down every existing socket.

### 8.3. Observe and Recover

Hold the fault across multiple probe cycles—for example, 90 seconds in this lab—while re-calling the endpoints. That duration does not guarantee covering every resync or retry interval of DiscoveryClient.

Expected results under the sample policy:

- `/livez` keeps returning 200.
- `/readyz` and `/api/stock` keep returning 200 because `inventory` remains reachable.
- `orders` UID, container ID, and `restartCount` stay unchanged.
- Logs may show Kubernetes client connection errors or reconnect attempts.
- Aggregated health may change or remain `UP`, depending on contributors and caches; do not treat it as sole proof.
- Do not expect discovery to pick up new instances while unable to read the API.

To evaluate discovery, change the endpoints of a test Service and observe `DiscoveryClient.getInstances(...)` through an existing internal diagnostic path. Compare with the Service/EndpointSlice seen by an operator account. Responses served from cache do not prove data freshness.

Restore:

```powershell
kubectl -n probe-lab delete networkpolicy orders-api-cut
kubectl -n probe-lab exec $targetPod -c netcheck -- curl --insecure --connect-timeout 1 --max-time 2 -sS -o /dev/null -w "%{http_code}" https://kubernetes.default.svc:443/version
```

Wait for the client to reconnect and verify discovery data updates again. HTTP returning from the API proves only that transport recovered.

### 8.4. Difference from a Cluster-Wide API Outage

This experiment tests **a Pod unable to reach the API**, while the control plane still serves kubelet and operator accounts. It does not fully simulate a cluster-wide API outage.

If the API genuinely stops serving, kubelet may continue running probes per cached configuration, yet Pod status reporting, EndpointSlice updates, and reconciliation can stall. Do not assume every readiness failure immediately propagates across all load balancers. `kubectl`, `exec`, and port-forward may also become unavailable.

Testing a full control-plane outage requires a dedicated environment and pre-positioned data-plane observation paths. Never cite single-Pod isolation results as proof for a full control-plane outage.

## 9. Experiment B: Mandatory Dependency Outage

### 9.1. Take inventory Out of Service

Once Experiment A has fully recovered:

```powershell
kubectl -n probe-lab scale deployment/inventory --replicas=0
kubectl -n probe-lab get pods -l app=inventory
kubectl -n probe-lab get endpointslices -l kubernetes.io/service-name=inventory -o yaml
```

Wait for inventory Pods to terminate and ready endpoints to disappear. Re-check the endpoints via Pod port-forward.

| Check Path | Result Once Fault Is Detected | Meaning |
| --- | --- | --- |
| `/livez` | HTTP 200 | Web server still serves probes |
| `/readyz` | HTTP 503 | Mandatory dependency snapshot is `DOWN` |
| `/actuator/health/inventory` | HTTP 503 | Contributor reflects dependency outage |
| `/ping` | HTTP 200 | Local processing still works |
| `/api/stock` | HTTP 503 | Bounded dependency call fails |
| Pod Ready | `False` after readiness threshold | Ineligible for normal traffic |
| `orders` restarts | Does not increase | No restart for an external failure |

Both `orders` replicas share `inventory`, so both can become unready simultaneously. That is the intended consequence of strict readiness in this example; it does not conjure healthy replicas for a broken shared dependency.

When a Service has zero ready endpoints, clients may observe timeouts or connection errors; Ingress or upstream proxies may emit 503 themselves. Distinguish Pod Actuator HTTP responses from Service client errors.

### 9.2. Measure State Transition Timing

Observed delay can include:

```text
Wait for next background sample
+ time to detect inventory failure
+ time to reach readiness failureThreshold
+ time to propagate status to EndpointSlice and data plane
```

Do not assert "at exactly second 10 the Pod must vanish from the Service". Poll until the condition is met or the observation window expires, and record the actual timestamps.

```powershell
$deadline = (Get-Date).AddSeconds(60)
$becameUnready = $false

do {
    $podState = kubectl -n probe-lab get pod $targetPod -o json | ConvertFrom-Json
    if ($podState.metadata.uid -ne $baselineUid) {
        throw 'Pod was replaced; experiment must be re-evaluated.'
    }

    $ready = $podState.status.conditions |
        Where-Object { $_.type -eq 'Ready' }

    if ($ready.status -eq 'False') {
        $becameUnready = $true
        break
    }
    Start-Sleep -Seconds 2
} while ((Get-Date) -lt $deadline)

if (-not $becameUnready) {
    throw 'Pod was not observed unready within the test window.'
}
```

While holding the fault, continue sampling `/livez` and restart count across multiple liveness intervals. Failing readiness properly does not by itself prove liveness is configured properly.

### 9.3. Prove Self-Recovery

```powershell
kubectl -n probe-lab scale deployment/inventory --replicas=1
kubectl -n probe-lab rollout status deployment/inventory --timeout=120s
kubectl -n probe-lab wait --for=condition=Ready pod/$targetPod --timeout=120s

$after = kubectl -n probe-lab get pod $targetPod -o json | ConvertFrom-Json
$afterRestart = ($after.status.containerStatuses |
    Where-Object { $_.name -eq 'orders' }).restartCount
$afterContainerId = ($after.status.containerStatuses |
    Where-Object { $_.name -eq 'orders' }).containerID

[pscustomobject]@{
    SamePod = ($after.metadata.uid -eq $baselineUid)
    SameContainer = ($afterContainerId -eq $baselineContainerId)
    RestartUnchanged = ($afterRestart -eq $baselineRestart)
}
```

Confirm `/readyz`, `/api/stock`, and requests from `probe-client` to the Service succeed again. `successThreshold: 2` prevents re-admitting traffic on a single lucky probe pass.

If the error clears only after restarting `orders`, self-recovery has failed. Investigate caches, connection pools, retries, or circuit breakers that do not recover.

## 10. Extending Closer to Production Deployments

### 10.1. Slow Dependencies Instead of Fast Failures

Scaling to 0 typically causes fast failures rather than hanging requests. Use a stub or test proxy to inject response delays, packet drops, or HTTP 500s within the lab.

Measure `/livez`, `/readyz` latency, queued requests, threads, connection pools, and I/O resources. Verify snapshot expiration when the background task stalls and automatic recovery once upstream normalizes.

In the sample code, the health endpoint reads only the snapshot. If readiness still hangs on upstream, check whether the group includes another I/O-performing contributor. If the web server saturates, liveness can still time out even without network-calling contributors; evaluate real resource usage and load.

### 10.2. Losing RBAC Permissions

In the lab namespace, you can temporarily delete and restore the RoleBinding:

```powershell
kubectl -n probe-lab delete rolebinding orders-discovery-read

# Observe 403 errors on new operations or re-list/re-watch.

kubectl -n probe-lab create rolebinding orders-discovery-read --role=orders-discovery-read --serviceaccount=probe-lab:orders
```

A RoleBinding affects both Pods, unlike single-Pod egress isolation. Existing watches or caches may delay visible errors.

| Symptom | Area to Check |
| --- | --- |
| HTTP 403 from API | RBAC, namespace, resource, and verbs |
| HTTP 401 | Token and authentication |
| TLS handshake failure | CA, hostname, certificates |
| Connect timeout or connection refused | Network path, policies, proxy, or API endpoint |
| Read timeout | Target accepted connection but response exceeded budget |

Do not escalate to `cluster-admin` to turn probes green. Availability probes do not need API read access; discovery needs only properly scoped permissions.

### 10.3. ConfigMap, Secret, and Configuration Watcher

API loss can delay fetching updated configuration while already loaded values remain usable. Test startup and runtime separately.

| Integration Style | What to Verify |
| --- | --- |
| Reading config via API at startup | Can it start? Which fail-fast, retry, and fallback rules apply? |
| Config loaded in memory | Are current values still safe to keep serving? |
| ConfigMap/Secret via volume | Present files and sync behavior; do not assume files vanish during brief API errors |
| Secret via environment variables | Current process values; do not expect live mutation just because the Secret changed |
| Configuration Watcher | Receiving events, calling refresh, and converging config after recovery |

Never print Secrets to test. Use a non-sensitive version marker and prove the application actually switched to the new version.

With Configuration Watcher, separate watcher process failures, watcher API errors, and errors calling target apps. `orders` readiness does not prove the entire refresh pipeline works.

### 10.4. DiscoveryClient and Spring Cloud LoadBalancer

Successful requests during API loss may rely on instances cached by discovery or LoadBalancer. Verify separately:

1. Existing instances keep working during API connectivity loss.
2. Old instances are removed while the app cannot read the API.
3. New instances appear yet have not reached the cache.
4. After recovery, the client updates its list and stops picking failed endpoints.

Do not assume a uniform TTL across all implementations or assume LoadBalancer guarantees fresh data.

If you only need to call a stable Kubernetes Service via DNS, evaluate whether the app genuinely needs DiscoveryClient and Spring Cloud LoadBalancer. Dropping unnecessary integration also shrinks the API dependency surface to operate.

### 10.5. Startup When Faults Already Exist

A running application surviving API loss does not prove a newly launched instance can start up.

In a separate test, launch an isolated replica while keeping baseline replicas intact. Observe discovery or config-read startup errors, startup duration, startup probe, and readiness.

In the sample code, `inventory` failing does not exit the process: the background task flags the fault, `/livez` can pass, and `/readyz` stays 503. If your project has synchronous startup steps that strictly call the API or upstream, startup behaves differently; document real behavior and desired policy.

## 11. Common Troubleshooting Patterns

| Symptom | Cause to Check | Action |
| --- | --- | --- |
| API loss restarts containers | Liveness points to root health or contains an API-calling contributor | Check manifest and liveness membership |
| API blocked yet always "passes" | Fault injection ineffective, old watch alive, or cache-only reads | Prove new connections fail and inspect real client behavior |
| Inventory fails yet readiness stays 200 | Wrong group include, wrong bean name, or stale sample | Check config, sampling schedule, and observation window |
| Actuator healthy yet app refuses requests | Separate management port or main web server saturated | Probe application port and test business requests |
| Probes receive 401, 403, or redirects | Spring Security or proxy blocking endpoint | Permit exact probe paths per policy |
| All replicas unready | Readiness checks a shared failing dependency | Evaluate fallback and traffic-admission policy |
| Readiness flaps | Flaky upstream, overly tight timeouts, or unstable recovery | Measure latency and tune thresholds deliberately |
| Readiness false yet traffic still arrives | Existing connections, direct Pod calls, or unconverged discovery | Test with new connections and inspect the exact route |
| Pre-failure logs lost | Container restarted or Pod replaced | Check UID, container ID, restarts, and `--previous` logs if available |

When testing a fault, avoid changing image, probes, and RBAC at the same time. Multiple simultaneous changes make outcomes hard to explain.

## 12. Acceptance Criteria and Reporting

| Field | Required Content |
| --- | --- |
| Subject | Namespace, Pod, UID, container ID, image, and library versions |
| Policy | Mandatory dependencies, optional dependencies, and fallbacks |
| Probes | Paths, ports, timeouts, periods, and thresholds |
| Baseline | HTTP codes, latency, Ready state, endpoints, and restarts before fault |
| Fault evidence | Blocked target or stub state, blast radius |
| During fault | Probe HTTP, business requests, Ready, EndpointSlice, logs, and resources |
| Post-recovery | HTTP success, discovery/config convergence, unchanged UID and restarts |
| Limitations | Caches, un-reconnected watches, unsupported CNI, or untested startup |

Record a pass only when the fault was verified active, behavior matched policy, zero unexpected restarts occurred, and self-recovery was evidenced. If fault injection could not be verified, record **insufficient evidence**.

## 13. Restore the Lab Environment

Always remove network fault policies before finishing:

```powershell
kubectl -n probe-lab delete networkpolicy orders-api-cut --ignore-not-found
kubectl -n probe-lab scale deployment/inventory --replicas=1
kubectl -n probe-lab rollout status deployment/inventory --timeout=120s
kubectl -n probe-lab wait --for=condition=Ready pods -l app=orders --timeout=120s
kubectl -n probe-lab label pod $targetPod fault-case-
kubectl -n probe-lab delete pod probe-client --ignore-not-found
```

If you tested deleting the RoleBinding, restore it before checking discovery. Stop port-forward sessions and log tails. The `netcheck` ephemeral container exits when its command finishes; do not keep it as a production workload component.

Run a final check confirming readiness, business requests, and discovery/config data have recovered, with no leftover fault-injection policies. Together with container identity and restart counts, those results verify whether the application recovers from dependency failures as designed.
