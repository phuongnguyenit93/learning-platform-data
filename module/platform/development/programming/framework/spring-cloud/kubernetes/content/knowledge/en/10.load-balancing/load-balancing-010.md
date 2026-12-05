# Observing Which Replicas Receive Requests to Verify Distribution

## Goal of the observation

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, what needs to be proved is which replicas of a Spring application running on Kubernetes actually receive requests. Three Running Pods and multiple HTTP 200 responses are not enough to conclude all three Pods are receiving traffic.

After this lesson, you will be able to:

- Attach the handling Pod's identity to application responses and logs.
- Send a batch of requests with correlation IDs through the exact client using Spring Cloud LoadBalancer.
- Tally responses per Pod while also recording errors and missing data.
- Explain results based on the request path, Ready state, retries, and timing of replica set changes.

This lab uses DiscoveryClient and Spring Cloud LoadBalancer. ConfigMap, Secret, and Configuration Watcher are not prerequisites for observing replicas; enable only the Kubernetes features the application truly needs. The relevant RBAC here is read permission for discovery metadata on the calling application.

## 1. Identify which layer distributes requests

Two paths must be distinguished:

| Path | Component deciding next target | What can be concluded from responses |
| --- | --- | --- |
| `@LoadBalanced` client, `POD` mode | Spring Cloud LoadBalancer selects an instance supplied by DiscoveryClient | Which Pod actually answered after caller-side selection |
| Client routing via Kubernetes Service, including `SERVICE` mode | Kubernetes Service and downstream networking route to endpoints | Which Pod actually answered along the Service path |

In `POD` mode, Spring Cloud Kubernetes looks up instances by service ID. In `SERVICE` mode, the call target is built from Service and namespace. Declare the mode explicitly when running experiments. See [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Diagram for the main test run in this lesson:

```mermaid
flowchart LR
    T[Request sender] --> C[probe-client: /probe]
    C --> L[LoadBalancer WebClient - POD]
    D[DiscoveryClient] -. instance list .-> L
    K[Kubernetes API] -. discovery data .-> D
    L --> A[replica-echo - Pod A]
    L --> B[replica-echo - Pod B]
    L --> E[replica-echo - Pod C]
```

Discovery arrows represent metadata flow, not HTTP payload forwarding for each request.

If you call `http://replica-echo:8080/whoami` directly with a regular HTTP client inside the cluster, you are testing the Service/DNS path. If you call that address with a LoadBalancer-attached WebClient in `POD` mode, the name `replica-echo` serves as the service ID for instance selection. The same URL string can traverse different mechanisms depending on client configuration.

## 2. Preparing an explainable test run

Assume a lab namespace `lb-lab`, target application `replica-echo`, and caller application `probe-client`.

| Component | Initial test run condition |
| --- | --- |
| Backend | Three Pods running the same app version, all Ready, label `app=replica-echo` |
| Caller | One `probe-client` Pod using one reused LoadBalancer-enabled WebClient |
| Service | Name `replica-echo`, port 8080, selector matching backend Pods |
| Discovery | Sees the proper namespace and backend instance set |
| Traffic | Sent sequentially, with no background load hitting the same endpoint |
| Retry | Retries disabled during the baseline measurement |
| Infrastructure | No rollouts or replica changes during the measurement window; note any proxies or service meshes |

The Java snippets below assume a Spring Boot project on Java 17+ and a compatible Spring Cloud release train. These are components added to two existing Spring Boot applications that already have entry classes; there is no need to change library versions just to run this observation.

Commands in this lesson target a lab environment where the applications are deployed. Container images must include the illustrative code before running measurements. Adjust namespace, Deployment, or label names if your environment uses different names.

## 3. Having the backend self-report the handling Pod

### 3.1. Injecting identity from the Downward API

In the backend Deployment's container, add the following environment variables:

~~~yaml
spec:
  replicas: 3
  template:
    metadata:
      labels:
        app: replica-echo
    spec:
      containers:
        - name: app
          # Keep the application image already built and published for the lab environment.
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
            - name: POD_NAMESPACE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.namespace
~~~

This is a configuration snippet to merge into an existing Deployment, not a complete Deployment manifest. Preserve required fields such as image and workload selector.

The Downward API injects the Pod's own name, UID, and namespace into the container without requiring the backend to call the Kubernetes API for those values. See [Downward API](https://kubernetes.io/docs/concepts/workloads/pods/downward-api/).

Pod name is easy to read in summary tables. Pod UID uniquely identifies the Pod object, even if a name is reused after an old Pod is replaced. Container restarts within the same Pod retain the same Pod UID; to distinguish individual process restarts, add a separate startup identifier.

### 3.2. Returning identity in JSON, headers, and logs

In a backend app with the Web or WebFlux starter, place the following controller in a package scanned by Spring Boot:

~~~java
package example.echo;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class WhoAmIController {
    private static final Logger log =
            LoggerFactory.getLogger(WhoAmIController.class);

    private final String podName;
    private final String podUid;
    private final String namespace;

    public WhoAmIController(
            @Value("${POD_NAME:local}") String podName,
            @Value("${POD_UID:local}") String podUid,
            @Value("${POD_NAMESPACE:local}") String namespace) {
        this.podName = podName;
        this.podUid = podUid;
        this.namespace = namespace;
    }

    @GetMapping("/whoami")
    public ResponseEntity<ReplicaReply> whoami(
            @RequestHeader("X-Request-Id") String requestId) {
        log.info("replica_probe requestId={} pod={} uid={}",
                requestId, podName, podUid);

        return ResponseEntity.ok()
                .header("X-Served-By", podName)
                .header("X-Request-Id", requestId)
                .body(new ReplicaReply(requestId, podName,
                        podUid, namespace));
    }

    public record ReplicaReply(
            String requestId,
            String podName,
            String podUid,
            String namespace) {
    }
}
~~~

An illustrative response:

~~~json
{
  "requestId": "lb-run01-001",
  "podName": "replica-echo-7b96c76c5c-q2m8v",
  "podUid": "80484e89-1bc5-4e5b-b602-31a66ab9eb74",
  "namespace": "lb-lab"
}
~~~

The name and UID values above are illustrative only. In the cluster, if you receive `local`, inspect environment variable injection and the running image before collecting statistics.

Request ID links a single call from the sender to the backend response and logs. It is not a Pod identifier. The lab generates safe, unique IDs per run; when adapting this pattern into real applications, validate incoming ID formats and avoid logging sensitive data.

Do not use the observation endpoint as a readiness probe, because health checks will pollute log counts. Keep the application's health endpoint separate.

### 3.3. Service targeting the right backends

Corresponding Service in the lab namespace:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: replica-echo
  namespace: lb-lab
spec:
  selector:
    app: replica-echo
  sessionAffinity: None
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

`sessionAffinity: None` is appropriate so Service-path tests do not intentionally pin by client IP. This setting does not govern direct Pod selection by Spring Cloud LoadBalancer in `POD` mode.

## 4. Sending through the proper LoadBalancer-enabled WebClient

### 4.1. Caller-side dependencies and configuration

In the caller project, include the following dependencies with a compatible project Spring Cloud BOM. This example chooses the Kubernetes Java Client; do not add Fabric8 alongside it for the same role.

~~~xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-webflux</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-client-loadbalancer</artifactId>
</dependency>
~~~

The Kubernetes Client starter provides discovery; the LoadBalancer starter integrates target selection with Spring Cloud LoadBalancer. Client choices are described in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Configuration for the caller running in-cluster:

~~~properties
spring.application.name=probe-client
spring.cloud.kubernetes.discovery.all-namespaces=false
spring.cloud.kubernetes.discovery.namespaces[0]=lb-lab
spring.cloud.kubernetes.loadbalancer.mode=POD
spring.cloud.loadbalancer.retry.enabled=false
~~~

Do not add retries in WebClient, gateway, or service mesh during the baseline run. If retry layers are active, account for them when interpreting results.

Declare the builder in the caller application:

~~~java
package example.probe;

import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.reactive.function.client.WebClient;

@Configuration
@EnableDiscoveryClient
public class ClientConfiguration {
    @Bean
    @LoadBalanced
    public WebClient.Builder loadBalancedWebClientBuilder() {
        return WebClient.builder();
    }
}
~~~

Caller endpoint accepting requests, forwarding the request ID, and returning backend responses:

~~~java
package example.probe;

import java.time.Duration;
import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RequestHeader;
import org.springframework.web.bind.annotation.RestController;
import org.springframework.web.reactive.function.client.WebClient;
import reactor.core.publisher.Mono;

@RestController
public class ProbeController {
    private final WebClient client;

    public ProbeController(@LoadBalanced WebClient.Builder builder) {
        this.client = builder.build();
    }

    @GetMapping("/probe")
    public Mono<ResponseEntity<String>> probe(
            @RequestHeader("X-Request-Id") String requestId) {
        return client.get()
                .uri("http://replica-echo:8080/whoami")
                .header("X-Request-Id", requestId)
                .exchangeToMono(response -> response.toEntity(String.class))
                .timeout(Duration.ofSeconds(3));
    }
}
~~~

Each call to `/probe` issues one HTTP call to the backend when retries are off. The builder carries `@LoadBalanced`; a standalone WebClient created via `WebClient.create()` will not automatically receive that bean's LoadBalancer configuration.

Spring Cloud LoadBalancer handles instance selection and defaults to `RoundRobinLoadBalancer` unless configured otherwise. Retries and caching are also factors to record when reading results. See [Spring Cloud LoadBalancer](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

### 4.2. Checking permissions and network paths

The caller must use a ServiceAccount with a Role/RoleBinding in the discovery namespace. Exact permissions depend on the implementation and discovery configuration; typically read access is needed for Services, Pods, and the endpoint resource the client uses. When using EndpointSlice, permissions reside in the `discovery.k8s.io` API group.

Example permission checks run from an operator account with impersonation privileges:

~~~powershell
kubectl auth can-i list services -n lb-lab --as=system:serviceaccount:lb-lab:probe-client
kubectl auth can-i watch endpoints -n lb-lab --as=system:serviceaccount:lb-lab:probe-client
kubectl auth can-i list endpointslices.discovery.k8s.io -n lb-lab --as=system:serviceaccount:lb-lab:probe-client
~~~

These commands only illustrate checking individual permissions; a single `yes` does not prove all required permissions are present. If the command itself is denied impersonation, that is not a conclusion about the caller's permissions. Cross-check resources and verbs reported as `Forbidden` in application logs and grant precisely scoped permissions. Secret read permissions or cluster-admin rights are unnecessary for returning replica identity.

In `POD` mode, NetworkPolicy must permit the caller to reach the backend port at Pod IPs. Resolving a Service name alone does not prove direct Pod reachability is open.

## 5. Lock down the Pod set before measuring

Run in the lab terminal:

~~~powershell
kubectl -n lb-lab rollout status deployment/replica-echo
kubectl -n lb-lab rollout status deployment/probe-client
kubectl -n lb-lab get pods -l app=replica-echo -o wide
kubectl -n lb-lab get pods -l app=replica-echo -o custom-columns='NAME:.metadata.name,UID:.metadata.uid,IP:.status.podIP'
kubectl -n lb-lab get service replica-echo -o yaml
kubectl -n lb-lab get endpointslices -l kubernetes.io/service-name=replica-echo -o yaml
~~~

Record the three Pod names and UIDs, start time, LoadBalancer mode, caller count, and application versions. Verify the Service selector, endpoint addresses, and endpoint Ready status. Reconcile the Deployment's Pod set, the Service's endpoint set, and the instance set seen by the caller rather than merely counting desired `replicas`. Steps for inspecting selectors and endpoints are in [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

If the caller uses a different endpoint mechanism, inspect the corresponding resource watched by that client version as well. Seeing a valid EndpointSlice in Kubernetes does not prove the caller's discovery cache is updated.

To send from a local workstation, open a separate terminal:

~~~powershell
kubectl -n lb-lab port-forward deployment/probe-client 18080:8080
~~~

This port-forward fixes the entry point at the caller so you observe the caller's backend selections. **Do not port-forward into the backend Deployment or Service and use those results to claim LoadBalancer distributes traffic across backends.** Port-forwarding to a Service still picks one Pod to forward to, not a standard ClusterIP Service test.

## 6. Sending 300 requests and preserving error records

Run the following PowerShell in a second terminal. Change `$probeRun` for each test run. The script keeps results in memory only; no statistics file is needed.

~~~powershell
$probeRun = 'lb-run01'
$probeTotal = 300
$probeUrl = 'http://localhost:18080/probe'

# Warm up separately; do not include in the measurement sample.
1..6 | ForEach-Object {
    $warmId = '{0}-warm-{1:D3}' -f $probeRun, $_
    try {
        $null = Invoke-RestMethod -Method Get -Uri $probeUrl `
            -Headers @{ 'X-Request-Id' = $warmId } -TimeoutSec 5
    } catch {
        Write-Warning ('Warm-up did not succeed: {0}' -f $warmId)
    }
}

$probeRows = @(foreach ($index in 1..$probeTotal) {
    $requestId = '{0}-{1:D3}' -f $probeRun, $index
    $watch = [System.Diagnostics.Stopwatch]::StartNew()
    try {
        $reply = Invoke-RestMethod -Method Get -Uri $probeUrl `
            -Headers @{ 'X-Request-Id' = $requestId } -TimeoutSec 5

        if ($reply.requestId -ne $requestId) {
            throw 'Request ID in response does not match.'
        }
        if ([string]::IsNullOrWhiteSpace([string]$reply.podName) -or
            [string]::IsNullOrWhiteSpace([string]$reply.podUid) -or
            $reply.podName -eq 'local' -or $reply.podUid -eq 'local') {
            throw 'Response lacks valid cluster Pod identity.'
        }
        if ($reply.namespace -ne 'lb-lab') {
            throw 'Response belongs to a namespace outside the test.'
        }

        $watch.Stop()
        [pscustomobject]@{
            RequestId = $requestId
            PodName = [string]$reply.podName
            PodUid = [string]$reply.podUid
            Success = $true
            LatencyMs = $watch.ElapsedMilliseconds
            Error = ''
        }
    } catch {
        $watch.Stop()
        [pscustomobject]@{
            RequestId = $requestId
            PodName = ''
            PodUid = ''
            Success = $false
            LatencyMs = $watch.ElapsedMilliseconds
            Error = $_.Exception.Message
        }
    }
})

$probeGood = @($probeRows | Where-Object { $_.Success })
$probeBad = @($probeRows | Where-Object { -not $_.Success })

$probeRows | Select-Object -First 12 | Format-Table

$probeDistribution = @($probeGood |
    Group-Object -Property PodUid |
    ForEach-Object {
        [pscustomobject]@{
            PodName = $_.Group[0].PodName
            PodUid = $_.Name
            Responses = $_.Count
            PercentOfSuccess = [math]::Round(
                100.0 * $_.Count / $probeGood.Count, 2)
        }
    } |
    Sort-Object -Property PodName)

$probeDistribution | Format-Table -AutoSize
[pscustomobject]@{
    Sent = $probeTotal
    SuccessfulResponses = $probeGood.Count
    FailedOrInvalid = $probeBad.Count
    ObservedPods = $probeDistribution.Count
} | Format-List

$probeBad | Select-Object -First 10 | Format-Table -AutoSize
~~~

`Invoke-RestMethod` routes HTTP or invocation errors into the `catch` branch. Responses lacking identity or with mismatched request IDs are also recorded as error samples rather than silently skipped. The warm-up batch uses distinct IDs so it does not mix into the 300 main requests.

If every request fails, the distribution table is empty; there is no division by zero because there are no success groups to compute over. Fix the errors before analyzing load balancing.

This sample counts **valid responses received by the sender**. It does not capture every execution on the backend: a backend might finish processing while the response is lost or the caller times out. Logs remain necessary for cross-checking errors.

## 7. Reading results under the test assumptions

Illustrative example of a steady run:

| Pod | Valid responses | Share of 300 responses |
| --- | ---: | ---: |
| replica-echo-…-q2m8v | 100 | 33.33% |
| replica-echo-…-r6n4b | 100 | 33.33% |
| replica-echo-…-t9k7p | 100 | 33.33% |

These are illustrative numbers, not pre-measured cluster output. Always compare observed UIDs against pre- and post-test Pod snapshots; seeing any three names is not enough to confirm they are the three expected replicas.

Let `N_ok` be the number of valid responses and `n_i` be the response count for Pod i:

~~~text
Response share of Pod i = n_i / N_ok × 100%
Total valid responses + total error samples = total requests sent
~~~

With three fixed instances, one caller, and no background load, retries, instance filters, or custom algorithms, round-robin output should show alternating selection; across 300 successful selections, you expect roughly 100 per instance. Do not assume which Pod is selected first.

Do not treat the illustrative table as a universal guarantee for every call path. Random algorithms exhibit statistical variance; multiple callers keep independent selection state; proxies, routing policies, errors, and membership changes can make response counts diverge from selection counts. If controlled round-robin skews heavily, investigate the cause rather than dismissing it as randomness.

Separate three conclusion tiers:

1. **Distribution occurred:** multiple UIDs from the expected backend set answered.
2. **Full coverage:** every expected UID during the steady window answered; an absent Pod must be counted as 0 when reconciling.
3. **Policy match:** ratios, selection sequence, and errors match the algorithm and recorded test conditions.

Three Pods receiving equal request counts does not prove equal CPU, processing time, or active task count. To assess resource load, also measure response times, concurrency, and per-Pod resource usage.

## 8. Cross-checking request IDs with backend logs

After the run, inspect logs across all backend Pods:

~~~powershell
kubectl -n lb-lab logs -l app=replica-echo --all-containers=true --prefix=true --tail=-1 --max-log-requests=10 --since=15m
~~~

Pick a specific request ID to verify the path:

~~~powershell
kubectl -n lb-lab logs -l app=replica-echo --all-containers=true --prefix=true --tail=-1 --max-log-requests=10 --since=15m |
    Select-String -SimpleMatch 'requestId=lb-run01-001 '
~~~

An illustrative log line:

~~~text
replica_probe requestId=lb-run01-001 pod=replica-echo-7b96c76c5c-q2m8v uid=80484e89-1bc5-4e5b-b602-31a66ab9eb74
~~~

A log line emitted before returning the response proves the handler reached the log statement; it does not prove the sender received the response. Cross-check the same request ID, Pod UID, and sender-side outcome.

If the same ID appears multiple times, check retries or client resubmissions before concluding a request was duplicated. When aggregating logs, filter strictly to IDs from the run and exclude `warm` IDs; health endpoints, background load, and other runs do not belong in this 300-request sample.

`--since` covers only the specified window. Deleted Pods or restarted containers can leave current logs incomplete; longer investigations require centralized logging and Pod metadata. Do not infer the backend never processed a request just because one log query missed the ID.

## 9. When only one replica responds

| Symptom | Check next | Direction of explanation |
| --- | --- | --- |
| Only one UID, yet port-forwarded to backend | Check target of the port-forward command | Test run was pinned to one backend |
| Three Running Pods yet only one Ready endpoint | Readiness, selector, EndpointSlice | Existing Pod count differs from eligible target count |
| Three valid endpoints yet caller reports no instances | Namespace, discovery filters, RBAC, sync logs | Caller lacks the same view as the Kubernetes API |
| HTTP succeeds yet always returns `local` | Environment variables and backend image | Missing identity data for measurement |
| Using manually constructed WebClient and seeing skew | Injected bean, qualifier, active mode | Call is not proven to traverse Spring Cloud LoadBalancer |
| Skew when going through Service | Session affinity, reused connections, proxy or mesh | Behavior belongs to Service network path and proxy chain |
| One UID disappears mid-run | Rollout, scale, readiness, network error, discovery cache | Measurement window no longer had a fixed backend set |
| Logs show multiple lines for same ID | Per-layer retries, resubmissions | Executions may exceed logical request count |

A Kubernetes Service can maintain client-IP session affinity when `ClientIP` is configured. In addition, on the Service path, multiple HTTP requests can reuse one connection already mapped to an endpoint. Thus you cannot demand every HTTP request over the same connection pick a new Pod. Details depend on the active networking and proxy mechanisms. See [Virtual IPs and Service Proxies](https://kubernetes.io/docs/reference/networking/virtual-ips/).

In `POD` mode, application-side LoadBalancer selects an instance for the call before connecting to the target address. Connection pools do not collapse three selected Pod addresses into a single Pod address. Check the actual instance list and client bean before blaming every skew on keep-alive.

## 10. Controlled expansion after a steady baseline run

Change only one factor per run and use a new request ID prefix:

- **Scale backend from three to four replicas:** wait for the new Pod to become Ready, verify endpoints and let discovery sync, then run a fresh measurement window. The new UID should appear in the new sample; do not merge pre- and post-scale windows to demand a 25% share across combined data.
- **Test `SERVICE` mode:** redeploy the caller with the corresponding config and re-measure, noting Service policies and connections. Do not treat `POD` mode's strict alternation as a mandatory standard for this run.
- **Scale callers to multiple replicas:** drop the single-caller assumption and include caller identity in logs or observation data. A single port-forward session still targets one selected caller Pod, so it does not exercise multi-caller load on its own.
- **Observe a backend leaving Ready:** run only in a controlled lab; track when endpoints, discovery, and responses change. Retain transition-window errors for evaluation rather than stripping them from results.

ConfigMap or Configuration Watcher can serve other configuration-update lessons in this module. For this measurement, know which config is actually effective at the caller; editing a config source does not mean the LoadBalancer mode changed inside a running process.

## 11. Completion criteria for the lab

A verification record sufficient for someone else to audit should contain:

- Namespace, service ID, `POD` or `SERVICE` mode, any custom algorithm, caller count, and measurement timestamp.
- Expected Pod name/UID set with Ready states at the start and end of the measurement window.
- Total requests sent, total valid responses, total errors, and response counts per UID, including expected UIDs with a count of 0.
- At least one request ID correlated between sender data and the matching backend's logs.
- Conclusion level explained: whether distribution occurred, full coverage was achieved, and behavior matched policy under recorded conditions.

Observation data is valuable when you can point to **which request reached which Pod, via which target-selection mechanism, and within what condition window**. That provides the basis to decide whether Spring Cloud LoadBalancer is necessary for the application's call path or whether Kubernetes Service mechanics already satisfy deployment requirements.
