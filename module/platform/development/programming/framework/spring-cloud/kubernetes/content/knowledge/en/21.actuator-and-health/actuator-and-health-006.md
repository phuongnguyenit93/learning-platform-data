# Management Port and Routing to Administrative Endpoints

In a Spring Cloud Kubernetes application, business APIs, kubelet probes, monitoring systems, and Configuration Watcher may all target the same Pod while requiring different ports, paths, and permissions. If you only change `management.server.port` and leave the Service, probes, and discovery metadata unchanged, the business API may keep working while monitoring or configuration updates fail.

This lesson belongs to the **Actuator and Health** chapter of the **SPRING_CLOUD_KUBERNETES** module. The goal is to design the path from each caller to the right administrative endpoint, while recognizing what Spring Boot provides versus what requires Spring Cloud Kubernetes.

## 1. Expected Outcomes and Running Scenario

After this lesson, you should be able to:

- Compute the exact Actuator URL when sharing or separating the management port.
- Wire application port, container port, `targetPort`, Service port, and Ingress backend accurately.
- Choose where to place probes to verify the application's ability to accept connections.
- Restrict administrative access paths and configure Watcher when Actuator does not use the default URL.
- Isolate failures hop-by-hop instead of opening extra endpoints or granting extra RBAC to troubleshoot.

Suppose the `orders` service exposes `GET /api/orders` and runs two replicas in namespace `apps`. Illustrative design:

| Caller | Target Address | Purpose |
| --- | --- | --- |
| Users via Ingress | Service `orders:80` → Pod `8080` | Call business API |
| Kubelet | Directly Pod `8080`, `/livez` and `/readyz` | Check container lifecycle and readiness state |
| Monitoring system | Pod `9090` or Service `orders-admin:9090` | Read `/manage/health`, scrape `/manage/prometheus` |
| Configuration Watcher, if used | Each instance, port `9090`, `/manage/refresh` | Trigger application configuration reload |

Port `9090` in this lesson is the application's management port, independent of the Prometheus server's own port. These values are choices for the example, not mandatory framework ports.

```mermaid
flowchart LR
    User[User] --> Ingress[Ingress]
    Ingress --> AppService[Service orders:80]
    AppService --> App[Pod orders:8080]
    Kubelet[Kubelet] -->|/livez, /readyz| App
    Monitor[Internal monitoring] --> AdminService[Service orders-admin:9090]
    AdminService --> Management[Pod orders:9090 /manage]
    Watcher[Configuration Watcher] -->|POST /manage/refresh when enabled| Management
```

## 2. Distinguish Listening Ports from Routed Ports

`server.port` and `management.server.port` configure listeners inside the Spring process. In a Pod manifest, `containerPort` documents which port the container uses; declaring it does not start a listener and does not create a Service.

A request through a Service also needs `spec.ports[].port` mapped to `targetPort`. For example, a client calls `orders:80`, while connections to the container are forwarded to `8080`. If `targetPort` is a name, that name must match a named port on the Pod. This is Kubernetes network mapping, not a port rewrite inside Spring configuration. [Reference: Service and port mapping](https://kubernetes.io/docs/concepts/services-networking/service/).

With this lesson's design:

```text
API:
orders.apps.svc.cluster.local:80
  -> Service targetPort: http
  -> Pod containerPort named http: 8080
  -> server.port: 8080

Management:
orders-admin.apps.svc.cluster.local:9090
  -> Service targetPort: management
  -> Pod containerPort named management: 9090
  -> management.server.port: 9090
```

Creating an extra management Service only provides another route to an already running listener. Conversely, deleting that Service does not make listener `9090` disappear: callers with network reachability to the Pod IP can still attempt direct connections.

## 3. Computing the Exact Actuator Path

Spring Boot property examples in this lesson follow the 3.5 documentation line; the Watcher section references Spring Cloud Kubernetes 3.3. Your project should use compatible versions via its Spring Cloud BOM rather than mixing the latest versions of individual libraries ad hoc.

Spring Boot uses the default Actuator prefix `/actuator`. You can change it with `management.endpoints.web.base-path`. When separating the management port, this prefix sits beneath `management.server.base-path`; when sharing the port, it sits beneath the web application's corresponding context path. [Spring Boot port and path rules](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

The table below covers a Servlet application; each row is an independent configuration:

| Configuration | Direct Health URL |
| --- | --- |
| `server.port=8080`, shared port, default paths | `http://<pod-ip>:8080/actuator/health` |
| Same as above, plus `server.servlet.context-path=/shop` | `http://<pod-ip>:8080/shop/actuator/health` |
| `server.port=8080`, `management.server.port=9090`, Actuator base path `/manage`, default management server base path | `http://<pod-ip>:9090/manage/health` |
| Same as previous row, plus `management.server.base-path=/ops` | `http://<pod-ip>:9090/ops/manage/health` |

Do not prepend `/shop` to a separate management URL just because the business API uses that context path. With WebFlux, consider `spring.webflux.base-path` instead of the Servlet property.

A useful practice rule is to write out three parts before editing manifests:

```text
scheme + host:actual-port + actual-path
```

Only then determine where each caller obtains the host, port, and path. For example, kubelet reads the port from the probe definition, Ingress reads the Service port from the backend spec, and Watcher can read the management port and base path from metadata.

## 4. Illustrative Application Configuration

Assume the project already has the web starter and a controller serving `/api/orders`. Add Actuator; only add the Prometheus registry if you genuinely need Prometheus scrape format:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
```

No explicit versions are listed here because they are managed by your project's dependency management. To expose only health endpoints, you do not need DiscoveryClient or Kubernetes API permissions.

Example `application.yml`:

```yaml
spring:
  application:
    name: orders

server:
  port: 8080

management:
  server:
    port: 9090
    address: 0.0.0.0
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
        add-additional-paths: true
```

The sample application sets no context path. `0.0.0.0` allows the management listener to accept connections on the Pod's IPv4 address. If you bind management to `127.0.0.1`, checks from inside the container may succeed while requests from another Pod to the Pod IP fail to reach that listener. Spring Boot only allows configuring a separate management address when the management port differs from the main port. [Customizing the management server address](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html#actuator.monitoring.customizing-management-server-address).

Exposure configuration only selects which endpoints are exposed over HTTP. It does not create endpoints whose dependencies are missing, nor does it configure HTTP authorization. If your project uses Spring Security, configure appropriate rules; the sample calls below assume health is readable and monitoring has metrics read access as needed.

## 5. Probes Must Check the Right Listener

When Actuator runs on a separate port, the health endpoint can return success even while the API port is failing to accept connections. `add-additional-paths` exposes the liveness and readiness groups on the main port at `/livez` and `/readyz`. That is why the example points both probes at `8080`. This tests through the business listener, though it is not an exhaustive test of every API feature. [Spring Boot: Kubernetes probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

The Deployment snippet below assumes the `apps` namespace exists and the sample image is replaced with your application image. The configuration from section 4 must be packaged into or provided to the container.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders
  namespace: apps
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders
  template:
    metadata:
      labels:
        app: orders
    spec:
      containers:
        - name: orders
          image: registry.example.test/orders:1.0
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          startupProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 30
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
```

The intervals are starting values for practice; tune them to actual startup duration and load characteristics. `startupProbe` defers running liveness/readiness until startup succeeds. Readiness failures exclude the Pod as a ready backend; liveness failures reaching the threshold restart the container. Normal HTTP probes target the Pod directly rather than going through a Service or Ingress. [Kubernetes probe configuration](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

If you choose to place probes on the management port, specify `port: management` and `/manage/health/liveness` or `/manage/health/readiness`. In that case, accept the limitation that checks pass through the management listener instead.

Do not use aggregated health as liveness just to cover more components. A shared system failure such as a database outage should not automatically restart every replica. The readiness group should also reflect whether the application should accept traffic under that condition.

## 6. Create Two Services with Clear Responsibilities

The business Service exposes only the API port. The management Service is optional for clients needing a stable DNS address:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders
  namespace: apps
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: http
      port: 80
      targetPort: http
---
apiVersion: v1
kind: Service
metadata:
  name: orders-admin
  namespace: apps
  labels:
    app: orders
    purpose: management
spec:
  type: ClusterIP
  selector:
    app: orders
  ports:
    - name: management
      port: 9090
      targetPort: management
```

Both selectors match Pods with `app=orders`, yet each Service forwards to a different port. With this setup:

```text
http://orders.apps.svc.cluster.local/api/orders
http://orders-admin.apps.svc.cluster.local:9090/manage/health
```

The following address is not a valid path to Actuator in this design:

```text
http://orders.apps.svc.cluster.local/manage/health
```

It still hits `8080`, because Service `orders` only points to the business port. Changing the request path does not make the Service switch to `9090`.

With DiscoveryClient and Spring Cloud LoadBalancer, business calls must use service ID `orders`, not `orders-admin`. If a single Service exposes multiple ports, configure discovery port selection explicitly—such as `spring.cloud.kubernetes.discovery.primary-port-name=http`—according to your implementation and version. Do not rely on port ordering to pick the business port. [DiscoveryClient port selection rules](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

To collect per-replica metrics, monitoring should discover and scrape each Pod/endpoint at port `9090`, path `/manage/prometheus`. Repeatedly scraping a single ClusterIP address can hit different replicas, corrupting per-instance time series. When using Prometheus Operator, configure a ServiceMonitor matching Service port name `management` and this path; the CRD/operator must be present. You cannot assume `orders-admin` always surfaces diagnostics for unready Pods, because backend selection also depends on endpoint readiness.

## 7. Ingress Only Forwards Routes That Are Truly Needed

Assuming the cluster has IngressClass `nginx`, the example below routes only `/api` to the business Service. The application still receives the original `/api/orders` path; the example does not use rewrites:

```yaml
apiVersion: networking.k8s.io/v1
kind: Ingress
metadata:
  name: orders
  namespace: apps
spec:
  ingressClassName: nginx
  rules:
    - host: orders.example.test
      http:
        paths:
          - path: /api
            pathType: Prefix
            backend:
              service:
                name: orders
                port:
                  number: 80
```

Ingress requires a corresponding controller to reconcile it. Its backend references the **Service port**, which is `80` here; it does not reference `containerPort: 8080` directly. [How Ingress routes to a Service](https://kubernetes.io/docs/concepts/services-networking/ingress/).

This design declares no route to `/manage`. If administrative access from an operations network is required, define a dedicated hostname, authentication method, TLS, and backend `orders-admin:9090`. Renaming the prefix to an obscure string does not replace access control.

When a reverse proxy performs rewrites, distinguish the external path from the path the application receives. For example, `/ops/orders/health` may be rewritten to `/manage/health`; kubelet calling the Pod directly must still use the application's local path, not copy the external Ingress path.

## 8. Port Separation Must Pair with Access Policy

There are four independent decisions:

| Layer | Question to Answer |
| --- | --- |
| Endpoint and dependencies | Does the endpoint exist and is it enabled? |
| HTTP exposure | Is the endpoint exposed over HTTP? |
| Application authorization | Which identity may read metrics or trigger refresh? |
| Network and routing | Which sources can reach the listener, via Service or direct Pod IP? |

Spring Security can apply rules to Actuator; if you declare a custom `SecurityFilterChain`, handle both Actuator and the rest of the application. Probes must be allowed to reach selected paths without redirection to a login page. For `POST` endpoints, check CSRF rules compatible with how the client authenticates; do not disable all protection just to fix a 403. [Securing Spring Boot HTTP endpoints](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.security).

Kubernetes RBAC controls Kubernetes API access, such as who can read ConfigMaps, Secrets, or Services. It does not protect the application's HTTP `POST /manage/refresh`. Nor does a ServiceAccount token automatically become valid credentials for Spring Security unless an authentication mechanism is configured to validate it. [Scope of Kubernetes RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/).

The NetworkPolicy example below intentionally leaves business port `8080` reachable from any source routable in the cluster, while allowing only two Pod groups to reach `9090`: Prometheus in namespace `monitoring` and Watcher in namespace `platform-ops`. Namespaces and Pod labels must match the real environment.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-management-access
  namespace: apps
spec:
  podSelector:
    matchLabels:
      app: orders
  policyTypes:
    - Ingress
  ingress:
    - ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-ops
          podSelector:
            matchLabels:
              app: config-watcher
      ports:
        - protocol: TCP
          port: 9090
```

Within a single `from` item, both selectors combine (AND); separate `from` items act as alternative allowed sources (OR). NetworkPolicy requires CNI support, does not filter by HTTP path, and policies targeting a Pod are additive. Another policy opening `9090` broadly can negate the intended restriction. If sources have egress isolation, allow the matching egress direction too. Test both kubelet probes and real traffic on your cluster's CNI. [NetworkPolicy semantics](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

`ClusterIP` provides internal routing scope; it does not create an allowlist of callers. State-changing endpoints require proper authentication and authorization beyond network boundaries.

## 9. Configuration Watcher Must Know the Management Port and Base Path

This section applies only if you chose to refresh configuration via Configuration Watcher over HTTP. If rolling restarts after updating ConfigMaps/Secrets suffice, keep the health/metrics configuration from earlier sections and skip the refresh flow.

With the HTTP implementation, Watcher uses DiscoveryClient to locate target instances and invokes their refresh endpoint. The default URL does not match an application that moved Actuator to `9090/manage`. You must supply the right port and prefix to Watcher. [Spring Cloud Kubernetes 3.3: Watcher and non-default management port](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/spring-cloud-kubernetes-configuration-watcher.html#_non_default_management_port_and_actuator_path).

You can annotate **Service `orders`, which Watcher uses to discover instances**:

```shell
kubectl -n apps annotate service orders 'boot.spring.io/actuator=http://:9090/manage' --overwrite
```

This annotation format is meant for Watcher, not as a literal URL to paste into `curl`. The host comes from the discovered instance; in this example, the intended target is:

```text
POST http://<instance-ip>:9090/manage/refresh
```

The annotation holds the management base path without pre-appending `/refresh`. It does not open a listener, change the Service's `targetPort`, or configure HTTP authorization. Another option is setting `spring.cloud.kubernetes.configuration.watcher.actuatorPath` and `spring.cloud.kubernetes.configuration.watcher.actuatorPort` on the **Watcher** application itself; pick the mechanism consistent with the scope of managed applications.

For the refresh flow to work, the target application must also have Spring Cloud's refresh endpoint and expose it over HTTP. For example, replace the current exposure value with:

```properties
management.endpoints.web.exposure.include=health,prometheus,refresh
```

This is an optional change for Watcher-enabled designs; the initial health/metrics config does not expose refresh. The end-to-end flow requires:

1. Watcher has RBAC to read/watch the right resources in the right namespaces and matches the target application.
2. Discovered instances expose host and management metadata compatible with your discovery version/implementation.
3. The management listener accepts connections on Pod IP port `9090`, permitted by NetworkPolicy and egress rules.
4. The application permits Watcher's identity to invoke `POST /manage/refresh` under the chosen security mechanism.
5. The ConfigMap/Secret source is loaded by the application and the changed properties can actually apply via refresh.

Service `orders-admin` is not mandatory if Watcher calls each instance directly. A single refresh request sent to a ClusterIP lands on only one chosen backend and does not guarantee updating both replicas. Changing the URL also does not cause pre-constructed bean values or process environment variables to mutate on their own.

## 10. Step-by-Step Verification Practice

The commands below target learners running on a test cluster where the application is deployed; they do not assume direct reachability to Pod IPs from your workstation.

### 10.1. Inspect Pods and Port Mappings

```shell
kubectl -n apps get pods -l app=orders -o wide
kubectl -n apps get service orders orders-admin -o yaml
kubectl -n apps get endpointslices -l kubernetes.io/service-name=orders-admin -o yaml
```

Cross-check selectors, port names, port numbers, and endpoint addresses before editing the application. If no backend is ready, inspect Pod probes and events with `kubectl describe pod <pod-name> -n apps`.

### 10.2. Inspect a Single Pod via Port-Forward

In one terminal, replace `orders-xxxxx` with an actual Pod name:

```shell
kubectl -n apps port-forward pod/orders-xxxxx 18080:8080 19090:9090
```

In another terminal, use `curl.exe` on Windows or `curl` on your corresponding OS:

```shell
curl.exe -i http://127.0.0.1:18080/livez
curl.exe -i http://127.0.0.1:18080/readyz
curl.exe -i http://127.0.0.1:19090/manage/health
curl.exe -i http://127.0.0.1:19090/manage/prometheus
curl.exe -i http://127.0.0.1:18080/manage/health
```

Once the Pod is ready and HTTP permissions match, the first three health URLs succeed; metrics requires the registry and corresponding access permissions. The last URL does not serve Actuator in this design; its exact status code may reflect your security filter chain or fallback routing.

Port-forwarding lets you test the application through a dedicated Kubernetes control-plane tunnel requiring appropriate API permissions. Success there does not prove Service DNS, Ingress, NetworkPolicy, or Pod-to-Pod paths are right. [Kubernetes: port-forward](https://kubernetes.io/docs/tasks/access-application-cluster/port-forward-access-application-cluster/).

### 10.3. Test from the Actual Caller Location

If the caller container has an HTTP tool, test from the monitoring Pod or a diagnostic Pod with matching labels/permissions:

```shell
curl -i http://orders-admin.apps.svc.cluster.local:9090/manage/health
```

Next, test from a test Pod outside the permitted sources to verify network restrictions. Cross-check results against all active policies. For Watcher, inspect the actual target URL in logs and verify state on each replica after a safe config change; do not rely solely on a 200 response from a Service.

## 11. Troubleshooting Matrix

| Symptom | Hop to Check | Evidence-Based Fix |
| --- | --- | --- |
| `Connection refused` on `9090` | Listener and bind address | Check loaded config, actual port, and whether listener binds only loopback |
| Connection timeout from another Pod | Routing, ingress/egress policy, mesh if present | Compare permitted sources with failing source; check policies on both ends |
| Service fails to reach backend | Selector, EndpointSlice, readiness, `targetPort` | Match Pod labels, port names, and ready backends |
| `/actuator/health` returns 404 after changing prefix | Base path | Call `/manage/health` on the right listener |
| `/manage/health` returns 404 on API port | Target port | Point caller to management port; do not add business routes to hide the mistake |
| Probe returns 401/403 or redirects to login | HTTP permissions on probe paths | Permit the exact `/livez`, `/readyz`, or chosen health group paths |
| Health returns 503 | Health payload/status mapping | Check health group status and lifecycle; distinguish from connection failure |
| Management health passes yet API refuses connections | Checked listener differs from API listener | Check `/readyz` on main port and ability to serve business requests |
| Watcher mistakenly calls `8080/actuator/refresh` | Metadata and Watcher config | Cross-check Service annotation or Watcher's actuator path/port settings |
| `POST /manage/refresh` returns 403 | Authentication, authorization, and CSRF | Check HTTP security rules; granting Kubernetes ConfigMap RBAC will not fix this HTTP error |
| Metrics returns 404 | Registry, exposure, and scrape path | Check Prometheus dependency, endpoint exposure, and `/manage/prometheus` |
| Only one replica updates configuration | Request destination and instance list | Ensure Watcher calls each instance directly; verify per-Pod results |

## 12. Practice Exercises

Using the `orders` service from this lesson, apply these changes in a test environment and record the actual URL for each caller:

1. Change the management port from `9090` to `9191`. Identify everywhere that must be updated if the management Service keeps external port `9090`.
2. Change the base path from `/manage` to `/internal-actuator`. Keep probes on `/livez`, `/readyz` on the main port; explain why you do not copy the new prefix to those probes.
3. Give the application Servlet context path `/shop` while keeping the management port separate. Compute the direct health URL and inspect the corresponding API route configuration.
4. Compare one request to `orders-admin` against two direct requests to both Pods when inspecting or refreshing both replicas.

Self-check hints: in exercise 1, the listener, `containerPort`, named `targetPort`, target-port policies, and Watcher metadata must align; the Service's external port can stay `9090`. In exercise 2, update the scrape path, admin calls, and Watcher base path. In exercise 3, with the default management server base path, health remains `http://<pod-ip>:9090/manage/health`; the business API gains `/shop`, and the old `/api` route needs adjustment.

When choosing features for a deployment, start from real needs: Actuator for health; registry and scrape mechanism when metrics are needed; DiscoveryClient and Spring Cloud LoadBalancer when client-side discovery/load balancing is needed; Configuration Watcher when that refresh workflow is needed. Separating the management port is an operational choice, not a reason to pull in every Spring Cloud Kubernetes component or grant Secret read permissions to every application.