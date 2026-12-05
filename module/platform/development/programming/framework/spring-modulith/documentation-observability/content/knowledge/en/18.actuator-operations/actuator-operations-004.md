# Restricting Endpoints to the Management Network Only

## 1. Why Does Actuator Need a Separate Management Network?

In a Spring Boot application using **Spring Modulith**, modules such as **order**, **payment**, and **notification** can be observed through health, metrics, module metadata, and tracing. Spring Boot Actuator provides endpoints for operations systems to read that information. Some endpoints also expose configuration, beans, thread dumps, logs, or internal application details. If management URLs are published on the same public access path as business APIs, outsiders can probe system structure and status.

This lesson belongs to the **Actuator and Operations** chapter of **SPRING_MODULITH_DOCUMENTATION_OBSERVABILITY**. This learning module guides you through using Spring Modulith to document application module boundaries and observe interactions in Spring Boot via module graphs, Actuator, event metrics, tracing, and context propagation. The direct topic here is **restricting endpoints to the management network only**: separating the management port, binding the right network address, controlling exposure, setting security policies, restricting infrastructure routes, and verifying from both allowed and denied networks.

After this lesson, you can:

1. Distinguish between an endpoint being **registered**, **exposed**, **permitted for access**, and **network-reachable**.
2. Use `management.server.port` and `management.server.address` to create a dedicated management listener.
3. Expose only required endpoints and set appropriate access levels.
4. Protect Actuator using Spring Security, firewalls, security groups, ingress, and Kubernetes NetworkPolicy.
5. Keep required orchestrator probes working without widening the entire management surface.
6. Test access paths from the management network, business network, and public network.

## 2. Four Defense Layers to Coordinate

An endpoint is truly confined to the management network only when application configuration and infrastructure jointly restrict access paths. Changing the port alone or adding Spring Security alone is insufficient if ingress still forwards requests from the Internet.

~~~mermaid
flowchart TD
    Client["Client / Monitoring agent"] --> Network["Network boundary"]
    Network --> Bind["Management listener: address + port"]
    Bind --> Exposure["Actuator exposure allowlist"]
    Exposure --> Access["Endpoint access level"]
    Access --> Auth["Authentication + authorization"]
    Auth --> Endpoint["Health / Metrics / Modulith"]
    Public["Public Internet / user network"] -.->|Denied by firewall / policy| Bind
~~~

| Layer | Question to Answer | Mechanism |
| --- | --- | --- |
| **Network reachability** | Who can open a TCP connection to the management port? | Private subnet, firewall, security group, NetworkPolicy, bind address. |
| **HTTP exposure** | Which endpoint IDs have HTTP URLs? | `management.endpoints.web.exposure.include/exclude`. |
| **Endpoint access** | Can the client read or mutate data? | `management.endpoints.access.default`, `management.endpoint.<id>.access`. |
| **Identity and authorization** | Who is allowed to call the endpoint? | Spring Security, OAuth2 Resource Server, mTLS, or internal mechanisms. |

**Principle:** use multiple independent layers. Firewalls reduce which clients can reach the listener; exposure reduces which endpoints have URLs; access limits permitted operations; authentication/authorization verifies identity and permissions. If one layer is misconfigured, remaining layers still limit exposure.

## 3. Separating the Management Port from the Business Port

By default, Actuator HTTP often shares the same port as the application server. Set `management.server.port` to create a dedicated management port:

~~~yaml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,metrics,prometheus,modulith
~~~

With this configuration:

- Business APIs listen on port **8080**.
- Actuator HTTP listens on port **9090**.
- The default Actuator path is `/actuator/{endpointId}`, unless base path or path mapping has been changed.

Example addresses:

~~~text
http://application-host:8080/api/orders
http://management-host:9090/actuator/health
http://management-host:9090/actuator/metrics
http://management-host:9090/actuator/modulith
~~~

**A separate port does not equal a private network.** If both ports bind on `0.0.0.0` and the firewall allows Internet access to 9090, management endpoints remain public. Combine bind addresses with infrastructure-level network policies.

If the application needs no HTTP management endpoints at all, disable the HTTP listener with `management.server.port: -1`. This suits setups using only JMX or another management channel; confirm monitoring agents no longer rely on HTTP Actuator before disabling it.

### 3.1. Bind Only on Loopback for Local-Host Management

If the application runs directly on a machine and only local processes need to read Actuator:

~~~yaml
management:
  server:
    port: 9090
    address: 127.0.0.1
~~~

The management listener now accepts connections only on that host's loopback interface. Another machine cannot call it via the host's LAN IP. You can use an SSH tunnel or a local management agent for access.

### 3.2. Binding on an Internal Interface

If the host has an interface dedicated to management, bind to that specific private address:

~~~yaml
management:
  server:
    port: 9090
    address: 10.20.5.12
~~~

`10.20.5.12` is only an example; it must actually be assigned to the host/container interface when the server starts. If the address does not exist or cannot be bound, the application may fail to start.

**Important condition:** Spring Boot only allows binding the management server to a different address from the server address when the management port differs from the server port. When sharing the same port, you cannot create an independent listener solely on an internal interface using `management.server.address`.

### 3.3. Dedicated SSL on the Management Port

The management server can have its own SSL configuration when using a separate management port:

~~~yaml
server:
  port: 8443
  ssl:
    enabled: true
management:
  server:
    port: 9443
    ssl:
      enabled: true
~~~

This illustrates two SSL-enabled listeners. Configure keystores/certificates and private keys via a secret manager or mounted secrets; never store secrets directly in the repository. SSL protects payload confidentiality and endpoint identity, but **does not replace network isolation**.

## 4. Expose Only Needed Endpoints

Spring Boot exposes only `health` over HTTP and JMX by default. When enabling more endpoints, use a minimal allowlist tailored to operational needs:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus,modulith
        exclude: shutdown,env,configprops,beans,heapdump,threaddump
~~~

In YAML, `include` and `exclude` accept endpoint IDs, not URL paths. `exclude` takes precedence over `include`. Do not use `include: "*"` just for quick testing; when a new endpoint is needed, add its exact ID and evaluate the data it exposes.

### 4.1. Which Endpoints to Consider?

| Endpoint | Purpose | Scope Recommendation |
| --- | --- | --- |
| `health` | Application status and health contributors. | May be needed by orchestrators; restrict details and routes. |
| `info` | Application metadata provided by configuration. | Expose only if it reveals no sensitive data. |
| `metrics` | Read meters and measurements. | Monitoring/admin network only. |
| `prometheus` | Scrape metrics for Prometheus. | Prometheus or monitoring subnet only. |
| `modulith` | Application module metadata and dependency relationships. | Management/architecture network only. |
| `env`, `configprops` | Configuration and environment details. | Avoid remote exposure without strictly controlled need. |
| `beans`, `conditions` | Bean structure and auto-configuration. | For internal diagnostics; never expose publicly. |
| `heapdump`, `threaddump` | Runtime diagnostic data that can be large or sensitive. | Strictly restricted; enable only under incident procedures. |
| `loggers`, `shutdown` | Alter logging or stop the application. | Avoid broad permissions; require strict authorization if enabled. |

### 4.2. Set Explicit Access Levels

On Spring Boot versions supporting endpoint access properties, you can deny by default and open read-only access only for needed endpoints:

~~~yaml
management:
  endpoints:
    access:
      default: none
  endpoint:
    health:
      access: read-only
    info:
      access: read-only
    metrics:
      access: read-only
    prometheus:
      access: read-only
    modulith:
      access: read-only
~~~

An endpoint must be both **exposed** over HTTP and **permitted access** to be usable. Access levels do not create authentication or replace a firewall. For older Spring Boot 3.x or versions lacking these properties, consult the reference for your exact version; rely on exposure and Spring Security rather than copying incompatible properties.

## 5. Protecting with Spring Security

Even when Actuator resides on the management network, require a valid identity. The example below targets a Spring MVC/Spring Security servlet application and assumes management endpoints are exposed on the management listener.

The application needs the appropriate Spring Security dependency, such as `spring-boot-starter-security`. The example uses HTTP Basic for illustration; in real environments, assign roles to monitoring service accounts and operators with distinct identities.

### 5.1. Use `EndpointRequest` Instead of Hard-Coding Paths

`EndpointRequest` builds matchers from Actuator endpoints and the configured base path. This avoids missing endpoints if `management.endpoints.web.base-path` changes:

~~~java
package com.example.shop.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.web.SecurityFilterChain;

@Configuration(proxyBeanMethods = false)
class SecurityConfiguration {

    @Bean
    @Order(1)
    SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
        return http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(authorize -> authorize
                .requestMatchers(EndpointRequest.to("health")).permitAll()
                .anyRequest().hasRole("OPS"))
            .httpBasic(Customizer.withDefaults())
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain applicationSecurity(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(authorize -> authorize
                .anyRequest().authenticated())
            .httpBasic(Customizer.withDefaults())
            .build();
    }
}
~~~

The first chain matches only Actuator endpoints and requires the `OPS` role; the second chain handles the rest of the application. Chain order is critical: if a general chain catches requests first, the Actuator matcher may not take effect as expected.

The `health` rule permits unauthenticated calls so kubelet can invoke readiness/liveness probes; only use this when the health response hides details (e.g., `management.endpoint.health.show-details: never`) and the management port is unreachable from public networks. If policy requires every request to authenticate, choose an appropriate probe mechanism instead of letting probes fail.

The example uses HTTP Basic to illustrate authorization. Configure an identity with the `OPS` role; the default user generated by Spring Boot does not have this role automatically. Production should integrate identities from an appropriate system (such as OAuth2 Resource Server, SSO, or mTLS at a proxy), manage secrets safely, and use HTTPS. With WebFlux, configure `SecurityWebFilterChain` and `ServerWebExchangeMatcher` accordingly; do not copy servlet `SecurityFilterChain` into a reactive application.

### 5.2. With a Custom `SecurityFilterChain`, Manage All Rules

When Spring Security is on the classpath and the application has not declared a `SecurityFilterChain`, Spring Boot can auto-configure Actuator protection rules. Once you declare a `SecurityFilterChain` yourself, Boot's default security configuration yields control; you must define complete rules for both Actuator and business APIs.

Do not create a `permitAll()` chain for all of Actuator simply because the management port is in an internal subnet. Internal networks can be compromised, misconfigured, or shared with untrusted workloads.

### 5.3. Separate Roles per Endpoint When Needed

If a monitoring agent only needs to scrape Prometheus while operators need Modulith metadata, you can create a finer-grained policy:

~~~java
@Bean
@Order(1)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    return http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(authorize -> authorize
            .requestMatchers(EndpointRequest.to("prometheus"))
                .hasRole("METRICS")
            .requestMatchers(EndpointRequest.to("health"))
                .hasAnyRole("OPS", "METRICS")
            .anyRequest().hasRole("OPS"))
        .httpBasic(Customizer.withDefaults())
        .build();
}
~~~

This is an example per-endpoint policy, not a complete configuration for every system. Combine it with the chain for business APIs as shown above, define how roles are issued to service accounts, and test both unauthenticated requests and wrong roles.

This snippet is an **alternative to the `actuatorSecurity` method in section 5.1**; do not declare another chain with the same matcher and order. If Prometheus scraping cannot use HTTP Basic, allow `prometheus` only from the designated monitoring network/service account per policy; never accidentally allow all endpoints.

## 6. Network Firewalls and Routing

The bind address restricts which interface a process listens on. Firewalls or network policies restrict which sources may connect to that interface. Both must be configured.

### 6.1. Hosts or Private Cloud

Example logical policy:

| Source | Destination | Port | Action |
| --- | --- | ---: | --- |
| Monitoring subnet `10.20.0.0/16` | Management IP `10.20.5.12` | TCP 9090 | Allow |
| Bastion subnet `10.30.4.0/24` | Management IP `10.20.5.12` | TCP 9090 | Allow |
| Public Internet | Management IP `10.20.5.12` | TCP 9090 | Deny |
| User subnet | Management IP `10.20.5.12` | TCP 9090 | Deny |
| User subnet | Application IP | TCP 8080/8443 | Per business API policy |

This is an illustrative model; choose CIDRs according to your real network and least-privilege principles. Do not block inbound traffic only on the host: also check cloud security groups, load balancers, NAT, route tables, and subnet firewalls.

### 6.2. Do Not Put the Management Port on a Public Load Balancer

If a public load balancer only needs to forward business APIs, declare listeners/rules pointing exclusively to the application port. Do not add a `/actuator/**` path rule or a second listener pointing to the management port. Check ingress controllers, API gateways, service meshes, and reverse proxies; an accidental wildcard route can expose management endpoints on a public hostname.

If metrics must be scraped from outside the cluster, use a controlled monitoring gateway, private connectivity/VPN, or a Collector/agent inside the same management network. Avoid publishing the management port to the Internet merely because Prometheus lives in another network.

## 7. Docker: Do Not Publish the Management Port to the Public Host

Containerized applications typically need the management listener bound to an interface reachable from container networks. Binding `127.0.0.1` inside a container prevents Prometheus or an agent in another container from connecting via the container IP.

Example app configuration in Docker:

~~~yaml
server:
  port: 8080
management:
  server:
    port: 9090
    address: 0.0.0.0
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
~~~

Binding `0.0.0.0` inside the container does not require publishing the port to the host. For example, Docker Compose can publish only the application port:

~~~yaml
services:
  shop:
    image: shop-modulith:latest
    ports:
      - "8080:8080"
    expose:
      - "9090"
    networks:
      - app-net
      - management-net

  prometheus:
    image: prom/prometheus:latest
    networks:
      - management-net

networks:
  app-net:
  management-net:
    internal: true
~~~

In this example, `expose` only documents the internal port for the network; it does not publish port 9090 to the host like `ports`. An `internal` network helps limit external connectivity within Docker network capabilities. In real environments, inspect every network attached to the `shop` container; a second network with external routing can still make the management port reachable to workloads on that network.

## 8. Kubernetes: Separate Service and NetworkPolicy

In Kubernetes, a clean deployment pattern is:

- The Pod exposes both the application port and management port.
- The public/internal Service for business APIs targets only the application port.
- A **ClusterIP** management Service targets only the management port.
- No public Ingress is created for the management Service.
- A NetworkPolicy permits only required monitoring namespaces/pods and bastion workloads to access the management port.

### 8.1. Deployment and Services

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: shop-modulith
  namespace: shop
spec:
  replicas: 2
  selector:
    matchLabels:
      app: shop-modulith
  template:
    metadata:
      labels:
        app: shop-modulith
    spec:
      containers:
        - name: app
          image: example/shop-modulith:1.0.0
          ports:
            - name: http
              containerPort: 8080
            - name: management
              containerPort: 9090
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: management
          livenessProbe:
            httpGet:
              path: /actuator/health/liveness
              port: management
---
apiVersion: v1
kind: Service
metadata:
  name: shop-api
  namespace: shop
spec:
  selector:
    app: shop-modulith
  ports:
    - name: http
      port: 80
      targetPort: http
  type: ClusterIP
---
apiVersion: v1
kind: Service
metadata:
  name: shop-management
  namespace: shop
spec:
  selector:
    app: shop-modulith
  ports:
    - name: management
      port: 9090
      targetPort: management
  type: ClusterIP
~~~

Both Services here are `ClusterIP`; business APIs can be exposed via a separate Ingress/Gateway as required. The management Service is never attached to a public ingress. Kubelet probes call readiness/liveness endpoints on the Pod; binding management to loopback inside the container can cause kubelet calls via Pod IP to fail. Inside a Pod, management is typically bound to the appropriate interface and restricted by NetworkPolicy.

### 8.2. NetworkPolicy Allowing Only the Monitoring Namespace

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: allow-management-from-monitoring
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: shop-modulith
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app: prometheus
      ports:
        - protocol: TCP
          port: 9090
~~~

NetworkPolicy requires a CNI plugin that enforces policies. Putting `namespaceSelector` and `podSelector` in the same `from` item selects matching pods within the matching namespace. If bastions or other probes/agents must be permitted, add explicit rules and review under least privilege. NetworkPolicy does not configure HTTP authentication; keep Spring Security enabled if endpoints expose sensitive metadata.

Kubelet performs HTTP probes against the Pod IP. How node-originated traffic interacts with NetworkPolicy depends on the CNI and platform; verify that probes are not blocked after applying the policy. If an exception must be added for node/probe traffic, scope it with CNI-supported mechanisms and continue keeping the management Service off public ingress.

### 8.3. Don't Forget Egress Paths and Node Access

An ingress policy blocking source pods does not mean the management port cannot be reached through other routes. Verify:

- Whether the CNI actually enforces NetworkPolicies.
- Whether any NodePort/LoadBalancer/Ingress exposes the management Service or Pod port.
- Whether hostNetwork, privileged DaemonSets, node-level agents, or port-forwarding create alternate access paths.
- Whether the `monitoring` namespace genuinely runs only trusted workloads.
- Whether monitoring agent egress rules allow reaching the intended management Service without overly broad rules.

## 9. Health Probes: Open Only What Is Needed

Kubernetes commonly needs health endpoints for readiness/liveness checks. You can enable health probes specifically:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      show-details: never
  endpoints:
    web:
      exposure:
        include: health,metrics,prometheus,modulith
~~~

`/actuator/health/liveness` and `/actuator/health/readiness` distinguish whether the process is alive from whether the application is ready for traffic. Never leak internal health contributor details in public responses. If a public load balancer needs a health endpoint, consider a minimal dedicated health response and restrict call paths; never expose `metrics`, `env`, `beans`, or `modulith` just because a probe needs `health`.

Note on readiness: a temporarily unavailable external dependency should not always fail liveness. If liveness depends on a database/backend, Kubernetes may mass-restart pods during a shared dependency outage. Design health groups around system recovery semantics.

## 10. Testing from Allowed and Denied Networks

A management network configuration is verified only when testing both positive and negative paths. Test from the actual network environments rather than inferring from `curl localhost` on a developer workstation.

### 10.1. Positive Test from the Management Network

From Prometheus/monitoring pod or an authorized bastion:

~~~bash
curl -i http://shop-management.shop.svc.cluster.local:9090/actuator/health
curl -i http://shop-management.shop.svc.cluster.local:9090/actuator/metrics
~~~

Expected: DNS resolves, TCP connects, and endpoints respond according to security policy. With Spring Security enabled, clients need valid credentials or workload identity.

### 10.2. Negative Test from a User/Public Network

From a pod in an unauthorized namespace or a machine outside the VPN:

~~~bash
curl --connect-timeout 3 -i \
  http://shop-management.shop.svc.cluster.local:9090/actuator/metrics
~~~

Expected at the network layer: connection times out/refused or no route exists, depending on policy enforcement. If the request reaches the application and returns HTTP 401/403, Spring Security rejected it, but network isolation is not yet proven. Distinguish those two layers of results.

### 10.3. Checking Public Ingress

Test Actuator paths on the application's public hostname:

~~~bash
curl -i https://api.example.com/actuator/health
curl -i https://api.example.com/actuator/modulith
curl -i https://api.example.com/actuator/env
~~~

Expected: management paths are not routed by public ingress; typically returning 404/403 at the gateway or no route. Do not inspect status codes alone: verify whether the response came from ingress or the application, since a 404 from the app still proves the request reached the app.

### 10.4. Verifying Actual Listeners and Ports

On the host or inside the container, verify which interface and port the process listens on using tools like `ss`, `netstat`, container inspect, or platform tooling. Confirm no unexpected listener exists on the management port. Record bind addresses, service endpoints, firewall rules, and network policies as configuration evidence.

## 11. Common Configuration Mistakes

| Symptom | Possible Cause | How to Fix |
| --- | --- | --- |
| Management port still reachable from Internet | Port 9090 published or public firewall/ingress permits it. | Remove public mapping/rule, restrict to private subnet, and re-test externally. |
| `management.server.address` has no effect | Management port equals server port, or address is not assigned to any interface. | Use a separate management port and bind to an IP present on the host. |
| App runs in Docker, monitoring container cannot connect | Management bound to `127.0.0.1` inside container. | Bind to container interface, use a private network, and do not publish port to host. |
| Kubernetes readiness probe fails | Management bound only to loopback while probe calls Pod IP; wrong port/path or health group disabled. | Bind to appropriate Pod interface, verify named port and health probe path. |
| Management Service exposed publicly | Ingress/Gateway/LoadBalancer mistakenly targets management Service/port. | Separate Services, remove public route, and verify `targetPort`. |
| Endpoint returns 404 | Not exposed, wrong base path, missing endpoint dependency, or gateway rewrite. | Check endpoint ID, exposure, base path, and app logs. |
| Endpoint returns 401/403 | Missing identity or insufficient role. | Check auth headers/identity provider and authorization rules. |
| Custom `SecurityFilterChain` leaves other APIs open | Boot security auto-config backed off and remaining chain lacks rules. | Declare chains for both Actuator and application, and check ordering. |
| `metrics` available but `modulith` missing | Missing Modulith Actuator dependency or endpoint not exposed. | Check starter/module Actuator and `include` list. |
| Prometheus scrape fails | NetworkPolicy blocks monitoring pod or auth unconfigured. | Allow the right namespace/pod and configure appropriate credentials. |
| Health leaks component details | Health `show-details` configured too broadly. | Restrict details by role and keep public responses minimal. |
| Blocked port on host yet still reachable | Alternate path via reverse proxy, service mesh, NodePort, or port-forward. | Audit all routing paths and policies at every layer. |

## 12. Safe Deployment Process

~~~mermaid
flowchart TD
    A["List management endpoints and clients"] --> B["Separate management port"]
    B --> C["Bind private interface"]
    C --> D["Allowlist endpoint IDs"]
    D --> E["Access level + Spring Security"]
    E --> F["Firewall / SG / Service / NetworkPolicy"]
    F --> G["Positive test from monitoring"]
    G --> H["Negative test from user/public"]
    H --> I{"Unexpected access path?"}
    I -->|Yes| F
    I -->|No| J["Document runbook and monitor changes"]
~~~

1. **List endpoints and clients:** Prometheus, orchestrator probes, operators, automation, or support tooling.
2. **Separate the management port:** define distinct business and management ports.
3. **Choose the bind address:** loopback for local-only access; private/Pod interface when agents live on a management network.
4. **Allowlist endpoints:** expose only `health`, `metrics`, `prometheus`, `modulith`, or strictly needed IDs.
5. **Set permissions and identity:** `read-only` where appropriate, dedicated roles for monitoring/operators, TLS, and secret management.
6. **Restrict routes:** firewall/security groups, private Services, ingress rules, and NetworkPolicy.
7. **Run both test suites:** authorized clients must succeed; unauthorized clients must be blocked at both network and application layers.
8. **Store evidence:** bind/port settings, endpoint allowlist, security rules, positive/negative test results, and permission owners.

## 13. Operating the Module Actuator and Metrics Endpoints

In a Spring Modulith application, the `modulith` endpoint provides metadata on application modules and dependencies; `metrics`/`prometheus` can include module names, event counters, or performance figures. This data aids architecture verification and runtime observation, yet can also reveal packages, module names, technologies, or system scale.

Example allowlist for monitoring:

~~~yaml
management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,metrics,prometheus,modulith
  endpoint:
    health:
      show-details: never
~~~

If Prometheus only needs to scrape metrics, separate permissions:

- The Prometheus service account is permitted to read `prometheus`.
- Operators hold the `OPS` role to read `health`, `metrics`, and `modulith`.
- Sensitive endpoints such as `env`, `configprops`, `beans`, `heapdump`, `threaddump`, and `shutdown` are not exposed over HTTP unless governed by a special procedure.

Never let metric labels contain personal data or high-cardinality IDs. Restricting endpoints is only part of telemetry protection; continue controlling metric contents, trace attributes, and logs.

## 14. Pre-Production Verification Checklist

- [ ] `server.port` and `management.server.port` are separated if a distinct listener is required.
- [ ] `management.server.address` binds to the right interface and differs from server address only when ports differ.
- [ ] The management port is not published via public load balancer/Ingress/NodePort.
- [ ] Endpoint exposure uses an allowlist; `*` is not enabled without justification and controls.
- [ ] Default endpoint access is restricted as supported by the Spring Boot version.
- [ ] Spring Security has rules for Actuator and separate rules for business APIs.
- [ ] Monitoring agents/operators have distinct identities and least-privilege permissions.
- [ ] Firewalls/security groups/NetworkPolicy allow only required sources.
- [ ] Health probes remain functional without opening all of Actuator.
- [ ] Positive tests from the management network pass.
- [ ] Negative tests from user/public networks are blocked at the network layer.
- [ ] Public ingress does not forward management paths.
- [ ] Health responses do not expose unnecessary component details.
- [ ] Logs/metrics track denied access attempts and network configuration changes.
- [ ] Runbook documents owners, ports, CIDRs, Services, roles, and access grant/revoke procedures.

## 15. Official References

- **Spring Boot — Monitoring and Management Over HTTP:** https://docs.spring.io/spring-boot/reference/actuator/monitoring.html — management port, address, base path, SSL, and disabling HTTP endpoints.
- **Spring Boot — Actuator Endpoints:** https://docs.spring.io/spring-boot/reference/actuator/endpoints.html — endpoint access levels, exposure allowlists, and endpoint availability.
- **Spring Boot — Spring Security:** https://docs.spring.io/spring-boot/reference/web/spring-security.html — `SecurityFilterChain`, `EndpointRequest`, and auto-configuration behavior.
- **Spring Boot 3.5 — Actuator Endpoints:** https://docs.spring.io/spring-boot/3.5/reference/actuator/endpoints.html — exposure and security when using Boot 3.5.
- **Kubernetes — Network Policies:** https://kubernetes.io/docs/concepts/services-networking/network-policies/ — restricting ingress/egress by pod, namespace, and port.
- **Kubernetes — Service:** https://kubernetes.io/docs/concepts/services-networking/service/ — ClusterIP and how Services route to Pods.
- **Spring Modulith — Production-ready Features:** https://docs.spring.io/spring-modulith/reference/production-ready.html — Module Actuator and application module metadata.

## 16. Summary

To **restrict endpoints to the management network only**, coordinate four layers: **listener address/port**, **HTTP exposure**, **endpoint access and authentication/authorization**, and **network routing/firewalls**. `management.server.port` creates a dedicated port; `management.server.address` restricts the interface when the port differs from the application port; allowlists expose only needed endpoints; Spring Security enforces identity and permissions.

In Docker/Kubernetes deployments, keep the management port on private networks, isolate the management Service from public Ingress, and allow only legitimate monitoring workloads via NetworkPolicy. Always test both permitted and denied paths. Needing a health endpoint for probes is never a reason to expose all of Actuator; Module Actuator, metrics, and architectural metadata should only be reachable from designated management clients.
