# Distinguishing Application Clients from HTTP DiscoveryClient

## 1. Why Are These Two Concepts Easily Confused?

In a Spring application running on Kubernetes, the word "client" can refer to several distinct components:

- an HTTP client sending requests to business APIs;
- a DiscoveryClient finding services or instances;
- a Kubernetes API client reading cluster resources;
- Spring Cloud LoadBalancer picking an instance from a list;
- a DNS resolver resolving Service names.

These components can appear in the same call path, yet they do not do the same job. If checkout simply needs to call orders at http://orders:8080, the application needs an HTTP client and DNS. It does not necessarily need HTTP DiscoveryClient or a Kubernetes API client.

If the application needs to know which instances exist, it needs DiscoveryClient or another discovery mechanism. If it needs to read ConfigMaps or Secrets directly from the Kubernetes API, it needs an integration or API client with an identity and RBAC permissions. If it needs to select instances by custom policy, discovery and load balancing can work together.

This lesson belongs to the Kubernetes client section of the SPRING_CLOUD_KUBERNETES module. Its goal is to separate the responsibilities, inputs, network paths, and permissions of each client so you avoid adding unnecessary dependencies or RBAC.

## 2. Four Layers in a Call Path

~~~text
checkout application
      |
      | 1. Discovery: find service name or instance list
      v
DiscoveryClient / discovery source
      |
      | 2. Load balancing: select target if needed
      v
HTTP client
      |
      | 3. Send request via DNS or selected IP
      v
orders Service or orders instance
~~~

A real call path can skip the first two steps:

~~~text
HTTP client
      |
      | http://orders:8080
      v
Kubernetes DNS -> Service -> Pod
~~~

Or it can use the Kubernetes API separately to read data:

~~~text
Application
   |
   | HTTPS + ServiceAccount token
   v
Kubernetes API -> Service/EndpointSlice/ConfigMap/Secret
~~~

HTTPS to the Kubernetes API is not an HTTP request to the orders business API. The two paths have different authentication, authorization, timeouts, and failure modes.

## 3. What Does an Application HTTP Client Do?

An HTTP client is the component that builds and sends requests to an HTTP server. In Spring, this can be RestClient, WebClient, or another client depending on synchronous/asynchronous style and project dependencies.

It is responsible for tasks such as:

- building method, URL, headers, and body;
- opening or reusing connections;
- configuring connect timeout and read timeout;
- reading status codes and response bodies;
- mapping responses into DTOs;
- handling errors, retries, and circuit breakers per application policy;
- passing business API authentication.

Example client calling a configured URL:

~~~java
package com.example.checkout;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestClient;

@Configuration
public class OrdersHttpClientConfiguration {

    @Bean
    RestClient ordersClient(OrdersProperties properties) {
        return RestClient.builder()
                .baseUrl(properties.baseUrl())
                .build();
    }
}
~~~

Gateway using the client:

~~~java
package com.example.checkout;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestClient;

@Service
public class OrdersGateway {

    private final RestClient client;

    public OrdersGateway(
            @Qualifier("ordersClient") RestClient client) {
        this.client = client;
    }

    public String getOrder(String id) {
        return client.get()
                .uri("/orders/{id}", id)
                .retrieve()
                .body(String.class);
    }
}
~~~

The HTTP client does not natively know which Pods are running. If the base URL is http://orders:8080, the hostname `orders` is resolved by the runtime environment's DNS. The HTTP client simply sends requests to that hostname.

## 4. What Does DiscoveryClient Do?

DiscoveryClient is an abstraction for querying service or instance metadata from a discovery source. It typically returns service IDs, addresses, ports, and optionally metadata. It is not an HTTP client for sending business requests.

A conceptual model:

~~~java
List<ServiceInstance> instances =
        discoveryClient.getInstances("orders");
~~~

Once the list is retrieved, another component picks an instance and sends the HTTP request. That could be application code, Spring Cloud LoadBalancer, or another integration.

DiscoveryClient makes sense when the application needs to:

- enumerate services or instances;
- know the host and port of each instance;
- inspect metadata to filter or prioritize;
- use a uniform abstraction across environments;
- react to backend list changes.

DiscoveryClient does not provide:

- the business API contract;
- appropriate HTTP timeouts;
- authentication for orders;
- safe retries;
- DTO serialization;
- transaction handling;
- guarantees that a chosen instance remains healthy after discovery.

Those remain the responsibilities of the HTTP client and application.

## 5. HTTP DiscoveryClient vs. Kubernetes API Client

The name "HTTP DiscoveryClient" can be confused with "Kubernetes API client." Distinguish them carefully:

| Component | Communicates With | Goal | Example Data |
| --- | --- | --- | --- |
| Application HTTP client | Business API | Send requests for business processing | GET order, POST payment |
| DiscoveryClient | Discovery source via abstraction | Find services or instances | Host, port, metadata |
| Kubernetes API client | kube-apiserver | Read cluster resources | Service, EndpointSlice, ConfigMap |
| DNS resolver | Internal DNS | Resolve hostnames | orders to Service IP |
| LoadBalancer | Instance list | Select target for a request | Suitable instance per policy |

DiscoveryClient may use the Kubernetes API underneath, yet its abstraction and purpose remain discovery. The Kubernetes API client is the layer communicating directly with the API server and must deal with resource paths, authentication, RBAC, watches, and resource versions.

An application HTTP client calling orders via a Service should not be turned into a Kubernetes API client. Conversely, a Kubernetes API client does not replace an HTTP client for calling business APIs.

## 6. Two Different HTTP Paths

### 6.1. HTTP to Business APIs

~~~text
checkout Pod
   |
   | HTTP: orders:8080/orders/123
   v
orders Service
   |
   v
orders Pod
~~~

Authentication may use application tokens, mTLS, or a gateway mechanism. DNS, Services, and NetworkPolicies affect this network path.

### 6.2. HTTPS to the Kubernetes API

~~~text
checkout Pod
   |
   | HTTPS: Kubernetes API
   | ServiceAccount identity
   v
kube-apiserver
   |
   +--> Service
   +--> EndpointSlice
   +--> ConfigMap
   +--> Secret
~~~

Authentication and authorization are based on the Pod's identity. RBAC determines permitted resources and verbs. A 403 error on this path is a Kubernetes API permission error, not an orders authorization error.

Both paths can coexist in one process, but they should have separate timeouts, logs, and metrics to avoid misdiagnosis.

## 7. Calling Services via DNS: No DiscoveryClient Needed

Suppose checkout calls orders in the same namespace. Simple configuration:

~~~yaml
orders:
  base-url: http://orders:8080
~~~

Service manifest:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 8080
      targetPort: http
~~~

The HTTP client uses this base URL. When orders Pods change IPs or scale replicas, checkout continues using the name `orders`. Kubernetes updates the endpoints behind the Service.

In this scenario:

- the HTTP client needs DNS and network access;
- readiness of orders affects endpoints;
- timeouts and retries belong to the client;
- there is no need to list Pods via the Kubernetes API;
- there is no need for DiscoveryClient just to locate orders;
- there is no need for Spring Cloud LoadBalancer if the Service data plane meets requirements.

This is usually the right starting point for a simple internal API.

## 8. Use DiscoveryClient When Instance Information Is Needed

Suppose checkout must select backends based on zone or version metadata. A single Service URL may not express that information. In that case, discovery can return an instance list:

~~~text
orders:
  - host: 10.10.1.12
    port: 8080
    metadata: zone=a, version=v2
  - host: 10.10.2.15
    port: 8080
    metadata: zone=b, version=v2
~~~

The application must answer these questions:

- Does this list come from Kubernetes Service, EndpointSlice, or another registry?
- Are returned addresses directly reachable from the Pod?
- Must instances be accessed through a Service or gateway?
- Is metadata stable and kept up to date?
- When the list is empty, should the application return an error or use a fallback?
- How long should the list be cached?
- When an instance is deleted right after discovery, how does the request handle it?

Discovery is not a complete health check. An instance appearing in the list does not guarantee the next request will succeed. Readiness, timeouts, and HTTP client error handling are still required.

## 9. Kubernetes API Client and RBAC

If DiscoveryClient or Config integration reads the Kubernetes API directly, the Pod needs a ServiceAccount and matching permissions. Example permissions for reading resources in one namespace:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: Role
metadata:
  name: checkout-discovery-reader
  namespace: shop
rules:
  - apiGroups: [""]
    resources: ["services"]
    verbs: ["get", "list", "watch"]
  - apiGroups: ["discovery.k8s.io"]
    resources: ["endpointslices"]
    verbs: ["get", "list", "watch"]
~~~

Binding:

~~~yaml
apiVersion: rbac.authorization.k8s.io/v1
kind: RoleBinding
metadata:
  name: checkout-discovery-reader
  namespace: shop
subjects:
  - kind: ServiceAccount
    name: checkout
    namespace: shop
roleRef:
  kind: Role
  name: checkout-discovery-reader
  apiGroup: rbac.authorization.k8s.io
~~~

This is only an architectural example. Actual resources and verbs must match the implementation and dependency version. Do not add Secret permissions if discovery only reads Services and EndpointSlices. Do not use a ClusterRoleBinding if a namespaced Role suffices.

An application that only calls http://orders:8080 likely does not need this Role. Granting discovery permissions to every application widens the access surface without improving DNS.

## 10. DiscoveryClient and Spring Cloud LoadBalancer

DiscoveryClient finds the list; LoadBalancer picks from the list. Both components can be combined:

~~~text
service ID orders
        |
        v
DiscoveryClient -> instance list
        |
        v
LoadBalancer -> selected instance
        |
        v
HTTP client -> request
~~~

LoadBalancer can choose round-robin, random, or a custom policy. However, verify what addresses discovery returns:

- If Pod IPs, the client needs direct network routing to Pods.
- If ClusterIP, the Service still picks the backend Pod; client policy does not pick individual Pods directly.
- If a gateway, final routing policy may reside at the gateway.
- If external to the cluster, appropriate egress and authentication are required.

Do not add LoadBalancer merely because DiscoveryClient was added. If the client only needs one stable Service URL, the Service already distributes traffic at the infrastructure layer.

When using an HTTP client with service IDs, inspect which bean or interceptor actually resolves the service ID. A plain hostname and a service ID do not always share the same semantics.

## 11. Application Clients Are Not Cluster Administration Clients

A Spring application may have two groups of clients:

### Business Clients

- Call orders, catalog, or payment.
- Use API tokens, mTLS, or application credentials.
- Care about DTOs, status codes, timeouts, and retries.
- Need no Kubernetes API permissions when using Service DNS.

### Kubernetes Administration or Integration Clients

- Read Services, EndpointSlices, ConfigMaps, or Secrets.
- Use the Pod's ServiceAccount.
- Are subject to RBAC, namespaces, watches, and resource versions.
- Must handle reconnects and API errors.

Do not mix cluster administration logic into business clients when you only need to make HTTP calls. Doing so makes code harder to test, widens permissions, and complicates failure modes.

An HTTP 404 from orders means the request reached the API but the path or data was wrong. A 403 from kube-apiserver means the identity lacks permission on the resource. Keep logs and metrics separate for these two failures.

## 12. ConfigMap, Secret, and Client Configuration

An HTTP client needs a base URL, timeouts, and credentials. These values can come from environment variables or ConfigMaps/Secrets:

~~~yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: checkout-settings
  namespace: shop
data:
  ORDERS_BASE_URL: http://orders:8080
  ORDERS_TIMEOUT_MS: "800"
~~~

Credentials should live in a Secret:

~~~yaml
env:
  - name: ORDERS_API_TOKEN
    valueFrom:
      secretKeyRef:
        name: orders-client
        key: token
~~~

Reading configuration via environment variables is not the same as reading a ConfigMap via the Kubernetes API. With environment variables, Kubernetes injects values at container creation; the process does not automatically receive updates when the ConfigMap changes. With API integration or a watcher, the application can receive events, though refresh and validation must be designed.

DiscoveryClient does not replace Config integration. A Kubernetes API client may power both, yet the resources and goals remain distinct.

## 13. Common Layer-Confusion Mistakes

### Using the Kubernetes API to Call Business APIs

The Kubernetes API knows cluster resources, not the orders contract unless the application stores custom metadata itself. Calling orders must use the business API URL.

### Calling DNS While Adding Pod List Permissions

Service DNS does not require the application to list Pods. Inspect the Service, EndpointSlice, and network before opening RBAC.

### Discovery Succeeds but Requests Fail

The instance list may be stale, an instance may be NotReady, or the client cannot route to the address. Bounded caching, timeouts, and error handling are required.

### LoadBalancer Configured but Requests Hit the Same Pod

Connection pools and keep-alive may keep requests on the same connection. Furthermore, LoadBalancer might select the Service rather than Pods. Identify the target-selection layer before diagnosing a bug.

### API Client Gets 403 So Developer Changes the Orders URL

A 403 from kube-apiserver calls for RBAC analysis. Changing the business HTTP URL will not fix permissions to read ConfigMaps or EndpointSlices.

### Reading a Secret and Logging It

This is a security risk. Logs should only record resource names, keys, or safe fingerprints when needed for diagnostics.

## 14. Client Verification Workflow

Follow the questions cleanly without mixing paths:

1. Is the HTTP client's host a Service DNS name, a service ID, or an instance address?
2. If Service DNS, does the Service have matching selectors and Ready endpoints?
3. If a service ID, which bean resolves the service ID to instances?
4. Where does discovery get its data, and is it cached?
5. If calling the Kubernetes API, does the ServiceAccount have the right resources and verbs?
6. Are business API timeouts separated from Kubernetes API timeouts?
7. Do logs distinguish orders requests from kube-apiserver requests?
8. When the instance list is empty or the API has transient errors, what is the fallback?
9. When a ConfigMap or Secret changes, does the client use old values or refresh?

The verification commands below are examples for an authorized environment:

~~~bash
kubectl -n shop get service orders
kubectl -n shop get endpointslices -l kubernetes.io/service-name=orders
kubectl auth can-i list endpointslices \
  --as=system:serviceaccount:shop:checkout -n shop
~~~

`auth can-i` checks ServiceAccount permissions, not business API authorization. Do not grant this permission to checkout if the application only calls Services via DNS.

## 15. Quick Decision Table

| Question | Appropriate Choice |
| --- | --- |
| Only need to call an internal API by stable name? | HTTP client + Service DNS |
| Need a list of services or instances? | DiscoveryClient or registry |
| Need to read Kubernetes resources directly? | Kubernetes API client/integration + RBAC |
| Need to pick instances by policy? | Discovery + Spring Cloud LoadBalancer |
| Need startup configuration? | Environment, ConfigMap/Secret env, or volume |
| Need runtime configuration updates? | Config integration, watcher, and refresh mechanism |
| Need to call a business API? | HTTP client, not Kubernetes API client |
| Need to verify networking? | DNS, Service, endpoints, NetworkPolicy, and timeouts |

This table does not replace concrete architecture decisions, but it helps you start from requirements instead of starting from dependencies.

## 16. Conclusion

An application HTTP client sends requests to business APIs. DiscoveryClient finds services or instances. A Kubernetes API client reads cluster resources. DNS resolves Service names. Spring Cloud LoadBalancer selects instances when client-side selection control is needed.

A checkout application that simply calls http://orders:8080 generally needs an HTTP client, DNS, and network access; it does not necessarily need DiscoveryClient, a Kubernetes API client, or LoadBalancer. When discovery, direct configuration reads, or watchers are required, add the corresponding integration, restrict RBAC, and separate timeouts, logs, and metrics for each path.

Properly distinguishing these clients keeps Spring Cloud Kubernetes projects smaller, safer, and easier to diagnose.
