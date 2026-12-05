# Impact of headless Services on the replica list

## Lesson objectives

In the **ServiceInstance and Ports** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson explains why a headless Service changes how target addresses are looked up via DNS yet does not automatically change the number of elements returned by `DiscoveryClient`.

After this lesson, you will be able to:

- Distinguish desired replica count, running Pod count, endpoint count, and `ServiceInstance` count.
- Explain the difference between DNS resolution and discovery via the Kubernetes API.
- Predict the instance list when a Pod is not Ready or a Service enables `publishNotReadyAddresses`.
- Choose between calling through a Service or calling individual Pods directly, while verifying the right port.

The example uses the Spring Boot application `catalog-api` in the `demo` namespace, with three Pods serving HTTP on port `8080`. IP addresses in this lesson are illustrative data only.

## 1. What does a headless Service change?

A regular Service is assigned a ClusterIP so clients can use a stable virtual address. For a headless Service, you set `spec.clusterIP: None`. Kubernetes allocates no ClusterIP and performs no load balancing through a virtual address for that Service. If the Service defines a selector, backends are still represented by EndpointSlices. [Kubernetes Service documentation](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services)

This creates two address-lookup paths to distinguish:

| Lookup Path | Regular Service | Headless Service |
| --- | --- | --- |
| DNS A/AAAA for Service name | Returns the ClusterIP for the configured address family | Returns the eligible published backend addresses |
| Discovery via Kubernetes API | Can read the endpoints behind the Service | Can also read the endpoints behind the Service |
| Connection target when calling by DNS | The Service's virtual IP | A backend address chosen by the client |
| Component picking the backend | Cluster Service forwarding mechanism | The client or another component on the path |

Example in an IPv4-only cluster:

~~~text
catalog-api.demo.svc.cluster.local
    -> 10.96.20.10                 # ClusterIP

catalog-api-headless.demo.svc.cluster.local
    -> 10.42.1.21, 10.42.2.35      # IPs of the two published backends
~~~

`cluster.local` is the assumed domain in this example; real clusters may use another domain. A/AAAA records contain IP addresses, not ports. DNS SRV records for named ports can supply additional port and target info. [Kubernetes DNS documentation](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/#services)

**You cannot use the number of IPs in a regular Service's DNS response to conclude the application has only one replica.** One ClusterIP can represent many backends.

## 2. DiscoveryClient does more than DNS resolution

With a Kubernetes `DiscoveryClient` implementation reading the Kubernetes API, the call:

~~~java
List<ServiceInstance> instances =
        discoveryClient.getInstances("catalog-api");
~~~

discovers instances from the discovery resources the client is configured to read. It does not simply query DNS, receive a ClusterIP, and construct a single instance.

Each `ServiceInstance` supplies data for calling a target, such as `serviceId`, `host`, `port`, `uri`, and metadata. Spring Cloud Kubernetes implementations can use Endpoints or EndpointSlices depending on configuration and version; `spring.cloud.kubernetes.discovery.use-endpoint-slices=true` selects the EndpointSlice path on supported versions. [Kubernetes DiscoveryClient documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html)

Therefore, if two Services select the same Pods and apply the same filtering conditions, switching to headless is not why a list would change from one element to three. `DiscoveryClient` can already see individual endpoints of a regular Service.

A helpful mental model:

~~~text
Deployment.spec.replicas
    -> number of Pods the controller tries to maintain

Service.spec.selector + Pod status
    -> backends represented in EndpointSlice

namespace + filters + readiness + port selection + data seen by client
    -> ServiceInstance list at query time

instance selection algorithm + HTTP connection
    -> backend actually receiving the request
~~~

These lines represent distinct layers. They do not form a strictly synchronized one-to-one count.

## 3. Example: three Pods yet only two usable instances

Suppose three Pods share the label `app: catalog-api`:

| Pod | IP | Running | Ready | HTTP Port |
| --- | --- | --- | --- | --- |
| catalog-api-a | 10.42.1.21 | Yes | Yes | 8080 |
| catalog-api-b | 10.42.2.35 | Yes | Yes | 8080 |
| catalog-api-c | 10.42.3.48 | Yes | No | 8080 |

Create two independent Services with the same selector. These are two separate objects for comparison, not a command converting a running Service:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog-api
  namespace: demo
spec:
  type: ClusterIP
  selector:
    app: catalog-api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
---
apiVersion: v1
kind: Service
metadata:
  name: catalog-api-headless
  namespace: demo
spec:
  type: ClusterIP
  clusterIP: None
  publishNotReadyAddresses: false
  selector:
    app: catalog-api
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: 8080
~~~

A headless Service here still has `type: ClusterIP`; there is no `type: Headless` value. Setting `clusterIP: None` disables allocating a virtual IP.

With discovery excluding not-ready endpoints, converged data, a single IPv4 address family, and one HTTP port, the expected output is:

~~~text
getInstances("catalog-api")
    catalog-api          10.42.1.21:8080
    catalog-api          10.42.2.35:8080

getInstances("catalog-api-headless")
    catalog-api-headless 10.42.1.21:8080
    catalog-api-headless 10.42.2.35:8080
~~~

Both lists contain the same set of network targets, while differing in `serviceId` because they belong to two differently named Services. Do not compare them by assuming the entire object or `instanceId` must be identical.

In this scenario:

~~~text
desired replicas               = 3
Running Pods                   = 3
Ready Pods                     = 2
instances per Service          = 2
ClusterIP of regular Service   = 1 IPv4 address
~~~

When the third Pod transitions to Ready, the list can grow to three once the relevant components update. The reason is an eligible backend becoming available, not because headless created an extra Pod.

## 4. Readiness and two easily confused mechanisms

### 4.1. Filtering on the Spring Cloud Kubernetes side

The following property controls whether addresses not marked ready by Kubernetes are included in discovery results:

~~~properties
spring.cloud.kubernetes.discovery.include-not-ready-addresses=false
~~~

The default value documented by Spring Cloud Kubernetes is `false`. Setting it to `true` can help observability tools looking for unready instances too; it can also introduce targets not yet fit for business traffic into the client's candidate list. [Discovery properties](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html)

This is a discovery-side setting. It does not change the Pod's readiness probe and does not force Kubernetes DNS to publish extra records.

### 4.2. Publishing endpoints on the Kubernetes Service side

A Service can enable:

~~~yaml
spec:
  clusterIP: None
  publishNotReadyAddresses: true
~~~

For Kubernetes-managed endpoints, this flag tells the controller to ignore ready/not-ready distinctions when publishing endpoints; the controller may represent an endpoint as ready even while the Pod is not Ready. Therefore, `include-not-ready-addresses=false` on the Spring side does not guarantee filtering out unready Pods in this case. [Service API definition](https://kubernetes.io/docs/reference/kubernetes-api/core/service-v1/)

Keeping the three-Pod example, assuming endpoints already exist and ignoring terminating state:

| publishNotReadyAddresses | include-not-ready-addresses | Expected Outcome |
| --- | --- | --- |
| false | false | Two ready endpoints |
| false | true | May also include the unready Pod's endpoint |
| true | false | May include all three because endpoints are published as ready |
| true | true | May also include all three |

This table shows predictions under the stated conditions, not a guarantee that every transient state yields a fixed count. A Pod without an IP yet or not yet added to endpoints by the controller does not appear solely because one of these two flags is enabled.

A real-world scenario is a group of peers needing to see one another before initialization completes. If readiness itself depends on finding peers, requiring every member to be Ready prior to discovery creates a deadlock. Publishing addresses early helps peer identification, though the application must still handle peers not yet serving business requests.

If you need both peer lookup and business calls, design two Services with different publishing policies: one Service for peer discovery and one Service for traffic requiring readiness. Make explicit which Service each client uses.

## 5. ServiceInstance count is not the official replica count

In the simple example, one IPv4 endpoint on one port corresponds to one Pod, making counting intuitive. In practice, check further:

- **Selector:** A Service may select fewer Pods than a Deployment, or select Pods from multiple workloads if labels overlap.
- **Namespace:** If discovery spans multiple namespaces, same-named Services can widen results beyond expectations.
- **Readiness and lifecycle:** Starting, terminating, or replaced Pods can appear differently across observation timestamps.
- **Multiple EndpointSlices:** One Service can have multiple slices. Counting slices is not counting backends.
- **Multiple address families and port groups:** One Pod or Service can appear across multiple network objects; reconcile identities and addresses before concluding extra replicas exist.
- **Manually managed endpoints:** A selectorless Service does not get controller-generated EndpointSlices from Pods; backends may not represent Deployment replicas.

An EndpointSlice can include `targetRef` pointing to a Pod along with `ready`, `serving`, and `terminating` conditions. When aggregating manually, inspect all slices belonging to the Service and deduplicate endpoints; never blindly count address rows. [EndpointSlice documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/)

To find the desired replica count, inspect the corresponding workload. To find targets a client can pick right now, inspect the client's own instance list. Those two questions require two different data sources.

## 6. Headless Service does not forward ports for the client

In the opening example, everything used `8080` to isolate the effect of headless. Consider a different configuration:

~~~yaml
ports:
  - name: http
    port: 80
    targetPort: 8080
~~~

With a regular Service, connections to `ClusterIP:80` can be forwarded to the backend on `8080`.

With a headless Service DNS name, A/AAAA takes the client to backend IPs. If the HTTP client constructs `http://catalog-api-headless:80`, it can connect straight to `PodIP:80`. Writing `targetPort: 8080` in YAML does not create an `80 -> 8080` forwarder at the Pod address.

Therefore, always verify the **host and port** pair the client actually uses:

~~~text
10.42.1.21:8080  # right target if the app listens on 8080
10.42.1.21:80    # not equivalent just because Service has port 80
~~~

With endpoint-based discovery, check the port represented in the endpoint resource and `ServiceInstance.getPort()`. When multiple ports exist, declare clear names and configure the primary port instead of relying on element order.

Headless does not enable HTTPS automatically. Scheme, port, and certificates must match the direct connection path to the backend; if TLS is used, also verify the name the client checks against certificates.

## 7. Which list does Spring Cloud LoadBalancer see?

Spring Cloud Kubernetes LoadBalancer has `POD` and `SERVICE` modes. In `POD` mode, it uses `DiscoveryClient` to fetch instances. `SERVICE` mode builds the target using the Service DNS name and Service port. [LoadBalancer documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html)

That leads to different ways of reading the results:

| Call Approach | Target Set the Application Must Understand |
| --- | --- |
| LoadBalancer POD mode | Instances returned by discovery after filtering and data refresh |
| LoadBalancer SERVICE mode with regular Service | Service name pointing to virtual IP; cluster forwards to backends |
| DNS call path to headless Service | Service name may resolve to multiple IPs; resolver and HTTP client behavior govern connectivity |

With headless, having multiple DNS addresses does not prove the client distributes calls evenly across Pods. Resolvers can cache; HTTP clients can reuse connections to one address. Counting requests over a kept-alive connection is not an adequate test of replica discovery.

When the goal is client-side Pod selection based on metadata or custom policies, inspect the `POD`-mode discovery path. When the goal is simply calling an API via a stable Service, a regular Service and Kubernetes DNS can satisfy the requirement without bringing per-Pod lists into the application.

## 8. Observing ServiceInstance in a Spring application

Assume the application already has a Kubernetes `DiscoveryClient` compatible with your Spring Boot/Spring Cloud version stack. Example configuration enabling EndpointSlice observation in the `demo` namespace:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - demo
        use-endpoint-slices: true
        include-not-ready-addresses: false
        primary-port-name: http
      loadbalancer:
        mode: POD
~~~

The `loadbalancer` block is only needed when the application integrates the corresponding LoadBalancer. Discovery properties must be placed on the component actually reading the Kubernetes API; if using Discovery Server over HTTP, configure and grant permissions on the server side under that architecture.

You can add a diagnostic controller in a lab environment:

~~~java
package example.discovery;

import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;

import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DiscoveryInspectionController {

    private final DiscoveryClient discoveryClient;

    public DiscoveryInspectionController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/{serviceId}")
    public List<Map<String, Object>> inspect(
            @PathVariable("serviceId") String serviceId) {

        return discoveryClient.getInstances(serviceId).stream()
                .map(this::describe)
                .toList();
    }

    private Map<String, Object> describe(ServiceInstance instance) {
        Map<String, Object> row = new LinkedHashMap<>();
        row.put("serviceId", instance.getServiceId());
        row.put("instanceId", instance.getInstanceId());
        row.put("host", instance.getHost());
        row.put("port", instance.getPort());
        row.put("uri", instance.getUri().toString());
        row.put("metadata", instance.getMetadata());
        return row;
    }
}
~~~

The Java snippet uses `Stream.toList()`, which requires Java 16 or later. Diagnostic routes should only be reachable in environments or networks authorized to observe infrastructure.

Call sequentially:

~~~text
GET /internal/discovery/catalog-api
GET /internal/discovery/catalog-api-headless
~~~

Compare the `host:port` sets, `serviceId`, and namespace in metadata if present. Do not rely on array order to assign meaning like "Pod number one", and do not treat an IP as a persistent member identifier after Pods are recreated.

This is a target-listing operation; the controller does not send HTTP requests to each target. Having instances in the list does not prove the network path, application, and TLS are all working.

## 9. RBAC must match the discovery path

An application making ordinary DNS calls does not need Kubernetes API read permissions just to resolve names. A client or Discovery Server reading the API must have the corresponding permissions.

The example below grants read permissions for Services and EndpointSlices in the `demo` namespace for the EndpointSlice path in this lesson:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: catalog-discovery-reader
  namespace: demo
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: catalog-discovery-reader
  namespace: demo
subjects:
  - kind: ServiceAccount
    name: catalog-caller
    namespace: demo
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: catalog-discovery-reader
~~~

Assume ServiceAccount `catalog-caller` already exists and the Pod calling the API uses that account. These permissions cover only the two resources under discussion, not a blanket permission set for every Spring Cloud Kubernetes feature.

If the client uses Endpoints, grant permissions on `endpoints` in the core API group. If another feature needs Pod metadata, check that feature's permission requirements too. Never add Secret or ConfigMap read permissions merely to fix missing EndpointSlice read permissions.

## 10. Verification workflow in a hands-on environment

The commands below are for learners running against a cluster that already hosts the corresponding example. They do not deploy workloads or create Services themselves.

### Step 1: Check selector and Service type

~~~sh
kubectl -n demo get service catalog-api catalog-api-headless -o yaml
kubectl -n demo get pods -l app=catalog-api -o wide
~~~

Check `clusterIP`, selector, `publishNotReadyAddresses`, port names, `port`, and `targetPort`. Inspect labels on the Pods rather than just looking at the Deployment name.

### Step 2: Read all EndpointSlices of each Service

~~~sh
kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api -o yaml

kubectl -n demo get endpointslices \
  -l kubernetes.io/service-name=catalog-api-headless -o yaml
~~~

Multi-line commands use POSIX shell syntax; in PowerShell, place the whole command on one line.

Record:

- `addressType`, `endpoints[].addresses`, and `targetRef` if present.
- `conditions.ready`, `serving`, and `terminating` if represented.
- `ports[].name` and `ports[].port`.

If the application reads Endpoints, also cross-check that exact resource:

~~~sh
kubectl -n demo get endpoints catalog-api catalog-api-headless -o yaml
~~~

### Step 3: Check DNS from a Pod inside the cluster

If a utility Pod `dns-tools` already exists and has `nslookup`:

~~~sh
kubectl -n demo exec dns-tools -- \
  nslookup catalog-api.demo.svc.cluster.local

kubectl -n demo exec dns-tools -- \
  nslookup catalog-api-headless.demo.svc.cluster.local
~~~

Distinguish the DNS server address in the output from the answer section for the Service. If DNS and API data do not match immediately, record the observation timestamp and account for propagation/cache delays before drawing conclusions.

### Step 4: Observe the application

Use the diagnostic controller from the previous section to fetch both lists. With converged data as in the example, expect both targets `10.42.1.21:8080` and `10.42.2.35:8080` in each list.

After a Pod changes readiness state in the test environment, re-observe both Kubernetes resources and the application output. Do not just wait a fixed interval and assume every cache layer has synchronized.

### Step 5: Verify which target receives requests

If the target application exposes an endpoint returning the Pod name, send multiple requests using the exact HTTP client used in practice. Compare against the discovered instance set while reviewing connection logs and errors.

This observation separates three questions: which targets the client sees, which target the client picks, and whether that target handles the request successfully.

## 11. Common diagnostic cases

| Symptom | What to Check |
| --- | --- |
| Headless DNS returns multiple IPs yet DiscoveryClient is empty | Namespace, Service filters, RBAC, selected discovery API, and client logs |
| Three Running Pods yet only two instances | Readiness, PodIP, remaining Pod's endpoint, and update timing |
| Enabling headless leaves instance count unchanged | Can be completely expected if discovery already listed individual endpoints |
| Set `include-not-ready-addresses=false` yet unready Pod still appears | `publishNotReadyAddresses` and actual endpoint ready state |
| Instance exists yet calls fail with connection refused | `host:port`, port the app actually listens on, and Pod lifecycle |
| Only one Pod receives most requests via headless DNS | Resolver, cache, connection pool, and how the HTTP client picks addresses |
| Two lists appear to contain duplicate replicas | Namespace scope, address families, multiple slices, and aggregation logic |
| Calling PodIP fails while calling Service succeeds | Port, NetworkPolicy, proxy/mesh path, and TLS across the two call paths |

For example, if `catalog-api-c` is not Ready yet appears in the list, do not immediately scale down replicas or change the LoadBalancer algorithm. First inspect that Pod's endpoint and check the address-publishing flag. That locates the cause at the data-producing layer before modifying the target-selection layer.

## 12. Feature selection for deployment

A headless Service fits when the application needs to identify individual backends or implement peer discovery itself. It does not supply a request-distribution algorithm, application health checks, or replica management.

For a Spring application that only needs to call an API via a Service name, start from concrete connectivity requirements. Only add `DiscoveryClient` and Spring Cloud LoadBalancer when the application needs an endpoint list, metadata, or client-side target selection.

ConfigMap, Secret, and Configuration Watcher serve configuration management within the module's scope, not generating replica lists for headless Services. If an application uses external configuration to control readiness or discovery, configuration updates must still be observed separately from endpoint changes.

When reading a `ServiceInstance` list, always tie it to **which Service, which namespace, which endpoint source, which readiness condition, and which port**. That gives you a solid basis for explaining why two, three, or zero targets appear at observation time.
