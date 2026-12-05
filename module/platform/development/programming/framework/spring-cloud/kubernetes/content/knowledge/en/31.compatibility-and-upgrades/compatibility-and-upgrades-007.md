# Reviewing Changes in Endpoints and EndpointSlice

In the **Compatibility and Upgrades** chapter of the Spring Cloud Kubernetes (`SPRING_CLOUD_KUBERNETES`) module, this lesson guides you through reviewing changes when an application or cluster transitions from Endpoints to EndpointSlice. The goal is to preserve the right set of serving instances for `DiscoveryClient`, Spring Cloud LoadBalancer, and components that look up instances for configuration updates.

Running scenario: the `gateway` application discovers the `orders` service in the `sck-lab` namespace. The team is preparing an upgrade and wants to move discovery to EndpointSlice without missing backends, picking the wrong port, or sending requests to unready instances.

After this lesson, you should be able to:

- Distinguish changes in API support status from changes in data structure.
- Inventory components still reading Endpoints, including scripts and standalone controllers.
- Verify Spring Cloud Kubernetes configuration, ServiceAccount, and EndpointSlice read permissions.
- Verify discovery across multiple slices, readiness, ports, and endpoint lifecycles.
- Establish evidence-based transition, observation, and rollback criteria.

The illustrative commands use PowerShell. They target a learning environment or an environment where you have appropriate permissions; this lesson does not assume a pre-existing cluster or application image built from this document.

## 1. Understand the Change Milestone Before Planning

`Endpoints` belongs to core API `v1`; `EndpointSlice` belongs to `discovery.k8s.io/v1`. EndpointSlice provides a sharded endpoint data model and reached GA in Kubernetes 1.21. Endpoints was marked deprecated starting in Kubernetes 1.33. Deprecated does not mean the API is removed immediately in the very next upgrade. [Moving from Endpoints to EndpointSlice — Kubernetes](https://kubernetes.io/blog/2025/04/24/endpoints-deprecation/)

Three aspects must be distinguished:

| What changes | Question to answer |
| --- | --- |
| Cluster serves the API | Does the target cluster serve the exact group/version the client calls? |
| Client chooses the data source | Are the Spring Cloud Kubernetes version and config reading Endpoints or EndpointSlice? |
| Client interprets the data | Do slice merging, status filtering, and port selection match requirements? |

Another trap is that EndpointSlice exists, yet the client calls an old API version. Kubernetes stopped serving `discovery.k8s.io/v1beta1` in 1.25; the migration target is `discovery.k8s.io/v1`. Therefore, merely seeing the word "EndpointSlice" in dependencies or manifests does not prove compatibility. [Deprecated API Migration Guide — Kubernetes](https://kubernetes.io/docs/reference/using-api/deprecation-guide/#endpointslice-v125)

Do not write down an assumed milestone like "Endpoints will definitely be removed in version X" without an official announcement. Check the target cluster's release notes and actual client behavior.

## 2. Key Differences Lie in the Data Model

| Aspect | Endpoints | EndpointSlice |
| --- | --- | --- |
| API | Core `v1` | `discovery.k8s.io/v1` |
| Relationship to a typical Service | One object with the same name as the Service | Multiple objects can be associated with one Service |
| Lookup method | By namespace and Service name | By namespace and label `kubernetes.io/service-name` |
| Addresses and ports | Inside `subsets` | Each slice has `addressType`, a `ports` list, and `endpoints` |
| Status | `addresses`, `notReadyAddresses` | `conditions.ready`, `serving`, `terminating` |
| Consumer responsibility | Read the relevant subsets | Merge all matching slices and deduplicate endpoints |

Traditional Endpoints can be truncated when a Service has too many backends. Beyond 1,000 endpoints, the object may hold at most 1,000 and carry the annotation `endpoints.kubernetes.io/over-capacity: truncated`. A client reading only that object will miss backends. [Over-capacity Endpoints — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/#over-capacity-endpoints)

EndpointSlice splits data across multiple objects. By default, the controller targets up to 100 endpoints per slice; do not multiply the slice count by 100 to guess Pod count. Slices can be partially filled or split by address family and port set. [EndpointSlices — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)

### Data-Reading Example

Suppose the Service has port 80 and forwards to a Pod port named `http`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: sck-lab
spec:
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
```

Backend Pods behind the Service declare port `http` as 8080. Abbreviated Endpoints data may look like:

```yaml
apiVersion: v1
kind: Endpoints
metadata:
  name: orders
  namespace: sck-lab
subsets:
  - addresses:
      - ip: 10.244.1.10
    notReadyAddresses:
      - ip: 10.244.2.20
    ports:
      - name: http
        port: 8080
        protocol: TCP
```

Below are two illustrative slices, with extra endpoints and metadata omitted:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-abc12
  namespace: sck-lab
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    port: 8080
    protocol: TCP
endpoints:
  - addresses:
      - 10.244.1.10
    conditions:
      ready: true
      serving: true
      terminating: false
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: orders-def34
  namespace: sck-lab
  labels:
    kubernetes.io/service-name: orders
addressType: IPv4
ports:
  - name: http
    port: 8080
    protocol: TCP
endpoints:
  - addresses:
      - 10.244.2.20
    conditions:
      ready: false
      serving: false
      terminating: false
```

This is a structural observation example, not a manifest to apply over controller-managed slices. Controller-generated suffixes can change; do not hardcode logic against a fixed name like `orders-abc12`.

With a policy that selects only ready endpoints, the expected discovery list in this example is `10.244.1.10:8080`. When calling a Pod IP directly, the port to use is the target port recorded in the slice; do not pair Service port 80 with a Pod IP.

## 3. Inventory Every Consumer Before Flipping the Flag

Upgrading one application does not automatically upgrade other components reading endpoints.

| Component | What to review |
| --- | --- |
| App using `DiscoveryClient` directly | Version, client family, namespace, API flag, and RBAC |
| Spring Cloud LoadBalancer | Does it pull Pod lists from `DiscoveryClient` or route via Service? |
| DiscoveryServer | Is this what actually calls the Kubernetes API on behalf of HTTP clients? |
| Configuration Watcher | Does its refresh mechanism use discovery to locate instances? |
| Operational scripts | Do they read `.subsets.addresses` or assume endpoint name equals Service name? |
| Custom libraries/controllers | Do they hardcode core API URLs, Endpoints models, or old object watches? |
| Dashboards and alerts | Are metrics based on a single Endpoints object or raw slice counts? |

Map out the actual call path before setting permissions:

```mermaid
flowchart LR
    A["gateway"] --> B["DiscoveryClient inside gateway"]
    B --> C["Kubernetes API: Service and EndpointSlice"]
    A --> D["HTTP DiscoveryClient"]
    D --> E["DiscoveryServer"]
    E --> C
    F["Configuration Watcher using discovery"] --> C
```

The diagram shows deployment patterns you may encounter; an application does not have to use both discovery paths at once. The ServiceAccount needing the new permissions belongs to the process actually calling the API.

For HTTP DiscoveryClient, namespace settings and server-side options must be verified on DiscoveryServer. Changing configuration only in `gateway` does not prove the server image switched to EndpointSlice. [DiscoveryClient for Kubernetes — Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

## 4. Confirm Support in Spring Cloud Kubernetes

In the lines cross-checked in this lesson, the property that enables EndpointSlice is:

```properties
spring.cloud.kubernetes.discovery.use-endpoint-slices=true
```

The Spring Cloud Kubernetes 5.0 reference documents the default as `false`, while requiring cluster API support and appropriate permissions. Do not assume upgrading Kubernetes or upgrading dependencies automatically flips this property to `true`. [Configuring EndpointSlice in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/discovery-client.html)

The property also exists in `KubernetesDiscoveryProperties` source at tags 3.3.0 and 5.0.0. These are concrete verification milestones, not a claim that all older versions support it identically. [3.3.0 Source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v3.3.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesDiscoveryProperties.java), [5.0.0 Source](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.0.0/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/KubernetesDiscoveryProperties.java)

Example discovery configuration scoped to the lab namespace:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - sck-lab
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
```

Before applying, check:

- Spring Boot, Cloud train, and Kubernetes starter are compatible.
- Only the starter/client family matching the current design is used.
- The property is effective on the process calling the API, not overridden by profiles or environment variables.
- The running version's Kubernetes client uses `discovery.k8s.io/v1`.
- Every configured namespace has corresponding read permissions.

Changing the discovery source may require recreating clients, informers, or caches. Roll out via a controlled startup/rollout; do not assume calling `/actuator/refresh` will switch the entire running mechanism.

## 5. Grant Permissions on the Right API Group

Permission to read core `endpoints` does not automatically grant permission to read `endpointslices` in `discovery.k8s.io`. RBAC distinguishes API groups and resources. A RoleBinding applies permissions within its namespace. [Using RBAC Authorization — Kubernetes](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)

The example below **adds** EndpointSlice permissions for the existing `gateway` ServiceAccount:

```yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: endpoint-slice-reader
  namespace: sck-lab
rules:
  - apiGroups:
      - discovery.k8s.io
    resources:
      - endpointslices
    verbs:
      - get
      - list
      - watch
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: gateway-endpoint-slice-reader
  namespace: sck-lab
subjects:
  - kind: ServiceAccount
    name: gateway
    namespace: sck-lab
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: endpoint-slice-reader
```

This is not the entirety of discovery permissions: the application may still need to read Services and other resources depending on enabled features. Keep necessary rules intact rather than replacing an entire existing Role with only this new rule.

Common mistakes:

- Writing `apiGroups: [""]` for EndpointSlice.
- Granting `get` when the client uses `list/watch` to build and update its cache.
- Binding the Role to backend `orders`'s ServiceAccount when `gateway` is the consumer.
- Enabling multi-namespace discovery while granting permissions in only one namespace.
- Putting the Service name in `resourceNames: ["orders"]` and assuming it grants read access to all slices of that Service.

Slice names are not fixed, and `list/watch` have specific constraints when restricted by name. A Service label filter also does not turn into an RBAC Role restriction. Adjust permissions to match the actual query mechanism rather than granting `cluster-admin`.

## 6. Inspect the Cluster Using the Right Identity

### 6.1. Inspect Available APIs and Data

```powershell
kubectl config current-context
kubectl version -o yaml
kubectl api-resources --api-group=discovery.k8s.io

$ns = 'sck-lab'
$serviceName = 'orders'

kubectl -n $ns get service $serviceName -o yaml
kubectl -n $ns get endpoints $serviceName -o yaml
kubectl -n $ns get endpointslices.discovery.k8s.io -l "kubernetes.io/service-name=$serviceName" -o yaml
```

Reading Endpoints during inventorying may emit deprecation warnings on newer clusters. Use those warnings to spot legacy consumers; do not treat silencing warnings as completing the migration.

Check the Service label, namespace, `addressType`, each port set, and endpoint conditions. A Service's EndpointSlices live in the same namespace; merely sharing a Service name in another namespace does not merge backend sets.

### 6.2. Check the Consumer's ServiceAccount

```powershell
kubectl -n $ns get pods -l app=gateway

# Replace with the actual consumer Pod name.
$consumerPodName = 'gateway-6b7c8d9f5c-abcde'
$consumerPod = kubectl -n $ns get pod $consumerPodName -o json | ConvertFrom-Json
$saName = $consumerPod.spec.serviceAccountName
$saIdentity = "system:serviceaccount:" + $ns + ":" + $saName

kubectl auth can-i list endpointslices.discovery.k8s.io -n $ns --as=$saIdentity
kubectl auth can-i watch endpointslices.discovery.k8s.io -n $ns --as=$saIdentity
kubectl auth can-i list services -n $ns --as=$saIdentity
```

`--as` requires the operator to have impersonation permissions. If impersonation is denied, you cannot infer the ServiceAccount's permissions yet. `kubectl get` succeeding with an admin account also does not replace checking the consumer's identity.

Afterward, inspect application logs, cache initialization errors, and API requests/audits if available in your environment. Evidence needs to show the process calling `/apis/discovery.k8s.io/v1/...`, not just that the property was written into a ConfigMap.

## 7. Review How Data Is Interpreted

### 7.1. Merge All Slices and Deduplicate

One Service can have multiple slices, and an endpoint can temporarily appear in multiple slices because updates arrive at watches/caches at different times. The consumer must assemble the complete network endpoint set rather than taking only the first element of the slice list. [Duplicate Endpoints — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#duplicate-endpoints)

If custom code exists, audit its assumptions:

- Does it use the Service name to `get` a single EndpointSlice?
- Does it read every slice matching the Service label in the target namespace?
- Does it handle slice adds, updates, deletes, and cache resynchronization?
- Does it distinguish address, port, and protocol when deduplicating?
- Does it retain stale data from deleted slices?

Do not deduplicate solely by Pod name: one target may have multiple ports, multiple address families, or no `targetRef` to a Pod. Nor should you use the slice name as a durable instance identifier.

### 7.2. Readiness and Termination Flow

| Condition | Meaning to evaluate |
| --- | --- |
| `ready` | Is the endpoint suitable for normal traffic under the API contract? |
| `serving` | Can the endpoint still serve; useful when considering draining |
| `terminating` | The endpoint is currently terminating |

Condition fields can be omitted; do not arbitrarily coerce an absent value to `false`. Read the nullable semantics and verify how your client version handles them. [EndpointSlice API Reference](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/)

In the normal case, `ready` aligns with serving and not terminating. A Service with `publishNotReadyAddresses: true` is an important exception: do not infer application health solely from `ready=true`. [EndpointSlice Conditions — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#conditions)

Readiness changing does not mean the JVM has stopped. Conversely, a terminating endpoint may still serve in-flight requests. Switching the discovery API does not create graceful shutdown or connection draining by itself; client and application behavior must be verified. [Pod and Endpoint Termination Flow — Kubernetes](https://kubernetes.io/docs/tutorials/services/pods-and-endpoint-termination-flow/)

### 7.3. Select the Right Port, Address Family, and Topology

Review Services with multiple ports, such as `http`, `https`, and management. Do not grab the first port and assume it is the business port. When a client configures a primary port, verify that name exists and matches the intended call target.

Each slice has an `addressType`; dual-stack Services can have IPv4 and IPv6 records. Two addresses do not necessarily represent two separate Pods. The client also needs connectivity over the selected address family.

Topology, zones, or hints may appear in the payload. A library reading EndpointSlices does not prove it enforces all Kubernetes traffic-distribution policies. When a client calls Pod IPs directly, inspect the actual instance selection algorithm.

## 8. Verify the List DiscoveryClient Actually Returns

Output from `kubectl` is raw input data; you also need to observe the result after application filtering, port selection, and caching.

In a lab application with Spring Web and `DiscoveryClient`, you can add a diagnostic controller:

```java
package vn.example.platform;

import java.util.List;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/internal/discovery")
public class DiscoveryInspectionController {
    private final DiscoveryClient discoveryClient;

    public DiscoveryInspectionController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/{serviceId}")
    public List<InstanceView> instances(
            @PathVariable("serviceId") String serviceId) {
        return discoveryClient.getInstances(serviceId).stream()
                .map(instance -> new InstanceView(
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure()))
                .toList();
    }

    public record InstanceView(
            String serviceId, String host, int port, boolean secure) {
    }
}
```

This diagnostic endpoint is meant for a lab or protected operations network because it exposes internal addresses. The example uses Java 17+ APIs; place the class in a Spring-scanned package.

In the first terminal:

```powershell
kubectl -n $ns port-forward pod/$consumerPodName 18080:8080
```

In the second terminal:

```powershell
curl.exe --max-time 5 http://127.0.0.1:18080/internal/discovery/orders
```

With the sample data in section 2 and a ready-only endpoint policy, the expected result contains host `10.244.1.10`, port `8080`, and omits `10.244.2.20`. Compare normalized address/port sets rather than JSON ordering.

Observe multiple times over a span longer than controller, watch, and client cache latencies. Two snapshots taken at different timestamps during an active rollout can differ without indicating a bug.

## 9. Verify LoadBalancer and Configuration Watcher

### LoadBalancer

Spring Cloud Kubernetes LoadBalancer has a Pod-selection path via `DiscoveryClient` and a Service path. In `POD` mode, changing the discovery source can directly alter the target address set. In `SERVICE` mode, selection points and traffic paths differ; testing must follow the active mode. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

Test business requests through the exact load-balanced client. Succeeding via Service DNS does not prove direct Pod IP calls via `DiscoveryClient` are also right. Conversely, there is no need to add discovery to an application just to shift backend APIs that Service infrastructure already manages.

### Configuration Watcher

With HTTP refresh using `DiscoveryClient`, the watcher must locate the right application instances and then send notifications. Review the image version, discovery properties, and ServiceAccount of the watcher itself or the server it relies on. [Configuration Watcher — Spring Cloud Kubernetes 5.0](https://docs.spring.io/spring-cloud-kubernetes/reference/5.0/spring-cloud-kubernetes-configuration-watcher.html)

An appropriate test is modifying a non-sensitive setting, such as `demo.message`, and verifying all eligible instances receive the new value. Seeing the ConfigMap update alone does not prove instance lookup and refresh succeeded.

Reading ConfigMaps/Secrets belongs to a separate configuration path; switching to EndpointSlice does not grant permissions to read them and does not alter mounted-file update behavior.

## 10. Selectorless Services Need a Separate Review

For Services with selectors, controllers typically create and update endpoints from Pods automatically. For selectorless Services, an organization's own script or controller may be the endpoint publisher.

EndpointSlice mirroring from legacy Endpoints was also marked deprecated starting in Kubernetes 1.33. Therefore, switching only the consumer to EndpointSlice while still relying on a publisher that writes Endpoints and expecting mirroring leaves the transition incomplete. [EndpointSlice Mirroring — Kubernetes](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#endpointslice-mirroring)

Example of an external Service and directly managed slice:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-external
  namespace: sck-lab
spec:
  ports:
    - name: http
      port: 80
      targetPort: 8080
---
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: inventory-external-v4
  namespace: sck-lab
  labels:
    kubernetes.io/service-name: inventory-external
    endpointslice.kubernetes.io/managed-by: learning-platform
addressType: IPv4
ports:
  - name: http
    port: 8080
    protocol: TCP
endpoints:
  - addresses:
      - 192.0.2.10
    conditions:
      ready: true
```

`192.0.2.10` is an illustrative address and must be replaced with a valid, routable backend. Manually setting `ready: true` is an assertion by the publisher; Kubernetes does not run readiness probes against this external backend.

Clarify who updates addresses, conditions, and slice lifecycles. Check Service-linking labels, ports, addresses, and publisher write permissions. Avoid letting an old publisher, mirroring, and a new publisher write inconsistent datasets for the same Service.

## 11. Test Scenarios During Upgrades

You do not need to test every Kubernetes feature; prioritize the assumptions your system relies on.

| Scenario | What must be proven |
| --- | --- |
| Small Service, one slice | Discovery returns the right host and target port |
| Service with multiple slices | No backends missed by reading only the first slice |
| One unready Pod | Client applies the configured instance selection policy |
| Scale up then down | New addresses appear; old addresses leave the cache |
| Rolling update | Instance set shifts within acceptable bounds; terminated targets are not kept too long |
| Multi-port Service | Does not pick the management port or confuse Service port with Pod port |
| Dual-stack if used | Right address family and connectivity; do not count addresses as Pod count |
| Selectorless Service if used | New publisher and consumers agree on the data |
| Watcher refresh if used | All required instances are discovered and updated |
| Client loses and recovers watch | Cache returns to accurate state; permission errors are not masked |

In a lab with active workloads, you can watch changes over time:

```powershell
kubectl -n $ns get endpointslices.discovery.k8s.io -l "kubernetes.io/service-name=$serviceName" -w
```

In another terminal, execute planned scaling or rollouts while calling the diagnostic endpoint and business requests. Do not scale workloads to thousands of Pods just to force multiple slices; use a test environment matched to available resources.

What should be compared is the set of eligible backends and serving behavior, not slice counts, instance ordering, or strictly equal request ratios. Connection reuse and LoadBalancer caches can skew simple request distribution expectations.

## 12. Phased Transition and Rollback Preparation

### Phase 1: Record Baseline State

Save in the deployment record:

- Versions of the application, Spring Cloud Kubernetes, client, and cluster.
- Related consumers/publishers, including DiscoveryServer and watcher images.
- Namespace, ServiceAccount, legacy permissions, and effective discovery settings.
- Normal backend pool, update latency, and current error rates.

### Phase 2: Add Prerequisites for Reading EndpointSlice

Grant the new permissions before deploying new consumers. Retain Endpoints permissions for legacy consumers still running. Verify API group/version and slice data before flipping the flag on a canary group.

### Phase 3: Verify Canary

Confirm the actual API source in use, successful cache initialization, accurate instance lists, and stable business requests. Test readiness transitions, scaling, or rollouts relevant to your system.

### Phase 4: Expand and Remove Legacy Dependencies

Migrate remaining consumers, update scripts, and update selectorless publishers if any. Only after all dependencies are gone should you revoke unused legacy permissions or settings.

Do not delete controller-managed Endpoints or slices to "force a test" in production. Verify via configuration, logs/API audits, and discovery outputs; failure-injection tests belong in a controlled environment.

### Rollback Conditions

Rolling back to reading Endpoints is feasible only while the legacy API and legacy data still exist in full, along with required read permissions. If Endpoints is truncated or publishers no longer populate legacy data, that is not an equivalent rollback path.

A rollback must restore the exact consumer image/configuration and account for related servers/watchers. Do not flip a flag on one application and assume the entire system reverted to its prior state.

## 13. Diagnosing Common Errors

| Symptom | Hypothesis to check first |
| --- | --- |
| 403 on EndpointSlice list/watch | Wrong API group, missing verb, wrong RoleBinding, or wrong namespace |
| API returns 404/resource not found | Client calling an unserved API version or wrong path |
| Service exists yet discovery is empty | Labels, namespace, cache, readiness, filter, or primary port |
| Only a subset of backends visible | Reading only one slice, flawed deduplication, or still using truncated Endpoints |
| Terminated backend still receives requests | Watch/cache not updating, LoadBalancer cache, or connection reuse policy |
| Calling Service DNS works yet client fails | Different data path, wrong Pod port, address family, or discovery permissions |
| Only some instances receive refresh | Watcher/server discovery, instance filtering, or refresh request path |
| Snapshot changes while Pod count stays constant | Slice repacking, status transitions, port changes, or address family shifts |

Review findings should answer four questions: **who publishes endpoints, who reads which API, by what rules do consumers select targets, and what evidence shows the target set stays accurate as workloads change**. That provides a safer basis for upgrading than merely changing a resource name in a `kubectl` command.
