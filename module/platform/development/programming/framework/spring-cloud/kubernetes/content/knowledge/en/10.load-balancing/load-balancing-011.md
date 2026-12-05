# When DNS, Gateway, or Service Mesh Already Meets the Requirements

## Goal and scope

In the **Load Balancing** chapter of the **SPRING_CLOUD_KUBERNETES** module, knowing how to configure Spring Cloud LoadBalancer goes hand in hand with knowing when you do not need to add it to an application.

An application can call a service reliably via Kubernetes DNS, a Gateway, or an existing service mesh. If that call path already satisfies routing, backend health, performance, and operational needs, the application can use a regular HTTP client instead of reading Pod lists and picking targets itself.

This lesson helps you:

- Identify which component is responsible for choosing the backend.
- Distinguish the capabilities of DNS, Kubernetes Service, Gateway, and mesh.
- Spot policies duplicated across multiple layers.
- Verify behavior before dropping application-side LoadBalancer.

Examples use `order-service` calling `catalog-api` in the `demo` namespace. The target API exposes `GET /products/{id}`. All illustrative names, numbers, and policies must be adapted to your actual environment.

## 1. Start from the requirements of the call path

The first question to answer is: what does the application need beyond calling an API through a stable name?

| Requirement | What to verify in existing infrastructure |
| --- | --- |
| Call a stable Service name | Do DNS and Service work from the caller's environment? |
| Avoid sending new connections to unready backends | Are readiness and the active endpoint set right? |
| Route by path/header | Does a Gateway or L7 mesh component enforce that policy? |
| Split traffic by version | Do routes/subsets and measured ratios confirm it? |
| Timeouts, retries, outlier ejection | Which layer owns each policy and what is its blast radius? |
| Encryption and workload identity | Which security mechanism actually sits on the call path? |
| Target selection using custom business data | Can the existing layer express and enforce that rule accurately? |

A system does not need every row in the table. Only add a mechanism to satisfy a concrete unmet requirement.

“Gateway is installed” or “mesh is enabled in the namespace” is only initial configuration info. Concluding requirements are met must rely on traffic actually traversing that component and observed results.

## 2. When Kubernetes DNS and Service are already enough

### 2.1. DNS finds the address, Service provides the path to backends

For a standard Service:

~~~text
Application calls:
http://catalog-api.demo.svc.cluster.local/products/42

DNS:
catalog-api.demo.svc.cluster.local -> ClusterIP

Service forwarding path:
ClusterIP:Service port -> eligible backend
~~~

Standard Service A/AAAA records point to the ClusterIP for the configured address family. Short names depend on the caller's namespace and DNS search path; use namespace-qualified names when avoiding ambiguity. [Kubernetes DNS documentation](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/)

The cluster may use kube-proxy or another Service forwarding implementation. DNS is not a component that inspects individual HTTP requests and chooses Pods based on business logic.

Example Service:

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
      port: 80
      targetPort: 8080
~~~

Assume target Pods carry the matching label, listen on `8080`, and have proper readiness probes. The HTTP client calls Service port `80`; do not replace it with container port `8080` merely because you know the app inside listens on that port.

The example uses domain `cluster.local`. Adjust to your cluster's actual domain if different.

### 2.2. Conditions under which this is sufficient

DNS and Service can suffice when:

- The caller can reach the Service name and corresponding internal network.
- The application only needs the Service API, not Pod lists or per-instance metadata.
- Current connection distribution satisfies throughput and latency requirements.
- Behavior when backends change, stop, or restart has been verified.
- The application still enforces appropriate timeouts and error handling.

In that case, business code does not need to call the Kubernetes API or maintain instance caches.

### 2.3. Limits to understand accurately

With a connection-level Service path, multiple requests over a kept-alive connection can keep going to the same backend. HTTP/2 and gRPC can multiplex many requests or streams over few connections. Therefore, three Pods do not mean three HTTP requests give one request to each Pod.

Readiness changes also do not automatically close all existing open connections right away. Account for endpoint updates, connection pools, graceful shutdown, and transport behavior.

If requirements demand per-request balancing or specific long-lived connection handling, measure real behavior. You may need an L7 component, or tuning connection settings may already satisfy the requirement.

### 2.4. Headless Services are a different case

With `clusterIP: None`, DNS may return backend addresses instead of a ClusterIP. Kubernetes creates no virtual-IP forwarding mechanism for a headless Service. The client or another component must consume those addresses appropriately. [Headless Services documentation](https://kubernetes.io/docs/concepts/services-networking/service/#headless-services)

Never apply “DNS is enough” as a blanket conclusion for every headless Service. Check how many addresses the resolver returns, how they are cached, how the client retries, and which port is used.

## 3. Example Spring app using a regular HTTP client

Assume a Java 17 project using a compatible Spring Boot version set, with `RestClient` and the web starter. This example does not require the application to read discovery just to call the target API.

URL configuration:

~~~yaml
catalog:
  base-url: http://catalog-api.demo.svc.cluster.local
~~~

Create a dedicated client for the DNS call path:

~~~java
package example.catalog;

import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.env.Environment;
import org.springframework.web.client.RestClient;

@Configuration
public class CatalogHttpConfiguration {

    @Bean("catalogHttpClient")
    public RestClient catalogHttpClient(Environment environment) {
        String baseUrl =
                environment.getRequiredProperty("catalog.base-url");

        return RestClient.builder()
                .baseUrl(baseUrl)
                .build();
    }
}
~~~

Using the client:

~~~java
package example.catalog;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;

@Component
public class CatalogClient {

    private final RestClient httpClient;

    public CatalogClient(
            @Qualifier("catalogHttpClient") RestClient httpClient) {
        this.httpClient = httpClient;
    }

    public Product getProduct(long id) {
        return httpClient.get()
                .uri("/products/{id}", id)
                .retrieve()
                .body(Product.class);
    }
}
~~~

Data type:

~~~java
package example.catalog;

public record Product(long id, String name) {
}
~~~

Illustrative response contract:

~~~json
{
  "id": 42,
  "name": "Keyboard"
}
~~~

This client is built directly without `@LoadBalanced`. The host is handled by the transport's resolver/DNS path, and requests traverse the environment's actual networking infrastructure, including mesh if traffic lies within mesh scope.

The example keeps configuration brief to illustrate the mechanism. In real use, add timeouts, observability, TLS, and transport customizations appropriate for your Spring Boot version. Building directly does not automatically inherit every customizer of an auto-configured builder.

If the application still has a LoadBalancer client for another requirement, use separate beans and qualifiers. Do not force every HTTP client in the application onto the same routing policy.

## 4. When a Gateway is already the right routing point

### 4.1. Looking at the full path

A call path might look like:

~~~mermaid
flowchart LR
    A[order-service or another client] --> B[Stable Gateway address]
    B --> C[Route catalog]
    C --> D[Service catalog-api]
    D --> E[Backend Pod]
~~~

The Gateway can own path-based routing, edge authentication, header transformations, and other HTTP policies when configured. Callers only need to call the Gateway address under the published contract.

Example:

~~~text
Caller sends:
GET http://api-gateway.platform.svc.cluster.local/catalog/products/42

Gateway forwards after stripping /catalog prefix:
GET http://catalog-api.demo.svc.cluster.local:80/products/42
~~~

Do not assume all internal traffic passes through the Gateway. An ingress Gateway serving external traffic into the cluster does not automatically sit on a direct call between two internal Services.

If the current path only needs a direct Service, do not route traffic in a loop through a new Gateway just to avoid a client library. Account for extra network hops, capacity, latency, and Gateway blast radius.

### 4.2. Example Spring Cloud Gateway route using Service DNS

Illustrative Java snippet for Spring Cloud Gateway Server WebFlux:

~~~java
package example.gateway;

import org.springframework.cloud.gateway.route.RouteLocator;
import org.springframework.cloud.gateway.route.builder.RouteLocatorBuilder;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;

@Configuration
public class CatalogRoutes {

    @Bean
    public RouteLocator catalogRoutes(RouteLocatorBuilder builder) {
        return builder.routes()
                .route("catalog-route", route -> route
                        .path("/catalog/**")
                        .filters(filters -> filters.stripPrefix(1))
                        .uri("http://catalog-api.demo.svc.cluster.local:80"))
                .build();
    }
}
~~~

Assume the Gateway app has the matching dependencies, DNS environment, and compatible versions. This route uses an HTTP URL with a DNS host; the path to backends does not inherently need a caller-side LoadBalancer to find `catalog-api` Pods.

The caller must request the exact path `/catalog/products/42`. Changing the address from direct Service to Gateway while mistakenly keeping path `/products/42` can produce 404 even when DNS and networking work.

### 4.3. An `lb://` route still uses Spring Cloud LoadBalancer at the Gateway

If a route has the URI:

~~~text
lb://catalog-api
~~~

Spring Cloud Gateway uses LoadBalancer to resolve the service name into host and port. This is a case of **centralizing target selection at the Gateway**, not removing LoadBalancer from the entire system. [Spring Cloud Gateway filter docs](https://docs.spring.io/spring-cloud-gateway/reference/spring-cloud-gateway-server-webflux/global-filters.html#_reactiveloadbalancerclientfilter)

Applications calling the Gateway may not need their own discovery or LoadBalancer. The Gateway still needs dependencies, a candidate source, and access permissions matching the model it uses.

Do not put `lb://` into a regular HTTP client assuming Kubernetes DNS handles it as a protocol. That scheme has meaning only in components integrated to understand it.

### 4.4. Gateway policies do not replace all application responsibilities

A Gateway can authenticate requests at a system boundary, yet business authorization over an order or account must still be properly designed. Likewise, the Gateway having timeouts does not mean callers may wait indefinitely.

When concluding a Gateway suffices, state explicitly **which routing and target-distribution requirements it satisfies on which call path**.

## 5. When a service mesh already enforces the needed policy

A mesh can offload parts of discovery, backend selection, timeouts, retries, encryption, and telemetry out of individual applications. Exact capabilities depend on product, data plane mode, and configuration. [Istio traffic management model](https://istio.io/latest/docs/concepts/traffic-management/)

Conceptual model:

~~~text
App calls Service name with a regular HTTP client
    -> mesh data plane handles in-scope traffic
    -> route/backend-selection policy is applied
    -> backend receives request
~~~

To treat the mesh as meeting requirements, verify:

- Both caller and target lie within mesh-managed traffic scope.
- Hostname, port, and protocol are recognized properly.
- Required policies are loaded into the relevant data plane components.
- Backend outcomes and telemetry prove the policy took effect.

### 5.1. Mesh traffic splitting example

Assume Istio with an HTTP path having L7 processing, where target Pods share label `app: catalog-api` yet carry `version: v1` or `version: v2`. The Service selects both backend groups.

Example subset and weight configuration:

~~~yaml
apiVersion: networking.istio.io/v1
kind: DestinationRule
metadata:
  name: catalog-versions
  namespace: demo
spec:
  host: catalog-api.demo.svc.cluster.local
  subsets:
    - name: stable
      labels:
        version: v1
    - name: canary
      labels:
        version: v2
---
apiVersion: networking.istio.io/v1
kind: VirtualService
metadata:
  name: catalog-traffic
  namespace: demo
spec:
  hosts:
    - catalog-api.demo.svc.cluster.local
  http:
    - route:
        - destination:
            host: catalog-api.demo.svc.cluster.local
            subset: stable
          weight: 90
        - destination:
            host: catalog-api.demo.svc.cluster.local
            subset: canary
          weight: 10
~~~

This is an example for an environment with matching Istio CRDs and an appropriate data plane path, not a mesh installation manifest. Ratios must be observed across enough traffic; do not expect every tenth request to hit canary strictly. [Istio traffic shifting task](https://istio.io/latest/docs/tasks/traffic-management/traffic-shifting/)

If mesh policy already performs version splitting accurately, the application does not need an extra client-side instance filter splitting ratios again for the same purpose.

### 5.2. Having a mesh does not automatically mean having all L7 features

In Istio, sidecar and ambient modes have different data plane structures. Ambient mode includes an L4 processing layer; corresponding L7 capabilities require routing through a properly configured component such as a waypoint. [Istio data plane modes documentation](https://istio.io/latest/docs/overview/dataplane-modes/)

Therefore, enabling a mesh or mTLS does not prove header-based routing, canary request splitting, or per-HTTP-request timeouts are active.

If the application applies end-to-end encryption at a layer proxies do not decrypt, verify whether L7 policies can still apply along the actual path.

### 5.3. Calling PodIP directly does not yield a single fixed outcome across all meshes

A client selecting PodIPs itself can alter the host, service identification metadata, or how routes match. Evaluate that impact if you want to preserve Service-name-based policies.

However, never conclude that calling a PodIP guarantees bypassing the mesh or losing mTLS. Traffic may still be intercepted by the data plane depending on mode and configuration. Check routes, actual upstreams, and connection security evidence.

When the mesh layer owns backend selection, calling by the Service name its policies are designed to match generally makes the processing path easier to explain.

## 6. Why duplicating the same policy across layers hurts operations

Multiple layers can cooperate cleanly: the application picks the business service, Gateway picks the route, mesh picks the backend, Service infrastructure forwards. Problems arise when multiple layers independently make the same decision without a clear contract.

### 6.1. Retries can amplify requests

Suppose:

~~~text
App:     max 2 total attempts
Gateway: max 2 attempts per app transmission
Mesh:    max 2 backend attempts per Gateway transmission
~~~

Under failure conditions triggering retries at all three layers:

~~~text
Maximum backend attempts can reach 2 × 2 × 2 = 8
~~~

This illustrates total attempts, not the default interpretation of every property named “retries.” Different products count retry attempts or total attempts differently.

Load multiplication is especially dangerous for non-idempotent operations. Assign one owner for retries, define retryable error types, and enforce an end-to-end time budget.

### 6.2. Uncoordinated timeouts

If the caller waits only one second while a lower layer keeps retrying for three seconds, work can execute that the caller can no longer use.

The application still needs wait limits. Gateway/mesh still need their own limits. Bounds must coordinate around deadlines, transit times, and actual cancellation behavior instead of copying one number into every layer.

### 6.3. Multiple places keeping lists or ejecting backends

Kubernetes readiness, client discovery caches, and proxy outlier ejection states do not necessarily update at the same instant. One layer may still choose a target another layer restricted.

Adding a client LoadBalancer solely to duplicate policies already sufficient in the mesh creates one more list and update mechanism to explain during incidents.

### 6.4. Read permissions and overhead increase

An application reading the Kubernetes API directly needs appropriate identity, RBAC, and client/cache resources. If it only calls Service DNS or a Gateway URL, endpoint read permissions solely for discovery may no longer be needed.

This does not mean dropping all Kubernetes permissions. Applications still reading ConfigMaps, Secrets, or performing other tasks still need their corresponding permissions.

Meshes and Gateways carry their own costs too. Where they already exist and meet requirements, leveraging their features properly reduces duplicate configuration; there is no universal rule that deploying an entire mesh is cheaper than a LoadBalancer library.

## 7. Cases where application-side LoadBalancer is still worth considering

| Situation | What to evaluate further |
| --- | --- |
| Selecting shards from business data | Can the policy map cleanly to infra, or must it stay in app code? |
| Selecting instances by metadata unused by existing layers | Metadata source, freshness, and where decisions execute |
| Caller runs outside mesh scope | Reachability and backend selection mechanism for that caller |
| Protocols or long-lived connections fail to meet goals on current path | Measure distribution, recovery, and client/proxy support |
| Custom target-selection behavior absent from Gateway/mesh | Practical benefit versus extra integration cost |
| Application still has a feature listing individual instances | Discovery may remain needed even if business requests use DNS |

Having business logic does not automatically mean picking Pods inside the application. For example, an application can attach trusted routing metadata to requests, and Gateway/mesh can select targets under a designed contract.

Conversely, if the decision relies on data infrastructure lacks or cannot apply safely, keeping the decision inside the application can make sense. Document scope clearly so two layers do not enforce conflicting policies.

## 8. Moving a call path to a regular client in a controlled way

Suppose an application currently uses `@LoadBalanced` and wants to migrate a call path to DNS or an existing Gateway.

### Step 1: Document the current path and required behaviors

Record logical URLs, actual targets, port selection, timeouts, retries, auth, tracing, and any metadata policies.

Do not assume two URLs both returning HTTP 200 share identical security, version routing, and resilience policies.

### Step 2: Choose the address the new path should call

| New path | Example address | Points to confirm |
| --- | --- | --- |
| Direct Service | `http://catalog-api.demo.svc.cluster.local` | Service port, DNS, and network policy |
| Gateway | `http://api-gateway.platform.svc.cluster.local/catalog/products/42` | Route, path prefix, and auth at Gateway |
| Service via mesh | Service name recognized by mesh policy | Data plane, host/port, and active policy |

Never replace a Service name with a single Pod IP to dodge discovery errors. That couples to Pod lifecycle and defeats moving to stable infrastructure.

### Step 3: Create a dedicated client or builder without LoadBalancer

Use explicit qualifiers and preserve required transport, security, and metrics settings. Do not merely swap in an FQDN URL on a client still annotated `@LoadBalanced`: the FQDN host may still be treated as a service ID for discovery lookup.

### Step 4: Verify with an appropriate slice of traffic

Compare old and new paths across identical request types, contracts, and load conditions. Confirm the new path traverses the expected component rather than succeeding through an unintended fallback.

### Step 5: Trim leftover configuration after verification

If the entire application no longer needs Kubernetes discovery or Kubernetes LoadBalancer, consider disabling the corresponding features:

~~~yaml
spring:
  cloud:
    kubernetes:
      discovery:
        enabled: false
      loadbalancer:
        enabled: false
~~~

Apply only when no other consumer needs them. These flags do not automatically strip every interceptor/filter from clients declared with `@LoadBalanced`, nor do they globally disable LoadBalancer across the entire Spring ecosystem.

A Gateway still holding `lb://` routes still needs its matching mechanism at the Gateway. Applications still using discovery for other features must keep it properly enabled.

Next, review dependencies and endpoint read permissions dedicated solely to the retired path. Do not delete shared dependency groups or shared Roles if ConfigMap, Secret, or other features still rely on them.

### Step 6: Keep a clear rollback option

Record the rollback configuration/version and trigger conditions if the new path falls short. Migrations should vary few independent variables at once so root causes remain identifiable if outcomes diverge from expectations.

## 9. What evidence proves the existing layer is enough?

A useful evaluation covers both steady operation and backend changes.

| Scenario | Evidence to collect |
| --- | --- |
| Normal API calls | Responses match contract, right route/upstream, latency meets target |
| Backends added or removed | New connections/requests adapt per expected mechanism |
| One Pod unready | Target set for new traffic reflects chosen policy after update window |
| Controlled backend shutdown | Error rates and recovery time stay within bounds |
| Keep-alive HTTP or HTTP/2 connections | Actual load distribution and recovery behavior |
| Canary route changes | Telemetry and backends confirm expected route/subset |
| Transient errors | Attempt counts and total duration do not amplify unexpectedly |
| Required security | Identity, auth, and TLS evidence matching the path |

Request counts and load levels must adequately represent real needs. Do not use one successful request to prove every capability works.

A few read commands in a lab environment:

~~~sh
kubectl -n demo get service catalog-api -o yaml
kubectl -n demo get pods -l app=catalog-api -o wide
kubectl -n demo get endpointslices -l kubernetes.io/service-name=catalog-api -o yaml
~~~

From a utility Pod with the right resolver and HTTP client, test DNS and the Service URL. Name resolution from a personal workstation outside the cluster can differ from the Pod environment, so measure where the caller actually runs.

For a Gateway, inspect active routes and per-route access logs or metrics. For a mesh, inspect data plane config, upstreams, backend versions, and telemetry on that exact call path.

Watch cache state and observation timestamps. An endpoint changing status does not mean every layer updates within the same millisecond.

### Example of a well-founded conclusion

~~~text
Call path:
order-service -> catalog-api via Service DNS, within verified namespace/network.

Requirements:
Stateless API, no Pod selection by metadata, and no caller-side
version splitting needed.

Evidence:
Contract valid; target load met; backend replacement handled within
recovery limits; timeouts and attempt counts observed.

Decision:
Use a regular HTTP client for this path.
Keep discovery on other consumers if they still have dedicated needs.
~~~

If canary splitting is also required and handled accurately by the mesh, the conclusion should record the mesh route plus evidence of versions receiving traffic, rather than merely writing “mesh exists.”

## 10. Keeping feature boundaries clear in Spring Cloud Kubernetes

Not needing application-side LoadBalancer for one call path does not make all of Spring Cloud Kubernetes unnecessary.

| Feature | Can remain useful when requests use DNS/Gateway/mesh |
| --- | --- |
| ConfigMap | Supplies application config via chosen mechanism |
| Secret | Supplies sensitive data via proper deployment setup |
| Configuration Watcher | Notifies or assists config updates per actual integration |
| DiscoveryClient | Lists instances for observability or other logic if any |
| Spring Cloud LoadBalancer | Serves other call paths that still require client-side selection |

Updating a ConfigMap holding a base URL also does not guarantee an already-built HTTP client picks up the new URL automatically. An appropriate config reload or component rebuild mechanism is needed; that is separate from choosing a load-balancing layer.

The right decision is made per call path: **know which layer picks the target, prove that layer satisfies requirements, and keep extra mechanisms inside the application only for unmet needs**.
