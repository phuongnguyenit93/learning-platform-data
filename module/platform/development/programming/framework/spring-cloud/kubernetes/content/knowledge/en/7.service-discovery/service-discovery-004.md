# Retrieving Replica Lists from Endpoint Resources

> Chapter: Service Discovery — Module: SPRING_CLOUD_KUBERNETES.

An order application needs to know which backend addresses the `catalog` service currently has in order to observe them or choose a call target. Reading `Deployment.spec.replicas` only tells you the desired Pod count. Reading the Service's ClusterIP only tells you the shared access point. To see the concrete network targets behind a Service, you need to read endpoint resources or use `DiscoveryClient` to convert that data into `ServiceInstance` objects.

This lesson focuses on the service discovery portion of Spring Cloud Kubernetes: going from a Service to an address list, understanding the conditions for including an address in the list, and reading the results in a Spring application. This is the input data that can feed Spring Cloud LoadBalancer. ConfigMaps, Secrets, and Configuration Watcher serve configuration concerns; there is no need to add those components just to list backends.

## 1. Objectives and assumptions of the example

After this lesson, you will be able to:

- Distinguish between desired replica count, Pod count, and discoverable network target count.
- Read the address groups and ports of `Endpoints`, as well as the addresses in `EndpointSlice`.
- Select ready addresses, pair them with the right backend port, and avoid double-counting.
- Call `DiscoveryClient.getInstances("catalog")` and explain each result.
- Reconcile Kubernetes data with Spring output when backends are missing or permission errors occur.

The example uses the `shop` namespace, the `catalog` Service, and application Pods listening for HTTP on port `8080`. The `10.42.x.x` addresses below are illustrative data. The manifests in this lesson are for reading structure; only the parts explicitly marked as deployment configuration are intended for applying in a lab environment.

The Java examples use `record` syntax, suitable for Java 17 and later. The observer application runs inside the cluster with Spring Web and a Kubernetes DiscoveryClient implementation. When declaring dependencies, use the compatible Spring Boot, Spring Cloud, and Spring Cloud Kubernetes versions managed by your project.

## 2. What is a "replica" in discovery results?

In this lesson, a discovered replica typically corresponds to a Pod address and an application port. However, the network unit and deployment unit do not always coincide.

| Concept | Example | Meaning when reading the list |
| --- | --- | --- |
| Desired replicas | `Deployment.spec.replicas: 3` | Controller target; does not prove three backends can receive requests |
| Pod | `catalog-a` | Unit running containers; a Pod may be starting up or not Ready |
| Service | `shop/catalog` | Stable identity defining the selector and serving ports |
| ClusterIP and Service port | `10.96.20.10:80` | Shared access point of the Service |
| Backend network target | `10.42.1.11:8080/TCP` | Specific address and port published via endpoint resources |
| `ServiceInstance` | `host=10.42.1.11`, `port=8080` | Spring's discovery view of a service target |

Consider a Deployment desiring three replicas:

| Pod | Pod IP | Status at observation time |
| --- | --- | --- |
| `catalog-a` | `10.42.1.11` | Ready |
| `catalog-b` | `10.42.2.12` | Ready |
| `catalog-c` | `10.42.3.13` | Not Ready |

With the typical policy of accepting only ready addresses, the HTTP candidate list has two elements. This does not contradict `replicas: 3`. A starting Pod may already have an IP while not yet being ready to receive business requests.

Nor should you infer backwards that two addresses always mean two Pods: there can be multiple address families, multiple ports, or non-Pod backends. When you need an actual Pod count, inspect the Pod reference and UID rather than just counting address lines.

## 3. From Service to endpoint resources

The following Service maps access port `80` to the port named `http` on Pods carrying the label `app: catalog`. In this example, that named port on the Pod is `8080`:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: shop
spec:
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
```

For a Service with a selector, Kubernetes maintains endpoint resources based on matching Pods. `port: 80` is the Service port; when connecting directly to a Pod, the right address in this scenario is `PodIP:8080`. Do not take `PodIP` and arbitrarily pair it with `80`. How a Service connects selectors, ports, and backends is described in the [Kubernetes Service documentation](https://kubernetes.io/docs/concepts/services-networking/service/).

```mermaid
flowchart LR
    S["Service shop/catalog"] --> E["Endpoints or EndpointSlices"]
    E --> D["Kubernetes DiscoveryClient"]
    D --> I["ServiceInstance list"]
    I --> O["Backend observation"]
    I --> L["Target selection via LoadBalancer if needed"]
    E -. "published address" .-> A["10.42.1.11:8080"]
    E -. "published address" .-> B["10.42.2.12:8080"]
```

This is a discovery data-flow diagram. It does not mean every HTTP request goes through the API server. The API server supplies control-plane data; connections to backends occur over the application network path.

Kubernetes has two commonly encountered resource types:

- `Endpoints` in the core `v1` API, useful when inspecting older configurations or legacy systems.
- `EndpointSlice` in `discovery.k8s.io/v1`, splitting the backend set across multiple objects.

`Endpoints` has been marked deprecated since Kubernetes 1.33 and can have its data truncated when a Service has more than 1,000 backends. For new designs, prefer the EndpointSlice path if the implementation in use supports it. Do not assume the library default automatically switches to this choice. See [Endpoints limitations](https://kubernetes.io/docs/concepts/services-networking/service/#endpoints-deprecated).

## 4. Reading the Endpoints structure

For the Service with a selector in the example, the `Endpoints` object with the same name and namespace may carry abbreviated data like the following:

```yaml
apiVersion: v1
kind: Endpoints
metadata:
  name: catalog
  namespace: shop
subsets:
  - addresses:
      - ip: 10.42.1.11
        targetRef:
          kind: Pod
          namespace: shop
          name: catalog-a
      - ip: 10.42.2.12
        targetRef:
          kind: Pod
          namespace: shop
          name: catalog-b
    notReadyAddresses:
      - ip: 10.42.3.13
        targetRef:
          kind: Pod
          namespace: shop
          name: catalog-c
    ports:
      - name: http
        protocol: TCP
        port: 8080
```

You can inspect the live object with the command:

```powershell
kubectl -n shop get endpoints catalog -o yaml
```

Within each `subset`, `addresses` holds addresses marked as ready, `notReadyAddresses` separates unready addresses, and `ports` applies to that group. A single address can be paired with multiple ports. `targetRef` lets you trace back to the backend object, if present. This is the structure of [EndpointSubset in the Kubernetes API](https://kubernetes.io/docs/reference/kubernetes-api/core/endpoints-v1/#EndpointSubset).

To build the HTTP list from the snapshot above, pick the `http/TCP` port within the same subset, pair it with the two addresses in `addresses`, and obtain:

```text
10.42.1.11:8080/TCP
10.42.2.12:8080/TCP
```

A clear traversal algorithm is:

```text
for each subset:
    select the port with name = http and protocol = TCP in this subset
    if missing or not uniquely determined: report configuration issue
    for each address in subset.addresses:
        add (namespace, service, address.ip, port.port, protocol)
deduplicate matching network targets
```

Extended example: a second subset has address `10.42.4.14` and port `http:9090`. The resulting entry must be `10.42.4.14:9090`; do not assign `8080` to this address just because the first subset had port `8080`.

Therefore, reading only `subsets[0]` or extracting a single shared port for the entire object can produce an inaccurate list.

## 5. Reading EndpointSlices and aggregating all backends

An equivalent EndpointSlice snapshot could look like:

```yaml
apiVersion: discovery.k8s.io/v1
kind: EndpointSlice
metadata:
  name: catalog-demo-a
  namespace: shop
  labels:
    kubernetes.io/service-name: catalog
addressType: IPv4
ports:
  - name: http
    protocol: TCP
    port: 8080
endpoints:
  - addresses:
      - 10.42.1.11
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: catalog-a
  - addresses:
      - 10.42.2.12
    conditions:
      ready: true
      serving: true
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: catalog-b
  - addresses:
      - 10.42.3.13
    conditions:
      ready: false
      serving: false
      terminating: false
    targetRef:
      kind: Pod
      namespace: shop
      name: catalog-c
```

Do not look up an EndpointSlice by exact Service name. Select all slices carrying the label linking them to the Service:

```powershell
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

A Service can be associated with multiple slices, with different ports or address families. You must iterate over all matching slices and deduplicate network targets; during updates, the same endpoint can appear in multiple slices. This linking mechanism and aggregation requirement are explained in the [EndpointSlices documentation](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

### 5.1. Selecting endpoints by condition

| Condition | How to interpret |
| --- | --- |
| `ready` | Endpoint is marked able to receive normal traffic |
| `serving` | Backend is still capable of serving, useful when observing termination |
| `terminating` | Endpoint is in the process of terminating |

By the API contract, an omitted `ready` value is interpreted as `true`; an omitted `terminating` value is interpreted as `false`. For choosing candidates for new requests, this example uses the policy: `ready` is not `false` and `terminating` is not `true`. This is the example's policy, not a guarantee that every DiscoveryClient version filters identically. See [EndpointConditions](https://kubernetes.io/docs/reference/kubernetes-api/discovery/endpoint-slice-v1/#EndpointConditions).

There is an exception to understand when interpreting health: if a Service enables `publishNotReadyAddresses`, endpoints can be published as ready even though the Pod is not actually ready to serve business traffic. Thus, always read endpoint conditions alongside the Service configuration, and do not turn the word `ready` into proof that an HTTP request will certainly succeed. [Kubernetes describes this exception under the ready condition](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/#ready).

### 5.2. Deduplication key depends on the goal

If the goal is a list of network targets, a suitable key is:

```text
(namespace, serviceName, addressType, address, port, protocol)
```

If the goal is a Pod count, consider the key `(namespace, targetRef.uid)` when `targetRef` actually points to a Pod and has a UID. Do not merge every endpoint lacking a UID into the same Pod; keep them in an unidentified group.

Self-check example for counting: a Pod with one IPv4 and one IPv6 address can contribute two network addresses while still being a single Pod. Likewise, a backend exposing an HTTP port and a management port does not become two application replicas.

## 6. Building the list manually from EndpointSlices with PowerShell

The following snippet is an example for learners running with an account permitted to read the `shop` namespace. It retrieves all slices for `catalog`, picks IPv4 and the `http/TCP` port, filters endpoints according to the policy stated above, and deduplicates them. Selecting only IPv4 is an intentional choice for this lab exercise, not a general-purpose reader for every cluster.

```powershell
$namespace = 'shop'
$serviceName = 'catalog'
$portName = 'http'

$raw = kubectl -n $namespace get endpointslices `
    -l "kubernetes.io/service-name=$serviceName" -o json

if ($LASTEXITCODE -ne 0) {
    throw 'Unable to read EndpointSlice; check connectivity and RBAC.'
}

$sliceList = ($raw -join "`n") | ConvertFrom-Json

$candidates = foreach ($slice in @($sliceList.items)) {
    if ($slice.addressType -ne 'IPv4') {
        continue
    }

    $ports = @($slice.ports | Where-Object {
        $_.name -eq $portName -and
        $_.protocol -eq 'TCP' -and
        $null -ne $_.port
    })

    if ($ports.Count -ne 1) {
        throw "Slice $($slice.metadata.name): unable to uniquely identify HTTP port."
    }

    foreach ($endpoint in @($slice.endpoints)) {
        $ready = ($null -eq $endpoint.conditions.ready) -or
                 ($endpoint.conditions.ready -eq $true)
        $terminating = $endpoint.conditions.terminating -eq $true

        if (-not $ready -or $terminating) {
            continue
        }

        foreach ($address in @($endpoint.addresses)) {
            [pscustomobject]@{
                Namespace   = $namespace
                Service     = $serviceName
                AddressType = $slice.addressType
                Address     = $address
                Port        = $ports[0].port
                Protocol    = 'TCP'
            }
        }
    }
}

$instances = @($candidates | Sort-Object `
    Namespace, Service, AddressType, Address, Port, Protocol -Unique)

$instances | Format-Table
"Number of IPv4 HTTP targets: $($instances.Count)"
```

With the sample snapshot, the expected output is the two targets `10.42.1.11:8080` and `10.42.2.12:8080`. This result is derived from the illustrative data, not a log run against a specific cluster.

Notice in the code that `$ports` is selected inside the per-slice loop. A Service using a named target port can have backends on different numeric ports; this code structure preserves the correct pairing between addresses and ports in each group.

API errors are surfaced as exceptions instead of being turned into "no replicas". If you receive an empty list after a successful read, still check the selector, namespace, address family, and port name before concluding the entire application has stopped.

## 7. Feeding data into Spring DiscoveryClient

In a Spring application, it is usually better to use the `DiscoveryClient` abstraction if the goal is simply to obtain service instances. This reduces custom Kubernetes resource-traversal code inside business applications.

The example below uses Fabric8 without deploying an additional DiscoveryServer. The two dependencies required in a Spring Boot project with a compatible BOM are:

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

The following configuration selects the `shop` namespace, requests EndpointSlices, and keeps unready addresses out of the discovery list:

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

`primary-port-name` helps pick the port when a Service has multiple ports; if a Service carries a `primary-port-name` label, check that label value as well. Enabling EndpointSlices also requires permission to read the corresponding API group. The options and starters here are documented in [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html); check the documentation branch matching your project's library version.

`spring.application.name: order-service` names the calling application. It does not create or rename the `catalog` Service in Kubernetes. The name passed to `getInstances` in the example remains the Service name to discover: `catalog`.

The main application class is placed in a parent package of the controller below:

```java
package example.discovery;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;

@SpringBootApplication
@EnableDiscoveryClient
public class DiscoveryApplication {
    public static void main(String[] args) {
        SpringApplication.run(DiscoveryApplication.class, args);
    }
}
```

The observer controller only reads data from the discovery list without sending requests to the backends:

```java
package example.discovery;

import java.time.Instant;
import java.util.Comparator;
import java.util.List;

import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class CatalogDiscoveryController {
    private final DiscoveryClient discoveryClient;

    public CatalogDiscoveryController(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @GetMapping("/internal/discovery/catalog")
    public DiscoverySnapshot catalog() {
        List<InstanceView> instances = discoveryClient.getInstances("catalog")
                .stream()
                .map(instance -> new InstanceView(
                        instance.getServiceId(),
                        instance.getInstanceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.getUri().toString(),
                        instance.isSecure()))
                .sorted(Comparator.comparing(InstanceView::host)
                        .thenComparingInt(InstanceView::port))
                .toList();

        return new DiscoverySnapshot(Instant.now(), instances.size(), instances);
    }

    public record InstanceView(
            String serviceId,
            String instanceId,
            String host,
            int port,
            String uri,
            boolean secure) {
    }

    public record DiscoverySnapshot(
            Instant observedAt,
            int instanceCount,
            List<InstanceView> instances) {
    }
}
```

An illustrative response payload might be:

```json
{
  "observedAt": "2026-11-24T03:00:00Z",
  "instanceCount": 2,
  "instances": [
    {
      "serviceId": "catalog",
      "instanceId": "example-instance-a",
      "host": "10.42.1.11",
      "port": 8080,
      "uri": "http://10.42.1.11:8080",
      "secure": false
    },
    {
      "serviceId": "catalog",
      "instanceId": "example-instance-b",
      "host": "10.42.2.12",
      "port": 8080,
      "uri": "http://10.42.2.12:8080",
      "secure": false
    }
  ]
}
```

The `instanceId` values in the JSON are mocked placeholders; do not write code that depends on that string format. Treat it as an implementation-supplied identifier rather than parsing the string to deduce a Pod name.

`observedAt` is the time the controller created the response. It is not the time Kubernetes verified backend health, nor does it prove the cache was just synchronized. `instanceCount` is the size of the observed list, not the Deployment's replica field.

The `/internal/discovery/catalog` endpoint is intended for lab exercises or internal observation; if deployed in a real system, place it behind authentication and access restrictions because the response reveals internal network addresses.

## 8. Granting read permissions to the observer application

An illustrative deployment configuration uses a dedicated ServiceAccount as follows:

```yaml
apiVersion: v1
kind: ServiceAccount
metadata:
  name: discovery-reader
  namespace: shop
---
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services", "pods"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
---
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: discovery-reader
    namespace: shop
roleRef:
  apiGroup: rbac.authorization.k8s.io
  kind: Role
  name: discovery-reader
```

In the Pod template of the Deployment running `order-service`, specify:

```yaml
spec:
  template:
    spec:
      serviceAccountName: discovery-reader
```

This final snippet is a patch to merge into the existing Deployment, not a complete Deployment manifest.

The illustrative Role grants read access to `pods` to satisfy implementations or metadata features that access Pods; a program that only reads EndpointSlices directly as in section 6 does not automatically need that permission. If using the legacy `Endpoints` path, add read access for `endpoints` in the core API group as needed.

The Role only takes effect within the `shop` namespace; the RoleBinding links that permission to the ServiceAccount. Having `get` on a single object does not replace `list` and `watch`, which clients may use to initialize and maintain data. No write permissions or Secret read permissions are needed for this example. See the [Role and RoleBinding contract](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

You can verify permissions with an administrative account allowed to impersonate the ServiceAccount:

```powershell
kubectl auth can-i list services -n shop --as=system:serviceaccount:shop:discovery-reader
kubectl auth can-i list endpointslices.discovery.k8s.io -n shop --as=system:serviceaccount:shop:discovery-reader
kubectl auth can-i watch endpointslices.discovery.k8s.io -n shop --as=system:serviceaccount:shop:discovery-reader
```

If your account lacks impersonation permission, ask an operator to run that check. Succeeding with `kubectl get` under a personal account does not prove the application Pod can read the API.

## 9. Reconciling results when backends change

Assume the lab environment already has the `catalog` Deployment, the Service from section 3, and a Pod template declaring port `http:8080`. Observe in order:

```powershell
kubectl -n shop get service catalog -o yaml
kubectl -n shop get pods -l app=catalog -o wide
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -o yaml
```

First, compare the Service's selector with the Pod labels and verify the target port name. Next, note which addresses are published, their conditions, and the actual backend port. Finally, compare against the `/internal/discovery/catalog` response from the observer application.

In a lab namespace where changing the replica count is allowed, you can scale up Pods and watch:

```powershell
kubectl -n shop scale deployment catalog --replicas=4
kubectl -n shop get pods -l app=catalog -w
```

Use another terminal window to watch the endpoint resources:

```powershell
kubectl -n shop get endpointslices -l kubernetes.io/service-name=catalog -w
```

Once observation is complete, stop the watch command with `Ctrl+C`. If the lab requires restoring the replica count, return the Deployment to the value recorded before the change.

Example of a plausible progression when scaling from three to four replicas:

| Illustrative point in time | Pods created | Ready Pods | HTTP targets visible after convergence |
| --- | --- | --- | --- |
| Before scaling | 3 | 3 | 3 |
| New Pod just received an IP | 4 | 3 | 3 |
| New Pod passes readiness | 4 | 4 | 4 |

These rows are illustrative examples for explanation, not guarantees of update timing. There is latency between Pod status, endpoint resources, and data observed by the client. Take snapshots close together in time; do not compare pre-scale data against post-scale results and treat the difference as a discovery bug.

If you want to test a Not Ready scenario, use a lab backend with a readiness probe and a controlled way to fail the probe. Do not disable readiness just to force the instance count to equal the desired replica count.

## 10. Diagnosing missing or wrong lists

| Symptom | What to check first | Proper interpretation |
| --- | --- | --- |
| No slices for `catalog` | Namespace, whether Service has a selector, Pod labels | You may be searching the wrong scope or no backends are published yet |
| Slice has addresses but HTTP list is empty | `ready`, `terminating`, `addressType`, port name and protocol | Filters may exclude all addresses; not enough to conclude no Pods exist |
| API returns `403 Forbidden` | RoleBinding, effective ServiceAccount, denied API group and verb | This is a permission error; handle separately from a valid empty list |
| Spring sees fewer instances than replicas | Readiness, discovery scope, snapshot, and latency | Desired deployment count differs from currently discovered backends |
| Correct IP but calls fail | Backend port, HTTP/HTTPS, listener, and NetworkPolicy | Accurate discovery data does not guarantee network reachability |
| Target count jumps unexpectedly | Multiple ports, dual-stack, duplicate slices, or multiple namespaces | Redefine the counting unit and deduplication key |
| List retains stale addresses for long | Dropped watch, sync error, caching layer, or self-managed list | Inspect data source and logs before tuning cache durations |

For `403`, read the exact denied resource in the logs. Permission to read `endpoints` does not grant permission to read `endpointslices`, as they belong to different API groups.

For connection errors, test from where the calling application runs. A workstation failing to reach a Pod IP does not prove that Pod IP is wrong; the workstation's network path can differ from the path inside the cluster.

Do not catch every exception and return an empty list just to "keep the app running". Doing so makes API failures, permission errors, and true zero-backend states indistinguishable.

## 11. Using the discovery list for its intended purpose

An endpoint list is suitable for observing backends, supplying candidates to a load balancer, or cross-checking behavior when Pods change. It should not become an IP list copied into static configuration.

If the application only needs to call `http://catalog.shop.svc:80`, a Kubernetes Service and DNS may already meet the need. Only add Spring Cloud Kubernetes DiscoveryClient when you need an instance list or Spring discovery abstraction integration. Only add Spring Cloud LoadBalancer when the application genuinely needs to participate in instance selection.

A list with two instances does not imply the first instance is the best target. Do not default to `getInstances("catalog").get(0)` for every request; observation order is not a load distribution algorithm, and the list may be empty.

For cached implementations, avoid storing `getInstances` results indefinitely in a variable and reusing them. When Pods are replaced, stale addresses must be removed from the candidate set. Discovery reflects observed state; timeouts, connection error handling, and an appropriate retry policy remain the responsibility of the service call path.

Configuration Watcher, which tracks configuration changes, is not a tool for updating backend lists in this lesson. Do not add ConfigMap or Secret read permissions to fix a missing EndpointSlice permission error.

## 12. Key takeaways

- Start from the Service and namespace to discover, then follow through to the associated endpoint resources.
- With `Endpoints`, preserve the address-to-port relationship within each subset. With EndpointSlices, aggregate all slices for the Service.
- Filter backend ports and endpoint conditions according to your intended use; never pair a Service port arbitrarily with a Pod IP.
- Counting network targets and counting Pods are two different measurements; `replicas` is yet another metric.
- `DiscoveryClient.getInstances` provides Spring's view of the observed instance set. Scope RBAC properly and distinguish API read errors from a valid empty list.
