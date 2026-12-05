# Detecting secure connections and HTTPS metadata

## Objectives in the ServiceInstance and Ports chapter

In the **SPRING_CLOUD_KUBERNETES** module, a Spring application uses `DiscoveryClient` to locate where requests are served on Kubernetes. Finding the host and port only solves the address part. The application must also know whether that port expects HTTP or HTTPS, which component terminates TLS, and whether the HTTP client can verify the receiver's certificate.

This lesson focuses on the HTTPS metadata of `ServiceInstance`, the relationship between protocol and port, and how to verify a connection in an actual deployment. After this lesson, you will be able to:

- Read `host`, `port`, `URI`, and the `isSecure()` flag together to understand the address published by discovery.
- Declare HTTPS signals consistently with the application's actual listener.
- Distinguish HTTPS at the Pod, HTTPS at the Ingress, and encryption handled by a service mesh.
- Isolate port-selection errors, TLS errors, certificate errors, and Kubernetes API permission errors.

The examples assume a `learning` namespace, a caller application named `checkout`, and a callee application named `catalog`. These are illustrative names. The YAML snippets below present configuration examples in the lesson, not a request to modify a running cluster. Before applying them, verify the documentation for your project's exact Spring Cloud Kubernetes and Spring Boot versions.

## 1. Reading HTTPS metadata from ServiceInstance

`ServiceInstance` describes a service address returned by the discovery system. The methods to inspect include:

| Method | Information Read | Usage in This Lesson |
|---|---|---|
| `getServiceId()` | Service identifier | Confirm we are looking up `catalog` |
| `getHost()` | Instance host | Identify whether the client calls DNS or an IP address |
| `getPort()` | Instance port | Cross-check with the target listener |
| `isSecure()` | Flag indicating the port is described as using HTTPS | Understand how the client should pick the protocol |
| `getUri()` | Instance URI | Read scheme, host, and port together |
| `getScheme()` | Scheme when provided by the implementation | Useful for comparison; the interface allows a default `null` |
| `getMetadata()` | Metadata key-value pairs | Add context when troubleshooting |

These belong to the [ServiceInstance contract in Spring Cloud Commons](https://github.com/spring-cloud/spring-cloud-commons/blob/main/spring-cloud-commons/src/main/java/org/springframework/cloud/client/ServiceInstance.java). Do not assume every implementation returns identical metadata.

Example of a represented address:

```text
serviceId = catalog
host      = 10.42.2.17
port      = 8443
secure    = true
uri       = https://10.42.2.17:8443
```

The data above tells the client to use HTTPS to `10.42.2.17:8443`. It does not prove the listener is running, the certificate is unexpired, the CA is trusted, or the IP address appears in the certificate's Subject Alternative Name.

Separate three questions when reading discovery results:

1. **Is the address right?** Do the host and port point to the intended listener?
2. **Is the protocol right?** Does that listener accept plain HTTP or TLS for HTTPS?
3. **Is the identity verified?** Does the client successfully validate the certificate chain and target name?

An address marked HTTPS can still fail at any of these three steps.

## 2. How does Spring Cloud Kubernetes detect an HTTPS port?

With the default mechanism described in the DiscoveryClient documentation, a selected port is detected as secure through these signals: the `secured` label on the **Service**; if no label exists, an annotation of the same name; next, the `spring.cloud.kubernetes.discovery.known-secure-ports` list defaulting to `[443, 8443]`; and finally the port name `https`. Truthy values for `secured` include `true`, `on`, `yes`, and `1`. See [DiscoveryClient secure detection rules](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

These signals are protocol-description conventions. They do not configure server certificates and do not perform the TLS handshake on behalf of the HTTP client.

Explicit declaration example for a Service exposing only HTTPS:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: learning
  labels:
    app: catalog
    secured: "true"
    primary-port-name: https
spec:
  selector:
    app: catalog
  ports:
    - name: https
      protocol: TCP
      port: 443
      targetPort: 8443
```

Assume the backing application actually accepts HTTPS on `8443`. `secured` is placed under the Service's `metadata.labels`, whereas `spec.selector.app` selects Pods. Placing `secured` only on Pods is not equivalent to declaring it on the Service in the mechanism described above.

An annotation can be an alternative when an organization uses annotations for this attribute:

```yaml
metadata:
  name: catalog
  namespace: learning
  annotations:
    secured: "true"
```

There is no need to declare both a label and an annotation at once. Avoid configuring conflicting values and expecting one to fix the meaning of the other. In particular, do not use `secured: "false"` alone as a quick fix to force HTTP when the port name, port number, or other detection settings still imply HTTPS. Make the entire description match the actual listener and verify your version's behavior.

If the system standardizes HTTPS on a custom port such as `9443`, you can declare the detection list on the side running discovery:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        known-secure-ports:
          - 443
          - 8443
          - 9443
```

This configuration expresses a detection rule; it does not open port `9443` or enable TLS on the server. Keep all ports that must remain recognized as secure when declaring the list. Property names and defaults are listed in the [Spring Cloud Kubernetes configuration appendix](https://docs.spring.io/spring-cloud-kubernetes/reference/appendix.html).

When using DiscoveryServer with HTTP DiscoveryClient, inferring instance details happens on the server side. Setting the property only on an application consuming discovery results may not affect instance creation. Identify which component reads the Kubernetes API before choosing where to configure it.

## 3. HTTPS must match the right port and connection hop

### 3.1. Service port and Pod target port

In the illustrative Service, the two numbers play different roles:

| Call Path | Illustrative Address | What the Listener Must Support |
|---|---|---|
| Via Service DNS | `catalog.learning.svc.cluster.local:443` | Service port forwarding to the Pod's HTTPS listener |
| Directly to Pod endpoint | `10.42.2.17:8443` | Pod accepts HTTPS directly on `8443` |

`port: 443` is the Service port; `targetPort: 8443` is the target port. A Kubernetes Service forwards traffic to the backend based on port mapping; naming it `https` or choosing `443` does not turn HTTP into HTTPS automatically. See [Kubernetes Service concepts and port/targetPort mapping](https://kubernetes.io/docs/concepts/services-networking/service/).

```mermaid
flowchart LR
    A[checkout] -->|HTTPS to Service :443| S[Service catalog]
    S -->|TCP to Pod :8443| P[catalog with TLS listener]
```

On the direct-to-Pod call path, the hop through the Service address in the diagram is bypassed. Therefore, never take the Service port number and pair it with a Pod IP. `PodIP:443` might not exist even when `ServiceDNS:443` works.

Before discussing HTTPS, print the exact `host` and `port` returned by the instance. Do not apply a blanket assumption that every discovery mode uses Service DNS or that every mode uses Pod IPs.

### 3.2. Service exposing both HTTP and HTTPS

Suppose `catalog` has two independent listeners:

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
  selector:
    app: catalog
  ports:
    - name: http
      port: 80
      targetPort: 8080
    - name: https
      port: 443
      targetPort: 8443
```

The example actively selects the `https` port, avoiding reliance on list element ordering. Never set a generic HTTPS flag while leaving port selection unspecified: if the client selects the HTTP listener on `8080` yet initiates TLS, requests will still fail.

If there is an HTTP listener for management and an HTTPS listener for the business API, selecting the wrong port can even send requests to the management API. Thus, port names must clearly express their function, and discovery results must be verified before allowing business calls.

### 3.3. Relation to Spring Cloud LoadBalancer

Spring Cloud Kubernetes LoadBalancer has `POD` and `SERVICE` modes. `POD` uses DiscoveryClient; `SERVICE` selects the Service address. With multi-port Services, `SERVICE` uses `spring.cloud.kubernetes.loadbalancer.portName` to choose by name. The two modes follow different address- and port-selection paths; see the [LoadBalancer for Kubernetes documentation](https://docs.spring.io/spring-cloud-kubernetes/reference/load-balancer.html).

Example configuration for the path calling through a Service with a port named `https`:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        portName: https
```

Port-selection configuration alone is not enough to conclude all requests use HTTPS. You must still check the secure flag, the resolved URI, and the HTTP client configuration. A customized client or one that builds URLs manually may handle schemes differently than expected.

If a project only needs to call a stable Service DNS name and does not need metadata, instance filtering, or client-side load-balancing policies, it can use Kubernetes DNS directly. Only add DiscoveryClient or LoadBalancer when that capability solves a concrete requirement.

## 4. Identifying where TLS terminates

### 4.1. TLS terminates at the application inside the Pod

```text
checkout -- HTTPS --> catalog:8443
```

In this model, the `catalog` application must run a TLS listener; the `checkout` client must trust the CA that issued `catalog`'s certificate. The secure flag must accurately describe the connection from the client to that listener.

Example Spring Boot server configuration using a PEM SSL bundle, assuming your running version supports these properties:

```yaml
spring:
  ssl:
    bundle:
      pem:
        catalog-server:
          keystore:
            certificate: file:/etc/catalog-tls/tls.crt
            private-key: file:/etc/catalog-tls/tls.key
server:
  port: 8443
  ssl:
    enabled: true
    bundle: catalog-server
```

The certificate and private key are assumed to be mounted from a Secret at the corresponding paths. Declaring the bundle describes the TLS material; the server must reference that bundle to use it. See [SSL bundles in Spring Boot](https://docs.spring.io/spring-boot/reference/features/ssl.html) and [configuring SSL for the web server](https://docs.spring.io/spring-boot/how-to/webserver.html#howto.webserver.configure-ssl).

This example configures a single HTTPS server port. It does not automatically create an additional HTTP `8080` listener; a Service exposing both ports is only valid when the backend configures both listeners.

### 4.2. TLS terminates at the Ingress

```mermaid
flowchart LR
    U[User] -->|HTTPS :443| I[Ingress controller]
    I -->|HTTP to backend| S[Service catalog]
    S -->|HTTP :8080| P[Pod catalog]
    C[internal checkout] -->|HTTP via Service| S
```

In this illustrative setup, the public URL is HTTPS while the backend still receives HTTP. If `checkout` calls the Service or Pod directly, it does not pass through the Ingress TLS listener. Attaching `secured: "true"` to the HTTP backend just because the external website shows a padlock will make the client choose the wrong protocol.

TLS at the Ingress protects the hop up to the Ingress in this termination model. If HTTPS is also needed onward to the backend, you must configure TLS on the backend and configure how the controller verifies the backend appropriately. Details depend on the controller; see [TLS in the Kubernetes Ingress documentation](https://kubernetes.io/docs/concepts/services-networking/ingress/#tls).

A certificate for `catalog.example.test` at the Ingress also does not automatically match `10.42.2.17` or `catalog.learning.svc.cluster.local` when an internal client calls it.

### 4.3. TLS handled by a service mesh

Another model has a path like this:

```text
App A -- HTTP --> proxy A == mTLS ==> proxy B -- HTTP --> App B
```

Under this assumption, the application speaks HTTP with its local proxy; the mesh encrypts the hop between proxies. The `isSecure()` flag should reflect the protocol that the application's HTTP client must use on its configured call path. Do not flip it to `true` just to express that the mesh infrastructure uses mTLS.

If the mesh forwards end-to-end TLS or the application speaks HTTPS itself, the model differs. Draw every hop accurately, note the protocol on each hop, and only then choose metadata and scheme settings for the client.

## 5. Discovery metadata does not replace TLS trust configuration

For an HTTPS connection to be verified properly, check at least these conditions:

- The target accepts TLS on the right port.
- The server presents a matching, unexpired certificate chain.
- The client trusts the required CA.
- The hostname or IP used in the URI matches a SAN in the certificate.
- If the server requires mTLS, the client has a valid client certificate and private key.

For example, suppose the certificate has DNS SAN `catalog.learning.svc.cluster.local`, while the discovery URI is `https://10.42.2.17:8443`. Even if the CA is trusted, identity verification can fail because the SAN does not contain that IP.

The fix must fit the architecture: use a DNS name covered by the certificate, choose the appropriate Service call path, or issue certificates covering the called address. Never "fix" it by disabling hostname verification or trusting all certificates.

The role of each configuration source must also be clear:

| Component | Appropriate Content | What Does Not Happen Automatically? |
|---|---|---|
| Service metadata | Port name, HTTPS signal | Does not install certificates into client/server |
| ConfigMap | Non-sensitive config: service name, port, discovery rules | Does not create a TLS listener or replace private keystores |
| Secret | Sensitive material such as private keys, passwords | Does not guarantee the app has loaded the right certificate |
| HTTP client trust material | CA/certificates used to verify peers | Does not fix a wrongly selected host or port |
| Configuration Watcher or refresh mechanism | Designed notification/config-update flow | Does not automatically recreate every SSLContext or connection pool |

The table above is a design guide for the examples in this lesson. When rotating a Secret or changing TLS configuration, determine how the application reloads it, how open connections are handled, and whether a restart is required. Do not assume that because Kubernetes data changed, all clients immediately use the new TLS material.

RBAC to read Services/EndpointSlices and business HTTPS access permissions also belong to two different scopes. A ServiceAccount able to read the Kubernetes API does not mean the HTTP client trusts `catalog`'s certificate; a valid certificate also does not grant business authorization to call the API.

## 6. Inspecting discovery results in Java

The snippet below is for a lab environment that already has Spring Boot and a compatible DiscoveryClient implementation. It prints only the fields needed for this lesson, without calling the business API or dumping all metadata.

```java
package example.catalog;

import java.util.List;

import org.slf4j.Logger;
import org.slf4j.LoggerFactory;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Component;

@Component
public class CatalogDiscoveryInspector implements ApplicationRunner {

    private static final Logger log =
            LoggerFactory.getLogger(CatalogDiscoveryInspector.class);

    private final DiscoveryClient discoveryClient;

    public CatalogDiscoveryInspector(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    @Override
    public void run(ApplicationArguments args) {
        List<ServiceInstance> instances =
                discoveryClient.getInstances("catalog");

        if (instances.isEmpty()) {
            log.warn("No catalog instances found yet");
            return;
        }

        for (ServiceInstance instance : instances) {
            log.info(
                    "service={} host={} port={} secure={} uri={}",
                    instance.getServiceId(),
                    instance.getHost(),
                    instance.getPort(),
                    instance.isSecure(),
                    instance.getUri());
        }
    }
}
```

Assumed output when discovery returns Pod endpoints:

```text
service=catalog host=10.42.2.17 port=8443 secure=true uri=https://10.42.2.17:8443
service=catalog host=10.42.3.21 port=8443 secure=true uri=https://10.42.3.21:8443
```

This is illustrative data, not logs from a tested cluster. During hands-on practice, inspect the entire instance list: even a single misconfigured Pod can cause intermittent failures when load balancing selects it.

Do not turn this snippet into a rule that always picks the first element to call the service. In real applications, use an instance-selection mechanism and an HTTP client configured for the system's requirements.

## 7. Hands-on workflow to verify a connection

### Step 1: Document the intended call path

Before testing a request, write a concise summary:

```text
Caller: checkout in namespace learning
Target: catalog
Call path: Service DNS or Pod endpoint
Ports: Service 443, backend 8443
Backend protocol: HTTPS
Certificate: SAN must match host in the actual URI
Trusted CA: supplied to checkout's HTTP client
```

Until you determine whether DNS or Pod IP is used, you cannot conclude which certificate is valid.

### Step 2: Cross-check Kubernetes objects and instances

The read-only commands below are for practitioners with access to the namespace:

```bash
kubectl get service catalog -n learning -o yaml
kubectl get endpointslices -n learning -l kubernetes.io/service-name=catalog -o yaml
kubectl get pods -n learning -l app=catalog -o wide
```

Compare port names, port mappings, endpoint addresses, readiness status, and Java logs. For other versions or discovery mechanisms, inspect the exact endpoint resource used by your implementation.

If you receive an empty list or `403 Forbidden` from the Kubernetes API, resolve namespace scope, selector, resources, and RBAC before troubleshooting the TLS handshake to `catalog`. Do not grant cluster-admin permissions just to satisfy a namespace-scoped read requirement.

### Step 3: Test TLS from an environment on the same network path

If a diagnostic Pod permitted to reach the backend and holding the required CA is available, you can test:

```bash
curl --cacert /etc/catalog-ca/ca.crt \
  --connect-timeout 3 \
  --max-time 10 \
  https://catalog.learning.svc.cluster.local:443/actuator/health
```

This command assumes the SAN includes that DNS name and the health endpoint is appropriately exposed. Substitute an endpoint permitted in your system. You do not need to expose Actuator to the Internet to perform this check.

Success with `curl` only confirms the path, CA, and `curl`'s own configuration. The Java HTTP client must still have matching trust material configured separately. If the real application calls Pod IPs, succeeding via Service DNS does not prove the Pod IP path also succeeds.

Do not add `-k` to the verification pass criteria: skipping certificate verification hides the exact identity issue this lesson is meant to uncover.

### Step 4: Verify the application's request

Observe the final URI used by the HTTP client and the actual outcome:

- `secure=true` and the HTTPS URI are consistent with the listener.
- The host in the request matches the certificate.
- Every backend is configured properly when multiple instances exist.
- Business requests satisfy authentication and authorization requirements separately.

An HTTP `401` or `403` response from the application may indicate the request passed TLS and was rejected at the business layer. Check the response source: a `403` from the Kubernetes API during discovery is a separate issue.

## 8. Diagnosing common scenarios

| Symptom | Hypothesis to Test | Resolution Path |
|---|---|---|
| `secure=true` yet TLS handshake fails | Target port actually speaks HTTP; wrong port chosen | Check listener, port name, and host/port pair |
| `secure=false` even though backend only accepts HTTPS | Missing or wrong detection signal; config placed on wrong component | Inspect the Service and the component building instances |
| Error like `PKIX path building failed` | Client cannot build trust chain; server missing intermediate | Check the certificate chain and the right client's truststore |
| Hostname/SAN mismatch error | URI uses a DNS/IP not covered by the certificate | Align target name, call path, and certificate |
| TLS fails when server requires client certificate | Missing or invalid client-side mTLS material | Check client certificate, private key, and server's trusted CA |
| Connection refused | Wrong port or no active listener | Check Pod and actual port; adding an HTTPS label will not fix it |
| Timeout | Could be network path, NetworkPolicy, or overloaded backend | Check connectivity and backend status; avoid immediately blaming CA |
| External URL via Ingress works, internal call fails | The two call paths terminate TLS in different places | Trace each hop and test the exact address the app calls |
| Only some requests fail TLS | Some Pods hold old certs/config or wrong backend picked | Compare each instance, rollout progress, and cert reload timing |

Exact exception names depend on the HTTP library and TLS provider. Use this table to form initial hypotheses; base conclusions on observed logs and call paths.

A Pod's `Ready` status is an operational signal, yet what it verifies depends on the probe. A probe checking only TCP or HTTP on another port does not verify that a Java client can complete an HTTPS handshake with the expected CA and hostname. Choose health checks matching each objective and add caller-side observation when needed.

## 9. Three practical scenarios

**HTTPS backend at the Pod:** `catalog` accepts TLS on `8443`, and the Service exposes `443 → 8443`. On the Service call path, the certificate must cover the Service DNS name used by the client. If switching to Pod IP calls, re-evaluate whether the certificate identity fits. Do not keep hostname assumptions unchanged when changing how instances are selected.

**HTTPS only at the Ingress:** users visit `https://catalog.example.test`, and the Ingress calls the HTTP `8080` backend. Internal clients calling the backend directly must use the backend's protocol. If the internal hop must also be encrypted, update the TLS/mesh design and verify it before changing the `secure` flag.

**HTTPS on a custom port:** an organization uses `9443` for the TLS API while also having another management port. Select the right API port, declare detection signals on the component constructing instances, and verify the listener. Adding `9443` to the detection list is not enough if the client is still directed to the management port.

When signing off on a configuration, preserve evidence including the intended call path, the host/port/URI returned by discovery, where TLS terminates, and certificate verification results from the application's own HTTP client. That evidence distinguishes an HTTPS metadata description from a genuinely working HTTPS connection.
