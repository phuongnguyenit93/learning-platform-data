# Application Addresses, Management Ports, and Actuator Paths

## Lesson Objectives

In the **Configuration Watcher** chapter of the **SPRING_CLOUD_KUBERNETES** module, the watcher may detect a ConfigMap change yet fail to refresh the application because it calls the wrong address, port, or path.

A refresh URL must match all of these simultaneously:

```text
HTTP method + scheme + host + port + endpoint path
```

After this lesson, you will be able to:

- Distinguish Pod addresses, Service addresses, and Ingress addresses.
- Distinguish business ports, Service ports, management ports, and the watcher's own port.
- Calculate the exact Actuator path when a context path or separate management server is configured.
- Declare metadata so the watcher resolves the target URL.
- Diagnose discovery, connectivity, TLS, endpoint, and authorization failures separately.

The main example uses the `orders` application in the `shop` namespace, running business traffic on `8080` and management on `9090`. Details regarding URL construction precedence are checked against watcher source code **5.1.0**; re-verify when using a different release line.

## 1. An Application Address Has Multiple Meanings

| Address | Illustrative Example | When Used |
|---|---|---|
| Pod IP | `10.42.1.17` | Calling a single instance directly inside the cluster network |
| Service DNS | `orders.shop.svc.cluster.local` | Accessing a Service to be routed to a backend |
| Service ClusterIP | `10.96.20.30` | Virtual address of a Service inside the cluster |
| Ingress domain | `orders.example.com` | Entering through a path with routing, TLS, or rewrites |
| Loopback | `127.0.0.1` | Calling a process within the same network namespace |

In the HTTP approach, Configuration Watcher uses DiscoveryClient to fetch `ServiceInstance`s and sends requests to each matching instance. Do not assume the watcher calls the application's Ingress domain.

Instances returned by discovery carry host, port, scheme, and metadata. Those are the inputs to inspect when troubleshooting, rather than looking only at the URL users visit in a browser. See [DiscoveryClient for Kubernetes](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

### 1.1. localhost Depends on Where the Command Runs

If the watcher runs in its own Pod, `localhost:9090` inside the watcher points to the watcher Pod's network namespace. It does not point to the `orders` Pod.

Containers in the same Pod typically share a network namespace, but that does not apply across two separate Deployments.

A successful `curl` to `localhost` inside the application container does not prove the watcher from another Pod can connect.

### 1.2. One Request Through a Service Does Not Update Every Replica

A single `POST` request to a Service is normally forwarded to one backend. With three replicas, calling the Service once does not prove all three replicas received a refresh.

DiscoveryClient helps the watcher determine the set of instances to call. Spring Cloud LoadBalancer picking a target for a single call does not automatically broadcast signals to all instances either.

## 2. Four Port Types Commonly Confused

| Setting | Example | Meaning |
|---|---|---|
| `server.port` | `8080` | Application's business HTTP listener |
| `management.server.port` | `9090` | Separate management listener if configured differently from the business port |
| `Service.spec.ports[].port` | `80` | Port used by Service callers |
| `Service.spec.ports[].targetPort` | `8080` or named `http` | Backend port the Service forwards to |

In addition:

- `containerPort` documents a port in the Pod spec; it does not make the JVM open a listener.
- The watcher has its own management port, often `8888` in official deployment examples. This port is not the management port of `orders`.
- A local workstation port used during port-forward is not the port the watcher will use inside the cluster.

Example business path:

```text
orders:80
   -> Service routes to Pod:8080

Direct management route:
watcher
   -> Pod:9090
```

When calling `PodIP:9090` directly, the request does not pass through `Service port -> targetPort` mapping. Do not replace `9090` with `80` merely because the Service exposes port `80`.

Kubernetes explains the relationship between `port` and `targetPort` in [Service](https://kubernetes.io/docs/concepts/services-networking/service/).

## 3. Determining Spring Boot's Actual Actuator Endpoint

### 3.1. Sharing the Business Port

With Servlet configuration:

```yaml
server:
  port: 8080
  servlet:
    context-path: /api

management:
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,refresh
```

If the refresh endpoint exists and is accessible, the call path is:

```text
POST http://POD_IP:8080/api/manage/refresh
```

`/api` is the Servlet application's context path. For reactive applications, evaluate `spring.webflux.base-path` instead; do not copy Servlet properties into WebFlux.

### 3.2. Management Server on a Separate Port

Main example for this lesson:

```yaml
server:
  port: 8080
  servlet:
    context-path: /api

management:
  server:
    port: 9090
    base-path: /ops
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,refresh
  endpoint:
    health:
      probes:
        enabled: true
```

Expected paths:

```text
Business:               http://POD_IP:8080/api/...
Management health:      http://POD_IP:9090/ops/manage/health
Management refresh:     POST http://POD_IP:9090/ops/manage/refresh
```

When the management server uses a separate port, the web endpoint base path is placed relative to `management.server.base-path`. Do not prepend `server.servlet.context-path=/api` to the separate management path.

These rules are described in [Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/reference/actuator/monitoring.html).

### 3.3. Base Path Differs From the Final Endpoint

`/ops/manage` is the base path in the example. `/refresh` is the trailing segment identifying the operation.

If an application remaps the refresh endpoint to another name using path mapping, do not assume the watcher automatically discovers that mapping. Check the configurability of the watcher version and the URL it actually builds.

Simply adding `refresh` to exposure is not enough if the application lacks Spring Cloud refresh support, if the endpoint is disabled, or if execution access is restricted. Spring Boot Actuator and Spring Cloud refresh are two parts that must be integrated properly.

## 4. Which Inputs Does the Watcher Use to Build the URL?

According to the `HttpRefreshTrigger` implementation in watcher 5.1.0:

1. Scheme and host come from `ServiceInstance`.
2. If metadata contains `boot.spring.io/actuator`, the annotation-handling branch extracts the port and base path.
3. Without the annotation, the watcher uses its `actuatorPath`; port uses `actuatorPort` if validly configured, otherwise the `ServiceInstance` port.
4. Append the endpoint according to strategy: `/refresh` for refresh or `/shutdown` for shutdown.

See [HttpRefreshTrigger 5.1.0 source code](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/HttpRefreshTrigger.java).

Illustrative model for the refresh strategy:

```text
scheme from instance
  + host from instance
  + selected management port
  + selected management base path
  + /refresh
```

Example with an instance whose host is `10.42.1.17` and scheme is `http`:

| Management Port | Base Path | Expected URL |
|---|---|---|
| 8080 | /actuator | `http://10.42.1.17:8080/actuator/refresh` |
| 8080 | /api/manage | `http://10.42.1.17:8080/api/manage/refresh` |
| 9090 | /ops/manage | `http://10.42.1.17:9090/ops/manage/refresh` |

IPs in this lesson are illustrative only. Never hardcode Pod IPs into long-lived configurations; Pods can be replaced.

## 5. Declaring Management Port and Path on the Service

### 5.1. The Annotation Must Reside on the Service Used by Discovery

Business Service example:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: shop
  annotations:
    boot.spring.io/actuator: "http://:9090/ops/manage"
spec:
  selector:
    app.kubernetes.io/name: orders
  ports:
    - name: http
      port: 80
      targetPort: http
```

With appropriate discovery scheme/host, the watcher is expected to send:

```text
POST http://POD_IP:9090/ops/manage/refresh
```

The `http://:9090/ops/manage` syntax is metadata describing port and path per the watcher's convention; do not use that literal string as a URL to `curl`.

Official documentation introduces the annotation in [Non-Default Management Port and Actuator Path](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html#non-default-management-port-and-actuator-path).

Placing this annotation on a ConfigMap or solely inside a Pod template is not equivalent to placing it on the Service from which the watcher reads metadata.

### 5.2. Do Not Append /refresh to the Annotation

Correct value for the example:

```yaml
boot.spring.io/actuator: "http://:9090/ops/manage"
```

Value prone to causing incorrect calls:

```yaml
boot.spring.io/actuator: "http://:9090/ops/manage/refresh"
```

Because the watcher appends the operation endpoint itself, the second value can produce `/ops/manage/refresh/refresh`.

Use a clean base path and avoid unnecessary trailing slashes. Do not assume every metadata parsing branch normalizes strings identically.

### 5.3. Annotations Do Not Create Listeners

Adding metadata does not make the application automatically switch from `8080` to `9090`. You must align:

- Spring Boot configuration.
- The listener actually opened by the JVM.
- Service metadata.
- Discovery target and network path.
- Endpoint protection rules.

If the application still listens only on `8080`, a `9090` annotation may be syntactically valid yet requests will still fail to connect.

## 6. Global Configuration on the Watcher Side

When applications within the watcher's scope share the same port and base path, you can configure them on the watcher:

```yaml
spring:
  cloud:
    kubernetes:
      configuration:
        watcher:
          actuator-path: /ops/manage
          actuator-port: 9090
```

This is configuration for the **watcher Deployment**, not a way to open a management listener inside business applications.

If using environment variables, the corresponding property-binding names are:

```yaml
env:
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_ACTUATORPATH
    value: /ops/manage
  - name: SPRING_CLOUD_KUBERNETES_CONFIGURATION_WATCHER_ACTUATORPORT
    value: "9090"
```

In watcher properties, `actuator-path` remains the base path; do not include `/refresh`.

In the checked 5.1.0 source code, default `actuatorPath` is `/actuator` and a negative `actuatorPort` indicates using the instance's port. See [ConfigurationWatcherConfigurationProperties 5.1.0](https://raw.githubusercontent.com/spring-cloud/spring-cloud-kubernetes/v5.1.0/spring-cloud-kubernetes-controllers/spring-cloud-kubernetes-configuration-watcher/src/main/java/org/springframework/cloud/kubernetes/configuration/watcher/ConfigurationWatcherConfigurationProperties.java).

### 6.1. Annotations and Global Settings Are Not Always Merged Field-by-Field

In the URI-building branch noted above, when the annotation is present, it is handled in its own branch. Do not design around an assumption that "if the annotation specifies only a path, the port comes from global config."

Use one clear contract:

- If using per-Service metadata, provide both the appropriate port and base path.
- If using global settings, avoid leftover metadata that overrides expectations.
- Whenever switching mechanisms, verify the final URL in watcher logs.

This is a version-specific detail; team deployment docs should record both the watcher version and where each value is defined.

### 6.2. Metadata Must Reach ServiceInstance

The annotation on the Service must also appear under the key the watcher reads in discovery metadata.

When explicit declaration is needed on the watcher:

```yaml
spring:
  cloud:
    kubernetes:
      discovery:
        metadata:
          add-annotations: true
```

If a prefix is configured for annotation metadata, verify whether the resulting key still matches `boot.spring.io/actuator` looked up by that watcher version. Do not simply see the annotation in YAML and assume the watcher used it.

## 7. Host and Scheme Are Not Inferred From Annotation Shape

An important limitation of the watcher 5.1.0 codebase is that host and scheme are built from `ServiceInstance`. The annotation branch takes path and port; do not treat the annotation's host/scheme as an arbitrary destination URL.

Design implications:

- Do not put an Ingress host into the annotation expecting the watcher to call the Ingress instead.
- Do not assume changing `http` to `https` in the annotation enables TLS for the request.
- When the watcher still calls HTTP despite expecting HTTPS, check instance scheme/security metadata and the actual URL.
- When business and management ports have different TLS policies, explicitly evaluate the capabilities of your version, discovery, and HTTP client.

The main example uses internal HTTP for both listeners to clarify ports/paths. With HTTPS, also account for trusted CAs, certificate SANs, SNI, and caller identity.

If the watcher calls a Pod IP while the certificate only lists the Service DNS name, certificate verification may fail. Never turn off TLS verification as a standard fix for addressing; pick a compatible addressing and certificate design.

`management.server.ssl.*` properties affect only the application's management listener. They do not update the watcher's trust store or scheme selection mechanism.

## 8. Must the Service Expose the Management Port?

Distinguish between call paths:

| Call Path | Must Service Declare Management Port? |
|---|---|
| Direct `PodIP:9090` | Not mandatory just to reach the direct listener |
| Via `orders:9090` | Service must define a matching port forwarding to the backend |
| Via a dedicated management Service | That Service must have the right selector and port mapping |
| Via Ingress/gateway | Requires corresponding routes and backends by design |

With the Service in Section 5 exposing only `port: 80`, calling `orders:9090` is not an equivalent test to `PodIP:9090`.

If a separate management Service is needed for diagnostics or operations tooling:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-management
  namespace: shop
spec:
  selector:
    app.kubernetes.io/name: orders
  ports:
    - name: management
      port: 9090
      targetPort: management
```

A separate management Service does not automatically change the watcher's application target. If the watcher still looks up the `orders` application, metadata must sit on the Service matching that discovery path.

Never use a single call to a management Service to conclude every Pod has refreshed.

## 9. Preparing the Pod: Port Declarations and Listener Checks

Snippet of the application's Pod template:

```yaml
metadata:
  labels:
    app.kubernetes.io/name: orders
spec:
  containers:
    - name: orders
      image: registry.example.com/shop/orders:REPLACE_WITH_APPROVED_VERSION
      ports:
        - name: http
          containerPort: 8080
        - name: management
          containerPort: 9090
      readinessProbe:
        httpGet:
          path: /ops/manage/health/readiness
          port: management
      livenessProbe:
        httpGet:
          path: /ops/manage/health/liveness
          port: management
```

This is a snippet to assemble into an appropriate Deployment, not a complete Deployment. Replace the sample image with a real application carrying the required configuration and dependencies.

Two notes:

- A management listener bound solely to `127.0.0.1` will not accept requests from a watcher in another Pod even if `containerPort` is declared.
- Probes running on a separate management server can pass while the business serving path is broken. Health checks must reflect the serving readiness your system requires.

`management.server.address` controls the bind address of the management server when using a separate port; compare with actual configuration. Probe behavior is described in [Kubernetes probes](https://kubernetes.io/docs/concepts/workloads/pods/probes/).

Do not substitute `localhost` success or Pod `Running` status for cross-Pod connectivity checks to the right listener.

## 10. When a Service Has Multiple Ports

Discovery follows rules to pick a port for `ServiceInstance`. Inputs can include the `primary-port-name` label, `spring.cloud.kubernetes.discovery.primary-port-name` property, and port names `http`/`https`.

Example declaring primary port intent:

```yaml
metadata:
  name: orders
  labels:
    primary-port-name: http
spec:
  ports:
    - name: http
      port: 80
      targetPort: http
    - name: management
      port: 9090
      targetPort: management
```

Do not rely on reordering `ports` so the watcher happens to pick the right port by chance. For a watcher needing a separate management port, provide explicit port/path metadata.

The discovery port may also be consumed by business callers. Changing the global primary port to management just to fix refresh can send business clients to the wrong listener.

Inspect both `Endpoints` or `EndpointSlices` data and the actual `ServiceInstance`. When using a different discovery backend or version, do not infer port outcomes from a single Service field alone.

## 11. Ingress Path and In-Pod Path Can Differ

Suppose an Ingress accepts:

```text
https://orders.example.com/admin/refresh
```

and rewrites it to:

```text
http://POD_IP:9090/ops/manage/refresh
```

If the watcher calls instances directly, it needs the **in-Pod** path, not the pre-rewrite path.

Conversely, a successful `curl` through the Ingress only proves the Ingress path works. It does not prove:

- The watcher can reach Pod IPs.
- The management port permits the watcher source.
- The URL built by the watcher matches the internal path.
- The watcher's HTTP client has the right TLS and identity.

When a service mesh is present, account for mTLS policies, routing, and caller permissions of the watcher workload. A right host/path can still be rejected by the proxy.

For IPv6 or special addresses, let libraries construct URIs and verify syntactic validity. Avoid manual string concatenation of IP and port in custom code.

## 12. Endpoint Existence, Exposure, and Authorization Are Three Separate Things

For `POST /ops/manage/refresh` to take effect, all of these must hold simultaneously:

1. The application includes Spring Cloud refresh endpoint support.
2. The endpoint is not disabled or restricted from execution.
3. The endpoint is exposed over HTTP.
4. The caller passes HTTP authentication and authorization.
5. CSRF rules, if active, handle management requests per design.
6. The network permits the watcher to reach the right listener.

The configuration:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,refresh
```

does not grant caller identity to the watcher and does not open a NetworkPolicy.

Kubernetes RBAC allowing the watcher to read ConfigMaps or Services is likewise not equivalent to permission to `POST` to the application. A Kubernetes token is not automatically a credential accepted by the application's Spring Security setup.

Spring Boot describes exposure and endpoint security layers in [Actuator Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

Changing the base path is not an authentication control. Design proper networking and caller identities, keeping management access within necessary boundaries.

## 13. Checking Networking in the Exact Direction the Watcher Calls

An illustrative ingress rule for the management port:

```yaml
# Snippet of an additional rule in the application's NetworkPolicy.
ingress:
  - from:
      - podSelector:
          matchLabels:
            app.kubernetes.io/name: config-watcher
    ports:
      - protocol: TCP
        port: 9090
```

With `podSelector` as above, sources are matched in the same namespace as the policy. A watcher in another namespace needs appropriate `namespaceSelector` and `podSelector` rules.

This is only an illustrative rule. When assembling a complete NetworkPolicy, preserve required business, health, and operations paths; do not apply it as if it covered all application traffic.

If the watcher has egress isolation, egress rules must also allow the needed connections. NetworkPolicy rules are additive and require a CNI plugin that enforces them. See [Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

A diagnostic Pod in the same namespace with different labels, service account, or mesh identity may not share the same network permissions as the watcher.

## 14. Refresh URL Troubleshooting Procedure

### Step 1: Identify Where the Application Actually Listens

Check listener configuration, port, and base path from runtime or effective config sources:

```text
server.port                  = 8080
management.server.port       = 9090
management.server.base-path  = /ops
management web base path     = /manage
operation endpoint           = /refresh
```

From there, derive the expected URL for a Pod; do not reuse an old Pod IP that has been replaced.

### Step 2: Check the Service and Backend Addresses

```bash
kubectl get service orders -n shop -o yaml
kubectl get pods -n shop -l app.kubernetes.io/name=orders -o wide
kubectl get endpointslices -n shop -l kubernetes.io/service-name=orders -o yaml
```

Cross-check selector, Pod IPs, readiness, port names, and backend ports. If your discovery version reads `Endpoints`, inspect that resource as well:

```bash
kubectl get endpoints orders -n shop -o yaml
```

Valid EndpointSlice output alone does not prove the watcher has permission to read or is using those backends.

### Step 3: Read the URL the Watcher Actually Sends

```bash
kubectl logs deployment/config-watcher -n shop --tail=100
```

The Deployment name must match your environment. You can enable controlled DEBUG logging for the package:

```yaml
logging:
  level:
    org.springframework.cloud.kubernetes.configuration.watcher: DEBUG
```

Compare scheme, host, port, and path in the refresh dispatch log against the expected URL. Do not turn on logging of full Secret payloads or auth headers just to hunt down a port/path error.

### Step 4: Test the Endpoint via Port-Forward

In a lab environment where calling refresh is permitted:

```bash
kubectl port-forward -n shop pod/ORDERS_POD_NAME 19090:9090
```

In another terminal on Windows:

```powershell
curl.exe --include --max-time 5 http://127.0.0.1:19090/ops/manage/health
curl.exe --include --max-time 10 --request POST http://127.0.0.1:19090/ops/manage/refresh
```

Substitute the real Pod name and apply environment authentication if needed. `19090` is just the local port running port-forward; never put this number into the watcher's annotation.

Port-forward verifies the listener and path on a single Pod. It does not test the full network path from the watcher to the application, so success here does not rule out NetworkPolicy or mesh blocks.

### Step 5: Test From a Watcher-Equivalent Network Origin

If a diagnostic container has `curl` and appropriate authorization:

```bash
kubectl exec -n shop DIAGNOSTIC_POD_NAME -- curl --include --max-time 5 http://ACTUAL_POD_IP:9090/ops/manage/health
```

Replace the placeholder values. Never assume watcher or application images always ship with a shell or `curl`. To prove a policy applies to the watcher, the test origin must share equivalent network conditions and identity.

Once connectivity and path are verified, test the `POST` request per authorized lab or operational procedures.

### Step 6: Verify the Applied Result

A successful HTTP response confirms the request was handled by the endpoint, not that every bean or every replica adopted the fresh data.

Check:

- The effective configuration identifier on each Pod.
- Non-sensitive properties that actually changed.
- Behavior of clients or business tasks consuming the configuration.
- Pod UID and restart count to distinguish a refresh from a Pod replacement.

An empty-list response may indicate no keys changed per the endpoint's mechanism. Do not automatically attribute that response to an addressing error, nor treat it as proof the whole system converged.

## 15. Classifying Failures by Evidence

| Symptom | Possibilities to Check |
|---|---|
| No instances found | Namespace, app name, Service, selector, discovery filters, RBAC |
| DNS fails to resolve | Wrong Service/namespace name or caller DNS path |
| Connection refused | Wrong port, listener not open, loopback bind, or Pod restarting |
| Timeout | NetworkPolicy, routing, mesh, connectivity, or app not responding in time |
| TLS handshake error | Scheme, trusted CA, cert hostname, SNI, or client cert requirement |
| HTTP 404 | Wrong port/path, missing endpoint, not exposed; may also be masked by security layer |
| HTTP 405 | Wrong HTTP method on an existing route; check the specific route |
| HTTP 401 | Unauthenticated or rejected credentials |
| HTTP 403 | Insufficient authority, CSRF, or proxy/application policy |
| HTTP 3xx to login page | Hitting an interactive login flow; does not prove refresh ran |
| HTTP success yet stale values | Source unchanged, overridden, non-refreshable bean, or wrong Pod checked |

Status codes are diagnostic clues, not unique conclusions. Always identify whether the response came from the JVM, a proxy, a gateway, or another app listening on that port.

Avoid increasing delays or granting extra Kubernetes permissions merely to work around a broken management URL.

## 16. Practical Comparison Across Variants

Using a refresh-capable lab application, vary one factor at a time and record the resulting URL:

| Case | Target Refresh URL Assuming HTTP |
|---|---|
| Shared port 8080, no context path, default base | `http://POD_IP:8080/actuator/refresh` |
| Shared port 8080, context `/api`, base `/manage` | `http://POD_IP:8080/api/manage/refresh` |
| Management 9090, management base `/ops`, web base `/manage` | `http://POD_IP:9090/ops/manage/refresh` |
| Annotation accidentally includes `/refresh` | Observe duplicated endpoint error, then revert to base path |
| Management bound to loopback | Local calls succeed while watcher in another Pod fails |
| Service exposes port 80 only | Distinguish testing `Service:9090` from testing `Pod:9090` |

For each case, record clearly:

1. Application configuration.
2. Pod and Service ports.
3. Watcher metadata or global settings.
4. Observed `ServiceInstance`/URL.
5. HTTP status and which layer returned the response.
6. Effective configuration version actually used by the application.

A complete addressing contract must answer **which instances the watcher calls, over which protocol, on which port, and at which path**. Once those four values match runtime and access policies, diagnosing source reloading and configuration application inside Spring rests on solid ground.
