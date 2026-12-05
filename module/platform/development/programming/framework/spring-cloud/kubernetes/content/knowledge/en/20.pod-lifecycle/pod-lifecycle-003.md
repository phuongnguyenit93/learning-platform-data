# Readiness and When a Pod Is Added to the Endpoint Set

In the **Pod Lifecycle** chapter of **SPRING_CLOUD_KUBERNETES**, readiness answers the question: should a Pod receive additional traffic through the Service's routing mechanism right now? This is a different question from whether the container is running, the HTTP port is open, or the Pod object exists in the Kubernetes API.

A Pod may already appear in an **EndpointSlice** while its corresponding endpoint still carries `ready: false`. After the Pod transitions to Ready, the controller updates the EndpointSlice and routing components still have to pick up that change. Therefore, "having an address in an EndpointSlice," "being marked ready," and "receiving requests through the Service" are three milestones that must be kept distinct.

This lesson uses a catalog service with two replicas to observe those milestones. The illustrative application uses Java 17 and Spring Boot 3.5.x; the Kubernetes side uses `discovery.k8s.io/v1` EndpointSlice and a ClusterIP Service with a selector. When applying this to another project, choose Spring Boot and Spring Cloud versions compatible with your project's BOM.

## 1. Two Different Meanings of "Added to the Endpoint Set"

When someone says "an unready Pod is not in the endpoints yet," clarify which set they mean:

| Observed Set | Can It Contain an Unready Pod? | Meaning |
| --- | --- | --- |
| Pods matching the Service selector | Yes | This is label-based selection |
| Addresses listed in an EndpointSlice | Yes | An endpoint carries an address and associated conditions |
| Backends eligible for normal traffic | Typically excludes unready endpoints | Routers also evaluate conditions and traffic policies |
| Instance list held by a client | Depends on discovery, filters, and caching | May not yet reflect the latest change |

For a Service with a selector, the control plane manages EndpointSlices describing the matching backends. The selector does not turn into "labels plus health check results"; readiness is represented by the endpoint's conditions. [Kubernetes Services and selectors](https://kubernetes.io/docs/concepts/services-networking/service/#defining-a-service).

Example of an address already listed but not yet eligible for traffic:

~~~yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-service-example
  namespace: readiness-lab
  labels:
    kubernetes.io/service-name: catalog-service
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - "10.244.1.20"
    targetRef:
      kind: Pod
      namespace: readiness-lab
      name: catalog-service-example-pod
    conditions:
      ready: false
      serving: false
      terminating: false
~~~

This is an illustration for reading the data structure, not a manifest to apply yourself. In the lab, EndpointSlices are managed by Kubernetes; do not edit them manually to force a Pod into the traffic path.

Key conditions include:

- `ready`: signal that the endpoint is eligible to receive traffic under normal usage.
- `serving`: serving capability; for Pod-backed endpoints, tied to the Pod's Ready status.
- `terminating`: the endpoint is in the process of terminating.

Normally, `ready` reflects being serving and not terminating. An exception exists when the Service sets `publishNotReadyAddresses`. [EndpointSlice conditions](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

If a condition field is absent, do not assume every field defaults to false: the API specifies that missing `ready` and `serving` values default to true, while `terminating` defaults to false. When diagnosing, follow the API contract rather than only checking whether a field is present. [EndpointConditions API](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/#EndpointConditions).

## 2. From Application Readiness to Actual Traffic

A typical flow involves multiple independent actors:

~~~mermaid
sequenceDiagram
    participant App as Spring Application
    participant Kubelet as Kubelet
    participant API as Kubernetes API
    participant Controller as EndpointSlice controller
    participant Router as Routing component
    participant Caller as Client

    App->>App: Complete required initialization
    Kubelet->>App: GET readiness endpoint
    App-->>Kubelet: HTTP success
    Kubelet->>API: Update Pod Ready
    API-->>Controller: Pod status change
    Controller->>API: Update endpoint conditions
    API-->>Router: EndpointSlice change
    Router->>Router: Update selectable backends
    Caller->>Router: Connect to Service
    Router->>App: Select Pod as backend
~~~

The diagram illustrates a successful path; it does not promise that every consumer updates at the exact same instant or that the very next request is guaranteed to pick the new Pod.

### Milestones to Record

| Milestone | What Just Happened? | What Cannot Be Inferred Yet |
| --- | --- | --- |
| Container Running | The process has started | The application has finished loading required data |
| HTTP server listening | The port accepts connections | The Pod is Ready |
| Readiness HTTP succeeds | The application returned success for a probe | The kubelet has published the updated status |
| Pod Ready=True | Pod status reflects readiness conditions | Every EndpointSlice and proxy has updated |
| Endpoint eligible | The control plane published a usable backend | Every client has evicted stale caches |
| Request reaches Pod | One live call path selected the Pod | All call paths in the system have converged |

Pod Ready can also depend on other containers and `readinessGates`. If a custom gate has not been updated or is not True yet, a passing probe in the application container is not enough for the Pod to be Ready. Inspect Pod conditions rather than looking only at the `STATUS=Running` column. [Pod readiness and readiness gates](https://kubernetes.io/docs/concepts/workloads/pods/pod-lifecycle/#pod-readiness).

### Why There Is No Single Instantaneous Moment

Latency can be broken down to plan observations:

~~~text
Time until Pod becomes eligible to receive traffic
≈ application initialization time
+ probe wait and execution time
+ Pod status update time
+ EndpointSlice update time
+ consumer backend update time.
~~~

If a client maintains its own list of Pod IPs, you must also account for that client's cache and refresh mechanism. This formula is a way to analyze causes, not a latency bound guaranteed by Kubernetes.

Similarly, when readiness breaks, it takes time to detect enough failures and propagate the change across layers. A single state change inside Spring does not mean every caller immediately stops sending requests.

## 3. Readiness, Liveness, and Startup Answer Three Different Questions

| Probe | Question | Action When Failures Reach Threshold |
| --- | --- | --- |
| Readiness | Should more traffic be sent to this container/Pod? | Marks container unready; affects Pod condition and backend selection |
| Liveness | Does the process need to be restarted to recover? | Kubelet handles restarting the container per configuration |
| Startup | Has the initial startup phase completed? | If exceeded, the container is treated as a failed startup |

When a startup probe is configured, liveness and readiness probes wait for the startup probe to succeed. A readiness failure does not restart the container on its own. Without a readiness probe, Kubernetes has no measure of business readiness from the endpoint you intend to expose. [Roles of the three probe types](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

An application that loses connectivity to a required data source may be temporarily unready while the JVM itself is still healthy. Putting that condition into liveness easily turns a dependency outage into mass replica restarts.

Conversely, a TCP probe only proves the port can be opened; it does not prove caches are ready or the primary processing path works. Readiness should express the application's own ability to serve, with low check overhead and a bounded response time.

### Do Not Use a Fixed Delay as a Business Condition

`initialDelaySeconds: 30` only postpones when probing begins. It does not prove that data loading finished after 30 seconds.

One deployment may take 15 seconds to start, while another takes 45 seconds due to resource or data changes. A better approach is:

- Have the application keep itself unready while mandatory initialization is still incomplete.
- Use a startup probe to provide a bounded startup budget.
- Have the readiness probe check the actual condition instead of waiting for a timer and defaulting to success.

## 4. Representing Readiness in Spring Boot

The sample application only needs Web and Actuator. It does not need Kubernetes API permissions for the kubelet to run readiness probes or for the EndpointSlice controller to watch the Pod.

Here are the dependencies in a project whose Spring Boot version is managed by a parent or BOM:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-web</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

Application `application.yml` configuration:

~~~yaml
spring:
  application:
    name: catalog-service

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
~~~

The two paths used in this lesson are:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

Spring Boot uses availability state to power the corresponding health groups. In this sample, Actuator and the business API share port 8080. If a project moves management to a separate port, a passing probe on the management port does not prove the main web server can accept connections. You can set `management.endpoint.health.probes.add-additional-paths=true` to serve `/livez` and `/readyz` on the main port and configure probes accordingly. [Spring Boot Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 4.1. Main Application

Each class below lives in its own Java file within the `example.readiness` package.

~~~java
package example.readiness;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;

@SpringBootApplication
public class CatalogApplication {

    public static void main(String[] args) {
        SpringApplication.run(CatalogApplication.class, args);
    }
}
~~~

### 4.2. Simulating Initialization Before Readiness

Under the `readiness-lab` profile, add a runner that holds the initialization phase for 20 seconds:

~~~java
package example.readiness;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Profile("readiness-lab")
@Configuration(proxyBeanMethods = false)
public class ReadinessLabConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(ReadinessLabConfiguration.class);

    @Bean
    ApplicationRunner simulateCatalogWarmup() {
        return args -> {
            log.info("WARMUP_STARTED");
            Thread.sleep(20_000);
            log.info("WARMUP_COMPLETED");
        };
    }
}
~~~

`Thread.sleep` only creates an observation window long enough for the lab. In real business logic, replace it with the required data-loading step, complete with bounded timeouts and explicit failure handling.

Spring Boot marks the application ready after application runners and command-line runners complete. Therefore, a synchronous runner works well to demonstrate mandatory work before readiness. If you offload that work to the background and let the runner return immediately, you must reflect the incomplete initialization in readiness yourself; Boot does not automatically know whether background tasks have finished. [SpringApplication: readiness and runners](https://docs.spring.io/spring-boot/3.5/reference/features/spring-application.html#features.spring-application.application-availability.readiness).

### 4.3. Controlling State to Observe Endpoint Removal

The controller below exists only in the lab profile. `/who` returns the Pod handling the request; `POST /lab/readiness` lets you flip the state to observe the propagation sequence.

~~~java
package example.readiness;

import java.util.Map;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.beans.factory.annotation.Value;
import org.springframework.boot.availability.ApplicationAvailability;
import org.springframework.boot.availability.AvailabilityChangeEvent;
import org.springframework.boot.availability.ReadinessState;
import org.springframework.context.ApplicationContext;
import org.springframework.context.annotation.Profile;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestParam;
import org.springframework.web.bind.annotation.RestController;

@Profile("readiness-lab")
@RestController
public class ReadinessLabController {

    private static final Logger log =
            LoggerFactory.getLogger(ReadinessLabController.class);

    private final ApplicationContext context;
    private final ApplicationAvailability availability;
    private final String podName;

    public ReadinessLabController(
            ApplicationContext context,
            ApplicationAvailability availability,
            @Value("${POD_NAME:local}") String podName) {
        this.context = context;
        this.availability = availability;
        this.podName = podName;
    }

    @GetMapping("/who")
    public Map<String, String> who() {
        log.info("WHO_REQUEST pod={}", podName);
        return Map.of(
                "pod", podName,
                "readiness", availability.getReadinessState().name());
    }

    @PostMapping("/lab/readiness")
    public Map<String, String> changeReadiness(
            @RequestParam("accepting") boolean accepting) {
        ReadinessState next = accepting
                ? ReadinessState.ACCEPTING_TRAFFIC
                : ReadinessState.REFUSING_TRAFFIC;

        AvailabilityChangeEvent.publish(context, next);
        log.info("READINESS_CHANGED pod={} state={}", podName, next);

        return Map.of("pod", podName, "state", next.name());
    }
}
~~~

`AvailabilityChangeEvent.publish` updates the availability state inside the application. It does not call the Kubernetes API to modify the Pod or EndpointSlice. The kubelet still has to read the probe and propagate the state through the orchestration flow. [AvailabilityChangeEvent API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/availability/AvailabilityChangeEvent.html).

Enable this profile only in a practice environment and never expose state-control endpoints on public access paths. In a real application, the components managing serving capability decide state transitions; business clients must never arbitrarily toggle readiness.

One intentional detail in the sample: `/who` can still return HTTP 200 when readiness is `REFUSING_TRAFFIC` if called directly against the Pod. Readiness is a signal for infrastructure backend selection; it does not automatically install a filter blocking all requests inside the application.

## 5. Deployment and Service for Verification

Save the practice manifest below as `readiness-lab.yaml` in your sample project. The image must be built from the application containing the three Java classes and configuration shown above; replace the image name with an actual image pullable in your cluster.

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: readiness-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: catalog-service
  namespace: readiness-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: catalog-service
  template:
    metadata:
      labels:
        app: catalog-service
    spec:
      automountServiceAccountToken: false
      containers:
        - name: app
          image: example/catalog-service:readiness-lab
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: SPRING_PROFILES_ACTIVE
              value: readiness-lab
            - name: POD_NAME
              valueFrom:
                fieldRef:
                  fieldPath: metadata.name
          startupProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 30
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 2
            timeoutSeconds: 1
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: http
            periodSeconds: 10
            timeoutSeconds: 1
            failureThreshold: 3
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-service
  namespace: readiness-lab
spec:
  type: ClusterIP
  publishNotReadyAddresses: false
  selector:
    app: catalog-service
  ports:
    - name: http
      port: 80
      targetPort: http
~~~

Intentional choices in the manifest:

- Two replicas allow removing one Pod while keeping a serving backend available.
- The Service selector matches the labels on the Pod template.
- `targetPort: http` points to the named container port 8080.
- The startup probe checks liveness so "runner not finished yet" is not mistaken for "needs immediate restart."
- The readiness probe checks the readiness group rather than aggregate health.
- `publishNotReadyAddresses: false` preserves the rule of excluding unready backends under normal conditions.
- The sample server does not call the Kubernetes API, so it needs no ServiceAccount token or RBAC to read endpoints.

Probe parameters control frequency, timeout, and how many consecutive results are needed to flip state. The `30 × 2` second budget of the startup probe is a configuration estimate, not a promise that every startup gets exactly 60 seconds. Likewise, do not infer that readiness is guaranteed to be withdrawn after exactly `3 × 2` seconds; first probe timing, response latency, and update propagation also factor in. [Configuring probe parameters](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/#configure-probes).

## 6. Observing Each Milestone in the Lab

The steps below are instructions to run in a test cluster after replacing the image. They are not output from a pre-run deployment.

### 6.1. Watch Pods and EndpointSlices Right from Startup

Open one terminal watching Pods, one terminal watching EndpointSlices, then apply the manifest from another terminal:

~~~powershell
kubectl get pods -n readiness-lab -l app=catalog-service -w
~~~

~~~powershell
kubectl get endpointslices -n readiness-lab -l kubernetes.io/service-name=catalog-service -w -o yaml
~~~

~~~powershell
kubectl apply -f readiness-lab.yaml
~~~

If the namespace did not exist when a watch started, re-run the watch command after `apply` creates the namespace.

During startup, cross-check logs:

~~~powershell
kubectl logs -n readiness-lab -l app=catalog-service --prefix=true --tail=100 -f
~~~

Expect a window where the container is already running, yet the runner has logged `WARMUP_STARTED` without `WARMUP_COMPLETED`. During that window, readiness fails. The Pod's address may already appear in the EndpointSlice with an unready condition.

After the runner completes, keep watching until the Pod becomes Ready and the endpoint condition changes. Do not treat a `"server started"` log line as proof that every proxy has started selecting the Pod.

### 6.2. Inspect Endpoint Conditions as a Table

The command below reads every slice attached to the Service instead of assuming a Service always has only one slice:

~~~powershell
$slices = kubectl get endpointslices -n readiness-lab -l kubernetes.io/service-name=catalog-service -o json | ConvertFrom-Json

$slices.items | ForEach-Object {
    $sliceName = $_.metadata.name
    $_.endpoints | ForEach-Object {
        [pscustomobject]@{
            Slice       = $sliceName
            Pod         = $_.targetRef.name
            Addresses   = ($_.addresses -join ',')
            Ready       = $_.conditions.ready
            Serving     = $_.conditions.serving
            Terminating = $_.conditions.terminating
        }
    }
} | Format-Table -AutoSize
~~~

If any field prints blank, inspect the raw YAML and apply the API semantics for omitted fields. Never count the number of addresses in the table and treat that as the number of ready backends.

In environments with multiple addresses or multiple slices, a client reading data directly must aggregate and deduplicate properly. For this two-replica lab, the main goal is correlating Pod names, IPs, and endpoint conditions.

### 6.3. Pick One Pod and Call It Directly

Wait until both replicas are ready before testing manual state changes:

~~~powershell
kubectl wait --for=condition=Ready pod -n readiness-lab -l app=catalog-service --timeout=180s

$pods = kubectl get pods -n readiness-lab -l app=catalog-service -o json | ConvertFrom-Json
$targetPod = $pods.items[0].metadata.name

kubectl port-forward -n readiness-lab "pod/$targetPod" 18080:8080
~~~

Keep the port-forward terminal running. From another PowerShell terminal:

~~~powershell
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/who'
curl.exe -i --max-time 3 'http://127.0.0.1:18080/actuator/health/readiness'
~~~

Record the `pod` field so you know exactly which replica you are controlling.

Port-forwarding to a Pod is direct diagnostics and bypasses Service backend selection. Even `kubectl port-forward service/...` is not an equivalent test of ClusterIP traffic, because the tool picks one Pod to forward to.

### 6.4. Make a Pod Unready Without Killing the Process

After the application finishes initializing, change the state of the port-forwarded Pod:

~~~powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/lab/readiness?accepting=false'

curl.exe -i --max-time 3 'http://127.0.0.1:18080/actuator/health/readiness'
Invoke-RestMethod -Uri 'http://127.0.0.1:18080/who'
~~~

Expected sample behavior:

- The readiness endpoint returns a failure HTTP status, defaulting to 503 for refusing traffic.
- Direct calls to `/who` can still return 200 and report `REFUSING_TRAFFIC`.
- Once probe failures hit the threshold, the Pod transitions to not Ready.
- The matching endpoint in the EndpointSlice is no longer marked ready.
- The container stays Running and the restart count does not increase solely because readiness failed.

Inspect the Pod using:

~~~powershell
kubectl get pods -n readiness-lab -l app=catalog-service
kubectl describe pod -n readiness-lab $targetPod
~~~

The commands using `$targetPod` must run in the terminal where that variable was set, or re-declare the exact Pod name in your active terminal.

If the probe does not flip as expected, check the path, port, HTTP status code, and security settings. This example does not add Spring Security; projects with security must permit kubelet access to the chosen health paths.

### 6.5. Verify Through the Actual Service Path

To test internal routing, use a tool Pod with curl in the same namespace. The example below uses `curlimages/curl`; environments with a private registry can substitute an appropriate tool image:

~~~powershell
kubectl run readiness-caller -n readiness-lab --image=curlimages/curl --restart=Never --rm -it --command -- sh
~~~

Inside the tool Pod's shell, call multiple times:

~~~sh
curl --http1.1 -H 'Connection: close' -sS --max-time 3 http://catalog-service/who
~~~

Opening a fresh connection on each call lets you observe backend selection without holding onto a persistent HTTP connection. Once state has converged and one replica is unready, regular Service requests should land on the remaining ready replica.

Do not expect the two Pods to alternate strictly one-for-one before removing a Pod. Backend selection depends on cluster networking and policies.

Restore the removed Pod from the direct-call terminal:

~~~powershell
Invoke-RestMethod -Method Post -Uri 'http://127.0.0.1:18080/lab/readiness?accepting=true'
~~~

Continue observing the Pod, EndpointSlice, and new calls through the Service. Once readiness passes enough consecutive checks and consumers update, the replica is allowed back into rotation without creating a new Pod.

### 6.6. Record Results Accurately

A useful observation table looks like this:

| Action | State Inside Spring | Pod Ready | Endpoint ready | New Service Calls After Convergence |
| --- | --- | --- | --- | --- |
| Runner not finished yet | REFUSING_TRAFFIC | False | False or address not present yet | Chooses another replica if available |
| Runner finished | ACCEPTING_TRAFFIC | Transitions to True | Transitions to True | Can select this replica |
| POST accepting=false | Changes immediately in app | Changes after probes | Changes after controller update | Avoids this replica |
| POST accepting=true | Changes immediately in app | Changes after probes | Changes after controller update | Can select again |

This is the expected sequence to verify, not a promise that every step completes within the same second. Record observation timestamps alongside Pod names and IPs; never compare Pod `resourceVersion` against EndpointSlice `resourceVersion` to infer global ordering.

## 7. What Changes When Using Spring Cloud Kubernetes?

Pod readiness is expressed jointly by the application, the kubelet, and Pod conditions. Spring Cloud Kubernetes consumes Kubernetes data for discovery or target selection; it does not replace that readiness flow.

Two call paths must be distinguished:

~~~text
Path A:
Client -> Service DNS/ClusterIP -> cluster networking layer -> Pod

Path B:
DiscoveryClient -> ServiceInstance/Pod IP list
Client + Spring Cloud LoadBalancer -> selected Pod
~~~

In Path A, Service routing tracks backends. In Path B, the client application itself participates in Pod selection and may retain stale data for some time.

Spring Cloud Kubernetes LoadBalancer supports `POD` and `SERVICE` modes. `POD` mode uses DiscoveryClient to find instances; `SERVICE` mode builds targets based on Services. When investigating, confirm which mode the application uses rather than only seeing a service name in a URL. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

### 7.1. Do Not Actively Route Business Traffic to Unready Instances

For a client discovering endpoints, the relevant setting is:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        include-not-ready-addresses: false
~~~

The documentation describes the default value as false. Setting it to true can help monitoring tools that need to reach unready instances, but it can cause a business client to select a Pod that regular Service routing is avoiding. [DiscoveryClient: not-ready addresses](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Do not confuse these two options:

| Option | Where It Is Set | Primary Effect |
| --- | --- | --- |
| `spec.publishNotReadyAddresses` | Kubernetes Service | Changes how the Service publishes endpoints |
| `include-not-ready-addresses` | Spring Cloud Kubernetes client | Changes whether the client includes unready addresses in discovery results |

Keeping the client setting false cannot undo readiness semantics if the Service already publishes all endpoints as ready via `publishNotReadyAddresses: true`.

### 7.2. Know Whether the Client Reads Endpoints or EndpointSlices

Where supported by the version and implementation, the client can be configured to read EndpointSlices:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        use-endpoint-slices: true
        include-not-ready-addresses: false
~~~

This is configuration on the **calling application**, not required configuration for the probed server. The client needs permission to read the corresponding API in the target namespace, such as the `discovery.k8s.io` group, resource `endpointslices`, with required verbs like `get/list/watch`. Additional Service or Pod read permissions depend on which discovery features are enabled. [DiscoveryClient: EndpointSlices and RBAC](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

If a client uses the older Endpoints API, data is typically split into `addresses` and `notReadyAddresses` per subset. Do not compare "total address counts" across the two API types and conclude readiness differs. Compare the same Pod, the same state, and the same client filter.

### 7.3. Endpoints Changed, Yet the Client Still Holds an Old List

Spring Cloud LoadBalancer includes a caching layer for instance lists; DiscoveryClient or custom configurations may also hold separate state. Inspect the actual supplier chain and cache rather than assuming every request queries the Kubernetes API fresh. [Spring Cloud LoadBalancer caching](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html#spring-cloud-loadbalancer-caching).

When a client still calls a withdrawn Pod:

1. Confirm that the endpoint condition changed in the Kubernetes API.
2. Inspect discovery results inside the exact client process.
3. Identify the cache layer, refresh interval, and connection reuse behavior.
4. Check whether the client calls Pod IPs directly or uses a custom instance list.

Do not immediately disable every cache to treat the symptom. First identify which layer introduces the delay and what freshness the system actually requires.

When you only need to call a stable Service over DNS, you can use the Service path without adding client-side DiscoveryClient and LoadBalancer. Add those features only when the application truly needs instance-level selection or metadata.

## 8. Exceptions and Limitations to Understand

### 8.1. publishNotReadyAddresses Changes the Default Assumption

`publishNotReadyAddresses: true` typically serves peer-discovery use cases, such as a headless Service for a StatefulSet that must publish member addresses before they are ready for business traffic. Endpoint controllers treat endpoints as ready under that option even when the Pod is not Ready. [Service API: publishNotReadyAddresses](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/#ServiceSpec).

Therefore, a Service used for peer discovery and a Service serving business requests may require different policies. Never enable this option merely to hide the symptom of "no ready backends yet."

### 8.2. Not Ready Does Not Mean Unreachable by Every Path

Readiness is not a NetworkPolicy or a firewall. Direct Pod IP calls, port-forwarding, or another proxy path can still reach the process.

Changing backends also does not mean all existing connections are closed. TCP connections, HTTP keep-alive, HTTP/2, or long-lived streams may continue according to each layer's behavior. If the application must reject new operations during draining, handle that at the application layer and coordinate connection closure properly.

Nor does readiness stop scheduled tasks or message consumers. They do not go through Service HTTP backend selection.

### 8.3. Pods in the Terminating State

During termination, you can observe `terminating: true`, `ready: false`, yet `serving: true`. This helps distinguish an endpoint still serving while draining from a normal endpoint.

Some proxy paths may route to an endpoint that is both serving and terminating when all available endpoints are terminating. Therefore, do not stretch "ready=false means zero traffic ever" into an absolute guarantee across all termination scenarios. [EndpointSlice: serving and terminating](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions).

Practicing readiness flips while the Pod stays alive separates the unready scenario from Pod termination sequencing. Graceful shutdown and connection draining must be designed explicitly for production deployments.

### 8.4. When Every Replica Is Unready

A ClusterIP Service and its DNS record can still exist even when zero eligible backends remain. Successful DNS resolution does not prove the application is usable.

Nor should you expect every call to return HTTP 503. A Service is a network routing construct; with no valid target, the client may see connection errors or timeouts. An upstream Ingress, Gateway, or HTTP proxy may generate its own HTTP response.

What matters is measuring request-serving capability and failure causes at the right layer, not relying on a single HTTP status code.

## 9. Choosing Meaningful Readiness Conditions

A useful readiness condition should tie directly to the instance's current ability to serve, remain lightweight enough to check frequently, and have a clear recovery path.

Examples for the catalog service:

| Condition | Include in Readiness? | Considerations |
| --- | --- | --- |
| Mandatory catalog data not finished loading | Yes | Do not accept requests before data is available to return |
| Primary HTTP server cannot accept connections | Yes | A probe on a separate management port might miss this |
| Secondary cache failed, fallback available | Usually no need to pull the whole Pod | Can the system still serve at an acceptable level? |
| Shared database is down | Decide based on business semantics | Does removing every replica from rotation help the system? |
| A single request just failed | Insufficient to declare the whole Pod unready | Avoid state flapping from localized errors |
| Auxiliary observability/logging service temporarily down | Usually should not block business traffic | Does it genuinely prevent serving requests? |

By default, Spring Boot does not automatically add every external health indicator into the readiness group. To check another component, add the appropriate indicator explicitly to the group, while keeping liveness free of external dependencies. [Spring Boot: checking external state](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes.external-state).

If multiple components can alter readiness state, define an aggregate policy. One component finishing a cache load must not flip the application back to ACCEPTING_TRAFFIC while another component is still draining or has a mandatory failure. The controller in this lesson only illustrates emitting the signal; it is not a full manager for all production readiness causes.

ConfigMaps or Secrets provide configuration inputs, and Configuration Watcher helps detect configuration changes in architectures that use it. They do not automatically prove that the new configuration was validated and applied successfully by the application. If an update changes serving capability, the application must reflect that outcome in readiness.

### Avoiding Readiness Flapping

Probe timeouts that are too short under high load, or a health check calling a slow dependency, can make Pods repeatedly leave and re-enter the backend pool. When one Pod is removed, load increases on the remaining Pods; if they share the same sensitive thresholds, the problem can cascade.

Tune based on observations:

- Health endpoint response times under normal load and under overload.
- Consecutive failures required to remove a Pod.
- Consecutive successes required to bring a Pod back.
- Spare capacity when one replica is removed.
- Recovery behavior and avoiding re-enabling readiness too early.

The smallest numbers do not automatically produce the best configuration. The goal is accurate state detection, appropriate reaction time, and system stability.

## 10. Layer-by-Layer Diagnosis

| Symptom | Layer to Inspect | Evidence to Collect |
| --- | --- | --- |
| Pod Running but not receiving requests | Readiness and application initialization | Runner logs, probe outcomes, Pod conditions |
| Readiness HTTP returns 200 but Pod is not Ready | Kubelet, other containers, or readiness gates | `kubectl describe pod`, `status.conditions`, per-container statuses |
| Pod Ready but no matching endpoint appears | Selector, Pod IP, port, and controller | Service YAML, Pod labels, all EndpointSlices |
| Endpoint has an address but ready=false | Readiness state | Pod and endpoint conditions, not just IP lists |
| Endpoint ready=true but requests fail | Network path and application | targetPort, listening port, NetworkPolicy, proxy, application logs |
| Endpoint removed yet client still calls Pod | Client or stale connections | DiscoveryClient, caches, direct Pod IP, connection pools |
| Readiness returns 401/403 or redirects | Health path and security | Actual HTTP response received by kubelet |
| Readiness failure causes container restart | Possibly misconfigured probes or another failure | Liveness/startup events, OOM, exit code, restart reason |
| No backends left yet DNS still resolves | Distinguish Service identity from backends | ClusterIP, EndpointSlices, and actual connections |

To inspect conditions directly:

~~~powershell
$pod = kubectl get pod -n readiness-lab $targetPod -o json | ConvertFrom-Json
$pod.status.conditions | Format-Table type,status,reason,lastTransitionTime -AutoSize
$pod.status.containerStatuses | Format-Table name,ready,restartCount -AutoSize
~~~

When determining root cause, start from the application and trace the chain:

~~~text
Readiness state in Spring
-> kubelet probe outcome
-> Pod Ready
-> EndpointSlice conditions
-> backends used by the routing layer
-> live client requests and connections.
~~~

The lab succeeds when you observe a Pod staying Running while being removed from backend selection via readiness, and then rejoining after recovery without restarting. You should also be able to explain why its address can still appear in the EndpointSlice, why state updates carry propagation delay, and why one successful direct call does not prove the Service or DiscoveryClient is selecting the right backend.
