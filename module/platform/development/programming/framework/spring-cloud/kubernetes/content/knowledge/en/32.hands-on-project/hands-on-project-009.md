# Simulating Endpoint Changes, API Server Failures, and Pod Termination

In the **Comprehensive Hands-On Project** chapter of **SPRING_CLOUD_KUBERNETES**, this lesson builds a caller and two backend Pods to observe three scenarios:

1. One backend becomes unready while its process continues running.
2. Caller loses access to the Kubernetes API while the business traffic path remains allowed.
3. One backend Pod is terminated and the Deployment creates a replacement Pod.

The goal is to distinguish **Kubernetes state**, **Spring's instance list**, **the actually selected instance**, and **request outcomes**. Do not infer fault tolerance merely from Running status or a single successful request.

## 1. Scope and Expected Outcomes

The lab uses a dedicated namespace `sck-failure-lab`. Modify only lab resources; never stop the control plane, alter node networking, or disrupt a real API server.

| Component | Role |
| --- | --- |
| `inventory` | Two-replica Deployment and backend Service |
| `caller` | Single-replica Deployment using DiscoveryClient and Spring Cloud LoadBalancer |
| `caller-discovery` | ServiceAccount reading discovery resources in the lab namespace |
| `/lab/instances` | Shows the list currently returned by Spring DiscoveryClient |
| `/lab/api-check` | Executes a direct Kubernetes API read |
| `/lab/call/lb` | Calls the backend using LoadBalancer in POD mode |
| `/lab/call/dns` | Calls DNS/Service directly with a non-LoadBalanced HTTP client |

The examples use Java 21, Spring Boot 3.5, Spring Cloud release train 2025.0, and Spring Cloud Kubernetes 3.3 as the baseline. Select compatible patch versions and record the resolved dependencies. This is a concrete experiment baseline, not a claim about latest releases.

You need a test cluster, `kubectl`, two application images pullable by the cluster, and a CNI enforcing NetworkPolicy. Specifically, the Kubernetes API loss experiment must be verified against your cluster's networking implementation; successfully creating a policy does not by itself prove traffic is blocked.

This lesson does not require ConfigMaps, Secrets, or Configuration Watcher to simulate discovery failures. Do not add those features unless they belong to your experiment objective.

## 2. Separating the Discovery Path from the Request Path

```mermaid
flowchart TD
    A["Caller: POD LoadBalancer"] --> D["DiscoveryClient"]
    D --> K["Kubernetes API"]
    D --> P["Backend Pod addresses"]
    P --> B["HTTP backend"]
    A2["Caller: Plain HTTP client"] --> S["DNS and Service inventory"]
    S --> B
```

In POD mode, LoadBalancer uses DiscoveryClient to obtain instances. The direct DNS path calls the Kubernetes Service and performs no Spring DiscoveryClient lookup per request. Both ultimately depend on the cluster's real networking components.

Do not equate Spring Cloud Kubernetes LoadBalancer's `SERVICE` mode with an HTTP client calling DNS directly: `SERVICE` mode still runs the library's own Service lookup logic. The lab uses a client completely free of `@LoadBalanced` as the control path. See [LoadBalancer for Kubernetes 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

When the API becomes unreachable, the data plane may continue using previously established state. That neither guarantees new endpoints will be updated nor guarantees every DiscoveryClient implementation continues returning the old list. Measure the behavior of your exact client, version, and cache settings.

## 3. Backend Application: inventory

Create a Spring Boot application with `spring-boot-starter-web` and `spring-boot-starter-actuator`. The backend does not call the Kubernetes API and needs no discovery starter.

### 3.1. Main Class

```java
package vn.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class InventoryApplication {
    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

### 3.2. API and Lab Readiness Switch

```java
package vn.example.inventory;

import java.util.Map;
import java.util.UUID;

import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class InventoryController {
    private final ApplicationContext context;
    private final String pod;
    private final String uid;
    private final String bootId = UUID.randomUUID().toString();

    public InventoryController(
            ApplicationContext context,
            @Value("${POD_NAME:local}") String pod,
            @Value("${POD_UID:local}") String uid) {
        this.context = context;
        this.pod = pod;
        this.uid = uid;
    }

    @GetMapping("/item")
    public Map<String, String> item() {
        return Map.of(
                "item", "sample-item",
                "pod", pod,
                "uid", uid,
                "bootId", bootId);
    }

    @PostMapping("/lab/readiness/{ready}")
    public Map<String, Object> readiness(@PathVariable boolean ready) {
        ReadinessState state = ready
                ? ReadinessState.ACCEPTING_TRAFFIC
                : ReadinessState.REFUSING_TRAFFIC;
        AvailabilityChangeEvent.publish(context, state);
        return Map.of("pod", pod, "ready", ready);
    }
}
```

This switch supports experiments inside an isolated namespace. Never deploy a public readiness-control endpoint in a business application. The endpoint only alters readiness; it does not kill the process and does not alter liveness.

### 3.3. Backend Configuration

```yaml
spring:
  application:
    name: inventory
  lifecycle:
    timeout-per-shutdown-phase: 20s

server:
  port: 8080
  shutdown: graceful

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

`/readyz` and `/livez` are probe paths on the application port. Readiness reflects ability to accept traffic, while liveness should not depend on transient API server or shared downstream errors. See [Spring Boot 3.5 Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

## 4. Caller Application

### 4.1. Dependencies

In a Spring Boot application with a compatible Spring Cloud BOM, add:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-loadbalancer</artifactId>
</dependency>
```

The lab selects one client family: Fabric8. Do not add Kubernetes Java Client to create a second DiscoveryClient in the same experiment.

### 4.2. Caller Configuration

```yaml
spring:
  application:
    name: caller
  cloud:
    kubernetes:
      client:
        namespace: sck-failure-lab
      discovery:
        namespaces:
          - sck-failure-lab
        all-namespaces: false
        include-not-ready-addresses: false
        use-endpoint-slices: true
      loadbalancer:
        mode: POD
    loadbalancer:
      cache:
        enabled: false
      retry:
        enabled: false
    discovery:
      client:
        health-indicator:
          enabled: false

server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
        add-additional-paths: true
```

Disabling Spring Cloud LoadBalancer's shared cache removes one variable; this does not mean every internal cache/lister inside the Kubernetes client is removed. Disabling retries at the LoadBalancer layer makes first-attempt errors clearly visible, though it does not assert every HTTP/Kubernetes library has zero retries.

The [DiscoveryClient 3.3 documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html) describes namespaces, instances, and EndpointSlices. LoadBalancer-layer cache/retry settings should be checked separately in [Spring Cloud LoadBalancer 4.3](https://docs.spring.io/spring-cloud-commons/reference/4.3/spring-cloud-commons/loadbalancer.html).

### 4.3. Main Class

```java
package vn.example.caller;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class CallerApplication {
    public static void main(String[] args) {
        SpringApplication.run(CallerApplication.class, args);
    }
}
```

### 4.4. Two HTTP Clients with Distinct Roles

```java
package vn.example.caller;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.web.client.RestTemplate;

@Configuration
public class HttpClients {
    private RestTemplate createClient() {
        SimpleClientHttpRequestFactory factory =
                new SimpleClientHttpRequestFactory();
        factory.setConnectTimeout(1000);
        factory.setReadTimeout(2000);
        return new RestTemplate(factory);
    }

    @Bean("podClient")
    @LoadBalanced
    RestTemplate podClient() {
        return createClient();
    }

    @Bean("dnsClient")
    RestTemplate dnsClient() {
        return createClient();
    }
}
```

These connect/read timeouts bound the HTTP call to the backend. Total request duration can still include discovery, instance selection, and library mechanics; do not interpret the two timeouts as a fixed end-to-end deadline.

### 4.5. Observation and Backend-Call Endpoints

```java
package vn.example.caller;

import java.util.List;
import java.util.Map;

import io.fabric8.kubernetes.client.KubernetesClient;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.client.RestTemplate;

@RestController
public class CallerController {
    private static final String NAMESPACE = "sck-failure-lab";

    private final DiscoveryClient discovery;
    private final KubernetesClient kubernetes;
    private final RestTemplate podClient;
    private final RestTemplate dnsClient;
    private final String callerPod;

    public CallerController(
            DiscoveryClient discovery,
            KubernetesClient kubernetes,
            @Qualifier("podClient") RestTemplate podClient,
            @Qualifier("dnsClient") RestTemplate dnsClient,
            @Value("${POD_NAME:local}") String callerPod) {
        this.discovery = discovery;
        this.kubernetes = kubernetes;
        this.podClient = podClient;
        this.dnsClient = dnsClient;
        this.callerPod = callerPod;
    }

    public record InstanceView(String id, String host, int port) {
    }

    @GetMapping("/lab/instances")
    public List<InstanceView> instances() {
        return discovery.getInstances("inventory").stream()
                .map(instance -> new InstanceView(
                        instance.getInstanceId(),
                        instance.getHost(),
                        instance.getPort()))
                .toList();
    }

    @GetMapping("/lab/api-check")
    public Map<String, Object> apiCheck() {
        long begin = System.nanoTime();
        int count = kubernetes.pods()
                .inNamespace(NAMESPACE)
                .withLabel("app", "inventory")
                .list()
                .getItems()
                .size();
        return Map.of(
                "caller", callerPod,
                "apiReachable", true,
                "podCount", count,
                "elapsedMs", (System.nanoTime() - begin) / 1_000_000);
    }

    @GetMapping("/lab/call/lb")
    public ResponseEntity<?> throughLoadBalancer() {
        return call("pod-lb", podClient, "http://inventory/item");
    }

    @GetMapping("/lab/call/dns")
    public ResponseEntity<?> throughDns() {
        return call(
                "dns-service",
                dnsClient,
                "http://inventory.sck-failure-lab.svc:8080/item");
    }

    private ResponseEntity<?> call(
            String mode, RestTemplate client, String url) {
        long begin = System.nanoTime();
        try {
            Map<?, ?> backend = client.getForObject(url, Map.class);
            return ResponseEntity.ok(Map.of(
                    "mode", mode,
                    "caller", callerPod,
                    "elapsedMs", (System.nanoTime() - begin) / 1_000_000,
                    "backend", backend == null ? Map.of() : backend));
        }
        catch (RuntimeException ex) {
            return ResponseEntity.status(503).body(Map.of(
                    "mode", mode,
                    "caller", callerPod,
                    "elapsedMs", (System.nanoTime() - begin) / 1_000_000,
                    "errorType", ex.getClass().getSimpleName()));
        }
    }
}
```

`/lab/api-check` executes a direct list call rather than reading the cached discovery list. On failure, this endpoint may return an application HTTP error and log an exception; do not treat a single HTTP code as complete diagnosis.

The call endpoints normalize errors on the caller to HTTP 503 while preserving exception type and elapsed time. This is a lab-code convention, not a guarantee that every library defaults to 503 when no instance exists. Never return fake data posing as a real backend result to hide errors.

Build both separate images using your hands-on project workflow; replace the placeholders in the manifest with your built/versioned images.

## 5. Baseline Lab Manifest

Save as `lab.yaml` in your hands-on project. `BUILT_INVENTORY_IMAGE` and `BUILT_CALLER_IMAGE` are placeholders to replace before applying.

```yaml
apiVersion: v1
kind: Namespace
metadata:
  name: sck-failure-lab
---
apiVersion: v1
kind: ServiceAccount
metadata:
  name: caller-discovery
  namespace: sck-failure-lab
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: caller-discovery
  namespace: sck-failure-lab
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
  name: caller-discovery
  namespace: sck-failure-lab
subjects:
  - kind: ServiceAccount
    name: caller-discovery
    namespace: sck-failure-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: caller-discovery
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory
  namespace: sck-failure-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory
  template:
    metadata:
      labels:
        app: inventory
        role: backend
    spec:
      automountServiceAccountToken: false
      terminationGracePeriodSeconds: 40
      containers:
        - name: app
          image: BUILT_INVENTORY_IMAGE
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: POD_UID
              valueFrom:
                fieldRef:
                  fieldPath: metadata.uid
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
---
apiVersion: v1
kind: Service
metadata:
  name: inventory
  namespace: sck-failure-lab
spec:
  selector:
    app: inventory
  ports:
    - name: http
      port: 8080
      targetPort: http
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: caller
  namespace: sck-failure-lab
spec:
  replicas: 1
  selector:
    matchLabels:
      app: caller
  template:
    metadata:
      labels:
        app: caller
        role: caller
    spec:
      serviceAccountName: caller-discovery
      containers:
        - name: app
          image: BUILT_CALLER_IMAGE
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
            - name: KUBERNETES_CONNECTION_TIMEOUT
              value: "1000"
            - name: KUBERNETES_REQUEST_TIMEOUT
              value: "2000"
            - name: KUBERNETES_REQUEST_RETRY_BACKOFFLIMIT
              value: "0"
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            failureThreshold: 24
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 2
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
```

The Role covers the chosen discovery path and the lab's direct Pod read, scoped to this namespace only. The backend needs no token because Pod identity is delivered via the Downward API and it does not call the Kubernetes API.

Fabric8's timeout/retry variables should be verified against the exact version in your dependency tree. The client documentation describes millisecond units and corresponding configuration groups at [Fabric8 Kubernetes Client](https://github.com/fabric8io/kubernetes-client#configuring-the-client). Do not substitute backend timeouts for Kubernetes API timeouts.

## 6. Confirming the Baseline State

Commands use PowerShell:

```powershell
kubectl config current-context
kubectl apply -f .\lab.yaml
kubectl -n sck-failure-lab rollout status deployment/inventory --timeout=180s
kubectl -n sck-failure-lab rollout status deployment/caller --timeout=180s
kubectl -n sck-failure-lab get pods -o wide
kubectl -n sck-failure-lab get endpointslice -l kubernetes.io/service-name=inventory -o yaml
```

Note the exact caller Pod name and a backend Pod name, and record IPs/UIDs for both backends:

```powershell
kubectl -n sck-failure-lab get pods -l app=inventory -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP,RESTARTS:.status.containerStatuses[0].restartCount'
```

In a separate terminal, set the caller name and open port-forward:

```powershell
$callerPod = 'CALLER_POD_NAME'
kubectl -n sck-failure-lab port-forward pod/$callerPod 18080:8080
```

In the control terminal:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/lab/api-check'
Invoke-RestMethod 'http://127.0.0.1:18080/lab/instances'
Invoke-RestMethod 'http://127.0.0.1:18080/lab/call/lb'
Invoke-RestMethod 'http://127.0.0.1:18080/lab/call/dns'
```

Before injecting faults, gather all baseline evidence:

- Both backends are Ready and eligible serving addresses appear in the EndpointSlice.
- `api-check` succeeds using caller's identity.
- The instance list reflects the expected backends.
- Both call paths return a backend along with Pod/UID/bootId.
- No pre-existing RBAC, DNS, or probe errors exist.

An EndpointSlice is a control object describing addresses and conditions such as ready/serving/terminating; do not merely count addresses and assume all are in use. See [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

## 7. Request Sampling Tool

In a terminal not running port-forward, define the function:

```powershell
function Invoke-LabSample {
    param([ValidateSet('lb', 'dns')][string]$Mode)

    $at = (Get-Date).ToUniversalTime().ToString('o')
    $timer = [System.Diagnostics.Stopwatch]::StartNew()
    $code = 200
    $backendPod = ''
    $backendUid = ''
    $errorType = ''

    try {
        $reply = Invoke-RestMethod -Uri "http://127.0.0.1:18080/lab/call/$Mode" -TimeoutSec 8 -ErrorAction Stop
        $backendPod = $reply.backend.pod
        $backendUid = $reply.backend.uid
    }
    catch {
        $code = 0
        if ($null -ne $_.Exception.Response) {
            $code = [int]$_.Exception.Response.StatusCode
        }
        $errorType = $_.Exception.GetType().Name
    }

    $timer.Stop()
    [pscustomobject]@{
        At = $at
        Mode = $Mode
        Code = $code
        Backend = $backendPod
        Uid = $backendUid
        ElapsedMs = $timer.ElapsedMilliseconds
        ClientError = $errorType
    }
}
```

Then start a bounded sampling loop:

```powershell
& {
    for ($i = 0; $i -lt 40; $i++) {
        Invoke-LabSample -Mode lb
        Invoke-LabSample -Mode dns
        Start-Sleep -Milliseconds 500
    }
} | Tee-Object -Variable samples | Format-Table -AutoSize
```

Perform changes in another terminal while sampling. Record the UTC timestamp right before each fault-injection or recovery command:

```powershell
(Get-Date).ToUniversalTime().ToString('o')
```

`Code=0` means the observer client received no usable HTTP response, such as a timeout or port-forward failure. It is not a Kubernetes API or backend status code.

Both paths are called sequentially so timestamps do not overlap; each row has its own timestamp. This script suits learning observation, not load testing or proving SLOs. Do not add retries to the script when measuring first-attempt failures.

Port-forward targets only the fixed caller; from there, caller makes in-cluster calls. If caller itself gets a Pod replacement, reopen port-forward and separate observation-path outages from backend errors.

## 8. Experiment A: Changing the Endpoint Set via Readiness

### 8.1. Removing One Backend from Traffic

Pick a Ready inventory Pod and store its name in `$target`. In a separate terminal:

```powershell
$target = 'CHOSEN_INVENTORY_POD_NAME'
kubectl -n sck-failure-lab port-forward pod/$target 28080:8080
```

In the control terminal, start a sampling run and flip readiness on the exact forwarded Pod:

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:28080/lab/readiness/false'
```

Observe state from the kubectl terminal:

```powershell
kubectl -n sck-failure-lab get pods -l app=inventory -o wide
kubectl -n sck-failure-lab get endpointslice -l kubernetes.io/service-name=inventory -o yaml
```

Wait for kubelet to report the Pod as not Ready. In the EndpointSlice, the address may still exist while its conditions change; distinguish **having an address in the object** from **being eligible to receive traffic**.

Query the observation endpoints again:

```powershell
Invoke-RestMethod 'http://127.0.0.1:18080/lab/instances'
Invoke-RestMethod 'http://127.0.0.1:18080/lab/call/lb'
Invoke-RestMethod 'http://127.0.0.1:18080/lab/call/dns'
Invoke-RestMethod 'http://127.0.0.1:28080/item'
```

### 8.2. Explaining the Results

Expectations to verify:

| Observation Layer | What to Observe |
| --- | --- |
| Pod | Still Running, but target Pod is not Ready |
| UID/bootId | Unchanged by readiness toggle |
| EndpointSlice | Eligible serving endpoints decrease |
| DiscoveryClient | After convergence, omits unready address per lab config |
| New requests | Route to the remaining Ready backend after updates propagate |
| Direct Pod access via port-forward | `/item` can still respond |

Readiness does not shut down the HTTP server and is not a kill command. The Deployment also does not necessarily replace a Pod just because it is not Ready; the lab's liveness probe remains healthy, so kubelet has no reason to restart the container.

Established connections, caches, or network state can make transition non-instantaneous. If a request still reaches that Pod, record the timestamp, call path, and endpoint state instead of immediately concluding readiness failed to work.

Never manually edit controller-managed EndpointSlices to force results. Change Pod state or the controller's input configuration and observe reconciliation.

### 8.3. Restoring Before the Next Round

```powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:28080/lab/readiness/true'
kubectl -n sck-failure-lab get pods -l app=inventory -o wide
kubectl -n sck-failure-lab get endpointslice -l kubernetes.io/service-name=inventory -o yaml
```

Confirm both backends are Ready, discovery matches, and both call paths return to normal. Then stop the backend port-forward if no longer needed.

## 9. Experiment B: Caller Loses Path to Kubernetes API

This simulates **Kubernetes API connection failure from caller**, not breaking the cluster-wide API server. Operator `kubectl` and the control plane continue running to inject, observe, and recover from the fault.

### 9.1. Preparing a Policy Selecting Only Caller

Save the following manifest as `caller-api-cut.yaml` in your hands-on project. Do not apply until you have a clean baseline.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: caller-without-apiserver
  namespace: sck-failure-lab
spec:
  podSelector:
    matchLabels:
      role: caller
  policyTypes:
    - Egress
  egress:
    - ports:
        - protocol: UDP
          port: 53
        - protocol: TCP
          port: 53
    - to:
        - podSelector:
            matchLabels:
              role: backend
      ports:
        - protocol: TCP
          port: 8080
```

The policy permits caller to send DNS on port 53 and HTTP to backend Pods in the same namespace. It adds no egress rule for the Kubernetes API. Backends and the kubectl workstation are outside the selector.

Prerequisites to understand beforehand:

- NetworkPolicy takes effect only when the CNI supports and enforces it.
- Allow rules across policies are additive; another policy might still allow caller to reach the API.
- Effect on already-open connections depends on the implementation.
- Node/hostNetwork traffic and NAT timing can make behavior differ across clusters.

Therefore this method has a **mandatory verification step**, not a guarantee that blocks the API on every cluster. See [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

If your cluster cannot enforce this isolation scope, mark the network test invalid and remove the policy. Use an environment with verified fault-injection mechanisms; do not expand to editing node iptables or stopping the control plane.

### 9.2. Injecting the Fault While Caller Is Active

Before applying:

1. Confirm both backends are Ready and `api-check` succeeds.
2. Call LB/DNS multiple times so the system has exercised discovery/instance selection.
3. Record active cache/retry settings, logs, and the instance list.
4. Keep a terminal ready with the policy deletion command.

Use a short, bounded fault window—for example, at most 30 seconds for the first trial; this is a lab bound, not a general SLO.

```powershell
kubectl apply -f .\caller-api-cut.yaml
```

Then run direct checks:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/api-check' -TimeoutSec 8
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/call/dns' -TimeoutSec 8
```

Read logs of the exact caller Pod:

```powershell
$callerPod = 'CALLER_POD_NAME'
kubectl -n sck-failure-lab logs $callerPod -c app --tail=200
```

Consider the API fault successfully injected only when:

- The direct `api-check` read fails to complete normally, with an expected connection/timeout error.
- The control backend/DNS path still works per the isolation target.
- Caller liveness is not tied to the API condition and there is no probe-induced restart loop.

If DNS/backend also fails, the experiment is blocking more than intended; do not use it to draw conclusions about the API dependency alone.

If `api-check` still succeeds, do not conclude the application "tolerates API loss." The policy may not be enforced, an existing connection may still be open, or topology exceptions may exist. Remove the policy after the fault window and mark the run as lacking evidence.

### 9.3. Observing Discovery and LoadBalancer Behavior

During the fault window, sample both call paths and try:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/instances' -TimeoutSec 8
```

Different outcomes may appear depending on client path and state:

| Outcome | Interpretation |
| --- | --- |
| DNS works, LB fails | Backend serving path works, but discovery/instance selection fails to respond |
| LB still works with old instance set | Cached state is being reused; does not prove the list is fresh |
| Discovery returns empty or throws error | Distinguish zero instances from lookup failure via logs |
| List returns fast but requests fail | Knowing an instance does not mean the backend is reachable |
| Caller remains Ready | Current probes do not verify all business paths; inspect request results |

Do not assume every Fabric8/Kubernetes Java Client shares identical cache behavior during API outages. Disabling the LoadBalancer cache also does not prove every request makes exactly one API call.

An HTTP 500 on `api-check` may come from the application catching a connection exception and returning an error, not proof the Kubernetes API server returned HTTP 500. Cross-check root causes:

| Root Error | Scope |
| --- | --- |
| 401/403 from Kubernetes API | Authentication/authorization; not equivalent to a network error |
| Timeout/connect failure | Connection path down or unresponsive within budget |
| Genuine HTTP 5xx from API | Upstream API/proxy returned an error response |
| HTTP 503 from lab call endpoints | Caller normalized a lookup/selection/backend failure to 503 |

### 9.4. Restoring the API and Confirming Convergence

Do not leave the fault active past the chosen window just to keep reading logs. Delete only the policy:

```powershell
kubectl -n sck-failure-lab delete networkpolicy caller-without-apiserver --ignore-not-found
```

Then check:

```powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/api-check' -TimeoutSec 8
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/instances' -TimeoutSec 8
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/call/lb' -TimeoutSec 8
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/lab/call/dns' -TimeoutSec 8
```

If the client needs to reconnect/relist, allow time per the configured settings and watch logs. Record the time from restoring network access until both the instance list and requests recover.

Do not check only that log errors stopped: the instance list must match current backend state and caller must successfully call the service again.

### 9.5. Distinguishing Warm State from Cold Start

The run above started from an already-running caller. It does not prove caller can cold-start when the API is unreachable.

An extended run can use a separate `caller-cold` Deployment, keeping `role: caller` to match the same policy while using a distinct `app` label/selector that does not overlap the main Deployment. Inject the fault before starting it and observe startup, readiness, discovery, and requests.

The application may fail startup, stall waiting to initialize caches, or become Ready while still unable to perform discovery. Base conclusions on actual observations rather than readiness alone. Do not restart the baseline caller to substitute for a warm-state test, as you would lose the baseline state for comparison.

## 10. Experiment C: Stopping a Backend Pod

Run this after removing the policy and confirming both backends are Ready.

### 10.1. Controlled Termination of One Pod

Pick a specific inventory Pod and record its name, UID, IP, and bootId. Open a watch terminal:

```powershell
kubectl -n sck-failure-lab get pods -l app=inventory -w
```

In another terminal, start LB/DNS sampling. Then delete the selected Pod with normal grace period:

```powershell
$victim = 'INVENTORY_POD_TO_STOP'
kubectl -n sck-failure-lab delete pod $victim --wait=false
```

Do not use `--force --grace-period=0` in this round. The experiment measures graceful termination and Pod replacement, not node power loss or abrupt crashes. Error rates and types must be explicitly recorded in the report.

### 10.2. Observing the Replacement Process

The Deployment/ReplicaSet maintains the desired replica count and creates a new Pod. Watch:

- The old Pod receives a deletion timestamp and begins terminating.
- Endpoint conditions change; do not treat a terminating Pod as a normal Ready endpoint.
- The replacement Pod starts, receives a new UID, and enters service only after passing readiness.
- Discovery/LoadBalancer and the Service path converge onto the current backend set.

See [Pod Lifecycle](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/) and [Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Some transitional requests may fail due to stale addresses or connections to the terminating Pod. Two replicas provide a replacement backend, not an absolute zero-error guarantee.

The new Pod UID must differ from the deleted Pod. IPs can be reused, so comparing IPs alone is insufficient. The new Pod's restart count may be 0; that does not contradict the old Pod having been replaced.

### 10.3. Confirming Round Completion

```powershell
kubectl -n sck-failure-lab get pods -l app=inventory -o wide
kubectl -n sck-failure-lab get endpointslice -l kubernetes.io/service-name=inventory -o yaml
```

Conclude only when:

1. The chosen Pod UID is no longer part of the serving set.
2. The exact desired number of backends are Ready and none are terminating.
3. The current instance list matches the expected endpoint set.
4. Post-convergence sampling shows no errors outside defined criteria.
5. Evidence shows caller is no longer routing to the removed backend, within measurement precision.

A standalone wait or rollout status does not prove all of these, especially when the Deployment template did not change and the ReplicaSet is replacing a deleted Pod.

## 11. Two Extensions to Understand Limits

### 11.1. Zero Backends Remaining

In a separate round after recording the baseline replica count, scale inventory to 0:

```powershell
kubectl -n sck-failure-lab scale deployment/inventory --replicas=0
```

Once endpoints are truly empty, compare LB errors with DNS/Service errors. The lab code generates no fake success fallback. A Service with zero backends does not necessarily return the same HTTP code as caller; failures may happen at the connection layer and be mapped to 503 by caller.

Restore and wait for both backends to become Ready before continuing:

```powershell
kubectl -n sck-failure-lab scale deployment/inventory --replicas=2
kubectl -n sck-failure-lab get pods -l app=inventory -o wide
```

### 11.2. Endpoints Changing While Caller Loses the API

Run this only after all three single-variable experiments are verified. Isolate caller's network access, verify `api-check` fails while the backend path works, and then replace one backend while the control plane continues running.

Compare:

- How did Kubernetes's real EndpointSlice change?
- Did DiscoveryClient return new data, stale data, an empty list, or an error?
- Did caller continue selecting an unusable address?
- Once the network fault is removed, did caller automatically converge onto the new endpoint set?

This tests the limits of relying on cached state. "Still able to reach existing backends during temporary API loss" does not mean "able to keep up with backend replacements during that outage."

Record combined rounds separately and never use their results to infer root causes for single-variable experiments.

## 12. Results Table and Evaluation Criteria

| Experiment | Kubernetes State | DiscoveryClient | LB/DNS Results | Recovery Criteria |
| --- | --- | --- | --- | --- |
| Readiness false | Pod alive but not Ready | Eligible instance set shrinks after convergence | Record targets and transitional errors | Ready true, both backends up |
| API isolated from caller | Backends/control plane still running | Record actual lookup/cache behavior | Compare POD path and DNS | Policy removed, API readable, list current |
| Stop one Pod | Old Pod terminates, new Pod has new UID | Tracks change per client mechanism | Record errors and selected backends | Both backends Ready, old target no longer chosen |
| Zero backends | Eligible endpoint set empty | Empty/error per actual path | No fake success returned | Scale to 2 and verify |
| Combined round | Endpoints change during caller API loss | Test staleness and recovery capability | Identify serving limits | Network and instance list both converge |

A strong report includes:

- Dependency versions, client type, LoadBalancer mode, and actual cache/retry settings.
- Namespace, caller, backend names, Pod UIDs/IPs, and fault/recovery timestamps.
- Proof the fault was scoped properly, especially in the API-loss round.
- Endpoint state, discovery list, and request outcomes at matching timestamps.
- Sample counts, first-attempt errors, latencies, and post-change convergence times.
- Recovery behavior, rather than describing only the failure window.
- Limitations: existing connections, small sample size, CNI/topology, observer timeouts, and warm vs. cold differences.

You can set an illustrative convergence budget for a test cluster, such as verifying full recovery within 60 seconds after restoration. That threshold must be chosen upfront and replaced with real system requirements in practice. If network isolation evidence is missing, mark the test invalid rather than recording PASS.

Convergence is not a single signal. API errors clearing, a fresh instance list, and successful business requests are three observations to cross-check together.

## 13. Diagnosing Unexpected Results

| Symptom | What to Check First |
| --- | --- |
| Baseline API check fails with 403 | Role/RoleBinding and ServiceAccount before injecting network faults |
| EndpointSlice lists address yet it is not selected | `ready`/`serving`/`terminating` conditions and client selection criteria |
| Readiness false yet Pod never restarts | May be completely expected because liveness remains healthy |
| Policy applied yet API remains reachable | CNI enforcement, other allow policies, existing connections, node/hostNetwork |
| API cut breaks DNS/backend as well | Overly broad isolation scope or NAT/CNI interaction |
| List looks right yet requests fail | Actual IP, port, connectivity, and observation timestamp |
| Requests still hit unready Pod | Reused connections, convergence window, or `include-not-ready` config |
| Caller crash-loops during API outage | Probes/liveness mistakenly wired to external dependency |
| API restored yet instances stay stale | Reconnect/relist behavior, cache layers, and convergence delay |
| Errors persist after backend deletion | Stale endpoints, caller selecting wrong target, or replacement Pod not Ready |
| All observations fail simultaneously | Check port-forward/caller before assuming the whole cluster broke |

Do not raise retries to hide errors before understanding the root cause. Retries may help bounded read requests, yet add load and do not make stale discovery data fresher. For writes, you must also evaluate idempotency and duplicate-execution risks.

To optimize afterward, change one variable per round: cache, timeout, retry, or call-path strategy. Reuse the same scenario and sampling script to compare rather than changing everything at once.

## 14. Cleanup and Deriving Deployment Decisions

First remove any remaining fault policy:

```powershell
kubectl -n sck-failure-lab delete networkpolicy caller-without-apiserver --ignore-not-found
kubectl -n sck-failure-lab get deployment,pod,service,networkpolicy
```

Stop port-forward sessions. If the namespace was created solely for this exercise and holds no resources to keep, clean up with:

```powershell
kubectl delete namespace sck-failure-lab
```

If sharing a namespace, delete only resources created for this lesson according to your environment's workflow.

Deployment decisions should follow your evidence: which applications truly need DiscoveryClient/POD LoadBalancer, which are well-served by Service DNS, whether endpoint convergence times are acceptable, and what policy applies when the API is unreachable. The lesson is complete when you can explain the path **Pod/endpoint → instance list → target selection → request outcome**, while proving the system returns to normal after every fault.
