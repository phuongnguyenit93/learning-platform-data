# Management endpoints, application ports, and probe ports

In the **Application Packaging** chapter of the **SPRING_CLOUD_KUBERNETES** module, clearly defining endpoints and ports ensures a Spring image runs properly inside a Pod. An application may serve business requests, expose monitoring data, and receive configuration refresh commands, yet those flows do not necessarily pass through the same port or the same access policy.

This lesson builds a running example: `orders-service` serves business HTTP on `8080`, places Spring Boot Actuator on `8081`, and lets Kubernetes check health via dedicated paths on the business port. Through this, you will understand the impact on DiscoveryClient, Spring Cloud LoadBalancer, and Configuration Watcher, rather than merely declaring another `containerPort` in the manifest.

## 1. Objectives and assumptions

After this lesson, you can:

- Distinguish HTTP endpoints, listening ports, Service ports, and ports checked by probes.
- Choose between sharing or separating the Actuator port based on deployment needs.
- Configure startup, readiness, and liveness probes with the exact target address.
- Restrict access to management endpoints while still letting kubelet check health.
- Diagnose errors from picking the wrong discovery port or wrong Configuration Watcher refresh URL.

The Spring Boot configuration examples use the `3.5.x` line, a web application with Actuator, no servlet context path or WebFlux base path configured, and internal HTTP. This is a version baseline for the examples; projects must choose Spring Cloud and Spring Cloud Kubernetes compatible with their actual Spring Boot version.

The YAML snippets and commands are practice material, not an assertion that an application or cluster has already been created in this module. The `training` namespace, image, and monitoring components in the example need to be prepared in your practice environment.

## 2. Four concepts to keep distinct

| Concept | Example | Meaning |
| --- | --- | --- |
| HTTP endpoint | `GET /api/orders/42` | An application operation handled upon receiving a request |
| Application port | `server.port=8080` | Where the web server serves business requests |
| Management port | `management.server.port=8081` | Where Actuator serves endpoints when configured on a separate port |
| Probe port | `httpGet.port: http` pointing to `8080` | The port kubelet connects to when performing a check |

**A probe port is not by default a third listener.** It can be the application port itself or the management port. Kubernetes chooses the check target; the application must actually have a listening server and matching handler at that target.

An endpoint is also not defined solely by its path. To verify completely, you need to know:

```text
scheme + host + port + path + HTTP method + authentication requirements
```

For instance, `GET http://POD_IP:8080/readyz` differs from `GET http://POD_IP:8081/manage/health/readiness`, even though both may reflect the same health group. `POST /manage/refresh` has an effect and permission requirements completely different from a health read.

In Kubernetes, `Endpoints` or `EndpointSlice` resources describe a Service's backend addresses. Do not confuse these resources with Spring Actuator's HTTP endpoints.

## 3. Mapping out request paths clearly

The primary model of this lesson:

```mermaid
flowchart LR
    C[Business client] --> S[Service orders-service port 80]
    S --> A[Pod port 8080]
    K[Kubelet on node] -->|GET /livez and /readyz| A
    A --> B[Business API and probe paths]
    M[Authorized collector] -->|GET /manage/prometheus| O[Pod port 8081]
    W[Configuration Watcher HTTP] -->|POST /manage/refresh when enabled| O
    O --> X[Management Actuator]
```

In this model:

- Clients call `orders-service:80`; the Service forwards to port `8080` of the Pod.
- Kubelet checks the Pod directly, not through the Service's load-balanced address.
- Collectors or Watcher access the management port according to how they are configured to discover targets.
- The business Service does not need to declare `8081` just for probes to work.

If a probe called the Service, a check could land on another healthy Pod and mask errors on the Pod being evaluated. Probe manifests must point to the listener of the container under inspection.

## 4. Two ways to lay out Actuator

### 4.1. Sharing a single port

A minimal configuration can be:

```yaml
server:
  port: 8080

management:
  endpoints:
    web:
      exposure:
        include: health
  endpoint:
    health:
      probes:
        enabled: true
```

When the management port is not separated, business APIs and health endpoints share port `8080`. Assuming no base path change, the probe paths are:

```text
GET :8080/actuator/health/liveness
GET :8080/actuator/health/readiness
```

This reduces listener count and routing configuration. However, if an Ingress forwards all paths to the Service, Actuator may share the external access path. Proper HTTP rules and access controls are needed; merely putting paths under `/actuator` does not create a separate network zone.

### 4.2. Separating the management port

Separating `8081` lets you manage monitoring or administrative traffic differently from business traffic. In return, a successful health request on the management server does not prove the business server can still accept connections.

For example, listener `8081` may still return healthy while listener `8080` or resources serving business requests are experiencing trouble. Therefore, the primary model keeps management Actuator on `8081` while placing additional health paths on `8080`.

| Deployment need | Consideration |
| --- | --- |
| Only health needed, small app, simple network config | Share port and restrict exposed endpoints |
| Need to separate metrics traffic, ops actions, or port-based policies | Separate management port |
| Want probes to reflect the main server's ability to accept HTTP | Check health paths on the business port |
| Want full resource fault isolation between management and business | Evaluate process architecture further; two ports in one JVM is not enough |

Spring Boot allows changing management port, bind address, and base path. With a separate management port, Actuator's base path is relative to the management server; when shared, the application's context path affects it. See [Spring Boot: Monitoring and Management Over HTTP](https://docs.spring.io/spring-boot/3.5/reference/actuator/monitoring.html).

## 5. Configuring Spring Boot for the two-port model

### 5.1. Required dependencies

The example application needs an appropriate web starter and `spring-boot-starter-actuator`. If you want `/manage/prometheus`, add `micrometer-registry-prometheus` with the version provided by the project's dependency management mechanism.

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

Merely adding `prometheus` to the exposure list does not create the endpoint if its supporting component is missing. `/manage/metrics` and `/manage/prometheus` also do not use the same data format; a Prometheus collector must hit the endpoint exporting the right format.

There is no need to install all Spring Cloud Kubernetes starters just to serve health endpoints. Discovery, config-reading, and load balancing components should only be added when the application truly needs them.

### 5.2. Application configuration

```yaml
spring:
  application:
    name: orders-service

server:
  port: 8080
  address: 0.0.0.0

management:
  server:
    port: 8081
    address: 0.0.0.0
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
        add-additional-paths: true
```

Meaning of each part:

- `server.port` and `management.server.port` determine the application's actual listeners.
- `0.0.0.0` allows accepting IPv4 connections across Pod interfaces. If bound only to loopback, traffic arriving at the Pod IP cannot reach that listener.
- `/manage` is the Actuator base path in the example, not a business API prefix.
- `probes.enabled` explicitly enables the relevant health groups, even when testing outside Kubernetes.
- `add-additional-paths` creates `/livez` and `/readyz` on the main server.
- `show-details` and `show-components` restrict information in health responses; they do not replace authentication or network policies.

Expected address table:

| Target | Path | Purpose |
| --- | --- | --- |
| Pod `8080` | `/api/orders/...` | Business API of the sample app |
| Pod `8080` | `/livez` | Liveness on the main server |
| Pod `8080` | `/readyz` | Readiness on the main server |
| Pod `8081` | `/manage/health` | Aggregated health for operations |
| Pod `8081` | `/manage/health/liveness` | Liveness health group |
| Pod `8081` | `/manage/health/readiness` | Readiness health group |
| Pod `8081` | `/manage/prometheus` | Metrics data when dependencies and permissions match |
| Pod `8081` | `/manage/refresh` | Not yet exposed in baseline config; add only when needed |

Additional paths are a built-in Spring Boot feature; you do not need to write a custom controller that always returns `200 OK`. However, HTTP probes on the main server still do not test the entire business journey across DNS, Ingress, and database. See [Spring Boot: Kubernetes Probes](https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes).

### 5.3. Do not change only the manifest when changing ports

Declaring `containerPort: 8081` does not make Spring open that port. Conversely, omitting `containerPort` is not a way to block an active listener either.

When changing the management port via a ConfigMap, ensure the application picks up the value at startup and deploy a new Pod if the change requires recreating listeners. Do not assume a refresh command will move a running web server to a different port.

## 6. Distinguishing startup, liveness, and readiness

| Probe | Question to answer | Action when failing past threshold |
| --- | --- | --- |
| Startup | Has the container passed an acceptable startup phase? | Kubelet handles restarting the container per policy |
| Liveness | Is the instance in a state needing a restart to recover? | Container is restarted per policy |
| Readiness | Should the instance currently receive normal traffic? | Pod is no longer eligible as ready to receive normal traffic via Service |

A passing startup probe does not mean the application has finished every task to receive requests. With startup probe pointing to `/livez`, readiness remains responsible for waiting on `/readyz` conditions.

When a startup probe is present, liveness and readiness probes do not begin until the startup probe succeeds. Failing readiness by itself does not request a process restart. Other mechanisms like OOM or process exit can still cause restarts independently. See [Kubernetes: Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/).

### 6.1. Do not use aggregated health for every purpose

An aggregated health endpoint may include database, disk space, and library contributors. If liveness points to aggregated health, a transient outage in a shared system can cause simultaneous Pod restarts across replicas.

With a Spring Cloud Kubernetes app, temporary unavailability of the Kubernetes API does not automatically mean the JVM must restart. Instances may still hold cached discovery info or continue serving APIs that do not need immediate cluster queries.

Readiness should reflect the application's own ability to handle traffic. Incorporating an external system into readiness must follow business behavior: if every instance shares a failing dependency, removing all Pods from service also carries its own cost.

### 6.2. Do not turn probes into operations with side effects

Probes must be lightweight, bounded in time, and free of business state changes. Do not use an order-creation endpoint, config refresh endpoint, or heavy query as a liveness check.

If the application needs long initialization work, design readiness accordingly. Increasing timeouts just to hide a wrong path, authentication error, or dependency that never initializes only delays fault detection.

## 7. Deployment and Service matching the configuration

### 7.1. Deployment

Assume the image already includes the configuration from section 5. Replace `IMAGE_REF` with an actual image pushed to a registry; the namespace and image pull permissions must be prepared beforehand.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: orders-service
  namespace: training
spec:
  replicas: 2
  selector:
    matchLabels:
      app: orders-service
  template:
    metadata:
      labels:
        app: orders-service
    spec:
      containers:
        - name: orders-service
          image: IMAGE_REF
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 8081
          startupProbe:
            httpGet:
              path: /livez
              port: http
            timeoutSeconds: 2
            periodSeconds: 5
            failureThreshold: 36
          livenessProbe:
            httpGet:
              path: /livez
              port: http
            timeoutSeconds: 2
            periodSeconds: 10
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /readyz
              port: http
            timeoutSeconds: 2
            periodSeconds: 5
            failureThreshold: 3
            successThreshold: 1
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
```

`port: http` in the probes references the container's port name, defined as `8080`. It does not reference the Service's `port` field.

`36 × 5` gives an approximate `180`-second startup budget under the example's check interval. Do not treat this multiplication as the exact moment kubelet is forced to restart; actual timing also involves the first check, timeouts, and execution scheduling. Values should be tuned from actual startup and load measurements.

Do not set `httpGet.host` to a Service DNS name or `127.0.0.1` to "pick the Pod." With the standard Pod model here, let kubelet use the default target, which is the Pod IP.

If adding a sidecar or service mesh, verify probe configuration after admission or injection completes; the submitted manifest may not be the final configuration kubelet uses.

### 7.2. Business Service

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-service
  namespace: training
  labels:
    app: orders-service
    purpose: business
    primary-port-name: http
spec:
  selector:
    app: orders-service
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
```

A client in the same namespace calls `http://orders-service/api/orders/42`. The default HTTP port is `80`; `targetPort: http` routes requests to the container port named `http`, which is `8080`.

This Service does not expose port `8081`. Collectors can be configured to discover Pods directly, or operations can create a separate management Service if tooling requires it. The name `management` has no special security meaning in Kubernetes. See [Kubernetes: Service](https://kubernetes.io/docs/concepts/services-networking/service/).

With standard Service mechanics, unready backends are not selected to receive normal traffic. Direct Pod access, existing connections, or special settings like `publishNotReadyAddresses` must be considered separately; readiness is not a rule blocking all packets into a Pod.

## 8. Restricting management endpoints without breaking probes

### 8.1. Checking across multiple layers

For a management request to succeed, check each layer separately:

1. The component providing the endpoint is included in the application.
2. The endpoint is not disabled or access-restricted in Actuator config.
3. The endpoint is exposed over HTTP.
4. The request targets the right scheme, host, port, and path.
5. Network flow is allowed to reach the listener.
6. HTTP security allows that identity and operation.

Opening `management.endpoints.web.exposure.include` only solves part of it. A `ClusterIP` Service is also not an application authentication mechanism.

Target permission matrix for the example:

| Request | Desired rule |
| --- | --- |
| `GET :8080/livez` and `GET :8080/readyz` | Callable by kubelet, no login redirect, returns minimal info |
| `GET :8081/manage/prometheus` | Authorized collector only |
| `GET :8081/manage/info` | Authorized operators only if actually needed |
| `POST :8081/manage/refresh` | Authorized refresh caller only, when the feature is deployed |
| Endpoints such as `env`, `heapdump`, or `shutdown` | Keep excluded from exposure list without a specific need |
| Business APIs | Follows application authorization, not inferred from probe permissions |

If Spring Security is present, integrate these rules into existing `SecurityFilterChain` beans. Matchers for Actuator can use `EndpointRequest` to target endpoints, while additional health paths on the main server must be covered accurately. When declaring a custom filter chain, do not rely on Spring Boot automatically protecting the rest of the application. See [Spring Boot: EndpointRequest API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/actuate/autoconfigure/security/servlet/EndpointRequest.html).

Do not use `permitAll("/**")` to fix probe errors. Also do not embed a long-lived admin token into a probe HTTP header in the manifest just to get past an overly broad authentication rule.

For HTTP probes, kubelet's success range is not limited to `200`. A login redirect can cause mis-evaluation or warnings depending on how redirects are handled; the verification goal of this example is a direct health response with no redirect. Use `curl -i` to inspect both status and headers rather than only the final body.

### 8.2. Port-based network policies

The example below illustrates only ingress to `orders-service`:

- Port `8080` accepts requests from Pods with `role: business-client` in namespace `training`.
- Port `8081` accepts requests from a collector in namespace `observability` or Watcher in namespace `platform-system`.
- The cluster uses a CNI supporting NetworkPolicy and no other policy widens these sources.

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-service-ingress
  namespace: training
spec:
  podSelector:
    matchLabels:
      app: orders-service
  policyTypes:
    - Ingress
  ingress:
    - from:
        - podSelector:
            matchLabels:
              role: business-client
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: observability
          podSelector:
            matchLabels:
              app: metrics-collector
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: platform-system
          podSelector:
            matchLabels:
              app: configuration-watcher
      ports:
        - protocol: TCP
          port: 8081
```

Within each `from` element, having both a namespace selector and a Pod selector creates an AND condition. The two `from` elements in the management rule are alternative sources. Labels must match actual resources.

Standard NetworkPolicy controls connectivity by network and port, without distinguishing `GET /manage/prometheus` from `POST /manage/refresh` on the same listener. Therefore, a collector allowed onto `8081` must still be restricted to the proper operation at the HTTP layer.

Allowed policies are additive. Another policy opening `8081` to the entire namespace can widen effective scope beyond this example. If clients also have egress restrictions, allow connections from the client side as well.

Under the standard NetworkPolicy model, traffic from the node running the Pod has exceptions; do not use a Pod selector to model kubelet as a normal Pod client. Verify probes in practice if the platform adds host firewalls, extended CNI policies, or a service mesh. See [Kubernetes: Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/).

If an Ingress controller, gateway, or other business source exists, add the actual sources for `8080`. The configuration above does not automatically provide a public Ingress route.

## 9. Impact on DiscoveryClient and LoadBalancer

### 9.1. Do not advertise the management port as the business port

Suppose a Service has both `http` and `management`. If a client picks the wrong port, an order-lookup call may hit Actuator, returning `404` or an auth error, while Pods and discovery still look normal.

Spring Cloud Kubernetes has mechanisms to pick the primary port when a Service exposes multiple ports, including the `primary-port-name` label and `spring.cloud.kubernetes.discovery.primary-port-name`. Check exact precedence and behavior against your version. Do not rely on "the first port in YAML is guaranteed to be the right port." See [Spring Cloud Kubernetes: DiscoveryClient](https://docs.spring.io/spring-cloud-kubernetes/reference/discovery-client.html).

The example's business Service has only one port and also sets the `primary-port-name: http` label. Labels are metadata for the relevant client's port-selection logic; they do not alter Kubernetes `targetPort` rules.

If creating a separate management Service selecting those same Pods, avoid letting it enter the business service set discovered by clients. Use labels and discovery filtering supported by your implementation, rather than letting a management service name accidentally appear in the business service catalog.

### 9.2. Diagnose both host and port of a ServiceInstance

Service DNS and per-instance discovery can yield different kinds of addresses. Do not take `Service.port=80` and assume it works against a Pod IP listening only on `8080`.

When verifying the client, record:

```text
serviceId
host
port
scheme
port-selection metadata
```

Then cross-check against the actual Service, backends, and listeners. With Spring Cloud LoadBalancer, also verify the active mode or supplier; DiscoveryClient port-selection settings do not automatically apply identically across every LoadBalancer mode.

If you only need to call a stable Service via DNS, client-side load balancing may not be necessary. Separating the management port does not create an extra need to use Spring Cloud LoadBalancer.

## 10. Configuration Watcher needs to find the right refresh endpoint

### 10.1. Changing port or base path requires changing the refresh target too

The baseline config in this lesson does not yet expose `refresh`. When choosing refresh via HTTP, you must simultaneously have:

- The Spring Cloud component providing the corresponding refresh endpoint and an actually suitable configuration reload mechanism.
- Exposure for the required endpoint.
- The right management URL, along with matching HTTP permissions and network paths.
- Configuration Watcher deployed and configured for your version.

Example adding the endpoint once those prerequisites are met:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus,refresh
```

This is an update to the existing `management` configuration, not a second `management` key in the same YAML document.

In the model used here, the target is `POST :8081/manage/refresh`. Calling `POST :8080/actuator/refresh` out of habit gets both the port and base path wrong.

Configuration Watcher documentation describes the `boot.spring.io/actuator` annotation on a Service to advertise a non-default management port and path. For the example model, metadata can include:

```yaml
metadata:
  annotations:
    boot.spring.io/actuator: "http://:8081/manage"
```

This value is a metadata format understood by Watcher; it is not a complete URL to copy verbatim into a browser. Verify the actual URL Watcher constructs from the discovery host, port, and base path. Annotations do not create a new listener or Service port.

Watcher also has its own options for actuator path and port when resolving targets. Do not place those options on the target application expecting Watcher to pick them up automatically. See [Spring Cloud Kubernetes: Configuration Watcher](https://docs.spring.io/spring-cloud-kubernetes/reference/spring-cloud-kubernetes-configuration-watcher.html).

### 10.2. Three types of permissions do not substitute for one another

| Question | Related mechanism |
| --- | --- |
| Can Watcher read or watch config resources in Kubernetes? | ServiceAccount and RBAC |
| Can Watcher connect to the instance's management address? | Routing, listener, NetworkPolicy, and network platform |
| Is Watcher allowed to invoke the refresh operation over HTTP? | Application or proxy-layer authentication and authorization |

A Role allowing ConfigMap reads does not automatically grant permission to call `POST /manage/refresh`. A bearer token used with the Kubernetes API also does not automatically become a valid token for the application's Spring Security.

If the refresh endpoint is protected, verify the chosen Watcher implementation has a way to supply an appropriate identity, or a designed and tested intermediary mechanism. Do not disable authentication on the entire management port just because Watcher receives `401`.

A `403` from the Kubernetes API differs from a `403` from the management endpoint. The latter can also involve CSRF for `POST` requests. Check the URL, responding server, and corresponding logs before changing permissions. Do not disable CSRF application-wide by reflex; determine specifically how service-to-service operations should be protected.

### 10.3. Refresh must reach the right instance scope

If a refresh command is sent through a load-balanced Service, a single request typically reaches only one backend. Do not take one Pod changing values as proof that every replica updated.

When choosing per-instance HTTP refresh, verify the instance list and the result of each call. If choosing Spring Cloud Bus, the event transport path and success conditions differ from direct HTTP.

Updating a ConfigMap or Secret, updating mounted files, and application beans receiving new values are distinct events. Config changes affecting listeners or non-refreshable components may require a rollout instead of repeatedly calling an endpoint.

## 11. Verifying configuration via concrete paths

### 11.1. Check Pods and applied configuration

After deploying the practice application:

```shell
kubectl -n training get pods -l app=orders-service -o wide
kubectl -n training get deployment orders-service -o yaml
kubectl -n training get service orders-service -o yaml
kubectl -n training get endpointslices -l kubernetes.io/service-name=orders-service -o yaml
```

Cross-check configured listeners, port names, `targetPort`, probe paths, and backend ready conditions. When reading startup logs, verify both the business server and the management server; do not look only for a single line mentioning `8080`.

### 11.2. Check each port via port-forward

Open one terminal:

```shell
kubectl -n training port-forward deployment/orders-service 18080:8080 18081:8081
```

In another terminal, use `curl`; on Windows PowerShell you can call `curl.exe` explicitly:

```shell
curl -i http://127.0.0.1:18080/livez
curl -i http://127.0.0.1:18080/readyz
curl -i http://127.0.0.1:18081/manage/health
curl -i http://127.0.0.1:18080/manage/health
```

In the ready state, probe paths should return health directly. The `:18080/manage/health` request should not serve the management health endpoint in this two-port model; depending on security rules, it may be rejected before handler lookup.

Port-forwarding to a Deployment picks one Pod. Repeat checks per Pod when investigating differences across replicas.

**Port-forward only tests listeners and handlers.** It does not prove kubelet, Service clients, or Watcher from another namespace can traverse the network path. After this step, test from actual access sources as well.

### 11.3. Verify permissions via expected outcomes

| Source and request | Outcome to verify |
| --- | --- |
| Kubelet → Pod `8080/livez` | Probe succeeds directly while instance is alive |
| Kubelet → Pod `8080/readyz` | Accurately reflects readiness |
| Authorized business client → Service `80` | Business API works per authorization |
| Valid collector → `8081/manage/prometheus` | Metrics returned in expected format |
| Unauthorized client → `8081` | Blocked per designed policy |
| Watcher → each instance `8081/manage/refresh` | Succeeds when refresh is deployed and identity is valid |
| External management request via Ingress | Cannot pass through an unintended route |

A `200` on one endpoint is not enough to prove the entire system is right. Verify requests that must be denied as well, with each source playing its own role.

## 12. Quick diagnostic table

| Symptom | Cause to check | Resolution |
| --- | --- | --- |
| `Connection refused` on `8081` | Management listener not opened, config not loaded, or bound to loopback only | Check startup config and bind address |
| Probe returns `404` | Wrong port, base path, or health paths not enabled | Cross-check actual listener and probe path |
| Probe returns `401` or `403` | Spring Security rules, proxy, or HTTP policy blocking probes | Open only the exact health paths and operations needed |
| Probe hits a login page | Auth rule applies to health or triggers a redirect | Fix matcher and inspect status plus headers |
| Management health is fine while business hangs | Probes only hit the separate management server | Use health paths on main server and measure under load |
| All Pods restart when database fails | Liveness depends on aggregated health or external systems | Decouple liveness targets from shared dependencies |
| Service has Pods but no ready backends | Readiness has not passed or selector is wrong | Check conditions, probe events, and EndpointSlice |
| Client gets `404` from business call | Discovery or LoadBalancer picked the management port | Check host, port, and port-selection config |
| Watcher call to `/actuator/refresh` fails | Management port or base path changed without updating metadata | Verify actual URL and Watcher-side config |
| Watcher reads ConfigMap but refresh gets `403` | RBAC and HTTP security conflated; may involve CSRF | Identify which server returned the error and request permissions |
| One replica updates config, another does not | Only called one backend or missed instances | Check refresh strategy and per-instance results |
| Port-forward works but collector times out | Wrong network path, selector, policy, or address used by collector | Test from actual collector and check both egress and ingress |

For probe errors, inspect events and logs of the corresponding container. Replace `POD_NAME` with the actual Pod name:

```shell
kubectl -n training describe pod POD_NAME
kubectl -n training logs POD_NAME -c orders-service --tail=200
kubectl -n training logs POD_NAME -c orders-service --previous --tail=200
```

The `--previous` flag helps when a container has restarted and the previous instance still has logs; having no previous logs does not prove the application never hit an error.

## 13. Controlled hands-on practice

Use a test namespace and keep the same image while comparing port layouts:

1. Run the shared-port option with only the health endpoint. Identify which paths are reachable via the Service.
2. Switch to the two-port configuration, expose additional health paths on the main server, and update probes in sync.
3. Test port `8080`, `8081`, and Service `80` in turn; record responses and request paths.
4. In a test configuration, intentionally set an incorrect readiness path. Observe the Pod becoming unready while the process stays running, then restore it.
5. Verify a business client cannot invoke unauthorized management operations while kubelet probes still succeed.
6. If the application uses Configuration Watcher, check the refresh URL after changing the base path and confirm all replicas receive updates properly.
7. Document the required endpoints, allowed access sources, and protection mechanisms at each layer.

Self-assess with these questions:

- Why is `containerPort: 8081` not enough to open Actuator?
- Why is the probe port not necessarily a separate port?
- With `Service.port=80` and `targetPort=8080`, which port should kubelet check in this model?
- Why can Actuator on a separate port report healthy while the business server is experiencing failures?
- Does a Role allowing Watcher to read Secrets permit it to call the refresh endpoint?
- If refreshing through a load-balanced Service address, how do you know every replica was updated?
- When refresh, metrics, or discovery are not needed, which components and endpoints can be left out of deployment?

A good configuration ensures each party calls the right target and fulfills its exact role: clients use the business port, kubelet checks the health of the instance itself, and collectors and management components only access explicitly authorized endpoints.
