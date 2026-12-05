# Handling Missing Services or Services Without Endpoints

> Chapter: Service Discovery — Module: SPRING_CLOUD_KUBERNETES.

The `order-service` application needs to discover `catalog` before using a feature that depends on the product catalog. In Kubernetes deployments, sometimes a Service has not been created yet, sometimes the Service exists without any ready Pods, and sometimes the application lacks permission to read discovery data. All of these situations can manifest identically as failing to find an instance, yet each has a different fix.

The goal of this lesson is to design application behavior when no target is available and pinpoint the cause with appropriate evidence. Spring Cloud Kubernetes supplies DiscoveryClient; Spring Cloud LoadBalancer can consume the discovered list to select an instance. ConfigMaps, Secrets, and Configuration Watcher handle configuration—they do not create missing backends. Therefore, enable and grant permissions only for the features actually needed in the processing flow.

## 1. Distinguish three questions before handling

When a request fails to find a backend, separate three questions:

1. In the right cluster and namespace, does the Service resource exist?
2. Which endpoints does that Service have, and which ones are eligible for use?
3. What does the application currently observe through its client, filters, and cache layers?

The three answers may not agree at a given moment. For instance, a Service may already exist in the API server while the application's cache has not received the update yet. Another Service may have two endpoints, both marked `ready: false`, leaving no candidates for new business requests.

In this lesson, assume the target Service is `catalog` in the `shop` namespace. The main examples use a Service with a selector and Pod backends; selectorless Services or `ExternalName` Services must be evaluated according to their own mechanisms.

| State | Evidence required | Practical meaning |
| --- | --- | --- |
| Service does not exist | API returns `NotFound` when reading that Service in that namespace | The resource does not exist at read time |
| Service exists, no backend addresses yet | Reading the Service succeeds, but no addresses appear in related endpoint resources | Matching Pods may not exist yet, may be scaled to 0, or data is updating |
| Addresses exist, no usable candidates | Endpoints are unready, terminating, or excluded by filtering policies | No target satisfies the current policy |
| Unable to read discovery state | Permission error, API connectivity error, or client sync failure | Insufficient evidence to conclude the Service or backend disappeared |
| Instances exist, yet calls fail | Target was selected, then connection error, timeout, or HTTP error occurred | Failure is in the backend call step, not an empty discovery list |

`NotFound` is a scoped result: resource name, namespace, cluster, and read time. Not finding `shop/catalog` does not prove a `catalog` Service does not exist in another namespace.

## 2. Understanding the limits of an empty list

The following snippet can receive a list with zero elements:

```java
List<ServiceInstance> instances = discoveryClient.getInstances("catalog");
```

From the application's perspective, this result says the current query returned no instances for `catalog`. It is not enough to label the cause `SERVICE_NOT_FOUND`.

Hypotheses to check include:

- Wrong Service name or the application is discovering the wrong namespace.
- Service does not exist yet or was recently deleted.
- Service exists, yet its selector matches no Pods.
- Backends are unready, scaled to 0, or transitioning states.
- Discovery filters exclude the Service from the observed scope.
- The client or a cache layer does not yet reflect the latest update.

Even when also calling `getServices()`, you are still reading the catalog visible to the discovery client. That catalog is constrained by namespaces, filters, and data freshness. Moreover, calling `getServices()` followed by `getInstances()` is not a transactional snapshot: resources can change between the two calls.

Spring describes both methods and discovery scope in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html). When classifying the root cause, gather evidence from Kubernetes instead of guessing from list size alone.

Another mistake is catching API read errors and turning them into an empty list:

```java
// Example to avoid: erases the difference between read errors and empty results.
try {
    return discoveryClient.getInstances("catalog");
} catch (RuntimeException failure) {
    return List.of();
}
```

This code makes it hard for operators to notice when the application account lost permissions or the client hit an error. Keep errors as a distinct branch carrying the original cause.

## 3. Decide application behavior before tracing the incident

When no instances exist, the application must still make a bounded decision for the current request. Never wait indefinitely for a Pod to appear.

| Dependency role | Selectable behavior | Conditions to clarify |
| --- | --- | --- |
| Mandatory to perform the operation | Halt the flow and return a temporary dependency-unavailable error | Do not fabricate fake business output to mask the error |
| Supplementary information only | Return core data and mark supplementary section missing | API contract and UI must reflect missing-data state |
| Cacheable data permitted | Return stale data within defined bounds | Provenance, data age, and allowed business scope |
| Asynchronous contract exists | Persist to a durable queue and return accepted status | Report accepted only after durable persistence succeeds |

For example, losing a product recommendation service may merely hide the recommendations block. Losing a price-checking service during checkout must not silently turn prices into `0`. Two dependencies may both have zero endpoints yet require completely different fallback policies.

In this lesson's Spring example, the chosen policy is to return HTTP `503 Service Unavailable` when the requested observation cannot be served due to zero candidates or a failed discovery query. This is a design choice of the example, not a mandatory default for every Spring integration.

Do not map this infrastructure failure to an HTTP `404` for a business resource. "Cannot find a catalog backend" differs from "catalog confirmed no product exists with this ID". If your API manages Kubernetes Service resources themselves, `404` mapping may differ per that management API's contract.

## 4. Discovery result processing flow

```mermaid
flowchart TD
    A["Look up instances for catalog"] --> B{"Did client throw an error?"}
    B -- "Yes" --> C["Preserve cause; record discovery query failure"]
    B -- "No" --> D{"Does list have elements?"}
    D -- "No" --> E["Record no discovered instances"]
    D -- "Yes" --> F["Candidates available for target selection"]
    C --> G["Apply error or fallback policy"]
    E --> G
    F --> H["Execute call with timeout and separate error handling"]
    G --> I["Finish request within time budget"]
```

A non-empty list only provides candidates. A Pod can terminate immediately after discovery; the network can block connections; ports or protocols can be misconfigured. Therefore, checking the list does not replace error handling in the HTTP call step.

Conversely, crashing on `get(0)` against an empty list should not be how your application reports zero backends. Check for emptiness before selecting an element.

## 5. Spring example: keep both causes separate and return structured errors

The example uses Java 17 or later, Spring Web, and Fabric8-based Kubernetes DiscoveryClient. Dependencies belong in a Spring Boot project whose compatible versions are managed by a BOM:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-web</artifactId>
</dependency>
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8</artifactId>
</dependency>
```

The main application enables discovery and sits in the parent package of the classes below:

```java
package example.discovery;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class Application {
    public static void main(String[] args) {
        SpringApplication.run(Application.class, args);
    }
}
```

Scope configuration for the in-cluster example:

```yaml
spring:
  application:
    name: order-service
  cloud:
    kubernetes:
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - shop
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
```

Check properties against your project's Spring Cloud Kubernetes version. The example explicitly chooses EndpointSlices; the application's account must have permission to read that resource type. Do not enable cluster-wide discovery just to troubleshoot one missing Service.

### 5.1. Exception representing what the application actually observed

```java
package example.discovery;

public class DependencyUnavailableException extends RuntimeException {
    public enum Reason {
        NO_DISCOVERED_INSTANCE,
        DISCOVERY_QUERY_FAILED
    }

    private final String serviceId;
    private final Reason reason;

    public DependencyUnavailableException(
            String serviceId, Reason reason, Throwable cause) {
        super("Dependency unavailable: " + serviceId + ", reason=" + reason, cause);
        this.serviceId = serviceId;
        this.reason = reason;
    }

    public String serviceId() {
        return serviceId;
    }

    public Reason reason() {
        return reason;
    }
}
```

The name `NO_DISCOVERED_INSTANCE` intentionally describes only the observed outcome. It asserts neither that the Service resource does not exist nor that every Pod is dead.

### 5.2. Adapter checking the list and preserving the cause

```java
package example.discovery;

import java.time.Instant;
import java.util.List;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Service;

@Service
public class CatalogDiscoveryProbe {
    private static final String SERVICE_ID = "catalog";

    private final DiscoveryClient discoveryClient;

    public CatalogDiscoveryProbe(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public DiscoveryObservation inspect() {
        List<ServiceInstance> instances;

        try {
            instances = discoveryClient.getInstances(SERVICE_ID);
        } catch (RuntimeException failure) {
            throw new DependencyUnavailableException(
                    SERVICE_ID,
                    DependencyUnavailableException.Reason.DISCOVERY_QUERY_FAILED,
                    failure);
        }

        if (instances.isEmpty()) {
            throw new DependencyUnavailableException(
                    SERVICE_ID,
                    DependencyUnavailableException.Reason.NO_DISCOVERED_INSTANCE,
                    null);
        }

        return new DiscoveryObservation(
                SERVICE_ID,
                "CANDIDATES_DISCOVERED",
                instances.size(),
                Instant.now());
    }

    public record DiscoveryObservation(
            String serviceId,
            String state,
            int observedInstanceCount,
            Instant observedAt) {
    }
}
```

The `try` block wraps only the discovery call. The empty-list branch sits outside so the application's own exception is not caught and reclassified as `DISCOVERY_QUERY_FAILED`.

If the client throws an exception, the code preserves it as `cause`. However, informer- or cache-backed clients may experience background sync errors while `getInstances` continues returning stale or empty data. Thus, `DISCOVERY_QUERY_FAILED` in this sample simply means this invocation threw; it is not a comprehensive health check of the discovery synchronization mechanism.

`observedAt` is when the application built the response, not a sync timestamp from the API server. `CANDIDATES_DISCOVERED` also does not mean connectivity to each backend has been verified.

### 5.3. Controller and error mapping

```java
package example.discovery;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogDependencyController {
    private final CatalogDiscoveryProbe probe;

    public CatalogDependencyController(CatalogDiscoveryProbe probe) {
        this.probe = probe;
    }

    @GetMapping("/internal/dependencies/catalog/discovery")
    public CatalogDiscoveryProbe.DiscoveryObservation inspect() {
        return probe.inspect();
    }
}
```

```java
package example.discovery;

import java.time.Instant;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.http.CacheControl;
import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.ExceptionHandler;
import org.springframework.web.bind.annotation.RestControllerAdvice;

@RestControllerAdvice(assignableTypes = CatalogDependencyController.class)
public class DependencyErrorHandler {
    private static final Logger log =
            LoggerFactory.getLogger(DependencyErrorHandler.class);

    @ExceptionHandler(DependencyUnavailableException.class)
    public ResponseEntity<DependencyError> handle(
            DependencyUnavailableException failure) {
        if (failure.getCause() != null) {
            log.warn("Discovery query failed for service={}",
                    failure.serviceId(), failure.getCause());
        }

        DependencyError body = new DependencyError(
                "DEPENDENCY_UNAVAILABLE",
                failure.serviceId(),
                failure.reason().name(),
                "No suitable discovery information is currently available to serve the request.",
                Instant.now());

        return ResponseEntity.status(503)
                .cacheControl(CacheControl.noStore())
                .body(body);
    }

    public record DependencyError(
            String code,
            String serviceId,
            String reason,
            String message,
            Instant observedAt) {
    }
}
```

An illustrative response when the list is empty:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/json
Cache-Control: no-store
```

```json
{
  "code": "DEPENDENCY_UNAVAILABLE",
  "serviceId": "catalog",
  "reason": "NO_DISCOVERED_INSTANCE",
  "message": "No suitable discovery information is currently available to serve the request.",
  "observedAt": "2026-11-24T04:00:00Z"
}
```

This is the expected output from the sample code, not live output from a specific cluster. Internal endpoints require authentication and access limits when used outside lab environments.

In a business application, a similar check can live at the boundary of the dependency-access adapter. Do not turn this observation endpoint into a mandatory HTTP preflight before every real call: doing so adds an extra request and still does not eliminate the window during which state can change.

The sample has not yet added retries, client-wrapping timeouts, or log throttling. In production, configure timeouts on the layer that can actually block and throttle repeated logs during prolonged incidents. Never mistake a `try/catch` block for a wait-time bound.

## 6. When using Spring Cloud LoadBalancer

Spring Cloud LoadBalancer receives its candidate list through `ServiceInstanceListSupplier`, which can be backed by DiscoveryClient. Depending on configuration, the list may also pass through caches or filters before selection. This structure is described in the [Spring Cloud LoadBalancer documentation](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/loadbalancer.html).

Therefore, identify which list is empty:

```text
Kubernetes resource data
    -> DiscoveryClient's view
        -> List after suppliers/caches/filters
            -> Instance selected by LoadBalancer
                -> Backend call result
```

DiscoveryClient may see instances while the final list has no candidates matching the selection policy. In that case, adding Pods may not solve the problem; inspect the active filters.

How zero-candidate errors manifest depends on HTTP integration and library version: some paths return an error response while others throw an exception. Do not write handlers relying solely on matching log strings like `No servers available`. Identify the exact zero-candidate branch of your client and map it to the application's error contract.

The code in section 5 illustrates handling DiscoveryClient; it is not a replacement for the load-balancing algorithm. When real traffic already flows through LoadBalancer, handle the no-instance branch right at that integration boundary. An earlier successful probe check does not guarantee a subsequent selection succeeds.

## 7. Bounded retries and intentional recovery

Having zero endpoints is sometimes a brief state during startup, rollout, or waking from scale-to-zero. Even so, not every empty result clears up just by waiting longer.

| Proven cause | Primary remediation | Role of retries |
| --- | --- | --- |
| Misconfigured Service name | Fix name and config source | Retrying the same wrong name does not help |
| Not permitted to read API | Fix Role/RoleBinding or Pod identity | Do not continuously retry permission errors |
| Selector does not match labels | Fix config after verification | Simply waiting will not make labels match |
| Backend legitimately starting up | Monitor readiness and startup duration | Can re-check within a fixed budget |
| Temporary API connection error | Restore connectivity and sync mechanism | Backoff retries may be appropriate |
| Intentional scale to zero | Follow backend activation contract | Wait only if an activation mechanism and clear deadline exist |

An illustrative policy for a request with a `600 ms` total budget is to check once, then allow at most one re-check after a short randomized delay if sufficient budget remains and there is reason to believe the state is transient. Numbers must derive from system requirements; a short wait does not guarantee caches have refreshed.

Bound both attempt count and wall-clock time of every potentially blocking operation. Use a monotonic clock to measure processing deadlines. In reactive or async flows, schedule delays rather than blocking a thread with `Thread.sleep` on every request.

Also clarify which layer owns retries. If the API gateway, HTTP client, and service each retry multiple times, call volume can amplify rapidly while the system already lacks serving capacity.

Re-reading the discovery list sends no business operation to the backend. However, once a business request has been sent and times out, never assume the backend did not execute it. Especially for orders or payments, retry policies must account for idempotency and deduplication keys.

A circuit breaker can help curb certain repeated failures; it does not create Services, create Pods, or verify endpoint status. Define which failures count toward the circuit breaker so configuration bugs are not hidden.

## 8. Diagnosing in order of evidence

The commands below are for learners running in an authorized environment. No cluster modifications are needed to start diagnosing.

### 8.1. Check context, namespace, and Service

```powershell
kubectl config current-context
kubectl -n shop get service catalog -o yaml
```

Interpret each outcome separately:

- `NotFound`: double-check context, namespace, and Service name; then verify the expected deployment pipeline.
- `Forbidden`: the account running the command cannot read it; no conclusion yet on whether the Service exists.
- Timeout or connection error: check connectivity to the API server before blaming the backend.
- Read succeeds: continue inspecting selector, Service type, and endpoints.

The name passed to `getInstances("catalog")` in the example is the Service's `metadata.name`. Do not assume replacing it with the URL `http://catalog` or a full DNS name will be handled as the same service ID by every implementation.

### 8.2. Reconcile selector and Pod labels

Example Service selector:

```yaml
spec:
  selector:
    app: catalog
```

Then inspect:

```powershell
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get pods --show-labels
```

If the real selector has multiple conditions, include all conditions when checking. Matching one label is insufficient if the remaining labels do not match.

Zero matching Pods may result from a wrong selector, an undeployed app, or desired replicas set to 0. Edit the selector only after confirming which Pods should genuinely belong to the Service. Selecting the wrong group of running Pods can route traffic to another application.

The workflow for reconciling Services, selectors, and endpoints is outlined in [Kubernetes Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

### 8.3. Inspect all EndpointSlices of the Service

```powershell
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

Three distinct situations to recognize:

1. No matching slices or slices have no addresses: review selector, Pods, and resource update progress.
2. Addresses exist, yet none are eligible to accept requests: review endpoint conditions and filtering policies.
3. Valid candidates exist, yet Spring sees an empty list: inspect discovery scope, permissions, and client data freshness.

Inspect all slices labeled for the Service rather than checking only the first slice. Slice names do not necessarily equal the Service name. This relationship is described in the [EndpointSlices documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

If the project actually uses the legacy `Endpoints` path, inspect that exact resource too:

```powershell
kubectl -n shop get endpoints catalog -o yaml
```

In the legacy structure, distinguish `subsets.addresses` from `subsets.notReadyAddresses`. Never assume a business client must use an IP simply because it appears somewhere in the resource.

### 8.4. Check readiness and backend ports

Example endpoint with an address that is not ready yet:

```yaml
endpoints:
  - addresses:
      - 10.42.1.21
    conditions:
      ready: false
      serving: false
      terminating: false
```

A Pod in `Running` phase can still be Not Ready. On readiness probe failure, Kubernetes stops placing the Pod in the normal traffic-serving backend set; a readiness failure by itself does not restart the container. See [Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Inspect status and events of the specific Pod:

```powershell
kubectl -n shop describe pod catalog-demo
kubectl -n shop logs pod/catalog-demo --tail=100
```

`catalog-demo` is an illustrative name; replace it with the real Pod name. Check probes, listening ports, named target ports, and application state. For Services using a named `targetPort`, that name must be declared properly on the Pod; for numeric ports, verify the application actually listens on that port.

Do not turn on `include-not-ready-addresses` just to keep business lists non-empty. Similarly, `publishNotReadyAddresses` serves special discovery needs and does not make the application any healthier. If using those options for observation, keep a clear boundary from the candidate set permitted to receive real traffic.

### 8.5. Verify permissions of the application itself

The application may run with a different ServiceAccount than your personal account running `kubectl`. For example, a Deployment running as `discovery-reader` in namespace `shop` needs permissions matching its discovery mechanism.

Someone with impersonation rights can check:

```powershell
kubectl auth can-i list services -n shop --as=system:serviceaccount:shop:discovery-reader
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop --as=system:serviceaccount:shop:discovery-reader
kubectl auth can-i watch endpointslices.discovery.k8s.io -n shop --as=system:serviceaccount:shop:discovery-reader
```

Without impersonation rights, ask an operator to run the check. Inspect logs to identify the exact denied resource and verb. Permissions on `endpoints` in the core API group do not automatically grant permissions on `endpointslices` in `discovery.k8s.io`.

Do not grant `cluster-admin` to fix a missing-endpoint error. Grant the right permissions in the right namespace; add Pod read access only if the active implementation or metadata features require it.

### 8.6. Check client scope and data

When Kubernetes already has eligible backends yet the application still sees an empty list, check:

- Configured or resolved namespaces for the client.
- Service label filters and discovery filter expressions, if present.
- Whether the EndpointSlice or Endpoints read path is actually enabled.
- Cache initialization status, list/watch errors, and sync errors in logs.
- Additional LoadBalancer caches or lists stored in application code.

Do not treat the HTTP response timestamp of an observation endpoint as proof that the latest sync just completed. If the client exposes sync or watch health details, use that information alongside the endpoint snapshot.

## 9. Empty caches and recovery state

A system can cache a "zero instances" result. Without understanding data age, operators easily keep modifying the cluster even after backends have recovered.

Consider a hypothetical example:

| Time | Kubernetes state | State observed in application |
| --- | --- | --- |
| `t = 0 s` | No Ready backend yet | Outer cache stores empty list with 5-second TTL |
| `t = 2 s` | Ready backend now exists | Lower client updated, yet outer cache still holds empty list |
| After outer cache refreshes | Backend still Ready | Application finally sees candidates |

The 5-second TTL is an explanatory assumption, not a Spring default or recommended value. Which layer caches data, when it expires, and what triggers refresh depend on the specific configuration.

Define clearly who owns the cache and what freshness is required. Avoid keeping an empty list indefinitely in a static variable. Likewise, do not turn off all caches across the board without assessing load and the implementation's sync mechanism.

"Last known good" data also has limits: a previously working address may have been reclaimed. If business rules allow using stale data or candidates, bound its age, handle connection errors, and alert when data expires. An old list is no proof that an endpoint still exists.

## 10. Startup, caller readiness, and optional features

Not every dependency lacking endpoints should restart the calling application. A process can remain healthy, serve independent features, and return clear errors for the feature missing its dependency.

For a dependency required on every request, consider reflecting that state in the caller's readiness. Evaluate cascading failure risk: if every service loses readiness together because of one shared dependency, observability and recovery can suffer.

Never mechanically tie a remote service's availability to liveness. Restarting the caller does not create endpoints for the backend. Liveness should reflect whether the process can continue running, while readiness reflects ability to accept traffic under the chosen policy.

When a step must wait for discovery at startup, set an explicit deadline and timeout behavior. When a dependency is optional, start up and report degraded functionality. These choices belong to the operational contract and are never inferred automatically from dependency names.

If service ID or namespace comes from a ConfigMap, a wrong value can produce empty discovery. When fixing configuration, verify how the application actually picks up changes: some settings reload dynamically while others require a restart. Do not assume Configuration Watcher refreshes arbitrary components, and do not add Secret read permissions if the issue is merely a misspelled Service name.

## 11. Observing when an incident has ended

A structured `503` response helps callers handle failures, while operations also need to know the cause and duration.

Record the following details in application-defined logs or metrics:

| Information | Diagnostic value |
| --- | --- |
| Expected service ID and namespace | Distinguishes wrong service name from wrong scope |
| Result branch | Separates `NO_DISCOVERED_INSTANCE` and `DISCOVERY_QUERY_FAILED` |
| Observed candidate count | Detects transitions between having candidates and having none |
| Continuous outage duration | Separates brief blips from alert-worthy disruptions |
| Underlying API error code, if any | Distinguishes permission, auth, and connection errors |
| Client sync status, if provided | Assesses whether data is stale |

Metric names and labels must be designed by the project, not assumed to be default metrics guaranteed by sample code. Avoid high-cardinality labels like request IDs or Pod UIDs in aggregated metrics; keep those in logs or traces when needed.

Under heavy traffic, prefer logging on state transitions, summarizing, or sampling rather than printing a stack trace for every affected request. External error responses do not need to expose tokens, connection strings, or stack traces.

When confirming recovery, verify the full chain: matching backends appear in endpoint resources, the client sees candidates, and the business feature actually succeeds. Seeing desired replicas above 0 or seeing one warning log stop is insufficient to declare recovery.

## 12. Practicing observation without misattributing causes

In an isolated environment where changes are permitted, prepare the `catalog` Service, backend Deployment, and observer application. You can reproduce the scenarios below one by one, recording initial state each time for clean restoration.

| Practice scenario | Evidence to collect | Expected outcome under example policy |
| --- | --- | --- |
| Application queries an undeployed Service name | Reading that exact name returns `NotFound`; client sees no candidates after convergence | `503`, reason `NO_DISCOVERED_INSTANCE` |
| Scale backend Deployment to 0 in practice environment | Service still exists; no backend addresses remain after update | `503`, still not labeled as Service deleted |
| Backend has IP but readiness fails | Pod exists; endpoint conditions are ineligible | `503` if no other candidates exist |
| Missing required list/watch permissions | Logs or permission check show exact denied resource and verb | Discovery error handling; may fail startup or hold stale data depending on implementation |
| Backend restored | Endpoints, client view, and live calls recover in sequence | Resumes operating after data layers update |

The missing-permission scenario does not necessarily emit `DISCOVERY_QUERY_FAILED` at the sample endpoint: errors may appear during startup or in a background sync task. Record where the error actually surfaces instead of forcing every symptom into a single response.

If practicing with `scale`, use only a Deployment dedicated to this exercise and restore the recorded replica count. Never delete a shared Service just to test the missing-Service branch; pick an undeployed name in that environment instead.

## 13. Key takeaways

- An empty discovery list only proves no instances were supplied for that query; confirming a Service does not exist requires scoped evidence from Kubernetes.
- Distinguish Service existence, endpoint addresses existing, eligible endpoints, and callable backends. Each step answers a different question.
- Handle empty lists before indexing elements; keep query exceptions and root causes intact.
- Choose erroring, fallbacks, or bounded waiting based on the dependency's business role. Retries cannot fix wrong names, wrong selectors, or missing permissions.
- Reconcile namespaces, selectors, readiness, API groups, ServiceAccounts, and cache freshness before altering deployment config.
- Declare recovery only when both discovery data and the dependent business functionality meet requirements.
