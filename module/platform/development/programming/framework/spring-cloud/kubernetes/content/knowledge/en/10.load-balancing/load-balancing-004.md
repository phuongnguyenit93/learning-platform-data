# Selecting Ports and Protocols for Load-Balanced Requests

## Goal in the Load Balancing chapter

In the **SPRING_CLOUD_KUBERNETES** module, Spring Cloud LoadBalancer helps applications choose a call target from Kubernetes service information. Choosing the right service and the right instance is still not enough: the request must also use the right port, the right HTTP or HTTPS protocol, and the right address for certificate verification when TLS is enabled.

This lesson focuses on how those decisions work together. After this lesson, you will be able to:

- Distinguish Service ports, backend ports, and management ports.
- Choose the proper port configuration for `POD` and `SERVICE` modes.
- Understand the relationship between port names, `isSecure()`, scheme, and the resolved request URI.
- Verify the actual target rather than only reading the logical URL in source code.
- Diagnose errors caused by picking the wrong port or protocol before changing the load-balancing algorithm.

The examples use caller application `checkout`, target Service `catalog`, namespace `learning`, and an assumed cluster domain `cluster.local`. The main scope is a standard `ClusterIP` Service with a selector and an HTTP/HTTPS backend. Headless Services, `ExternalName`, gRPC, or other protocols must be examined separately per implementation.

## 1. Four details that must align before sending a request

A load-balanced request goes through a chain of decisions:

```mermaid
flowchart LR
    A[Logical URL: serviceId and path] --> B[Find eligible targets]
    B --> C[Select target and port]
    C --> D[Determine HTTP or HTTPS scheme]
    D --> E[Build URI to send request]
    E --> F[HTTP client connects and checks TLS if enabled]
```

Four details must be cross-checked:

| Detail | Question to answer |
| --- | --- |
| Service identifier | Are you calling the right Service and namespace? |
| Host | Calling Pod IP directly or Service DNS? |
| Port | Using the Service-side port or the Pod's endpoint port? |
| Scheme | Does the target listener accept HTTP or HTTPS? |

Example logical URL:

```text
https://catalog/api/identity
```

In a LoadBalancer-integrated HTTP client, `catalog` is used as the service identifier. The physical target will be determined afterward. With a regular HTTP client without LoadBalancer integration, `catalog` is merely a hostname passed to the runtime environment's DNS mechanism. Both call paths can look identical in code yet behave differently.

Do not use “the request reached some Pod” as the sole criterion. A request hitting the wrong management port can still receive an HTTP response while the intended business endpoint remains unused.

## 2. Read the Service's port contract first

Suppose the `catalog` application already has three independent listeners:

- Business HTTP on `8080`.
- Business HTTPS on `8443` with TLS actually configured.
- Management HTTP on `9090` with a separate access policy.

Illustrative Service:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: learning
  labels:
    app: catalog
    primary-port-name: https
spec:
  type: ClusterIP
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: 8080
    - name: https
      protocol: TCP
      port: 443
      targetPort: 8443
    - name: management
      protocol: TCP
      port: 9090
      targetPort: 9090
```

This is a resource example; it does not create listeners inside the application by itself. If the backend only serves HTTPS on `8443`, do not expose an extra HTTP port just to copy the example verbatim.

| Service port name | Port via Service | Illustrative backend port | Purpose |
|---|---:|---:|---|
| `http` | 80 | 8080 | Business HTTP API |
| `https` | 443 | 8443 | Business HTTPS API |
| `management` | 9090 | 9090 | Health/metrics or permitted management API |

`port` is the port exposed by the Service, while `targetPort` is the backend port traffic is forwarded to. Kubernetes also allows `targetPort` to reference a container port name; in that case, check the resolved value in the endpoints. See [Service and port mapping in Kubernetes](https://kubernetes.io/docs/concepts/services-networking/service/).

`protocol: TCP` describes the transport protocol. It does not determine whether the request must be HTTP or HTTPS. Port names and `appProtocol`, if used, also do not generate certificates or enable a TLS listener for Spring Boot; integrating components interpret those signals according to their own mechanisms.

## 3. Identify whether POD or SERVICE is active

Spring Cloud Kubernetes LoadBalancer has two primary modes. With this lesson's Service model:

| Mode | Target selected on app side | Port expected in illustrative target | Path |
|---|---|---:|---|
| `POD` | Instance provided by DiscoveryClient, typically Pod endpoint | 8443 when HTTPS selected | `checkout → PodIP:8443` |
| `SERVICE` | Service address | 443 when HTTPS selected | `checkout → ServiceDNS:443 → Pod:8443` |

Mode and Service port selection rules are described in [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html). Inspect the actual starter/auto-configuration to know which call path this configuration affects.

```mermaid
flowchart TB
    C[checkout] -->|POD: HTTPS to 10.42.2.17:8443| P1[Pod catalog A]
    C -->|SERVICE: HTTPS to catalog...:443| S[Service catalog]
    S -->|Forwards to :8443| P1
    S -->|Forwards to :8443| P2[Pod catalog B]
```

Do not pair Service port `443` with a Pod IP and assume a listener exists there. Nor should you pair Service DNS with `8443` when the Service only exposes HTTPS on `443`.

In `SERVICE` mode, the application selects the target at the Service level; routing the connection to a Pod depends on Kubernetes networking and related infrastructure. Reused HTTP connections may keep reaching the same backend. Do not expect every request over the same connection to pick a different Pod.

## 4. Selecting ports when using POD

### 4.1. Configuration targeting DiscoveryClient

`POD` mode retrieves instances via DiscoveryClient. For multi-port services, declare port-selection intent at the discovery layer:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        namespaces:
          - learning
        primary-port-name: https
      loadbalancer:
        mode: POD
```

In the illustrative Service, the following label also expresses the primary port:

```yaml
metadata:
  labels:
    primary-port-name: https
```

When multiple ports exist, the per-Service `primary-port-name` label takes precedence over the global `spring.cloud.kubernetes.discovery.primary-port-name` property. Therefore, changing the client property to `http` while leaving `catalog`'s label as `https` will not necessarily change `catalog`'s port.

Summary of selection over endpoint port lists in the referenced implementation:

1. One port: uses the single port.
2. Multiple ports: tries the primary name from the Service label, or the global property if no label is present.
3. If still unresolved: tries `https`, then `http`.
4. Finally, it may fall back to the first port in the port set; do not rely on this fallback choice.

Cases with no usable port must be treated as insufficient data for business calls. Selection details and fallback ordering are in [DiscoveryClientUtils](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DiscoveryClientUtils.java); check the tag matching your deployed version.

### 4.2. Expected outcome for the example

If the endpoint properly resolves `https → 8443`, an instance can be described as:

```text
serviceId = catalog
host      = 10.42.2.17
port      = 8443
scheme    = https
secure    = true
```

This is illustrative data, not output read from a cluster. What needs verification is the combination **Pod IP + endpoint port + scheme**, rather than copying port `443` from the Service.

Setting only `spring.cloud.kubernetes.loadbalancer.port-name: https` while staying on the `POD` path does not substitute for DiscoveryClient port configuration. The two properties sit in two different selection mechanisms.

If using HTTP DiscoveryClient via Discovery Server, deriving ports from Kubernetes resources happens on the server side. Configure discovery properly on the component producing instances; changing a property solely in the consuming application may not alter the data returned by the server.

## 5. Selecting ports when using SERVICE

### 5.1. Configuring the Service port name

Example client choosing HTTPS through Service:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        namespaces:
          - learning
      loadbalancer:
        mode: SERVICE
        port-name: https
        cluster-domain: cluster.local
```

`port-name` is a port name, not a port number. The value `https` must match `spec.ports[].name` in the Service.

For this mode: a Service without ports is skipped; a single-port Service uses that port; a multi-port Service selects by `port-name` and may fall back to the first port if the name is not found. The default name is `http`. Do not assume a wrong name will definitely halt the application immediately; inspect the selected target.

Expected example:

```text
serviceId = catalog
host      = catalog.learning.svc.cluster.local
port      = 443
scheme    = https
```

The keys `mode`, `port-name`, and `cluster-domain` are listed in the [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html). The `portName` form in some doc examples is the corresponding spelling via relaxed binding; this lesson uses `port-name` in YAML.

### 5.2. Common mis-selection scenarios

| Config or resource | What to inspect |
|---|---|
| Service has both `http` and `https`, client leaves default port name | Client may pick `http` instead of intended HTTPS |
| Client sets `port-name: https`, Service names it `https-api` | Name mismatch; check whether fallback picked another port |
| Service only has `management` port | Single-port rule may select that port |
| Service has label `primary-port-name: https`, `SERVICE` client picks `http` | Discovery label does not replace Service mode's `port-name` rule |
| Switched `POD` to `SERVICE` but still expecting port 8443 | Re-check Service port; this example requires 443 |

If multiple services use different business port names, a single global port name value may not fit all of them. Standardize naming contracts, split Services by purpose, or configure per-service selection via a mechanism supported by your version. Do not guess a per-service config prefix and assume the library will read it.

Separating the business Service from the management Service usually makes intent clearer. However, separating ports or Services is not an authorization mechanism; network policies and authentication must still be designed for the management API.

## 6. Selecting the protocol after the port is determined

### 6.1. HTTPS signals

The default mechanism described in the discovery documentation checks the Service label `secured`, the same-named annotation when the label is absent, the `spring.cloud.kubernetes.discovery.known-secure-ports` list defaulting to `[443, 8443]`, and then the port name `https`. Truthy values include `true`, `on`, `yes`, and `1`. See [secure detection in DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

Crucially, the signal must apply to the **selected port**. A custom port name like `tls-api` should not be assumed to carry the same meaning as the exact name `https` across all implementations.

If an entire Service's call path is designed for HTTPS and needs explicit declaration, a label can be used:

```yaml
metadata:
  labels:
    secured: "true"
```

Do not attach this flag indiscriminately to a Service exposing HTTP, HTTPS, and management together. If a client chooses the HTTP listener yet still inherits a Service-level secure flag, requests may attempt a TLS handshake with a non-TLS listener. The multi-port Service in the opening example intentionally omits a blanket HTTPS flag.

For HTTPS on a custom port, the recognition list may need extending on the component determining security. Account for the port number corresponding to the `POD` or `SERVICE` path, while preserving values still needed. Adding a number to the recognition list does not automatically enable TLS on that port.

### 6.2. The logical URI is not a port selection mechanism

On the URI reconstruction path using Spring Cloud Commons utilities, host and port are taken from the selected instance; scheme may come from `ServiceInstance.getScheme()` or be derived when the implementation supplies no scheme. See [LoadBalancerUriTools](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-commons/src/main/java/org/springframework/cloud/client/loadbalancer/LoadBalancerUriTools.java).

Therefore, the following is not a reliable way to force selection of the HTTPS port:

```text
https://catalog:8443/api/identity
```

If the selected instance carries a different port, the port in the logical URI can be replaced during the reconstruction step. To select `https`, configure the port at the actual instance source or Service selector.

Similarly, the letters `https` in the initial URI do not make the chosen listener support TLS. With an implementation returning an explicit scheme, that scheme may even take precedence during URI construction. Do not rely solely on a URL string in code as proof of an HTTPS-enforcement policy.

`DefaultKubernetesServiceInstance` represents scheme and URI based on secure status in the referenced implementation. Details are in [DefaultKubernetesServiceInstance](https://github.com/spring-cloud/spring-cloud-kubernetes/blob/main/spring-cloud-kubernetes-commons/src/main/java/org/springframework/cloud/kubernetes/commons/discovery/DefaultKubernetesServiceInstance.java). Verify your active implementation if wrappers, DiscoveryServer, HTTP interface clients, or other integrations are involved.

If business rules mandate HTTPS, enforce config/target checks and observe the live outbound request path. Do not let a fallback port or stale metadata silently route requests out of policy.

## 7. Load-balanced HTTP client example

The application needs a LoadBalancer implementation and a Kubernetes integration matching the Spring Cloud version suite in use. The two Kubernetes starters described in documentation are Fabric8-based and Kubernetes Java Client-based. Choose one suitable path; do not add multiple Kubernetes clients just to test which one works.

Example configuring a LoadBalancer-integrated `RestTemplate` in a servlet application that already has the required dependencies:

```java
package example.checkout;

import org.springframework.cloud.client.loadbalancer.LoadBalanced;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.web.client.RestTemplate;

@Configuration(proxyBeanMethods = false)
public class CatalogHttpConfiguration {

    @Bean("catalogRestTemplate")
    @LoadBalanced
    RestTemplate catalogRestTemplate() {
        return new RestTemplate();
    }
}
```

Usage snippet:

```java
package example.checkout;

import org.springframework.beans.factory.annotation.Qualifier;
import org.springframework.stereotype.Service;
import org.springframework.web.client.RestTemplate;

@Service
public class CatalogClient {

    private final RestTemplate restTemplate;

    public CatalogClient(
            @Qualifier("catalogRestTemplate") RestTemplate restTemplate) {
        this.restTemplate = restTemplate;
    }

    public String identity() {
        return restTemplate.getForObject(
                "https://catalog/api/identity", String.class);
    }
}
```

Assume `catalog` has endpoint `/api/identity` for practice. The URL string expresses intent to call HTTPS; the earlier configuration must still ensure the selected instance actually has the corresponding port and scheme.

This is a minimal integration example. HTTP transport still needs timeouts, trust material, authentication, and observability configured for the application. `new RestTemplate()` does not automatically install an internal CA from a Secret into the JVM.

Using service names in URIs and `@LoadBalanced` is described in [Spring Cloud Commons: LoadBalancer client](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/common-abstractions.html). If using WebClient, RestClient, or Feign, configure the proper integration for that client type; do not assume an annotation on another bean affects every HTTP call.

## 8. Observing the selected target

Looking only at input logs showing `https://catalog/...` does not tell you the physical port. On the RestTemplate path and integrations supporting `LoadBalancerRequestTransformer`, you can add instance observation in a lab profile:

```java
package example.checkout;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.cloud.client.loadbalancer.LoadBalancerRequestTransformer;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.context.annotation.Profile;

@Configuration(proxyBeanMethods = false)
@Profile("lb-debug")
public class LoadBalancerDebugConfiguration {

    private static final Logger log =
            LoggerFactory.getLogger(LoadBalancerDebugConfiguration.class);

    @Bean
    LoadBalancerRequestTransformer logCatalogTarget() {
        return (request, instance) -> {
            if (instance != null
                    && "catalog".equals(instance.getServiceId())) {
                log.info(
                        "Chosen service={} host={} port={} secure={} scheme={}",
                        instance.getServiceId(),
                        instance.getHost(),
                        instance.getPort(),
                        instance.isSecure(),
                        instance.getScheme());
            }
            return request;
        };
    }
}
```

This hook observes the selected instance, returns the request unmodified, and does not re-select another instance. The hook contract is at [LoadBalancerRequestTransformer](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-commons/src/main/java/org/springframework/cloud/client/loadbalancer/LoadBalancerRequestTransformer.java).

Illustrative output from two runs in two different modes:

```text
POD:
Chosen service=catalog host=10.42.2.17 port=8443 secure=true scheme=https

SERVICE:
Chosen service=catalog host=catalog.learning.svc.cluster.local port=443 secure=true scheme=https
```

The logs above do not prove the TLS handshake succeeded. Combine them with HTTP transport logs/traces or backend responses to confirm the final URI and request result. Avoid printing tokens, full headers, or queries containing sensitive data while diagnosing.

Calling `DiscoveryClient.getInstances("catalog")` directly is very useful in `POD`, but does not always reflect the Service selector of the `SERVICE` path. Observing the LoadBalancer path actively sending the request avoids comparing two different address sources.

## 9. HTTPS must match the actual connection hop

### 9.1. When the application in the Pod terminates TLS

If `catalog` accepts HTTPS on `8443`, the `POD` path requires the HTTP client to verify the certificate against the endpoint's actual host. A certificate containing only the DNS SAN `catalog.learning.svc.cluster.local` may not match Pod IP `10.42.2.17`.

The `SERVICE` path in the example uses Service DNS and port `443`; that name can match a certificate issued for Service DNS. Even so, a trusted CA and a backend listener actually speaking TLS are still required. Do not disable hostname verification to hide a path change that broke certificate name matching.

### 9.2. When Ingress terminates TLS

For example, public URL `https://catalog.example.test` passes through Ingress, while the backend Service routes to HTTP `8080`. An internal client calling the Service or Pod directly takes a different hop and does not traverse the Ingress TLS listener.

Do not attach `secured: "true"` to an HTTP backend just because the public URL is HTTPS. If the internal hop requires protection, deploy TLS or an appropriate encryption mechanism for that hop itself and then update ports and discovery signals.

### 9.3. When a service mesh handles mTLS

If the application speaks HTTP to a proxy and proxies speak mTLS to each other, the scheme the application must send still depends on the listener the client talks to. Having infrastructure mTLS does not automatically mean every `ServiceInstance` must declare HTTPS.

Correct port, correct protocol, valid certificate, and valid business authorization are conditions to verify separately. The secure flag is routing/protocol metadata; it is neither TLS verification output nor proof of API authorization.

## 10. Practice workflow for selecting ports and protocols

### Step 1: Write down the intended path

Example verification goal:

```text
Caller: checkout
Logical target: catalog
Namespace: learning
Purpose: HTTPS for business API
POD: expects Pod endpoint :8443
SERVICE: expects Service DNS :443
Management :9090: unused for this business request
```

The two modes are two separate configurations/test runs. Do not expect both paths to appear simultaneously from one `mode` value.

### Step 2: Cross-check resources and effective configuration

Read-only commands for practitioners with access permissions:

```bash
kubectl get service catalog -n learning -o yaml
kubectl get endpointslices -n learning -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n learning -l app=catalog -o wide
```

Read port names, endpoint mappings, backend addresses, and readiness. If the implementation uses Endpoints or another discovery source, inspect the corresponding resource. EndpointSlice shows useful resource state, but does not prove LoadBalancer refreshed its cache at that exact moment.

Verify that profile, mode, configured port name, and Service labels do not conflict. If logs show Kubernetes API read errors due to RBAC, resolve read permissions on the proper resources first; changing port names will not fix permission errors.

### Step 3: Call through the integrated HTTP client itself

Enable appropriate observation, call `CatalogClient.identity()`, and record:

- Selected service ID, host, port, and scheme.
- URI sent by the HTTP transport.
- TLS outcome when using HTTPS.
- Which backend instance actually processed the request when the lab endpoint reports identity.

A regular `curl https://catalog...` command bypasses Spring's interceptor. It can confirm DNS, Service, and TLS on a direct path, but does not prove `@LoadBalanced` chose the right target.

### Step 4: Check all involved backends

If multiple Pods serve traffic, ensure they all have the right listener and valid certificates. One successful call might simply have hit an updated Pod while an older Pod still causes intermittent errors.

During port changes, synchronize deployment order across listeners, Services, metadata, and client configuration to prevent a window where parties interpret ports differently. Readiness should probe appropriate serving capability; a TCP probe or HTTP health check on another port does not verify the business HTTPS path.

## 11. Troubleshooting common issues

| Symptom | Hypothesis to check | Useful action |
|---|---|---|
| Calls Pod IP on port 443 and gets connection refused | Used Service port instead of endpoint port | Check `mode`, instance, and `targetPort` |
| Calls Service DNS on port 8443 and fails | Service does not expose port 8443 | Check `spec.ports[].port` |
| Requests hit management port | Wrong port name or fell back to default selection | Set explicit business port name, inspect instance logs |
| Set `port-name: https` yet `POD` picks another port | Editing Service selector while instances come from discovery | Check `primary-port-name` and Service labels |
| Changed discovery `primary-port-name` yet `SERVICE` unchanged | Service mode uses its own name selection rule | Check `loadbalancer.port-name` |
| TLS handshake error or wrong-version message | HTTPS sent to an HTTP listener | Check port and secure flag before editing CA |
| Client sends HTTP to HTTPS listener | Wrong scheme or secure metadata | Cross-check instance and final URI |
| `PKIX` or SAN/hostname mismatch error | Wrong trust material or target name mismatches certificate | Check CA and actual host per mode |
| Reaches right port but gets `404` | Wrong path or hit a different listener than expected | Check serving app and API route |
| Gets `401`/`403` from business API | Connected successfully but authorization denied | Check auth/authz for that specific API |
| Some requests succeed, others fail | Backends or caches inconsistent during rollout | Compare individual instances, listeners, and update timestamps |

Do not increase retries to work around a consistently wrong port/protocol pair. Retries may keep hitting the same wrong target type and amplify load. First prove one request uses the right combination of service, host, port, and scheme.

## 12. Keeping configuration consistent in operations

Port selection configuration can come from application files, environment variables, or a ConfigMap. When a value from a ConfigMap is injected into a container as an environment variable, updating the ConfigMap does not change the running process's environment. A defined rollout or client reload mechanism is required.

Secrets can provide keys/certificates for TLS. Updating a Secret does not guarantee every HTTP transport and connection pool has loaded the new data. Configuration Watcher or refresh mechanisms are only effective when the component needing updates actually supports that lifecycle.

RBAC permissions for discovery, network reachability to backend ports, and API business authorization are separate scopes. Do not open cluster-admin rights to fix selecting `https` instead of `http`; nor should you open the management port just because LoadBalancer accidentally chose it.

Before considering configuration correct, gather evidence of the active mode, matched port name, resolved physical port, actual request scheme, and response at the right business listener. If you only need Service DNS with a stable port contract, weigh whether application-side load balancing is necessary; use Spring Cloud Kubernetes for the features that genuinely serve your deployment requirements.
