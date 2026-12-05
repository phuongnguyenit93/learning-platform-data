# Distinguishing Pod IP, ClusterIP, and DNS addresses

Part of the **ServiceInstance and Ports** chapter of the **SPRING_CLOUD_KUBERNETES** module.

When integrating Spring applications with Kubernetes, the same service can be represented by a logical name in DiscoveryClient, a Pod address, a ClusterIP, or a DNS name. Confusing these values often leads to calling the right application on the wrong port, connecting successfully inside the cluster while failing on a developer machine, or adding discovery mechanisms when DNS already meets the requirement.

The module covers DiscoveryClient, ConfigMap, Secret, Spring Cloud LoadBalancer, Configuration Watcher, RBAC, and Pod health monitoring. This lesson focuses on the meaning of addresses and ports, helping you read `ServiceInstance` accurately and choose the necessary connection path for your deployment.

After this lesson, you will be able to:

- Identify which address points to a Pod and which represents a Kubernetes Service.
- Explain what a regular Service's DNS resolves to and why a headless Service behaves differently.
- Pair `host`, `port`, and `scheme` accurately when reading a `ServiceInstance` or constructing a URI.
- Cross-check discovery results against the Service, EndpointSlice, and DNS queries inside the cluster.
- Distinguish address-discovery failures, name-resolution failures, and application-connection failures.

## 1. One service, multiple address representations

Suppose the `inventory-api` service runs in the `address-lab` namespace with two Pods and one Service:

| Component | Illustrative Value |
| --- | --- |
| Kubernetes Service name | `inventory-api` |
| Namespace | `address-lab` |
| First Pod | `10.244.1.23`, application listening on port `8080` |
| Second Pod | `10.244.2.37`, application listening on port `8080` |
| Service ClusterIP | `10.96.40.12` |
| Service port | `80` |
| Target port on Pod | `8080` |
| Service DNS | `inventory-api.address-lab.svc.cluster.local` |

These IPs are illustrative data; your cluster will assign different addresses. This lesson uses `cluster.local` as the assumed cluster domain. If your cluster uses a different domain, substitute the corresponding suffix.

The Service is defined as follows:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
  namespace: address-lab
spec:
  type: ClusterIP
  selector:
    app: inventory-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
~~~

In the selected Pod, the port named `http` corresponds to the application port:

~~~yaml
ports:
  - name: http
    containerPort: 8080
~~~

From here, there are three ways to represent the connection target:

~~~text
A specific Pod:
http://10.244.1.23:8080/

Service via virtual address:
http://10.96.40.12:80/

Service via DNS name:
http://inventory-api.address-lab.svc.cluster.local:80/
~~~

These three URIs can yield the same business response, but the lookup path and the component responsible for selecting the backend differ. Never swap one host for another while keeping the same port without verifying the meaning of the address–port pair.

## 2. Pod IP: the address of an execution unit

A Pod IP allows a client to communicate with a specific Pod when networking and access policies permit it. Containers in the same Pod share a network namespace; two containers in the same Pod do not have two separate Pod IPs for external clients to choose between. [Kubernetes networking model](https://kubernetes.io/docs/concepts/services-networking/).

In the example, calling:

~~~text
http://10.244.1.23:8080/
~~~

means targeting the port 8080 listener on the Pod with that IP. The call does not need to pass through the `inventory-api` Service ClusterIP for the Service to pick a Pod.

"Calling a Pod directly" describes how the target address is chosen. Along the network path there can still be a CNI, NetworkPolicy, sidecar, or other networking mechanism. You cannot assume that calling a Pod IP bypasses all control layers.

### 2.1. Stability of a Pod IP

A Pod can be replaced during a rollout, rescheduling, or when a controller creates new replicas. A container process restarting inside the same Pod is different from the entire Pod being replaced. When a new Pod appears, you should not expect it to keep the old Pod's address.

Therefore, never hardcode Pod IPs into long-lived business configuration. If you need per-instance selection, use a discovery source that tracks endpoint lifecycles and handle address changes occurring between instance selection and connection.

An address that previously succeeded is also not a permanent identifier for a replica. Diagnostic logs should include the observation timestamp, namespace, and related Pod info when available.

### 2.2. When is choosing a Pod IP useful?

Suitable scenarios include inspecting a specific instance, client-side load balancing, or protocols that need to know the peer list. Each scenario must handle disappearing endpoints, timeouts, and readiness changes.

A Pod IP is not the default choice for every client. If you only need to call an HTTP service inside the cluster, the Service's DNS name is usually the simpler starting point.

## 3. ClusterIP: a virtual address representing the Service

A ClusterIP is the Kubernetes Service's address within the service network space. The Service defines a backend set; the cluster's networking mechanism routes traffic to an eligible endpoint.

In the example above:

~~~text
10.96.40.12:80 -> an endpoint such as 10.244.1.23:8080
~~~

A ClusterIP is not the IP of a dedicated container running "the Service". Depending on the infrastructure, the implementation may rely on kube-proxy or an alternative networking component. Do not picture an application process actively listening directly on that virtual address. [Services and Kubernetes virtual IPs](https://kubernetes.io/docs/concepts/services-networking/service/).

### 3.1. Stability scope

A ClusterIP generally remains unchanged for the lifetime of the Service, even when the backing Pods change. If you delete and recreate the Service, the allocated address may differ. The DNS name lets clients keep referencing the Service by name instead of storing this IP.

By Kubernetes network design, a ClusterIP serves in-cluster connectivity. A developer laptop or external machine does not automatically have a route to it. An environment with a VPN, routing, or dedicated gateway may extend reachability, but that is additional network configuration.

### 3.2. ClusterIP does not mean a single fixed Pod

Multiple connections to the same ClusterIP can reach different Pods. An established TCP connection generally stays bound to that connection's backend; HTTP keep-alive or HTTP/2 may reuse the connection for multiple requests.

Therefore, calling a URL repeatedly and seeing the same Pod name several times does not prove the Service has only one backend. Conversely, receiving two different Pod names on two calls does not prove the distribution mechanism always splits every request evenly.

Availability also depends on endpoints, readiness, traffic policies, and network state. Having a ClusterIP does not guarantee the application will always respond successfully.

## 4. DNS: a name to locate the target, not a new network port

For the regular Service in the example:

~~~text
inventory-api.address-lab.svc.cluster.local
    -> 10.96.40.12
~~~

DNS resolves a name to an address. Once the address is obtained, the client connects to the port in the URI. For a regular Service, the DNS name is a way to reference the ClusterIP; there is no extra "DNS proxy" tier forwarding every HTTP packet.

### 4.1. Short names and namespaces

Inside a Pod with standard Kubernetes DNS configuration, you can encounter these forms:

| Name Form | Meaning in Example |
| --- | --- |
| `inventory-api` | Short name, searched using the calling Pod's search domains |
| `inventory-api.address-lab` | Includes the namespace under standard DNS configuration |
| `inventory-api.address-lab.svc.cluster.local` | Fully qualified name under the lesson's assumed cluster domain |

If the client is also in `address-lab`, the short name is usually sufficient. If the client is in another namespace, the short name might point to a same-named Service in the client's own namespace or resolve to nothing. Always specify the namespace explicitly when designing cross-namespace calls.

Kubernetes configures search domains for Pods; a regular Service's DNS name has an A or AAAA record matching its ClusterIP. A headless Service is an exception covered separately later. [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

Do not apply Pod search-domain rules directly to a laptop. A developer machine may use corporate or public Internet DNS and has no knowledge of the cluster's internal zone.

### 4.2. DNS A/AAAA records do not supply the HTTP port

Successfully resolving `inventory-api.address-lab.svc.cluster.local` does not tell you to use port 8080. For the Service in the example, the client uses port 80 because `spec.ports[].port` is 80.

SRV records can describe named ports, but a standard HTTP client does not automatically perform an SRV lookup simply because it received an HTTP URL. When configuring the URL, you still must know the appropriate scheme and port.

The port name `http` is a configuration name, not a command causing the server to open port 80 automatically. Similarly, using `https://` requires a matching listener and TLS setup; changing the scheme in the URI does not turn an HTTP listener into HTTPS.

## 5. Pairing the right address with the right port

With Service `port: 80`, `targetPort: http`, and a Pod port named `http` at 8080:

| Connection Target | Port Used in Example | Explanation |
| --- | --- | --- |
| Pod IP `10.244.1.23` | `8080` | This is the listener port on the endpoint |
| ClusterIP `10.96.40.12` | `80` | This is the port exposed by the Service |
| Regular Service DNS | `80` | The name resolves to the ClusterIP |
| `localhost` inside client Pod | Port of a process inside the client Pod itself | Does not automatically represent the inventory Service |
| Headless DNS in extended lab | `8080` | The name resolves to Pod IPs; there is no virtual IP mapping 80 to 8080 |

Two common mispairings are:

~~~text
http://10.244.1.23:80/
http://10.96.40.12:8080/
~~~

In the example, no configuration guarantees either address serves HTTP. The bug is not that "Kubernetes hasn't updated DNS yet"; the client combined a host from one layer with a port from another layer.

### 5.1. containerPort does not start a listener

Declaring `containerPort: 8080` documents the port and allows referencing it by name. The application inside the container must still actually open a listener on port 8080.

If the server binds only to loopback inside the Pod, access via the Pod IP may not work as expected. Always check the application configuration as well, not just the manifest.

### 5.2. host, port, scheme, and URI are distinct fields

A valid representation:

~~~text
host   = 10.244.1.23
port   = 8080
scheme = http
uri    = http://10.244.1.23:8080
~~~

Do not pass `http://10.244.1.23:8080` into the `host` field when an API expects separate host and port values. With IPv6, a URI also needs square brackets around the address, such as `http://[fd00::23]:8080/`; using URI builder APIs or library-provided URIs avoids many string-concatenation errors.

A URI without an explicit port may default to the scheme's standard port on the HTTP client side. That is different from Kubernetes automatically inferring `targetPort` from a DNS name.

## 6. What does ServiceInstance represent in Spring Cloud Kubernetes?

`DiscoveryClient.getInstances("inventory-api")` queries instances by service name. This argument is the service ID understood by the discovery provider; in Spring Cloud Kubernetes, it is typically the Kubernetes Service name within the configured namespace scope.

Endpoint-based discovery results usually contain the addresses of the instances behind the Service. Consequently, a `ServiceInstance` having `serviceId` `inventory-api` while its `host` is a Pod IP is completely normal.

Illustrative example when discovering endpoints of the Service in this lesson:

~~~json
[
  {
    "serviceId": "inventory-api",
    "host": "10.244.1.23",
    "port": 8080,
    "uri": "http://10.244.1.23:8080"
  },
  {
    "serviceId": "inventory-api",
    "host": "10.244.2.37",
    "port": 8080,
    "uri": "http://10.244.2.37:8080"
  }
]
~~~

This is a simplified representation that an observation app might produce, not a guarantee that every version serializes `ServiceInstance` to this exact JSON. Compare `host` against the address and `port` against the actual endpoint port; do not take the Service's port 80 and assign it to every instance.

Spring Cloud Kubernetes exposes fields such as `serviceId`, `host`, `port`, `URI`, and instance metadata. Port selection also depends on configuration when a Service defines multiple ports. [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 6.1. Do not assume host is always a Pod IP

The meaning of `host` depends on the provider and the discovered object kind. An `ExternalName` Service can resolve to an external DNS name instead of a Pod IP. A selectorless Service can also be backed by operator-managed endpoints.

Therefore, the right rule is: **read host together with port and the instance source**. Do not assume "every ServiceInstance host is a ClusterIP", and do not hardcode "every host is always a Pod IP".

Service ID is a logical name for looking up an instance list. It is not proof that the client's operating system can resolve that exact string via DNS.

### 6.2. Java code to inspect the data

The example uses Java 17 or later, Spring Boot, and a compatible Spring Cloud Kubernetes discovery starter, such as the Fabric8 starter. Versions should be managed by an appropriate project BOM.

The following configuration class can be placed in a package scanned by the application:

~~~java
package example.discovery;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.CommandLineRunner;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.cloud.client.discovery.EnableDiscoveryClient;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration
@EnableDiscoveryClient
@Profile("address-inspection")
public class AddressInspectionConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(AddressInspectionConfiguration.class);

    @Bean
    CommandLineRunner inspectInventory(DiscoveryClient discoveryClient) {
        return args -> {
            var instances =
                    discoveryClient.getInstances("inventory-api");

            for (var instance : instances) {
                log.info("serviceId={}, host={}, port={}, uri={}",
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.getUri());
            }

            log.info("instanceCount={}", instances.size());
        };
    }
}
~~~

Configuration for the example running inside the cluster:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        all-namespaces: false
        namespaces:
          - address-lab
        use-endpoint-slices: true
        primary-port-name: http
~~~

Enable the `address-inspection` profile for the inspection run. Grant the ServiceAccount permissions to read the corresponding Services and EndpointSlices; if the backend or other features access additional resources, read permissions must match those requirements too.

This example only logs address data; it does not call every URI and does not treat the instance count as a health check result. If the discovery cache is not yet populated or endpoints are changing, re-read after the system converges rather than drawing conclusions from a single log line.

You do not need to enable ConfigMap, Secret, or Configuration Watcher merely to read addresses. Configuration features neither create network routes to Pods nor change the meaning of a ClusterIP.

## 7. Calling standard DNS and calling via LoadBalancer are two distinct paths

An application can use a standard HTTP client:

~~~text
Input URL:
http://inventory-api.address-lab.svc.cluster.local:80/

Flow:
DNS -> ClusterIP:80 -> Pod endpoint:8080
~~~

On this path, the HTTP client is not required to use DiscoveryClient. The ability to read the Kubernetes API is also not a prerequisite just to resolve DNS and call the Service.

An HTTP client integrated with Spring Cloud LoadBalancer can accept a logical URL:

~~~text
Input URL:
http://inventory-api/

Possible flow:
service ID -> instance source -> pick a target -> connect
~~~

Visually similar URLs do not guarantee the same internal mechanism. You must know which client beans carry LoadBalancer interceptors or filters.

### 7.1. POD and SERVICE in Spring Cloud Kubernetes LoadBalancer

Spring Cloud Kubernetes LoadBalancer supports `POD` and `SERVICE` modes, configured via `spring.cloud.kubernetes.loadbalancer.mode`. `POD` mode uses DiscoveryClient to fetch instances; `SERVICE` mode builds the target from the Service and Service port. [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Two diagrams illustrating the same `inventory-api`:

~~~text
POD:
Logical URL inventory-api
 -> DiscoveryClient
 -> select 10.244.1.23:8080
 -> selected Pod

SERVICE:
Logical URL inventory-api
 -> resolve Service and namespace
 -> inventory-api.address-lab.svc.cluster.local:80
 -> Service mechanism selects endpoint
~~~

Changing the LoadBalancer mode does not mean every other `DiscoveryClient.getInstances()` call in the application turns into a list of ClusterIPs. Those are separate usage points with their own contracts.

A LoadBalancer-enabled client may also treat the entire hostname in the URL as a service ID. Therefore, do not arbitrarily pass a Kubernetes FQDN into a client expecting a logical name and assume it will use DNS like a regular client. Choose a client and address source consistent with your call path.

### 7.2. Avoid adding unnecessary target-selection layers

If the client has already chosen a Pod IP from discovery, the Kubernetes Service does not perform an extra backend selection step via ClusterIP for that address. If the client targets the Service, the Service layer still participates in routing the connection to an endpoint.

The goal is not to maximize the number of load-balancing layers. Determine which layer is responsible for picking replicas, refreshing endpoints, enforcing timeouts, and handling failed connections.

Do not cache a Pod IP indefinitely simply because a Circuit Breaker is configured. Likewise, do not assume DNS will switch backends for an already open HTTP/2 connection.

## 8. Two exceptions where a DNS name does not point to a ClusterIP

### 8.1. Headless Service

A headless Service sets `clusterIP: None`. With the Pod selector in the example, DNS can return the corresponding Pod addresses directly instead of a virtual IP.

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: inventory-peers
  namespace: address-lab
spec:
  clusterIP: None
  selector:
    app: inventory-demo
  ports:
    - name: http
      protocol: TCP
      port: 8080
      targetPort: http
~~~

Here, DNS for `inventory-peers` directs the client to the endpoints; there is no ClusterIP translation step mapping port 80 to 8080. The example chooses port 8080 to match the Pod listener.

~~~text
inventory-peers.address-lab.svc.cluster.local
    -> 10.244.1.23
    -> 10.244.2.37

HTTP connection:
http://inventory-peers.address-lab.svc.cluster.local:8080/
~~~

The client or resolver decides how to use the returned addresses. A DNS record list does not guarantee even per-request distribution, does not replace connection error handling, and can be affected by caching.

The published address set also depends on readiness and Service policy. Do not assume headless DNS always returns every Pod regardless of status. If you need stable per-peer identity, design hostnames, subdomains, or a StatefulSet appropriately. [Headless Services in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services).

### 8.2. ExternalName

A Service of type `ExternalName` can define an internal DNS alias to another hostname:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: partner-api
  namespace: address-lab
spec:
  type: ExternalName
  externalName: api.partner.example
~~~

DNS for the Service name returns a CNAME relationship; it does not create a Pod proxy mechanism or port mapping for the external hostname. HTTP or HTTPS access still depends on the port, Host header, SNI, and target certificate.

This example only illustrates the structure; `api.partner.example` is not a live lab endpoint being provided. When using discovery for ExternalName, verify the support and configuration of your Spring provider.

These two exceptions show that "DNS address" is simply a naming mechanism. To know whether a name leads to a Pod, a ClusterIP, or an external system, check both the Service type and the resolution result.

## 9. Lab: verifying the three access paths

### 9.1. Preparing dedicated workloads for the lab

You need a test cluster, `kubectl`, permission to create resources in the lab namespace, and the ability to pull the BusyBox image. The commands in this lesson are for you to execute; addresses, Pod names, and startup times depend on your cluster.

Save the following manifest in your lab environment and apply it with `kubectl apply -f <file>`:

~~~yaml
apiVersion: v1
kind: Namespace
metadata:
  name: address-lab
---
apiVersion: apps/v1
kind: Deployment
metadata:
  name: inventory-api
  namespace: address-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: inventory-demo
  template:
    metadata:
      labels:
        app: inventory-demo
    spec:
      containers:
        - name: http
          image: busybox:1.36
          command: ["sh", "-c"]
          args:
            - |
              mkdir -p /www
              hostname > /www/index.html
              exec httpd -f -p 8080 -h /www
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /
              port: http
            initialDelaySeconds: 2
            periodSeconds: 3
---
apiVersion: v1
kind: Service
metadata:
  name: inventory-api
  namespace: address-lab
spec:
  type: ClusterIP
  selector:
    app: inventory-demo
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Pod
metadata:
  name: address-client
  namespace: address-lab
spec:
  automountServiceAccountToken: false
  restartPolicy: Never
  containers:
    - name: client
      image: busybox:1.36
      command: ["sleep", "3600"]
~~~

The server returns the Pod hostname so learners can identify the backend. The `address-client` Pod uses only DNS and network connectivity; it does not need a ServiceAccount token to read the Kubernetes API. Creating and observing resources with `kubectl` still uses the operator's permissions.

Wait for the workloads to become ready:

~~~bash
kubectl rollout status deployment/inventory-api --namespace address-lab

kubectl wait --for=condition=Ready pod/address-client --namespace address-lab --timeout=120s
~~~

The client Pod remains alive for the duration of the lab sleep interval. If you return after that time expires, recreate the test client according to your environment's workflow.

### 9.2. Inspecting the three separate data sources

~~~bash
kubectl get pods --namespace address-lab --selector app=inventory-demo --output wide

kubectl get service inventory-api --namespace address-lab --output yaml

kubectl get endpointslices --namespace address-lab --selector kubernetes.io/service-name=inventory-api --output yaml
~~~

Record:

| Source | Values to Collect |
| --- | --- |
| Pod | IP of each Pod |
| Service | `spec.clusterIP`, `port`, `targetPort`, and selector |
| EndpointSlice | `addresses`, endpoint port, conditions, and `targetRef` |

An EndpointSlice can be split across multiple resources. Cross-check the entire set of slices bearing the Service's label; do not grab the first IP and conclude it is the ClusterIP.

In the lab, the endpoint port must match the 8080 listener. The ClusterIP obtained from the Service is a separate value, not an expected entry in the endpoint list.

### 9.3. Resolving the name from where the client actually runs

~~~bash
kubectl exec --namespace address-lab address-client -- nslookup inventory-api
~~~

The regular Service name is expected to resolve to the ClusterIP you just observed. `nslookup` output typically also displays the DNS server address; do not confuse the nameserver address with the address returned for `inventory-api`.

Test the fully qualified name using the lesson's cluster domain:

~~~bash
kubectl exec --namespace address-lab address-client -- nslookup inventory-api.address-lab.svc.cluster.local
~~~

If the short name works while the example FQDN does not, verify your actual cluster domain. You can inspect the resolver configuration inside the Pod:

~~~bash
kubectl exec --namespace address-lab address-client -- cat /etc/resolv.conf
~~~

These checks must be run inside the calling Pod. Resolution results on your laptop are no substitute for testing inside the Pod. [Kubernetes guide on debugging DNS](https://kubernetes.io/docs/tasks/administer-cluster/dns-debugging-resolution/).

### 9.4. Calling via Service DNS

~~~bash
kubectl exec --namespace address-lab address-client -- wget -T 3 -qO- http://inventory-api/
~~~

The HTTP URL omits a port, so the HTTP client defaults to port 80, matching the lab Service port.

You should receive the hostname of an `inventory-api` Pod. You can run it again to observe, though you should not expect two consecutive calls to always hit two different Pods.

### 9.5. Calling ClusterIP and Pod IP with the right ports

Assuming the values you observed match the illustrative IPs, the corresponding commands are:

~~~bash
kubectl exec --namespace address-lab address-client -- wget -T 3 -qO- http://10.96.40.12:80/

kubectl exec --namespace address-lab address-client -- wget -T 3 -qO- http://10.244.1.23:8080/
~~~

**Replace both IPs with your cluster's actual values before running.**

The ClusterIP command may return the hostname of either Pod. The Pod IP command must target the specific Pod matching that IP, provided the Pod has not been replaced and connectivity is permitted.

Your comparison table should contain:

| Call | Target Represented | Result to Verify |
| --- | --- | --- |
| Service DNS, port 80 | Name pointing to the Service | Hostname belonging to the backend set |
| ClusterIP, port 80 | Service directly by IP | Hostname belonging to the backend set |
| Pod IP, port 8080 | One specific endpoint | Hostname of the exact selected Pod |

Do not treat receiving identical response bodies as proof that the three address forms are the same thing. Cross-checking the Service and endpoints is what explains why they all reach this workload.

### 9.6. Observing Pod replacement

Note the current ClusterIP, then trigger a rollout in the lab:

~~~bash
kubectl rollout restart deployment/inventory-api --namespace address-lab

kubectl rollout status deployment/inventory-api --namespace address-lab

kubectl get pods --namespace address-lab --selector app=inventory-demo --output wide

kubectl get service inventory-api --namespace address-lab --output wide
~~~

After the rollout:

- Pod names and identities may change; the old Pod IP is not a durable address for the service.
- Because the Service was not recreated, its ClusterIP remains unchanged.
- Service DNS still references the Service name; clients do not need to store each Pod IP.
- Endpoint-based discovery must receive the updated endpoint set, with an update delay depending on the mechanism.

IPs can be reused, so do not require every post-rollout IP to differ from before. What matters is that clients do not rely on a fixed Pod IP to represent the entire service.

### 9.7. Extending the lab with a headless Service

Apply the `inventory-peers` manifest from section 8, then query:

~~~bash
kubectl exec --namespace address-lab address-client -- nslookup inventory-peers
~~~

Expect to see the eligible endpoint addresses instead of `inventory-api`'s ClusterIP. Then call:

~~~bash
kubectl exec --namespace address-lab address-client -- wget -T 3 -qO- http://inventory-peers:8080/
~~~

This headless Service uses port 8080 rather than port 80 from the regular Service in the lab. The port difference highlights that headless DNS provides no virtual-IP mapping step.

## 10. Troubleshooting errors at the right layer

| Symptom | Layer to Inspect | Pitfall to Avoid |
| --- | --- | --- |
| `UnknownHostException` or name resolution failure | Name, namespace, cluster domain, resolver, and DNS | Not enough evidence to conclude the Pod is down |
| Resolves to ClusterIP but HTTP times out | Route, NetworkPolicy, Service, endpoints, and listener | Successful DNS does not guarantee successful connection |
| Pod IP:8080 works while ClusterIP:80 fails | Selector, EndpointSlice, Service port, and Service dataplane | Do not assume the bug is in Java code |
| Service DNS:8080 fails in the lab | Wrong port in the Service URL | Do not use the Pod port for every host |
| Discovery returns host but client cannot connect | Client location, port, stale endpoint, network policy, and TLS | Discovery does not verify the full network path |
| HTTP 401 or 403 from target app | HTTP authentication, authorization, gateway, or related mesh | Do not equate automatically with Kubernetes RBAC errors |
| Kubernetes API returns 403 when discovery reads endpoints | ServiceAccount and API permissions | Do not tweak DNS to fix API read permissions |
| HTTP response comes from an unexpected Pod | Selector, namespace, Service ID, cache, and target-selection layer | Do not infer IP addresses from business names in logs |

An effective diagnostic sequence collects data layer by layer: what IP and listener the Pod has, which Pods the Service selects, what port the endpoint advertises, which address DNS returns, and which `host:port` the client ultimately connects to.

Kubernetes also recommends debugging Services by checking selectors, endpoints, ports, and backend reachability. This order separates Service configuration errors from application bugs. [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/).

### 10.1. A developer machine does not represent in-cluster networking

A Java program running on a laptop can read the Kubernetes API via kubeconfig while still having no route to the Pod IPs returned by discovery. API read permission and data-plane reachability are two independent concerns.

To test the lab application from a developer machine, you can use:

~~~bash
kubectl port-forward --namespace address-lab service/inventory-api 18080:80
~~~

Then:

~~~bash
curl http://localhost:18080/
~~~

Here, `localhost:18080` belongs to the machine running port-forward. It is a tool-established tunnel to the backend, not proof that the laptop can route directly to the ClusterIP. Port-forward also does not verify the Service's full load-balancing path.

### 10.2. Names and IPs do not replace security configuration

Calling an IP instead of DNS can change the HTTP Host header or the hostname checked against a TLS certificate. A TLS failure after changing the host does not necessarily mean the port is closed.

Do not disable certificate verification to mask this difference. Use the hostname, certificates, and authentication policy matching the designed call path.

## 11. Choosing an access method based on requirements

| Requirement | Appropriate Starting Point | Responsibilities to Account For |
| --- | --- | --- |
| Calling a regular HTTP service inside the cluster | Service DNS | Service port, timeouts, and reachability |
| Inspecting individual replicas for troubleshooting | Endpoint or Pod IP observed at that time | Changing addresses, management ports, and access permissions |
| Selecting replicas on the Spring client side | DiscoveryClient and appropriate LoadBalancer | List refresh, readiness, port selection, and error handling |
| Finding peers with individual identity requirements | Headless Service and matching workload design | Peer protocol, DNS caching, readiness, and member lifecycle |
| Calling the application from outside the cluster | Ingress, Gateway, LoadBalancer, or designed access path | External DNS, TLS, and routing to the service |
| Short-term local testing | Port-forward | Distinguish test paths from production deployment paths |

If the requirement is simply to call `inventory-api` by Service name, you do not need to write code to fetch the ClusterIP and save it in a ConfigMap. If you use a ConfigMap to manage URLs, manage the logical name or URL appropriate for the HTTP client in use; updating configuration does not alter the contract of the host–port pair.

Secrets manage sensitive data, Configuration Watcher supports configuration refresh flows, and DiscoveryClient serves service lookup. They do not replace DNS, network routing, or HTTP listeners. Understanding each layer helps enable only the Spring Cloud Kubernetes features you actually need.

## 12. Key takeaways

A Pod IP targets a specific execution unit. A ClusterIP represents a Service with a virtual address. DNS is a name resolved according to the Service type and resolver environment: a regular Service normally resolves to a ClusterIP, a headless Service resolves to endpoints, and ExternalName creates an alias to another hostname.

When reading a `ServiceInstance`, inspect `serviceId`, `host`, `port`, and `URI` together and cross-check them against the endpoint source. With `port: 80` and a Pod listener on 8080 as in the example, connecting to the Service uses port 80, whereas connecting directly to a Pod uses port 8080. The call path is only clear when you know both which layer an address represents and which component is responsible for picking the backend.
