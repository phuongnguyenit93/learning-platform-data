# Selecting the Wrong Address, Port, or Protocol

A Service with the right name and a non-empty instance list is still not enough to call an application successfully. A client may pair a Pod IP with the Service port, pick the management port instead of the business port, or send HTTPS to a listener that only speaks HTTP.

In the **Troubleshooting** chapter of the **SPRING_CLOUD_KUBERNETES** module, this lesson guides you through cross-checking the actual call target against DNS, Service, EndpointSlice, and the Spring application's listeners. Scope covers `DiscoveryClient`, Spring Cloud LoadBalancer, Configuration Watcher, address configuration from ConfigMaps/Secrets, and Pod health probe paths.

After this lesson, you can:

- Distinguish Service, Pod, gateway, and loopback addresses.
- Match each address type with its corresponding port.
- Separate HTTP/HTTPS from the underlying TCP transport protocol.
- Inspect the port chosen by `DiscoveryClient` or LoadBalancer.
- Identify where TLS terminates and diagnose certificate identity errors.
- Troubleshoot both business and management paths with evidence from the right client.

Examples use Spring Boot 3.5 and Spring Cloud Kubernetes 3.3 documentation. Namespaces, IP addresses, and hostnames are illustrative. `cluster.local` is only an example domain; real clusters may use a different domain.

## 1. Describe the Call Target with a Complete Set of Fields

Do not describe an incident merely as "calling catalog failed". Record at least:

```text
scheme       = http or https
logical name = catalog
host         = hostname or IP after target selection
port         = port of that address
path         = path the server actually receives
method       = GET, POST, ...
source       = which Pod/client is calling
route        = via Service, direct Pod, gateway, or proxy
TLS identity = hostname/identity to verify if applicable
```

For example, the two targets below may reach the same application over two different paths:

```text
http://catalog.apps.svc.cluster.local:80/api/items
http://10.42.1.17:8080/api/items
```

Never swap ports merely because both targets relate to `catalog`:

```text
http://10.42.1.17:80/api/items
```

The final target is wrong if the Pod only listens on 8080 and port 80 is the Service port.

If a gateway is added, the external target can differ in host, scheme, and path:

```text
https://api.example.test/catalog/api/items
```

Know where the gateway forwards and whether it rewrites paths. Do not use the external URL to infer the protocol of the listener inside the Pod directly.

## 2. Build a Reference Topology for Comparison

Suppose the `catalog` application has:

| Component | Illustrative value |
|---|---|
| Namespace | `apps` |
| Service | `catalog` |
| Business listener in Pod | HTTP on 8080 |
| Management listener in Pod | HTTP on 9090 |
| Management base path | `/manage` |
| Business Service port | 80 → Pod 8080 |
| Management Service port | 9090 → Pod 9090 |

**Spring Boot configuration:**

```yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /manage
      exposure:
        include:
          - health
          - refresh
```

The application must include the components providing the corresponding endpoints and appropriate access policies. This snippet only illustrates listener/path placement; it does not set up authentication, TLS, or network boundaries.

**Container port declarations in the Pod:**

```yaml
ports:
  - name: app
    containerPort: 8080
  - name: management
    containerPort: 9090
```

`containerPort` documents the container ports; it does not make a process open a socket automatically. The actual listener must be opened by the application on the right bind address and port.

**Illustrative Service:**

```yaml
apiVersion: v1
kind: Service
metadata:
  name: catalog
  namespace: apps
  labels:
    primary-port-name: http
spec:
  selector:
    app: catalog
  ports:
    - name: http
      protocol: TCP
      port: 80
      targetPort: app
    - name: management
      protocol: TCP
      port: 9090
      targetPort: management
```

This Service must select the right Pods labeled `app: catalog`. Both named `targetPort` entries resolve against the named ports in the Pod.

```mermaid
flowchart LR
    C[In-cluster client] -->|HTTP catalog:80| S[Service catalog]
    S -->|targetPort app| A[Pod HTTP 8080]
    O[Authorized management path] -->|HTTP catalog:9090| S
    S -->|targetPort management| M[Pod management 9090]
    D[Direct Pod-selecting client] -->|HTTP Pod IP:8080| A
```

In real environments, you can split out a separate management Service for clearer policy enforcement. Whether using one or multiple Services, prevent the management path from being exposed unintentionally.

## 3. Understand `port` and `targetPort` by Address Type

| Call path | Port needed in example | Reason |
|---|---:|---|
| DNS/ClusterIP of Service `catalog` for business | 80 | Port exposed by the Service |
| Direct Pod IP for business | 8080 | Does not traverse Service port mapping |
| DNS/ClusterIP for management | 9090 | Service exposes management port 9090 |
| Direct Pod IP for management | 9090 | Pod's management listener |
| Direct HTTP probe to Pod | Selected listener port | Does not automatically use Service port 80 |

Kubernetes allows `port` and `targetPort` to differ and supports named ports; see [Service](https://kubernetes.io/docs/concepts/services-networking/service/).

For selector-based Services, EndpointSlices reveal the backend address set and resolved ports. Do not look only at the Service and assume endpoints were generated properly.

If `targetPort: app` is used while one Pod generation lacks that named port or maps it unexpectedly, inspect the live EndpointSlice and Pod template. A rollout may be mixing multiple port configurations.

Likewise, `targetPort: 8080` does not mean Java is listening on 8080. An environment variable or startup flag could move the listener to 8081 while the manifest still describes the old configuration.

## 4. Choose the Right Address Type and DNS Scope

### 4.1. Short Names Depend on the Caller's Namespace

The name `catalog` inside a Pod in another namespace may resolve to a same-named Service in the caller's namespace or fail to resolve as expected.

To test the exact target in the example, use:

```text
catalog.apps.svc.cluster.local
```

Regular Service DNS and headless Services behave differently; refer to [DNS for Services and Pods](https://kubernetes.io/docs/concepts/services-networking/dns-pod-service/).

An FQDN reduces namespace confusion, though it still requires the right cluster domain, Pod DNS config, and execution environment. A cluster-internal hostname generally does not work as-is from an external machine without a corresponding DNS/network path.

### 4.2. Loopback Does Not Represent the Service

`localhost` or `127.0.0.1` is the current network namespace. Containers within the same Pod share networking and can use loopback for same-Pod listeners; another Pod cannot reach the `catalog` application via its own localhost.

If `curl` inside the server Pod succeeds against localhost while calls from a client Pod fail, check the bind address. An application listening only on `127.0.0.1:8080` will not accept connections to the Pod IP.

Do not change a Service `targetPort` to work around a listener bound to the wrong address. Verify the server configuration and application network requirements first.

### 4.3. Headless Services Do Not Perform ClusterIP Port Mapping

With a headless Service, DNS can return Pod addresses directly. Do not carry over the "Service 80 forwards to Pod 8080" assumption of a standard ClusterIP topology to that path.

Check the actual port via discovery/SRV records or the active endpoint. Resolving multiple Pod IPs alone does not tell you which port to connect to.

Do not switch to headless merely to avoid a Service issue without verifying whether consumers know how to pick endpoints and ports properly.

### 4.4. External Addresses and ExternalName

An `ExternalName` can point to an external DNS name rather than an in-cluster Pod. Assumptions about `targetPort`, readiness, or internal network paths must be revisited for that target type.

When switching hostnames from Service DNS to another hostname, consider both the HTTP `Host` header and TLS identity. An address returned by discovery does not guarantee the receiver's certificate matches the new name.

## 5. Check Which Port DiscoveryClient Actually Returns

### 5.1. Multiple Ports Require an Explicit Selection

In Spring Cloud Kubernetes 3.3, discovery port selection considers the `primary-port-name` label, `spring.cloud.kubernetes.discovery.primary-port-name`, and fallback steps. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/discovery-client.html).

The example Service sets:

```yaml
metadata:
  labels:
    primary-port-name: http
```

A client configuration may specify the port name:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        namespaces:
          - apps
        primary-port-name: http
```

The Service label and client property are not sources whose precedence can be ignored. Cross-check the exact rules of your implementation/version if they conflict.

The port name `http` in the example is the Service/endpoint port name to select. Do not confuse it with the container's named `targetPort` `app`.

Do not fix errors by reordering the port list and relying on a "first element" fallback. Changes to manifests, libraries, or controllers can break that assumption.

### 5.2. Inspect `ServiceInstance` Instead of Only Listing Names

Abbreviated diagnostic snippet, run safely in an internal channel:

```java
for (ServiceInstance instance : discoveryClient.getInstances("catalog")) {
    log.info(
        "service={} host={} port={} secure={} uri={}",
        instance.getServiceId(),
        instance.getHost(),
        instance.getPort(),
        instance.isSecure(),
        instance.getUri()
    );
}
```

`ServiceInstance` belongs to Spring Cloud Client Discovery; `discoveryClient` and `log` here are beans/loggers already injected or initialized in the application.

Do not dump full metadata, tokens, or client configuration. Host/IP values are internal metadata and should be logged only within appropriate observability boundaries.

Compare the `host/port/secure` tuple against real listeners. In the direct-Pod path of the sample topology, the business target needs the Pod IP and backend port 8080. If the client returns Pod IP with port 80 or 9090, find the rule, metadata, or implementation difference producing that tuple.

The candidate list does not prove which instance received a given request. Also log the final target selected by LoadBalancer/HTTP client, at an instrumentation level free of sensitive headers or query parameters.

## 6. Distinguish LoadBalancer `POD` and `SERVICE` Modes

Kubernetes LoadBalancer starters support `POD` and `SERVICE` modes; see [LoadBalancer for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/load-balancer.html).

| Mode | How to reason about the target |
|---|---|
| POD | Uses instances from `DiscoveryClient`; check backend address/port |
| SERVICE | Selects Kubernetes Service and constructs target via Service DNS/port |

Example for `POD`:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: POD
      discovery:
        primary-port-name: http
```

Alternative example for `SERVICE`:

```yaml
spring:
  cloud:
    kubernetes:
      loadbalancer:
        mode: SERVICE
        port-name: http
        cluster-domain: cluster.local
```

These are two alternative configurations in the example, not two blocks to combine and expect both to take effect.

`discovery.primary-port-name` and `loadbalancer.port-name` serve different selection steps. Check the actual bean/starter and active mode before changing properties.

With a logical URL such as `http://catalog/api/items` on a `@LoadBalanced` client, the hostname is a service ID processed by the target selector. With a plain `WebClient` calling `http://catalog.apps.svc.cluster.local:80/api/items`, the environment's DNS resolves the hostname.

Do not assume a URL containing a Service name uses Spring Cloud LoadBalancer if the client is not configured for it. Conversely, do not feed a full DNS URL into a client that treats the host as a logical service ID without checking how it looks up that name.

Switching modes can change network paths, where backends are chosen, and how TLS is applied. It requires verification, not treating it as a fix-all switch for every connection error.

## 7. Separate TCP, HTTP, and HTTPS

### 7.1. Port Numbers and Port Names Do Not Enable TLS

In a Service, `protocol: TCP` refers to the transport protocol. Both HTTP and HTTPS can run over TCP.

The following cases are not equivalent:

```text
TCP port 443 is open
HTTP on port 443
HTTPS on port 443
HTTPS on port 8443
```

Adding the name `https`, port 443, or `secured` metadata does not make an application create a TLS listener. `appProtocol` is a hint for implementations, not an instruction enabling encryption on the server.

Some discovery rules infer `secure` from metadata/names or port numbers. Consequently, metadata that does not reflect the real listener can cause the client to pick the wrong scheme. Keep client config, metadata, and the actual listener protocol consistent.

### 7.2. Calling HTTP with HTTPS

For example, the server speaks only HTTP on 8080, but the client uses:

```text
https://10.42.1.17:8080/api/items
```

The client may report TLS errors such as unrecognized SSL record, wrong protocol version, or connection closed. Error wording varies by client/server, so verify the listener instead of guessing from one error string.

Raising timeouts will not turn an HTTP listener into HTTPS. Fix the scheme/route or TLS configuration per design.

### 7.3. Calling TLS with Plain HTTP

If the server requires TLS on 8443 while the client sends plain HTTP:

```text
http://10.42.1.17:8443/api/items
```

You may see connection resets, responses indicating TLS is required, or other protocol errors. Even though TCP connects, the request does not pass the right protocol layer.

Port 443 forwarding to 8443 only means TLS works if the target listener or proxy actually handles TLS. A Service forwarding TCP does not convert HTTP into HTTPS or vice versa.

### 7.4. HTTP/2 and gRPC Require Additional Compatibility Conditions

The right scheme alone is not enough for every client. gRPC, HTTP/2 over TLS, and h2c require listeners/proxies supporting the right model. A server returning valid HTTP/1.1 does not prove the gRPC path works.

Add HTTP/2 configuration only when the application needs it and you know which hop requires it; do not use it as a random trial for a TCP or port-mapping error.

## 8. Identify Where TLS Terminates and Which Identity Must Be Verified

### 8.1. TLS at the Gateway Differs from TLS in the Pod

A common topology:

```mermaid
flowchart LR
    C[Caller] -->|HTTPS 443| G[TLS-terminating gateway]
    G -->|Internal HTTP per design| S[Service port 80]
    S --> A[Pod HTTP 8080]
```

External clients using HTTPS do not prove the Pod must also accept HTTPS. If security requirements demand encryption all the way to the backend, configure a matching TLS/mTLS hop rather than merely changing discovery labels.

Ingress handles routing and can terminate TLS per configuration/controller; see [Ingress](https://kubernetes.io/docs/concepts/services-networking/ingress/). Specific upstream behavior must be checked in the active implementation.

Likewise, a mesh may secure proxy-to-proxy traffic while the application speaks HTTP to its local proxy. Inspect each hop and actual policy before forcing the Java client to open an inappropriate TLS layer.

### 8.2. Trust Chain and Hostname Are Two Separate Checks

Even when hitting the right TLS listener, you can still encounter:

| Symptom | Investigation direction |
|---|---|
| Unable to build trust chain | CA/truststore and intermediate certificates |
| Hostname mismatch | Name in URL vs. certificate SANs |
| Certificate expired or not yet valid | Validity dates and relevant clocks |
| Server requires client certificate | mTLS, client identity, and key material configuration |
| SNI leads to wrong certificate/backend | Hostname sent during TLS handshake and routing |

If the certificate covers the Service DNS name while the client switches to a Pod IP, hostname verification can fail even with the right CA. Adding a CA will not fix a URL name absent from the certificate identity.

Never disable hostname verification or enable trust-all to turn a test into a production fix. Fix identity routing, certificates, or target selection per architecture.

### 8.3. Test One IP While Preserving TLS Hostname

Dedicated example for a TLS backend on 8443 holding a certificate matching the URL hostname:

```bash
curl --silent --show-error --connect-timeout 2 --max-time 5 --cacert "$CA_CERT" --resolve catalog.apps.svc.cluster.local:8443:10.42.1.17 --output /dev/null --write-out 'status=%{http_code}' https://catalog.apps.svc.cluster.local:8443/api/items
```

`--resolve` overrides address resolution for that host/port pair while the URL retains the hostname for HTTP/TLS handling. See [curl manual](https://curl.se/docs/manpage.html).

This example does not apply verbatim to the HTTP 8080 topology at the start. It tests a separately configured TLS backend.

Do not use `https://PodIP` with just an added `Host` header and assume TLS identity is preserved; an HTTP header does not replace the hostname/SNI checked during TLS.

A passing test separates DNS/IP-selection errors from TLS errors, but is not a reason to pin dynamic Pod IPs into production configuration.

## 9. Separate Watcher and Probe Management Ports from the Business Port

### 9.1. Watcher Must Know the Actual Management Target

In the sample topology, refresh resides at:

```text
http://<instance-address>:9090/manage/refresh
```

If Watcher takes the business port from discovery and uses the default path, it may call HTTP 8080 with `/actuator/refresh` and receive 404.

Spring Cloud Kubernetes 3.3 documents management annotations and Watcher properties for non-default ports/paths; see [Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html).

Example Service metadata snippet:

```yaml
metadata:
  annotations:
    boot.spring.io/actuator: "http://:9090/manage"
```

This is a framework-facing hint in the documented format, not a complete URL to pass directly to `curl`. Verify the final URL built by your exact Watcher version, including the refresh operation.

Management details must match each application. A global Watcher setting can be wrong if target applications use different ports/paths.

After fixing the URL, the caller still needs authentication, authorization, and an allowed network path. Moving from 404 to 401 does not mean the URL fix failed; it can indicate the request reached the right authentication layer and credentials now need completing.

### 9.2. A Passing Probe Does Not Prove the Business Port Works

A probe hitting 9090 can pass while the 8080 listener is bound incorrectly or unreachable. Health monitoring must reflect real serving capability as designed.

Spring Boot allows separating management port/base path; see [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html). Check separate management SSL configuration if present.

For direct Pod probes, use the corresponding listener port or named container port. Do not set Service port 80 on a probe merely because business clients call the Service on 80.

If you expose additional probe paths on the main port to verify the serving path, update security policies and probe configs to match the new path. Do not expose all Actuator endpoints just to fix a wrong-port probe.

## 10. Collect Evidence in Order

### 10.1. Compare Service, Endpoints, and Pods

Bash example for practitioners:

```bash
kubectl -n apps get service catalog -o yaml
kubectl -n apps get endpointslices -l kubernetes.io/service-name=catalog -o yaml
kubectl -n apps get pods -l app=catalog -o wide
kubectl -n apps logs <catalog-pod> -c catalog --since=10m --timestamps
```

EndpointSlices hold addresses, ports, and conditions related to backends; see [EndpointSlices](https://kubernetes.io/docs/concepts/services-networking/endpoint-slices/).

Cross-check each pair:

```text
Service selector → selected Pods
Service port name → EndpointSlice port name
Service targetPort → resolved backend port
Endpoint address → Pod or actual target type
Endpoint conditions → serving state per configuration
```

If an EndpointSlice lacks matching addresses, do not start by flipping HTTP/HTTPS schemes. First check selectors, readiness, and the endpoint-managing controller.

If the client reads legacy Endpoints, inspect the data that implementation uses rather than only checking the other API. Read permissions for the matching resource must also exist; a 403 on querying does not prove the target address is wrong.

### 10.2. Test from the Exact Caller Source

If the client container has appropriate tools:

```bash
kubectl -n apps exec <client-pod> -c order-service -- getent hosts catalog.apps.svc.cluster.local
kubectl -n apps exec <client-pod> -c order-service -- curl --silent --show-error --connect-timeout 2 --max-time 5 --output /dev/null --write-out 'status=%{http_code}' http://catalog.apps.svc.cluster.local:80/api/items
kubectl -n apps exec <client-pod> -c order-service -- curl --silent --show-error --connect-timeout 2 --max-time 5 --output /dev/null --write-out 'status=%{http_code}' http://10.42.1.17:8080/api/items
```

The HTTP commands above are only for a lab topology with a known protocol and send no real credentials. In environments requiring TLS or mTLS, use the proper protected path instead of downgrading to test.

An image may lack `getent` or `curl`. Use an approved diagnostic tool with matching network scope, or client runtime/trace telemetry. A debug Pod in another namespace may have different policies, DNS, and proxies, so it does not automatically represent the caller.

A successful command from a personal laptop also does not prove the path from the Pod works.

### 10.3. Inspect the Actual Listener

If tools exist in the test environment:

```bash
kubectl -n apps exec <catalog-pod> -c catalog -- ss -lnt
```

Compare against server startup logs. Distinguish `127.0.0.1`, interface addresses, wildcard bind addresses, and how the environment handles IPv4/IPv6.

If no socket tools exist, do not arbitrarily install tools into production containers just to continue testing. Use observation methods permitted by your environment's procedures.

### 10.4. Record the Client's Final Target and Check Proxies

Inspect instance selection, scheme, and URI after filters/rewrites. For IPv6 addresses, use proper URI construction rather than concatenating host/port strings in a way that drops required brackets.

Inspect effective proxy settings in the HTTP client. Some clients read environment variables while others use system properties or custom configuration; do not assume `NO_PROXY` is interpreted identically by every library.

The remote address reported by curl/sockets may be a proxy or Service IP rather than the final Pod. When intermediaries exist, use corresponding logs/traces to identify the real backend.

Kubernetes [Debug Services](https://kubernetes.io/docs/tasks/debug/debug-application/debug-service/) provides a procedure for inspecting Services and backends. Run hypothesis-driven checks rather than dumping entire configs/logs into shared channels.

## 11. Interpret Symptoms to Pick the Next Check

| Symptom | Hypotheses to separate | Useful check |
|---|---|---|
| DNS does not resolve | Wrong name/namespace/domain or caller DNS | Query from caller and verify expected FQDN |
| Connection refused | No listener or active rejection | Backend port, bind address, listener, and related policy |
| Connect timeout | Route, NetworkPolicy, endpoint, or unreachable target | From same caller, compare Service and Pod per topology |
| TLS error with malformed record | HTTPS sent to HTTP listener or wrong proxy hop | Verify scheme at each hop |
| Trust chain error | Incompatible CA/intermediate certificates | Receiver certificate and client truststore |
| Hostname/SAN error | URL uses name/IP absent from certificate | Name in URL, SNI, and certificate identity |
| 404 on all business requests | Picked management port, wrong path, or wrong app | Listener receiving request and final URI |
| 401/403 | An HTTP component denied per policy | Identity and response-generating layer; do not swap ports randomly |
| Intermittent success and error | Replicas differ in port/protocol or stale cached target | Correlate requests with specific instance/version |

This is a directional guide, not a one-to-one mapping between symptom and single cause. A timeout can come from resource exhaustion, proxies, or queues; gather additional evidence before changing configuration.

Once the right target is confirmed yet unreachable due to networking, stop changing discovery metadata to work around it. Move to fixing the right error layer.

## 12. Check Effective Configuration from ConfigMap/Secret

A valid URL inside a ConfigMap does not prove the client is using it. Check:

- The property the code/client actually reads.
- The active profile.
- Whether environment variables, system properties, or CLI arguments override it.
- Version-appropriate import/bootstrap mechanisms.
- Whether the value is read only at bean creation or supports updates.
- Whether the current Pod started before or after the change.

If the URL is injected into a process environment variable, editing the ConfigMap/Secret does not change that variable in a running process. If a mounted volume file updates, the application still needs a mechanism to reload and apply it.

Do not log whole configuration objects to inspect a URL if they also hold credentials. Log only approved parts such as scheme, host, port, and route template; strip userinfo, tokens, and sensitive query parameters.

If you update metadata/services while the client caches data, determine when the cache and connections refresh. A restart that makes an error vanish temporarily has not fixed the cause if the next change retains the stale target.

## 13. Hands-On Scenarios to Separate Root Causes

Use a test namespace with dummy data. Prepare a `catalog` app with a read-only endpoint, two listeners matching the sample topology, and a client that can safely observe target URIs.

### Scenario A: Pairing Pod IP with Service Port

Have the client try Pod IP port 80 while the business listener is on 8080.

**Evidence needed:** Service 80 → targetPort 8080, valid EndpointSlice/backends, and no listener on port 80.

**Fix:** use Service DNS with port 80 or Pod IP with port 8080 according to the chosen strategy. Never hardcode dynamic Pod IPs in place of production discovery paths.

### Scenario B: Selecting Management Port in Discovery

In the test environment, configure the primary port mistakenly to `management`. Client calls `/api/items` but reaches 9090.

**Evidence needed:** final `ServiceInstance`/URI points to the management port; requests show up at that listener.

**Fix:** set the right business port name at the corresponding selection source. Check other consumers because Service metadata may be shared by multiple apps.

### Scenario C: Metadata Says HTTPS While Listener Is HTTP

Create an inconsistency in the lab between secure metadata and a plaintext listener.

**Evidence needed:** final scheme is HTTPS while the backend has no TLS on that port.

**Fix:** align metadata, client, and listener with the architecture. If TLS is required, configure real TLS; never use trust-all or disable certificate checks.

### Scenario D: TLS Valid but Hostname Wrong

Use a TLS backend with a DNS certificate, then call directly via a Pod IP absent from SANs.

**Evidence needed:** connection reaches the right TLS listener, but identity verification fails.

**Fix:** preserve matching DNS identity or redesign the identity/certificate scheme. Use the hostname-preserving test to separate trust errors from SAN errors without turning diagnostic overrides into static configuration.

### Scenario E: Watcher Uses Default Port/Path

Application management runs on 9090 with base path `/manage`, while Watcher sends to the business port with `/actuator/refresh`.

**Evidence needed:** Watcher's final target URL, listener receiving the request, and effective management configuration.

**Fix:** adjust management metadata per implementation, then verify an authorized POST actually applies configuration to the target Pod set.

### Scenario F: Same Service Name in Two Namespaces

Caller uses a short name or overly broad discovery and reaches `catalog` in another environment.

**Evidence needed:** target `ServiceInstance`/DNS namespace and actual responding instance.

**Fix:** restrict namespaces and target names per requirement. Do not open all namespaces or grant broad RBAC to mask scope errors.

## 14. Verify the Fix with Both Connectivity and Behavior

A fix must satisfy criteria matching the call path:

| Goal | Evidence |
|---|---|
| Right address | Right Service/namespace or selected instance |
| Right port | Matches Service port or backend listener per address type |
| Right protocol | HTTP/TLS and app protocol compatible at every hop |
| Valid TLS | Trust and identity match without bypassing checks |
| Right operation | Method/path reaches the right endpoint and performs the right function |
| Stable rollout | Existing replicas and recreated Pods both carry the right configuration |
| Safe management | Management is not exposed unintentionally; unauthorized callers stay denied |

An HTTP 200 could come from the wrong app or another health endpoint. Inspect safe response/behavior details identifying the right service and version, not just status code.

For refresh, verify the applied revision or behavior across enough instances; a single request through a Service reflects only the backend picked for that call.

If Service DNS and Kubernetes routing already satisfy your needs, client-side discovery/load balancing may not be necessary. If client-side metadata or instance selection is needed, keep that feature while clearly observing the final targets it constructs.

The root cause should be stated with a concrete tuple: which client chose which host, which port, which scheme, and why that tuple failed to match the listener or target identity. Once that tuple is identified, the fix belongs squarely in the configuration source, Service, discovery, TLS, or management path that needs updating.
