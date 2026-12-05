# Observing Service Counts, Endpoints, and Replica Lists

In the **Observability** chapter of the **Spring Cloud Kubernetes** module, this lesson teaches how to answer three questions: which services an application sees, how many connection targets each service has, and which running replicas those targets correspond to.

These answers help investigate `DiscoveryClient` or Spring Cloud LoadBalancer errors during scaling, rollouts, or readiness changes. They also distinguish topology changes from configuration changes coming from ConfigMaps, Secrets, or Configuration Watcher. The goal is to pick the right data source to observe, with just enough read permissions for the chosen feature.

## Objectives and Environment

After this lesson, you will be able to:

- Distinguish between Service count, service names, EndpointSlices, connection addresses, and replicas.
- Read `DiscoveryClient`'s perspective without assuming every element in the list is a healthy Pod.
- Cross-check application data against Services, EndpointSlices, Pods, and Deployments.
- Design count measurements with clear scope, collection time, and error states.
- Explain discrepancies during rollouts, readiness transitions, or stale caches.

The Java section uses Spring Boot 3.5, Java 17 or later, and Spring Cloud Kubernetes 3.3.x with a compatible BOM; implementation details reference the **3.3.0, Fabric8** source code. This is an illustrative baseline, not an upgrade mandate. For other releases or clients, re-verify the API source, caching mechanism, and instance structure.

The Kubernetes section uses the EndpointSlice API `discovery.k8s.io/v1`. Illustrative commands run in PowerShell against the test namespace `learning`; the observed application is `orders-api`. The numeric results below represent learning scenarios, not live output from your cluster.

## 1. Identify the Object Before Counting

The word "endpoint" can refer to an HTTP URL like `/actuator/health`, the legacy `Endpoints` resource, or a network target behind a Kubernetes Service. In this lesson, backend endpoints behind a Service are the subject of observation; an application's HTTP path is only part of connectivity checks.

| Quantity | What Is Being Counted? | Equal to Replica Count? |
| --- | --- | --- |
| Service object count | Service resources within the query scope | No |
| Discovery service name count | Names returned by `getServices()`, after deduplication | No |
| EndpointSlice count | Resources grouping backends for a Service | No |
| Instance entry count | Items returned by `getInstances(serviceId)` | Can match only under specific conditions |
| Distinct network target count | Tuple of address, port, and relevant dimensions | Not always equal to Pod count |
| Distinct Pod count | Pods identified by UID within a defined scope | Not always equal to desired replicas |
| Desired replicas | `Deployment.spec.replicas` | Controller target |
| Ready/available replicas | Corresponding Deployment status fields | Controller observation |

A Service can select Pods from multiple workloads. A Pod can serve multiple Services or multiple ports. An `ExternalName` Service can point to an external DNS name and does not represent in-cluster Pods. Therefore, there is no universal rule that "one Service equals one Deployment."

Kubernetes stores backends in EndpointSlices and is replacing the legacy Endpoints API; the legacy API has limitations such as lacking dual-stack support and truncating data when too many addresses exist. See [Kubernetes Service: EndpointSlices and Endpoints](https://kubernetes.io/docs/concepts/services-networking/service/#endpointslices).

### 1.1. Define Scope for Every Number

Before comparing, record:

- Cluster and namespace being read.
- Service or filters applied.
- Data source: Kubernetes API, `DiscoveryClient`, or another component's cache.
- Readiness rules and port selection.
- Collection start/end timestamps.

For example: "Observer A's DiscoveryClient saw two targets for `orders-api` in namespace `learning` at 10:00:15" is verifiable. Saying "the system has two replicas" lacks both object and scope.

### 1.2. Service Names and Resource Identity

`DiscoveryClient.getServices()` returns a list of names; Spring Cloud Kubernetes deduplicates names when the same name appears across multiple namespaces. Hence, two Services `team-a/orders-api` and `team-b/orders-api` may contribute only one `orders-api` name in the discovery catalog. See [DiscoveryClient: Service Names and Instances](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

For resource inventory, use the key:

```text
(cluster, namespace, serviceName)
```

For connection target lists, include address, port, and protocol or scheme from the source data. For Pod counts, prefer Pod UID. Do not treat `host:port` as a durable Pod identifier because addresses can be reused.

## 2. Trace the Path from Replicas to Targets Seen by the Application

```mermaid
flowchart LR
    Desired["Deployment: desired replicas"] --> Pods["Pods and Ready status"]
    Selector["Service selector"] --> Slices["EndpointSlice and endpoint conditions"]
    Pods --> Slices
    Slices --> Source["Topology source used by client"]
    Source --> Discovery["DiscoveryClient: instance list"]
    Discovery --> LB["Spring Cloud LoadBalancer and cache if any"]
    LB --> Request["Actual request connection"]
```

The diagram shows relationships for cross-checking and does not assert that every implementation reads EndpointSlice directly. In Fabric8 3.3.0, the `getInstances()` path in [KubernetesDiscoveryClient](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/KubernetesDiscoveryClient.java) reads `Endpoints` resources; EndpointSlice is used in this lesson as the Kubernetes reference source. Do not infer that an EndpointSlice-related flag switches every read path across every version.

In a simple case with three desired replicas, three Pods selected by the Service, and one Pod not Ready:

| Perspective | Illustrative Value |
| --- | --- |
| Deployment desired | 3 |
| Pods selected by selector | 3 |
| Ready Pods | 2 |
| Eligible backends under normal policy | 2 |
| Discovery instances when excluding unready addresses | May be 2 |
| Successful business requests | Must be checked separately |

The value "2" does not itself prove a Pod was lost. It can reflect expected readiness policy.

In Kubernetes, EndpointSlice has `ready`, `serving`, and `terminating` conditions. The API specifies that an omitted `ready` value is interpreted as true; an omitted `terminating` value is false. Do not mechanically convert missing fields to false. See [EndpointSlice API: EndpointConditions](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/#EndpointConditions).

A Service enabling `publishNotReadyAddresses` alters the usual meaning of `ready`. When verifying whether a Pod is truly Ready, cross-check Pod conditions and appropriate endpoint conditions. Do not substitute an arbitrary ready filter for the full routing policy of kube-proxy or a service mesh.

## 3. Fetching Raw Data with kubectl

### 3.1. Inspect Services, Workloads, and Pods

```powershell
kubectl config current-context
kubectl -n learning get services
kubectl -n learning get service orders-api -o yaml
kubectl -n learning get deployment orders-api
kubectl -n learning get pods -l app=orders-api -o wide
```

The filter `app=orders-api` is only valid if it matches the actual Service and workload selector in your test environment. Always read `spec.selector` before reusing a filter from an example. For Services without a selector, check who manages the EndpointSlice instead of inferring a Pod list.

Counting Service objects via JSON, with command error checking:

```powershell
$serviceJson = kubectl -n learning get services -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read Service list'
}
$serviceList = $serviceJson | ConvertFrom-Json
@($serviceList.items).Count
```

This is the count of Service objects readable by the `kubectl` account in the namespace. It does not automatically equal the count of names `DiscoveryClient` sees, because identity access and filters may differ. JSON syntax, label selectors, and command output are described in [kubectl get](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_get/).

### 3.2. View All EndpointSlices for a Service

```powershell
kubectl -n learning get endpointslices -l kubernetes.io/service-name=orders-api
kubectl -n learning get endpointslices -l kubernetes.io/service-name=orders-api -o yaml
```

Inspect `addressType`, `ports`, `endpoints.addresses`, `conditions`, and `targetRef`. A Service having multiple slices does not mean it has that same number of replicas.

When aggregating, read all slices for the Service and deduplicate targets. Endpoints can appear repeatedly across slices; dual-stack can also give a single Pod multiple addresses. See [EndpointSlices: Management and Duplicate Endpoints](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#duplicate-endpoints).

### 3.3. List Addresses and Target Pods for Cross-Checking

The PowerShell snippet below builds only an address table and does not compute "healthy replicas":

```powershell
$sliceJson = kubectl -n learning get endpointslices -l kubernetes.io/service-name=orders-api -o json
if ($LASTEXITCODE -ne 0) {
    throw 'Failed to read EndpointSlice'
}
$sliceList = $sliceJson | ConvertFrom-Json

$rows = @(
    foreach ($slice in $sliceList.items) {
        foreach ($endpoint in $slice.endpoints) {
            foreach ($address in $endpoint.addresses) {
                [pscustomobject]@{
                    Slice       = $slice.metadata.name
                    AddressType = $slice.addressType
                    Address     = $address
                    Pod         = $endpoint.targetRef.name
                    PodUid      = $endpoint.targetRef.uid
                    Ready       = $endpoint.conditions.ready
                    Serving     = $endpoint.conditions.serving
                    Terminating = $endpoint.conditions.terminating
                }
            }
        }
    }
)
$rows | Format-Table -AutoSize
```

The table may contain multiple rows for one Pod. Count Pod UIDs only when `targetRef.kind` is `Pod`, the UID is non-empty, and the object is within the observed scope. External or manually managed endpoints may have no target Pod.

To count network targets, combine address with the slice's port/protocol, then deduplicate per your chosen definition. If multiple records with the same key show differing states during transitions, preserve the inconsistency flag for investigation; do not arbitrarily pick the first record.

### 3.4. View Replicas and Rollout Progress

```powershell
kubectl -n learning get deployment orders-api -o jsonpath='{.spec.replicas}{"\n"}{.status.replicas}{"\n"}{.status.readyReplicas}{"\n"}{.status.availableReplicas}{"\n"}{.status.updatedReplicas}{"\n"}'
kubectl -n learning rollout status deployment/orders-api
```

The lines correspond to desired replicas, status replicas, ready, available, and updated; some status fields may not yet exist. During a rolling update, old and new replicas can coexist. `available` also depends on conditions such as `minReadySeconds`. See [Kubernetes Deployment](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/).

Reads of Services, Pods, EndpointSlices, and Deployments occur at different instants. Brief discrepancies during a rollout should be re-observed before interpreting them as errors.

## 4. Reading DiscoveryClient's View from Inside the Application

Observations from `kubectl` use the operator's account. To know what the application actually sees, read `DiscoveryClient` itself inside that process.

The example below creates a **custom application-authored** Actuator endpoint named `discoveryinventory`. This is not a built-in Spring Cloud Kubernetes endpoint. It supports two diagnostic operations:

```text
GET /actuator/discoveryinventory
    List of service names and distinct name count

GET /actuator/discoveryinventory/orders-api
    List of instances and distinct target count for orders-api
```

Each read lists only the catalog or looks up a single service. The example does not scan `getInstances()` across the entire catalog on every metric scrape.

### 4.1. Dependencies and Scope Configuration

In a Spring Boot application whose versions are managed by a compatible BOM:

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
```

Example configuration:

```yaml
spring:
  application:
    name: discovery-observer
  cloud:
    kubernetes:
      client:
        namespace: learning
      discovery:
        enabled: true
        all-namespaces: false
        namespaces:
          - learning
        include-not-ready-addresses: false
        include-external-name-services: false
        catalog-services-watch:
          enabled: false
        metadata:
          add-labels: false
          add-annotations: false
          add-ports: false
          add-pod-labels: false
          add-pod-annotations: false

management:
  endpoints:
    web:
      exposure:
        include: "health,discoveryinventory"
```

Readiness and metadata options are declared explicitly for easy comparison; they do not represent universal defaults across all versions. You can check configuration properties in [KubernetesDiscoveryProperties 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesDiscoveryProperties.java).

This test uses only one discovery source, Kubernetes. If a real application has a `CompositeDiscoveryClient` or multiple registries, identify which client contributes the data. Generic abstractions do not guarantee the catalog comes only from Kubernetes; see [Spring Cloud Commons: DiscoveryClient](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html).

### 4.2. Writing the Inventory Endpoint

Place the following class in a package scanned by Spring Boot:

```java
package com.example.observer;

import java.time.Instant;
import java.util.List;
import java.util.Objects;

import org.springframework.boot.actuate.endpoint.annotation.Endpoint;
import org.springframework.boot.actuate.endpoint.annotation.ReadOperation;
import org.springframework.boot.actuate.endpoint.annotation.Selector;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.kubernetes.commons.discovery.KubernetesServiceInstance;
import org.springframework.stereotype.Component;

@Component
@Endpoint(id = "discoveryinventory")
public class DiscoveryInventoryEndpoint {

    private final DiscoveryClient discoveryClient;

    public DiscoveryInventoryEndpoint(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @ReadOperation
    public CatalogView catalog() {
        Instant startedAt = Instant.now();
        List<String> names = discoveryClient.getServices().stream()
                .filter(Objects::nonNull)
                .distinct()
                .sorted()
                .toList();

        return new CatalogView(discoveryClient.description(), startedAt,
                Instant.now(), names.size(), names);
    }

    @ReadOperation
    public ServiceView service(@Selector String serviceId) {
        Instant startedAt = Instant.now();
        List<InstanceView> instances = discoveryClient.getInstances(serviceId)
                .stream()
                .map(this::toView)
                .toList();

        long uniqueTargets = instances.stream()
                .map(instance -> new TargetKey(instance.namespace(),
                        instance.host(), instance.port(), instance.secure()))
                .distinct()
                .count();

        return new ServiceView(discoveryClient.description(), serviceId,
                startedAt, Instant.now(), instances.size(),
                uniqueTargets, instances);
    }

    private InstanceView toView(ServiceInstance instance) {
        String namespace = instance instanceof KubernetesServiceInstance kubernetes
                ? kubernetes.getNamespace() : null;

        return new InstanceView(namespace, instance.getInstanceId(),
                instance.getHost(), instance.getPort(), instance.isSecure());
    }

    private record TargetKey(
            String namespace, String host, int port, boolean secure) {
    }

    public record CatalogView(
            String source, Instant startedAt, Instant completedAt,
            int serviceNameCount, List<String> serviceNames) {
    }

    public record ServiceView(
            String source, String serviceId,
            Instant startedAt, Instant completedAt,
            int instanceEntryCount, long uniqueTargetCount,
            List<InstanceView> instances) {
    }

    public record InstanceView(
            String namespace, String instanceId,
            String host, int port, boolean secure) {
    }
}
```

`@Selector` maps the service name into the path segment. Custom endpoints and HTTP exposure are described in [Spring Boot: Implementing Custom Endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.implementing-custom).

Key points in the example design:

- `serviceNameCount` counts distinct names, not Service objects across the entire cluster.
- `instanceEntryCount` preserves the number of entries returned by the client, including duplicates.
- `uniqueTargetCount` deduplicates by namespace, host, port, and secure within **one service of one cluster**.
- `namespace` is retrieved via the Kubernetes interface when available; null means this information could not be obtained, without assigning a default namespace.
- `startedAt` and `completedAt` record the client invocation window, not proof that underlying data is fresh as of that moment.
- Exceptions thrown by the client will fail the request; the class does not turn exceptions into empty lists.

The `KubernetesServiceInstance` interface provides `getNamespace()`; there is no need to guess an arbitrary metadata key name. See [KubernetesServiceInstance 3.3.0](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesServiceInstance.java).

The deduplication key above does not count Pod UIDs, does not classify EndpointSlice conditions, and does not cover every protocol. Those fields are not part of the generic `ServiceInstance` contract. When you need that data, query the corresponding Kubernetes resource directly.

The endpoint also cannot detect every case where an implementation catches an error internally and returns an empty list. Therefore, successful results must still be read alongside client logs and state. Both a nonexistent `serviceId` and a Service with zero backends can yield an empty instance list.

### 4.3. RBAC for the Chosen Read Path

For the Fabric8 3.3.0 example using direct reads, you can prepare a Role in the test namespace as follows. The `learning` namespace must already exist:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-observer
  namespace: learning
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-observer-reader
  namespace: learning
rules:
  - apiGroups: [""]
    resources: ["services", "endpoints"]
    verbs: ["get", "list"]
  - apiGroups: [""]
    resources: ["pods"]
    verbs: ["get"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-observer-reader
  namespace: learning
subjects:
  - kind: ServiceAccount
    name: discovery-observer
    namespace: learning
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-observer-reader
```

The Pod `get` permission supports accompanying Pod/health contributors if they are active. The Role does not grant the application permission to inspect Deployment status or list Pods; `kubectl` cross-checks in this lesson use the operator's own account.

Attach `serviceAccountName: discovery-observer` to the observer Deployment's Pod template and ensure the client has the necessary credentials. Use the matching namespace for both workload and RoleBinding.

If the actual client reads/watches EndpointSlices, add a rule for API group `discovery.k8s.io` and resource `endpointslices` with the exact verbs used. If using an informer or catalog watch, also evaluate `watch` permissions. Do not treat the example Role as a complete permission list for every backend/client.

When checking permissions, test with the exact ServiceAccount instead of an admin account:

```powershell
kubectl auth can-i list services -n learning --as system:serviceaccount:learning:discovery-observer
kubectl auth can-i list endpoints -n learning --as system:serviceaccount:learning:discovery-observer
```

The user running `--as` must have impersonation permissions. An impersonation error does not prove the application's ServiceAccount lacks resource read permissions.

### 4.4. Calling the Endpoint and Reading Results

Assuming the observer Deployment is deployed on HTTP port 8080, pin one Pod for a consistent view:

```powershell
$observerPod = kubectl -n learning get pods -l app=discovery-observer -o jsonpath='{.items[0].metadata.name}'
kubectl -n learning port-forward "pod/$observerPod" 18080:8080
```

In another terminal:

```powershell
curl.exe -i http://localhost:18080/actuator/discoveryinventory
curl.exe -i http://localhost:18080/actuator/discoveryinventory/orders-api
```

If Spring Security or a gateway sits in front, supply environment-appropriate credentials. Exposure does not replace HTTP authorization. Restrict this endpoint to operators because it reveals internal topology.

Illustrative instance response:

```json
{
  "source": "Fabric8 Kubernetes Discovery Client",
  "serviceId": "orders-api",
  "startedAt": "2026-11-24T03:00:15Z",
  "completedAt": "2026-11-24T03:00:15.080Z",
  "instanceEntryCount": 2,
  "uniqueTargetCount": 2,
  "instances": [
    {
      "namespace": "learning",
      "instanceId": "pod-uid-a",
      "host": "10.244.1.11",
      "port": 8080,
      "secure": false
    },
    {
      "namespace": "learning",
      "instanceId": "pod-uid-b",
      "host": "10.244.2.12",
      "port": 8080,
      "secure": false
    }
  ]
}
```

The `instanceId` values here are illustrative. Never assume `instanceId` is always a Pod UID across every instance type, especially for external endpoints or Services without target Pods.

Cross-check host and port against the actual source resource used by the client. For the Endpoints read path in the chosen Fabric8 baseline:

```powershell
kubectl -n learning get endpoints orders-api -o yaml
```

EndpointSlice lets you inspect modern topology, while the Endpoints command explains the legacy client's perspective. When discrepancies arise from source-data limitations, address them according to the supported client/release rather than merely tweaking dashboard counting logic.

## 5. Turning Ad-Hoc Checks into Continuous Observation

The diagnostic endpoint opens detailed lists. Dashboards need aggregated measurements over time. Both needs should share count definitions without necessarily sharing how the data source is queried.

### 5.1. Define Metrics Before Naming Them

The names below are **custom metric proposals for this lesson**, not yet registered by the Java class in the previous section and not a promise of built-in metrics in Spring Cloud Kubernetes:

| Illustrative Metric Name | Type | Meaning |
| --- | --- | --- |
| `learning.discovery.service.names` | Gauge | Distinct discovery names within the observer's scope |
| `learning.discovery.instance.entries` | Gauge | Entry count for a `serviceId` |
| `learning.discovery.targets.unique` | Gauge | Distinct targets by the defined key |
| `learning.discovery.collection.success` | Gauge | 1 if the corresponding collection succeeded, 0 if it failed |
| `learning.discovery.snapshot.age` | Gauge, seconds | Age of the most recent successful collection result |
| `learning.discovery.collection.errors` | Counter | Number of failed collections |

Service and instance counts rise and fall with topology, making gauges suitable; cumulative errors belong in a counter. How gauges are sampled is explained in [Micrometer Gauges](https://docs.micrometer.io/micrometer/reference/concepts/gauges.html).

In a real deployment, add a collector, meter registrations, and an appropriate metrics export backend. Exposing `discoveryinventory` does not automatically create the time series in the table.

### 5.2. Collect Outside the Scrape Path

An applicable pattern:

```text
Periodic collection task with timeout
    -> Read DiscoveryClient for the selected scope
    -> Build an immutable snapshot
    -> Publish snapshot via a single reference swap
    -> Gauge only reads in-memory data

Management endpoint
    -> Reads snapshot and instance list when investigation is needed
```

For example, start with a 30-second period in a small cluster and tune for desired observation latency and actual cost. This is a design choice for the lesson, not a framework default.

Never call the Kubernetes API inside a gauge's value function. If the backend scrapes frequently or multiple observers run, collection load scales directly with monitoring requests. Scanning the full catalog can also multiply source API calls per cycle.

The snapshot should record at minimum the scope, client source, start/end timestamps, and per-query outcome. A fresh collection timestamp does not prove the underlying discovery cache is fresh; if possible, also observe source/cache update timestamps or confirm via independent cross-checks.

If one service fails while other services succeed, mark the snapshot as partial. Never present the sum of successful entries as the complete total for the entire scope.

### 5.3. Do Not Turn Errors into Zero Backends

Suppose the most recent collection saw two targets. On the next cycle, the API server times out:

```text
Accurate observation result:
    latest read failed
    most recent successful count remains 2
    that data has aged by additional seconds

Misleading result:
    backend count = 0
    no information about the collection error
```

Retain the last successful value alongside error status and data age, or represent the current value as unknown if your backend supports it. Once age exceeds the allowed freshness threshold, the dashboard must make clear the result is no longer trustworthy for current decisions.

An empty list after a successful read also needs context: the Service may have been deleted, have a mismatched selector, have no ready backends, or be excluded by client filters. A zero result should carry a well-defined meaning rather than conflating every cause.

### 5.4. Keep Detailed Identity in the Right Place

Aggregated metrics typically carry stable dimensions like cluster, namespace, and service. Lists of Pod UIDs, IPs, `instanceId`s, and metadata payloads belong in detail tables or access-controlled logs.

Never attach the entire replica list or arbitrary annotation values as metric labels. Continuously changing values explode time series and make aggregation confusing.

If three observers each see three targets, summing their gauges yields 9. That result triple-counts the same topology view. Preserve an `observer` dimension to detect discrepancies, or designate a single representative collector; never interpret a sum across observers as the replica count.

An adequate dashboard for this lab includes:

1. Cluster/namespace scope and client type.
2. Service name count alongside collection status.
3. Instance count per service and distinct target count.
4. Desired, ready, and available replicas from the workload source.
5. Snapshot age, source errors, and collection latency.
6. Links to inspect the corresponding instance/Pod list.

Workload information does not appear automatically inside `DiscoveryClient`. If the dashboard needs to compare desired vs. ready, use a separately authorized workload-monitoring source.

## 6. Interpreting Changes and Finding Causes of Discrepancies

### 6.1. Scenarios to Distinguish

| Observation | Possible Explanation | Next Cross-Check Step |
| --- | --- | --- |
| Service exists, instances = 0 | No eligible backends, wrong selector, or client filtered everything out | Service selector, EndpointSlice, topology source used by client |
| Pod in Running phase but missing from discovery | Pod not Ready or readiness interpreted differently by source | Pod conditions and endpoint conditions |
| Deployment desires 3, discovery sees 4 | Rollout has old and new replicas, multiple workloads share selector, or transitional data | OwnerReference, ReplicaSet, UID, and read timestamp |
| EndpointSlice has more entries than Pods | Multiple addresses, multiple ports, or duplicate entries | Deduplicate by measurement goal; count UIDs for Pod count |
| `kubectl` sees backends but application does not | Different namespace, permissions, filters, client, or cache | ServiceAccount identity and discovery configuration |
| `DiscoveryClient` sees targets but requests fail | Wrong port, scheme, network path, or business error | Controlled connectivity check and request logs |
| Multiple observers report different results | Different scopes or data freshness | Compare source, timestamp, and configuration per observer |
| Address disappeared in source yet old calls still work | Caller-side cache or reused connections | Actual destination logs, cache lifecycle, and connection pool |

For multi-port Services, check which port `DiscoveryClient` selects. A correct instance count can still pair with the wrong port. The Endpoints read path in the chosen Fabric8 version handles ready and optional unready addresses in [Fabric8KubernetesDiscoveryClientUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/v3.3.0/spring-cloud-kubernetes-fabric8-discovery/src/main/java/org/springframework/cloud/kubernetes/fabric8/discovery/Fabric8KubernetesDiscoveryClientUtils.java).

Kubernetes-side troubleshooting for Services and endpoints is outlined in [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/). Use that workflow alongside the client perspective to locate the layer where divergence begins.

### 6.2. Distinguish Topology from Configuration Updates

Configuration Watcher monitors configuration changes for the enabled feature; it is not proof that the discovery catalog or LoadBalancer cache changed at the same moment.

For example, updating a ConfigMap may cause an application restart or readiness change. A configuration event can lead to Pod and backend changes, yet each step must be observed separately. Do not conclude "Watcher is broken" simply because instance counts have not changed immediately after saving a ConfigMap.

Conversely, scaling a Deployment changes topology without necessarily modifying any ConfigMap or Secret. Pick signals from workload and service discovery for that scenario.

### 6.3. Set Alert Conditions on Trustworthy Data

An illustrative policy for a service that must always have backends:

```text
Evaluate missing-backend incident only when:
    collection for that exact service succeeded
    data has not exceeded the allowed age threshold
    the service is on the monitored list
    zero backends persist beyond the accepted transition window
```

Maintain separate alerts for collection errors or lost observability data. If source queries fail, the monitoring system should state "topology unknown" rather than asserting "all replicas are dead."

The transition window must account for rollout duration, readiness updates, collector period, and caches if present. Pick numbers according to system requirements; do not assume every discrepancy between desired and discovered counts requires paging.

## 7. Controlled Hands-On Practice

Perform this in the test namespace with a workload you manage:

1. Record context, selector, discovery source, and initial state of Service, Deployment, Pods, EndpointSlice, and the inventory endpoint.
2. If the environment does not have HPA or another controller managing replica counts, scale `orders-api` from one to three replicas using your standard procedure.
3. Observe each source until state stabilizes. Explain why the service name count can remain constant while the instance list grows longer.
4. Make one Pod unready using a prepared test mechanism, then compare existing Pods, Ready Pods, and instances returned by discovery.
5. Perform a rollout and distinguish old vs. new replicas by UID, owner, and observation timestamp. Do not evaluate solely by total row count.
6. Test a failed source-read scenario in an isolated environment. Verify error reporting and retention or invalidation of stale snapshots per design; do not record fake zeros.
7. Return the workload to its initial state and replica count per test procedure.

Do not edit controller-managed EndpointSlices directly to fabricate test results. Modify the workload or Service according to the scenario you wish to observe, then watch the controller update the source.

## 8. Self-Check Questions

- Two namespaces both contain `orders-api`: why might the name count from `getServices()` be one?
- A Service has two EndpointSlices and three Pods: what else must you read before stating how many backends exist?
- Why are `Running`, `Ready`, `availableReplicas`, and discovery instances distinct signals?
- When can the count of IP/port targets exceed the count of Pod UIDs without any error?
- One observer sees zero instances while another sees three: which data helps pinpoint the cause?
- Why does expanding RBAC permissions not fix wrong port selection or stale caches?
- What needs to be added before turning the diagnostic endpoint in this lesson into a continuously running metric source?
