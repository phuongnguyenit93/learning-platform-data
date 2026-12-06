# Isolating Admin Endpoints, Metrics, and Internal Documentation

> **Chapter:** Deployment and Operations  
> **Module:** **INTEGRATION_API_REST** — learn to design REST APIs around resources, URIs, HTTP methods, and statuses; build explicit data contracts with Java/Spring while practicing pagination, caching, idempotency, OpenAPI, authentication, authorization, error handling, and testing.
>
> **Principle:** Operational endpoints are also an **attack surface**. Admin operations, metrics, and internal API docs must never accidentally become public resources merely because they live inside the same REST application or succeed on `localhost`. Protect them simultaneously across **network, identity, authorization, exposure config, and deployment testing**.

## 1. Realistic Scenario and Objectives

An `orders-api` service exposes a business API:

```http
GET /v1/orders/ord-1001 HTTP/1.1
Host: api.example.test
Authorization: Bearer <user-access-token>
Accept: application/json
```

The exact same JVM may also serve operational endpoints:

```text
/actuator/health
/actuator/prometheus
/actuator/env
/actuator/loggers
/actuator/heapdump
/v3/api-docs
/swagger-ui/index.html
/internal/admin/cache/evictions
```

If the gateway forwards `/**` to the application without dedicated policies, outsiders can discover admin URLs, harvest service/route names, inspect metric labels, view configuration, or tamper with caches and log levels. Some endpoints leak only **metadata**, while others directly expose **secrets, user data, JVM resources, or application state**.

After this lesson, learners can:

1. Classify business APIs, health/probes, metrics, OpenAPI/Swagger UI docs, and admin endpoints by risk.
2. Design defense-in-depth controls: exposure allowlists, separate listeners/ports, routing/gateways, NetworkPolicies/firewalls, mTLS/OAuth2, authorization, and auditing.
3. Configure Spring Boot Actuator, Spring Security, and API docs per environment without mistaking a separate port for "already secure".
4. Return proper HTTP statuses for health, authentication, authorization, and overload; prevent internal leaks in error bodies, metrics, or OpenAPI.
5. Test from **outside the cluster**, **inside the cluster**, **monitoring pods**, and **admin accounts** to prove boundaries actually hold.

## 2. Inventory: Who Does Each Endpoint Serve?

Before writing configs, catalog the entire HTTP surface the application can expose.

| Group | Example | Valid consumer | Risk level and policy |
|---|---|---|---|
| Business API | `/v1/orders/**` | Authenticated, resource-authorized clients | Controlled public route, OAuth2/JWT or suitable auth, object-level authorization. |
| Liveness | `/livez` or `/actuator/health/liveness` | Authorized kubelets/load balancers | Return minimal status only, leak no internal subsystems. |
| Readiness | `/readyz` or `/actuator/health/readiness` | Kubelets/traffic controllers | Signals traffic readiness; no secrets or tenant details. |
| Metrics | `/actuator/prometheus` | Identified Prometheus/observability agents | Internal only; restrict scrapers, label data, and scrape cost. |
| Info | `/actuator/info` | Policy-dependent: monitoring/support | Exclude sensitive build metadata, commit URLs/private configs. |
| Diagnostics | `/actuator/env`, `/actuator/configprops`, `/actuator/beans`, `/actuator/mappings`, `/actuator/loggers` | Explicitly authorized SREs | **Never expose by default**; enable temporarily under strict controls if truly needed. |
| Memory/debug | `/actuator/heapdump`, `/actuator/threaddump`, `/actuator/logfile` | Approved special investigations | High risk: heaps can hold tokens/PII; restrict access, lifetime, storage. |
| OpenAPI spec | `/v3/api-docs`, `/v3/api-docs.yaml` | API authors, SDK builds, authorized reviewers | If internal-only, never publish externally; specs can reveal unreleased APIs/roles. |
| Swagger UI | `/swagger-ui/**`, `/swagger-ui.html` | SSO-authenticated developers/testers | Require SSO + internal network; never paste production tokens casually into browsers. |
| Business admin | `/internal/admin/**` | Narrowly scoped staff/automation | Strong authN, action-level authZ, auditing, approvals/rate limits where needed. |

**Exposure is not authorization.** When only health and Prometheus are needed, the right config is **not registering/not publishing** dangerous Actuator endpoints at all—then also restricting network access and authenticating allowed callers. "Basic Auth on everything" is a coarse policy that is hard to audit and risks credential leaks.

### 2.1. Classify by Risk Rather Than URL Names

Key threats:

- **Reconnaissance:** OpenAPI, mappings, beans, or version info help attackers enumerate routes and dependencies.
- **Information disclosure:** `env`/`configprops`/`heapdump`/logs can expose secrets, tokens, connection strings, or PII even with masking.
- **Operational disruption:** changing `loggers`, invoking shutdown if enabled, flushing caches, or triggering heavy jobs.
- **Resource consumption:** aggressive metric scraping, large heap dumps, excessive admin jobs, concurrent diagnostics.
- **Cross-tenant leaks:** metric labels/logs or admin endpoints exposing IDs or activity from other tenants.
- **Credential misuse:** Prometheus service account sharing admin privileges or tokens logged in plaintext.

Therefore, protect more than just `POST` routes. Even a read-only `GET` can leak secrets or trigger dangerous load.

## 3. Isolation Architecture: Multiple Layers and Accurate Trust Points

Reference architecture:

```mermaid
flowchart LR
    U[Public clients] --> GW[Public API gateway / ingress]
    GW -->|8080 /v1/**| APP[orders-api application]
    K[Kubelet probes] -->|8080 /livez, /readyz| APP
    M[Monitoring namespace] -->|9090 /actuator/prometheus| MGMT[Management listener]
    S[SRE / approved automation] -->|SSO + mTLS / private gateway| MGMT
    D[Internal developer] -->|SSO / internal docs host| DOCS[Internal docs deployment]
    APP --- MGMT
    APP --> DB[(Database)]
```

**Defense layers:**

1. **Minimal app exposure:** enable only health/info/prometheus when needed; turn off risky diagnostics. Turn off Swagger/OpenAPI in public production deployments when internal-only.
2. **Separate addresses/ports/paths:** dedicated management listener port, or separate internal deployment/host. Partitioning clarifies firewalls and routing, yet **is not authorization by itself**.
3. **Network isolation:** Ingress/Services/Load Balancers export only public routes; NetworkPolicies/firewalls permit management ports only from required sources, default-deny where suitable.
4. **Identity:** Prometheus/agents and SREs authenticate with distinct service/user identities. Protect flows with TLS/mTLS, OIDC/OAuth2, or trusted gateway auth.
5. **Authorization:** reading metrics differs from mutating loggers or evicting caches; least privilege, checking methods/actions and resources.
6. **Audit and monitoring:** detect both successful admin calls and unauthorized attempts without logging raw bearer tokens.

### 3.1. "Port 9090" Is Route Organization, Not Security

Deployment example:

```text
0.0.0.0:8080  -> /v1/**
0.0.0.0:9090  -> /actuator/**
```

If 9090 is still exposed via a NodePort, LoadBalancer, or wildcard ingress, outsiders can hit it directly. Even inside the same cluster, cross-pod access must be governed by NetworkPolicies/service mesh. A Kubernetes `containerPort: 9090` does **not** publish the port to the Internet by itself, yet a `Service`, `Ingress`, `Gateway`, host networking, or firewall rule can.

**Binding `127.0.0.1`:** restricts access to processes sharing the pod's network namespace; handy for co-located sidecars/agents or controlled proxies. However, if Prometheus runs in a **different pod** scraping Pod IP:9090 directly, loopback-bound listeners become **unreachable**. Never copy `management.server.address: 127.0.0.1` without confirming topology.

### 3.2. Never Treat CORS as a Security Boundary

CORS is a browser policy restricting JavaScript from reading cross-origin responses; `curl`, bots, and servers ignore browser CORS enforcement. Hiding Swagger UI in a frontend or tweaking `Access-Control-Allow-Origin` **does not protect** `/actuator/**`. Operational endpoints require server-side network, identity, and authorization enforcement.

### 3.3. Obscure DNS Names and Paths Are Not Security Either

Hosts like `ops-very-secret.example.test`, paths like `/internal/hidden/metrics`, or wiki-only URLs **do not replace** authentication and network isolation. Scanners, logs, source maps, proxy histories, or leaked configs reveal paths easily. URL paths are routing contracts, not secrets.

## 4. Spring Boot Actuator: Expose Little, Closed by Default

In Spring Boot 3 / Java 17+, add Actuator and the Prometheus registry only if Prometheus scraping is actually required:

```kotlin
// build.gradle.kts - illustrative dependencies aligned with Spring Boot BOM
dependencies {
    implementation("org.springframework.boot:spring-boot-starter-actuator")
    runtimeOnly("io.micrometer:micrometer-registry-prometheus")
}
```

Adding dependencies alone does not expose every management endpoint over HTTP. Actuator separates **available/enabled endpoints** from **web-exposed endpoints**. Policies must govern both.

### 4.1. Production Config with Dedicated Management Port

```yaml
# application-production.yml
server:
  port: 8080

management:
  server:
    port: 9090
  endpoints:
    web:
      base-path: /actuator
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
      probes:
        enabled: true
        add-additional-paths: true

springdoc:
  api-docs:
    enabled: false
  swagger-ui:
    enabled: false
```

**Reading every line accurately:**

- Port `8080` serves the business API, while `9090` serves the separate management web context.
- `include: health,info,prometheus` is a minimal illustrative list; **never** reflexively use `include: "*"` in production. Omit `info` if unnecessary.
- `show-details: never` and `show-components: never` prevent health responses from turning into infrastructure maps. You may restrict details to authorized principals via policy while keeping private networking.
- `probes.enabled: true` creates liveness/readiness health groups. `add-additional-paths: true` exposes `/livez` and `/readyz` on the **main application port**, catching cases where the management port is healthy while the API port stops accepting traffic.
- `springdoc.api-docs.enabled: false` and `springdoc.swagger-ui.enabled: false` disable springdoc-openapi routes; they **will not** disable docs if the project uses another library or custom routes. Verify in built/deployed environments.

**Specific warning:** A separate management port does not guarantee that `SecurityFilterChain` beans in the application context apply as expected to the management context. Verify security rules inside the **actual context serving 9090**, and test via HTTP across network zones. Never infer 9090 requires JWTs solely because the app API has a JWT filter.

### 4.2. Health, Liveness, and Readiness Mean Different Things

| Endpoint | Should reflect | Should not do |
|---|---|---|
| **Liveness** | JVM/app can continue executing. | Depend on DB/Redis/partners such that transient outages trigger cluster-wide restarts. |
| **Readiness** | Instance can accept application traffic right now. | Report `UP` merely because the management listener is alive while the API port is down. |
| **Diagnostic health** | Dependency/group status for SREs. | Leak component names, hostnames, versions, and exceptions publicly. |

Typical health group response:

```http
GET /readyz HTTP/1.1
Host: api.example.test
```

```http
HTTP/1.1 200 OK
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"UP"}
```

When unready, Actuator returns:

```http
HTTP/1.1 503 Service Unavailable
Content-Type: application/vnd.spring-boot.actuator.v3+json

{"status":"OUT_OF_SERVICE"}
```

**Note:** Spring Boot supplies liveness/readiness state indicators; readiness **does not automatically probe every DB/downstream**. If a missing critical dependency requires pulling traffic, configure health groups/availability state explicitly while avoiding turning shared outages into liveness failures. Verify orchestrator policies and real probe responses in tests.

`/actuator/health`, `/actuator/health/liveness`, and `/actuator/health/readiness` on the management port can assist internal diagnostics. For Kubernetes probes, point to `/livez`/`/readyz` on the application port when additional paths are enabled so probes verify the real traffic server.

### 4.3. Never Expose Diagnostics for Debugging Convenience

Sensitive endpoints:

| Endpoint | Real risk | Policy |
|---|---|---|
| `/actuator/env`, `/actuator/configprops` | Config values, metadata, and occasionally secrets if sanitization/config slips. | Never expose by default; enable briefly under incident procedures. |
| `/actuator/heapdump` | Heap can contain tokens, passwords, PII, request/session objects. | Never allow free downloads; use privileged diagnostics with secure storage. |
| `/actuator/threaddump` | Stacks, class names, code layout, runtime state. | High privileges, restricted access/retention. |
| `/actuator/loggers` | Can alter log levels, spike log volume, or inadvertently leak data. | Never expose by default; if mutations are needed, enforce action authZ and audits. |
| `/actuator/mappings`/`beans` | Reveals routes and implementation details. | Never public. |
| `/actuator/logfile` | Log contents can contain sensitive data. | Never expose over public HTTP. |
| `/actuator/shutdown` | Halts the service when enabled. | Keep disabled in normal environments. |

Actuator's value-masking sanitizer is a **supporting layer**, not a guarantee every secret is stripped. Even when `/actuator/env` masks values with `******`, property names, prefixes, config sources, and runtime structures remain valuable intelligence for attackers.

## 5. Spring Security: Right Permissions Per Endpoint

### 5.1. Authorization Matrix

Example access rules:

| Caller | Minimal health | Prometheus | Admin API | OpenAPI/Swagger UI |
|---|---|---|---|---|
| Unauthenticated Internet | Only essential probe paths if any; ideally never expose management | Deny | Deny | Deny if internal docs |
| Kubernetes probes | Permitted on `/livez`, `/readyz` | No | No | No |
| Monitoring service identity | Optional | `SCOPE_metrics.read` | No | No |
| SRE ops identity | Optional | Per role | `SCOPE_ops.admin` or narrower per-op scopes | May read docs per role |
| SSO-authenticated developer | Per policy | Typically no | No | `ROLE_DOCS_VIEWER` / equivalent policy |
| Business client | Not by default | No | No | No if docs are internal |

For JWTs, the resource server must still validate **signature/JWKS, issuer, audience, expiration, and scopes**. Having `SCOPE_ops.admin` in JSON claims is worthless unless signed by a trusted issuer for the right API audience. With mTLS/service mesh, bind certificate identities/SPIFFE IDs to allowed roles rather than trusting client-forgeable `X-User` headers.

**Rule:** `metrics.read` grants only read access to metrics—never permission to alter log levels, evict caches, or download heap dumps. State-changing admin endpoints need stronger permissions than read-only health checks.

### 5.2. SecurityFilterChain Example for Single-Context Deployments

The example below applies when **Actuator and the app share the same Servlet web context** (no separate management port), or after confirming the chain is active in the context serving the endpoint. It is a **policy reference**, not proof that port 9090 from Section 4 is secured.

```java
package example.orders.security;

import org.springframework.boot.actuate.autoconfigure.security.servlet.EndpointRequest;
import org.springframework.boot.actuate.health.HealthEndpoint;
import org.springframework.context.annotation.Bean;
import org.springframework.context.annotation.Configuration;
import org.springframework.core.annotation.Order;
import org.springframework.http.HttpMethod;
import org.springframework.security.config.Customizer;
import org.springframework.security.config.annotation.method.configuration.EnableMethodSecurity;
import org.springframework.security.config.annotation.web.builders.HttpSecurity;
import org.springframework.security.config.annotation.web.configurers.AbstractHttpConfigurer;
import org.springframework.security.config.http.SessionCreationPolicy;
import org.springframework.security.web.SecurityFilterChain;

@Configuration
@EnableMethodSecurity
public class ApiSecurity {

    @Bean
    @Order(1)
    SecurityFilterChain actuator(HttpSecurity http) throws Exception {
        return http
            .securityMatcher(EndpointRequest.toAnyEndpoint())
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(EndpointRequest.to(HealthEndpoint.class))
                    .permitAll()
                .requestMatchers(EndpointRequest.to("prometheus"))
                    .hasAuthority("SCOPE_metrics.read")
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()))
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .build();
    }

    @Bean
    @Order(2)
    SecurityFilterChain restrictedRoutes(HttpSecurity http) throws Exception {
        return http
            .securityMatcher("/internal/admin/**", "/v3/api-docs",
                "/v3/api-docs.yaml", "/v3/api-docs/**",
                "/swagger-ui", "/swagger-ui/**", "/swagger-ui.html")
            .authorizeHttpRequests(auth -> auth
                .requestMatchers("/internal/admin/**")
                    .hasAuthority("SCOPE_ops.admin")
                // Production serves no docs from public app deployments.
                .anyRequest().denyAll())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()))
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .build();
    }

    @Bean
    @Order(3)
    SecurityFilterChain businessApi(HttpSecurity http) throws Exception {
        return http
            .authorizeHttpRequests(auth -> auth
                .requestMatchers(HttpMethod.GET, "/v1/public-info")
                    .permitAll()
                .anyRequest().authenticated())
            .oauth2ResourceServer(oauth -> oauth.jwt(
                Customizer.withDefaults()))
            .csrf(AbstractHttpConfigurer::disable)
            .sessionManagement(session -> session.sessionCreationPolicy(
                SessionCreationPolicy.STATELESS))
            .build();
    }
}
```

**Reading this accurately:**

- `EndpointRequest.toAnyEndpoint()` matches only Actuator endpoints in the Spring context; test against the **real listener/context** and router. With a separate management port, check management security configuration, handlers, and active filter chains.
- `HealthEndpoint` uses `permitAll()` so probes work, which is safe only when health details/components are hidden and public ingress does not expose unwanted paths. For dedicated liveness/readiness paths, apply tight network/route limits.
- `prometheus` requires `SCOPE_metrics.read`—fitting a monitoring identity with Bearer tokens. If Prometheus uses mTLS/mesh instead of JWTs, align security config with that auth mechanism.
- `restrictedRoutes` explicitly matches `/v3/api-docs`, `/v3/api-docs.yaml`, grouped docs/configs, Swagger UI, and admin paths. Matching only `/v3/api-docs/**` **misses** sibling URL `/v3/api-docs.yaml`; if the default chain permits authenticated users, that creates a bypass. In production, **disabling docs routes via config** matters even more than returning 403.
- `businessApi` guards business routes, yet services still need object-level authorization; a JWT scope does not authorize reading another tenant's orders.
- `csrf.disable()` here applies to a **stateless Bearer-token** resource server without browser cookies/sessions. If an admin UI uses cookies or SSO sessions, enforce CSRF protection and a separate session security chain; never blindly copy `csrf.disable()`.
- `oauth2ResourceServer().jwt()` also needs a `JwtDecoder` and issuer/audience validators matching your identity provider; Spring Security does not automatically enforce custom audience rules unless configured.

**Important for Swagger UI:** A browser opening a page via top-level navigation does not attach Bearer tokens to HTML/JS asset requests. An internal docs UI requires a **dedicated SSO/browser session flow**, typically behind an internal proxy with OIDC login, group-based authorization, proper CSRF/session/cookies, and deny-by-default. Never just swap `denyAll()` for `hasAuthority("SCOPE_docs.read")` expecting browsers to send JWTs automatically.

### 5.3. Custom Application Admin Endpoints

Example state-changing `POST /internal/admin/cache/evictions`:

```http
POST /internal/admin/cache/evictions HTTP/1.1
Authorization: Bearer <ops-access-token>
Content-Type: application/json
Idempotency-Key: <operation-id>

{"cacheName":"order-summary","dryRun":true}
```

Mandatory controls:

1. Use **POST** for state mutations, never GET where crawlers, link previews, or monitors might trigger actions inadvertently.
2. Check `SCOPE_ops.admin` **plus** permission on the target cache/tenant/environment; a broad scope is insufficient when admin actions span tenants.
3. Allowlist `cacheName` and actions, bounding count/cost; never let callers pass arbitrary class/command/script names.
4. Support `dryRun` for risky operations; destructive actions may require approval/two-person rules per policy.
5. Enforce idempotency/correlation/audits: who ran it, purpose, target object, outcome; never log raw tokens or sensitive payload data.
6. If operations use SSO and browser cookies, protect against CSRF. For service-to-service Bearer/mTLS, preserve matching controls.
7. Apply rate limits/bulkheads and deadlines so an admin action cannot bring down the system.

Defense-in-depth at the method level with Spring Security method security:

```java
package example.orders.admin;

import org.springframework.security.access.prepost.PreAuthorize;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/internal/admin")
public class CacheAdminController {
    private final CacheEvictionService service;

    public CacheAdminController(CacheEvictionService service) {
        this.service = service;
    }

    @PreAuthorize("hasAuthority('SCOPE_ops.admin')")
    @PostMapping("/cache/evictions")
    public EvictionReceipt evict(@RequestBody EvictionRequest request) {
        return service.validateAuthorizeAuditAndExecute(request);
    }
}
```

`CacheEvictionService`, `EvictionRequest`, and `EvictionReceipt` are domain classes to implement. `@PreAuthorize` requires `@EnableMethodSecurity` in active config; the annotation does nothing without it. The service must still enforce real business policies, tenant/resource checks, and audits rather than relying solely on the annotation.

## 6. OpenAPI Docs and Swagger UI: Decouple Publishing from Deployment

A REST API can use OpenAPI contracts for client generation, breaking-change reviews, and contract tests **without** exposing `/v3/api-docs` to the Internet.

### 6.1. Three Ways to Distribute Docs

| Approach | Best fit | Requirements |
|---|---|---|
| **Static CI artifact** (versioned `openapi.yaml`) | Internal SDK generation, code review, contract tests | Stored in RBAC-protected repo/artifact registry; diffed/versioned per commit. |
| **Internal documentation portal** | Logged-in developers / self-service | SSO, group-based authorization, access logs, zero real secrets/examples. |
| **Runtime-generated spec endpoint** | Staging, dev, or dedicated internal debug envs | Blocked by network + identity; disabled on public production deployments. |

If serving runtime OpenAPI and Swagger UI inside an isolated internal environment is required, enable:

```yaml
# application-docs-internal.yml (internal deployment only)
springdoc:
  api-docs:
    enabled: true
  swagger-ui:
    enabled: true
```

This **only turns the feature on**; it does not configure SSO, firewalls, or safe CORS. **If you reuse production `ApiSecurity` from Section 5, `denyAll()` still blocks docs even with springdoc enabled**: internal docs deployments need a dedicated OIDC/session security chain (or an SSO proxy protecting origin traffic), rather than deleting `denyAll()` without real access control. Protect behind an internal gateway/proxy with OIDC sessions or browser-compatible auth. Ensure the UI never defaults to hitting production hosts with sensitive tokens or unintended admin endpoints.

### 6.2. What Can OpenAPI Leak?

- Unreleased endpoints such as `/internal/admin/**`, `/debug/**`, or webhook handlers.
- Internal request/response fields: customer IDs, error codes, feature flags.
- OAuth scopes, authorization schemas, dependency names, hosts, and environment URLs.
- Example values containing real emails/addresses/tokens if left unscrubbed.
- Generated HTML/JS docs or `Try it out` increasing browser/cookie/CORS exposure.

Maintain separate **public specs** and **internal specs** as needed, filtering operations, servers, examples, and extensions; never just hide UI links while leaving `/v3/api-docs` public. When a public API intentionally publishes official OpenAPI docs, review their contents carefully and secure the **implementation** rather than treating schema hiding as primary security.

### 6.3. Governing "Try It Out"

Swagger UI dispatches browser requests subject to SOP/CORS, CSP, cookies/SameSite, and CSRF just like any SPA. Never add wildcard CORS across the whole API merely to make a demo work. Use test environments, restricted accounts/scopes, never store production access tokens in local storage, and verify users hold permission for executed operations.

## 7. Metrics: Operational Data Also Has Sensitivity and Cost

The Prometheus endpoint typically returns text exposition format:

```http
GET /actuator/prometheus HTTP/1.1
Host: metrics.internal.example.test
Authorization: Bearer <metrics-token>
```

**Illustrative** output:

```text
http_server_requests_seconds_count{method="GET",uri="/v1/orders/{id}",status="200"} 8240
http_server_requests_seconds_count{method="POST",uri="/v1/orders",status="503"} 29
hikaricp_connections_active{pool="HikariPool-1"} 12
```

Metrics are essential yet can reveal endpoint names, payment volumes, connection counts, workloads, tenants, or business timing. Pair access control with **data minimization**:

- Never use `orderId`, `userId`, email, bearer tokens, full paths with IDs, or arbitrary `tenantId` as labels.
- Use route templates `/v1/orders/{id}` instead of `/v1/orders/ord-1001`; bound status/error codes; never put exception messages in labels.
- Never let a metrics endpoint query DBs or external APIs on every scrape; expose pre-aggregated counters/gauges/histograms with bounded cost.
- Cap series cardinality, retention, scrape intervals, and total volume within system capacity.
- Scrape over an internal endpoint secured by mTLS or a **monitoring identity** Bearer token, never a shared admin token.
- When using Prometheus service discovery, keep scrape credentials in infrastructure secret managers rather than public ConfigMaps or docs.

**Never enforce authentication only at a reverse proxy while Pod IP:9090 remains directly reachable** by untrusted cluster workloads. Add mTLS/service mesh, network policies, and listener/agent auth to eliminate proxy bypass paths.

## 8. Kubernetes: Export Only Public Ports, Restrict Sources to Management

### 8.1. Service and Ports

Suppose the pod uses application port 8080 and management port 9090. The public `Service` declares only 8080:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: orders-api
  namespace: shop
spec:
  selector:
    app: orders-api
  ports:
    - name: http
      port: 80
      targetPort: 8080
  type: ClusterIP
```

`ClusterIP` does not expose traffic to the Internet automatically; Ingress/Gateway selects public routes explicitly. **Never add the management port to the public Service/Ingress** out of habit. Monitoring can scrape Pod IP:9090 via authorized service discovery, or a dedicated private monitoring Service with extra network/mTLS controls. `containerPort` in a Deployment is metadata only, not a firewall rule.

### 8.2. NetworkPolicy Example

A NetworkPolicy applies to **Pods**; this example permits ingress on 8080 from the ingress controller in `ingress-system`, and on 9090 from Prometheus in `monitoring`:

```yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: orders-api-ingress-policy
  namespace: shop
spec:
  podSelector:
    matchLabels:
      app: orders-api
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ingress-system
          podSelector:
            matchLabels:
              app: ingress-controller
      ports:
        - protocol: TCP
          port: 8080
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: monitoring
          podSelector:
            matchLabels:
              app.kubernetes.io/name: prometheus
      ports:
        - protocol: TCP
          port: 9090
```

**Conditions and limitations to understand:**

- Namespace/pod labels must match your real cluster; names/labels above are examples. Mismatched labels break scraping or block app traffic.
- Kubernetes NetworkPolicies are **additive**: another policy allowing all traffic leaves 9090 reachable. Audit the **union of all policies** selecting the pod, not just one file.
- A CNI/network plugin must actually enforce NetworkPolicies; enforcement varies across clusters. Host networking, node traffic, and service meshes/proxies have specific behaviors; verify with test pods across namespaces.
- Pod/namespace labels and service accounts must be protected by RBAC/admission policies; labels are not cryptographic identities.
- This policy governs ingress; egress, API server access, DNS, node-to-pod health probes, Pod port-forwarding, and sidecars require separate evaluation.
- **Kubelet probes** target Pod IPs per cluster networking; if policies or CNIs affect node-to-pod traffic, verify liveness/readiness still work. This example puts `/livez`/`/readyz` on the application port so kubelet does not need broad access to the management port.

### 8.3. Liveness/Readiness on the Application Port

With `management.endpoint.health.probes.add-additional-paths: true`, the Deployment probes the main port:

```yaml
# Excerpt from spec.containers[] in Deployment
ports:
  - name: http
    containerPort: 8080
  - name: management
    containerPort: 9090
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
  failureThreshold: 2
```

Tune probe settings to startup time and readiness behavior. For slow-starting services, add `startupProbe` to avoid premature liveness kills during JVM warmup. Never put transient DB checks in liveness where DB blips cause mass restarts. **Readiness is a routing signal**, not an authentication mechanism.

### 8.4. Controlled Administrative Access

SREs debugging `/actuator/health` on 9090 should use governed paths:

- Private SRE gateway with SSO, mTLS, RBAC, and audit logging.
- Authenticated agent/sidecar exporting minimal telemetry via collectors.
- Emergency `kubectl port-forward`, **strictly under Kubernetes RBAC and incident logging**.

`kubectl port-forward` does not secure management endpoints if everyone holds `pods/portforward` permission. Control it under Kubernetes API RBAC alongside secret-read, exec, and pod-log permissions. Never bind port-forward carelessly to `0.0.0.0`.

## 9. HTTP Contract for Operational Endpoints

### 9.1. Statuses Should Reflect Actual State

| Scenario | Typically appropriate status | Notes |
|---|---|---|
| Liveness health `UP` | `200 OK` | Return minimal required status only. |
| Readiness `DOWN/OUT_OF_SERVICE` | `503 Service Unavailable` | Kubelet stops sending traffic per probe config. |
| Missing credentials on auth-protected endpoint | `401 Unauthorized` | For Bearer, include `WWW-Authenticate` per security framework. |
| Authenticated caller missing authority | `403 Forbidden` | Never echo others' sensitive scopes/claims. |
| Unexposed/non-existent endpoint | `404 Not Found` or security-layer rejection before routing | Do not assume "404 proves the endpoint does not exist". |
| Invalid admin request body/operation | `400 Bad Request`/`422 Unprocessable Content` | Contract validation, zero partial execution. |
| Admin action state conflict | `409 Conflict` | Clear idempotency/concurrency semantics. |
| Admin/metrics quota exceeded | `429 Too Many Requests` | Caller backs off, avoid retry storms. |
| Cluster capacity exhausted | `503 Service Unavailable` | May emit `Retry-After` where appropriate. |

Example `403` for metrics:

```http
HTTP/1.1 403 Forbidden
Content-Type: application/problem+json
Cache-Control: no-store

{
  "type": "https://api.example.test/problems/forbidden",
  "title": "Forbidden to access this endpoint",
  "status": 403
}
```

Never return stack traces or restricted config/bean names in error bodies. For public/minimal `health`, keep bodies short and stable; unlike business payloads, `health` is consumed by kubelets relying on HTTP status codes and simple JSON.

### 9.2. HEAD/OPTIONS and Bypass Paths

Test GET, HEAD, OPTIONS, and unexpected methods to ensure gateways/security routes leave no bypasses:

- `GET /actuator/prometheus` requires metrics permission.
- `HEAD /actuator/prometheus` must not leak headers or statuses reflecting privileged data outside policy.
- `POST /actuator/loggers/...` fails when unexposed, even from unauthorized internal pods.
- Path variants (`//`, encoded slashes, trailing slashes, uppercase, reverse-proxy rewrites) must normalize/deny safely; never protect one URL pattern while the proxy forwards another.
- Ensure distinct management base paths never accidentally match a public `/**` wildcard route.

Returning 404 can hide unexposed routes, yet never rely on "hiding endpoints with 404" instead of authentication. What matters is that **callers cannot read restricted data or perform unauthorized actions**.

## 10. Verifying Across Network Zones: Localhost Alone Is Not Enough

A local test:

```bash
curl -i http://localhost:9090/actuator/prometheus
```

only confirms the endpoint responds from localhost. It **does not** prove the outside world cannot reach 9090, or that unrelated cluster pods cannot read metrics.

### 10.1. Deployment Test Matrix

| Source / identity | URL / action | Expected outcome |
|---|---|---|
| Anonymous Internet | `https://api.example.test/v1/orders` | Requires auth or follows API contract. |
| Anonymous Internet | `https://api.example.test/actuator/prometheus` | **Unreachable** via public gateway. |
| Anonymous Internet | `https://api.example.test/v3/api-docs` | Internal docs never published in production. |
| Anonymous Internet | `https://api.example.test/swagger-ui/index.html` | Internal UI never published. |
| Non-monitoring cluster pod | `http://orders-pod:9090/actuator/prometheus` | Denied by network policy/mTLS/auth. |
| Authorized monitoring pod | `http://orders-pod:9090/actuator/prometheus` | Succeeds per scrape policy with valid metrics. |
| Monitoring pod lacking identity | `GET /actuator/prometheus` | `401`/`403` at auth layer if network permits, or blocked at network. |
| Kubelet probe | `GET /livez` on 8080 | `200` when live, no component details leaked. |
| Kubelet probe | `GET /readyz` on 8080 | `200` when ready; `503` when unable to serve traffic per policy. |
| SSO-authenticated developer | Internal docs host | Views scoped docs, zero real secrets/examples. |
| Normal business user | `POST /internal/admin/cache/evictions` | `403` or network-blocked beforehand. |
| SRE with valid admin scope | `POST /internal/admin/cache/evictions` | Executes per validation/approval and logs audit. |
| SRE with metrics scope, no admin | Change loggers or evict cache | Denied. |
| Authenticated caller | `/actuator/env`, `/actuator/heapdump` | Unexposed; remains unreadable. |

**Test both internal and public paths.** An `HTTP 404` at public ingress might only mean the gateway omitted the route; Pod IP:9090 must still be tested directly. Conversely, a 401/403 from the app only proves auth on that path, not the absence of another Service/NodePort bypass.

### 10.2. Spring MockMvc Test Example — Single-Context Deployments

For the `SecurityFilterChain` in Section 5 and a **test deployment without a separate management port**, use Spring Boot Test + Spring Security Test:

```java
package example.orders.security;

import static org.springframework.security.test.web.servlet.request.SecurityMockMvcRequestPostProcessors.jwt;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.*;

import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.MediaType;
import org.springframework.security.core.authority.SimpleGrantedAuthority;
import org.springframework.test.web.servlet.MockMvc;

@SpringBootTest(properties = {
    "management.endpoints.web.exposure.include=health,info,prometheus",
    "springdoc.api-docs.enabled=false",
    "springdoc.swagger-ui.enabled=false"
})
@AutoConfigureMockMvc
class ManagementSecurityTest {
    @Autowired MockMvc mvc;

    @Test
    void minimalHealthIsReadable() throws Exception {
        mvc.perform(get("/actuator/health"))
           .andExpect(status().isOk())
           .andExpect(jsonPath("$.status").exists())
           .andExpect(jsonPath("$.components").doesNotExist());
    }

    @Test
    void metricsNeedMonitoringScope() throws Exception {
        mvc.perform(get("/actuator/prometheus"))
           .andExpect(status().isUnauthorized());

        mvc.perform(get("/actuator/prometheus")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_metrics.read"))))
           .andExpect(status().isOk());
    }

    @Test
    void scopeForMetricsCannotExecuteAdminOperation() throws Exception {
        mvc.perform(post("/internal/admin/cache/evictions")
                .contentType(MediaType.APPLICATION_JSON)
                .content("{\"cacheName\":\"order-summary\",\"dryRun\":true}")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_metrics.read"))))
           .andExpect(status().isForbidden());
    }

    @Test
    void internalDocsAreNotAccessible() throws Exception {
        mvc.perform(get("/v3/api-docs")
                .with(jwt().authorities(
                    new SimpleGrantedAuthority("SCOPE_metrics.read"))))
           .andExpect(status().isForbidden());
    }
}
```

**Verify test scope:** this `MockMvc` test checks security matchers inside the Servlet context, requiring the Micrometer Prometheus registry and a valid JWT decoder config for context startup. The admin POST test here only proves **monitoring scope is denied**; add dedicated tests for `ops.admin` with safe domain fixtures, input validation, and auditing. If production runs with `management.server.port: 9090`, run real HTTP integration tests starting both listeners; `MockMvc` on the application context does not verify management-listener security.

`spring-security-test`'s `jwt()` mocks an Authentication, **without verifying real JWT signatures/issuers/audiences**. Token validation tests must exercise the real decoder or controlled JWKS/introspection stubs; never let mocked scopes replace full auth verification.

**Spring Security matcher caution:** In apps with multiple filter chains, an overly broad matcher or wrong `@Order` can send management URLs to the default chain. This test is one layer; also verify at runtime that every endpoint traverses the **intended chain and role**.

### 10.3. Verifying Real Deployments

From an authorized external vantage point:

```bash
# Public API serves business routes only, never internal routes.
curl -i https://api.example.test/actuator/prometheus
curl -i https://api.example.test/v3/api-docs
curl -i https://api.example.test/swagger-ui/index.html
```

From an authenticated monitoring pod:

```bash
# Illustrative only; DNS, TLS, and token handling must match real deployment
# without echoing tokens into shell history.
curl -i \
  -H "Authorization: Bearer <monitoring-test-token>" \
  https://metrics.internal.example.test/actuator/prometheus
```

When probing Pod IP/services directly, use authorized diagnostic channels and verify real network policies. Never pass `curl -k` to ignore TLS errors and claim access works; disabling certificate verification invalidates production parity.

### 10.4. Automated Regression Checks

Include in deployment pipelines:

1. Config checks: exact Actuator exposure allowlists, docs profile, Service/Ingress rules, and security chains.
2. Static YAML/Kubernetes policy checks: no public Service/Ingress on 9090, no `env`/`heapdump`/`shutdown` exposed.
3. Build HTTP tests: minimal health, metrics auth, admin scopes, docs disabled, JWT audience validation.
4. Staging network tests: from Internet, random pod, monitoring pod, and admin gateway.
5. Dynamic scans/binary config checks: hunt for unexpected endpoints and proxy path-normalization bypasses.
6. Rollout traffic comparisons: public 404/403/401 counts, scrape errors, readiness 503s, auth audits.
7. Rollback readiness if probes fail or metrics leak publicly; fix immediately rather than waiting for an incident.

## 11. Observability and Unauthorized Access Response

Emit structured security events:

```json
{
  "event.name": "management.access.denied",
  "service.name": "orders-api",
  "http.route": "/actuator/prometheus",
  "http.request.method": "GET",
  "http.response.status_code": 403,
  "principal.class": "application-client",
  "reason": "missing_scope",
  "request.id": "req-24e5"
}
```

Never log raw tokens, client secrets, cookies, PII-containing debug filenames, or admin request bodies. Successful admin actions require clear **who/what/when/where/outcome** audits with tenant/resource and approval IDs; audit logs need stricter integrity/retention/access controls than routine debug logs.

Metrics/signals to monitor:

- `401`/`403`/`404` counts on admin/management/docs routes, grouped by low-cardinality route template.
- `2xx` counts on sensitive endpoints, alerting outside maintenance windows.
- Scrape success, scrape duration, missing targets, cardinality, and collector ingestion lag.
- Liveness/readiness probe flips, restart counts, 503 readiness loops.
- Pipeline changes to Actuator exposure, docs profiles, NetworkPolicies, Services/Ingresses, and JWT/SSO policies.
- Frequency, approvers, TTLs, and cleanup of temporary diagnostic activations.

If metrics become publicly accessible, treat it as a configuration incident: close the network path first, assess what data could have been scraped, rotate potentially exposed credentials, preserve logs/audits, and add regression tests. **Never** merely rename the path to something obscure.

## 12. Deployment and Incident Runbooks

### 12.1. Pre-Deploy

- Inventory every URL exposed by Actuator, springdoc, frameworks, custom controllers, gateways, and debug tools.
- Classify each endpoint as public/internal/privileged, authorized callers, methods, HTTP statuses, and data sensitivity.
- Enable minimal exposure allowlists and disable internal docs on public production deployments.
- Audit listeners/ports, DNS, Services/Ingresses/Gateways/NodePorts/LoadBalancers, network policies, and service meshes; verify path rewrites.
- Apply OAuth2/mTLS/SSO per client type; check issuer/audience/scopes and tenant/resource authorization.
- Configure liveness/readiness boundaries accurately and probe the real traffic-receiving app port.
- Verify logs/metric labels exclude secrets/PII; store scrape credentials in secret managers.
- Run tests across network zones, never stopping at `curl localhost`.

### 12.2. Post-Deploy

- Verify business APIs work while management routes are unreachable via public ingress.
- Monitoring scrapes return `200` with proper identity and network path; unauthorized callers are blocked or receive 401/403.
- Internal docs require SSO and block anonymous callers; production exposes no docs.
- SREs can perform authorized actions with complete audits, while unprivileged callers cannot mutate state.
- Readiness reflects serving ability on the main app listener without DB-outage restart loops.
- Alert/roll back if unexpected internal ports or routes surface.

### 12.3. If Readiness Continuously Returns 503

Investigate in order:

1. Is `/readyz` targeting port 8080 with additional paths enabled?
2. Is the app starting up, draining/shutting down, or in `OUT_OF_SERVICE`? Is an appropriate `startupProbe` configured?
3. Did a DB/partner check accidentally enter liveness, causing continuous Kubernetes restarts?
4. Are NetworkPolicies/proxies blocking kubelet-to-pod traffic? How does your CNI handle node-to-pod probes?
5. Is management port 9090 `UP` while app port 8080 is deadlocked/saturated? Inspect JVM thread dumps/traces via secure admin channels; never assume both listeners behave identically.
6. If probe config changed in the rollout, roll back or fix health groups/dependencies by design—never disable health checks just to turn pods "green".

### 12.4. If Prometheus Scrapes Return 401/403 or Time Out

- Confirm the endpoint is exposed and the Micrometer Prometheus registry is installed.
- Check URL/port/scheme: 9090 is internal-only; is the scraper hitting the management route or public gateway?
- Check mTLS certificates, service identity/Bearer tokens, issuer/audience, and `metrics.read` permissions; never share admin tokens.
- On timeouts, check NetworkPolicy labels/CNI, sidecar/mesh policies, scrape timeouts, payload sizes, cardinality, and CPU.
- Never fix by setting `permitAll("/actuator/**")` or opening the entire management Service. Fix the monitoring identity/policy/route itself.

## 13. Scenario Exercises

### Exercise 1 — Spot Dangerous Configurations

A production service runs with:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: "*"
  endpoint:
    env:
      show-values: always

springdoc:
  api-docs:
    enabled: true
  swagger-ui:
    enabled: true
```

Public ingress routes `/**`, no network policies exist, and only business controllers carry `@PreAuthorize`. Build a threat model for `env`, `heapdump`, `prometheus`, `loggers`, and OpenAPI. Fix exposure, security, docs, and ingress configs; explain why putting `@PreAuthorize` only on business controllers is insufficient.

**Criteria:** includes access-path diagram, Actuator allowlist, docs policy, service-identity authZ, and real port/Ingress verification.

### Exercise 2 — Two-Port Isolation Topology

Design a Spring Boot 3 service using `8080` for API and `9090` for management, with liveness/readiness `/livez`/`/readyz` on 8080. Write the YAML configs and describe Service/Ingress/NetworkPolicy. Prometheus may call 9090 only from the monitoring namespace. Explain the difference between declaring `containerPort: 9090` and exposing a public `LoadBalancer`.

**Criteria:** verified tests showing Internet → management **blocked**, monitoring identity → metrics **allowed**, random pod → management **blocked**, and main-port probes working.

### Exercise 3 — SecurityFilterChain and Web Contexts

An app sets `management.server.port: 9090`, yet the team runs only `MockMvc` tests on the application port. Explain why green tests do not prove port 9090 is secured. Design dual-listener HTTP tests verifying valid JWT issuer/audience, metrics scope, admin scope, anonymous access, and cross-tenant isolation. Verify filter chain `@Order` when sharing one context.

**Criteria:** real runtime evidence against the management context; never rely on `with(jwt())` to claim production JWT signature verification works.

### Exercise 4 — Internal OpenAPI/Swagger UI

A team wants to offer Swagger UI to developers in browsers while keeping a public API. Design a docs portal with SSO, group-based authorization, safe CSRF/sessions, accurate CORS, and versioned spec artifacts. Contrast this with enabling `springdoc.swagger-ui.enabled=true` on public production services and merely "hiding links".

**Criteria:** browser UI successfully authenticates via SSO, leaks no internal specs or production tokens, and never opens wildcard CORS.

### Exercise 5 — Admin Cache Operation

Design `POST /internal/admin/cache/evictions` taking `cacheName` and `dryRun`, checking `ops.admin` scope and tenant permissions, validation, auditing, rate limits/idempotency, and two-person approval for heavy evictions. Select appropriate HTTP 400/401/403/409/429/503 statuses and Problem Details for errors.

**Criteria:** GET requests never mutate state, unauthorized callers never alter cache, and duplicate requests never repeat side effects.

### Exercise 6 — Unauthorized Access Drill

Simulate a deployment mistake exposing `/actuator/prometheus` via public ingress. Write a verification checklist, safely close the route, audit logs/metrics for exposure scope, check labels for PII, rotate potentially exposed credentials, and add CI regression tests. Never use the incident as an excuse to disable monitoring permanently.

**Criteria:** immediate containment steps, incident evidence, and recurrence prevention plan.

### Self-Check Questions

1. Why does a dedicated port 9090 fail to protect management endpoints by itself?
2. What is the difference between an Actuator endpoint being **enabled** vs. **web-exposed**?
3. Why must `/actuator/health` avoid returning DB details/hostnames to the Internet?
4. Should liveness and readiness depend on the same dependency list?
5. Why is `heapdump` far riskier than minimal `/actuator/health`?
6. Why are `CORS` and obscure URL names insufficient to protect metrics?
7. Should `SCOPE_metrics.read` allow altering log levels or evicting caches?
8. How does a separate `management.server.port` impact `SecurityFilterChain` scope and `MockMvc` tests?
9. Why do both `springdoc.api-docs.enabled=false` and `swagger-ui.enabled=false` matter for internal docs?
10. Why does securing Swagger UI while forgetting `/v3/api-docs` still expose the schema?
11. What does Kubernetes NetworkPolicy additivity imply for port 9090?
12. How do you prove Prometheus can scrape while unrelated pods cannot read metrics?
13. Why should probes run on the application port when the management listener uses a separate port?
14. Does `@PreAuthorize` enforce anything if method security is not enabled?
15. Why does `with(jwt())` not verify production JWT issuer/audience/signature checks?

**Completion criteria:** complete inventory, clear network and security architecture, environment-appropriate Actuator/docs config, external/internal tests, clean HTTP/error contracts, minimized sensitive data, runbooks, and alerts—never stopping at "just change the port".

## 14. Pre-Handoff Checklist

- [ ] Cataloged all business, health, metrics, diagnostic, docs, and admin endpoints plus their routing paths.
- [ ] Exposed only required Actuator endpoints; zero `include="*"` in production.
- [ ] Risky diagnostics (`env`/`heapdump`/`loggers`/`shutdown`) unreachable over HTTP during normal operations.
- [ ] Minimal health hides components/details; liveness/readiness follow proper semantics, probing the real app port.
- [ ] Management listener/port excluded from public Ingress/Service/NodePort/LoadBalancer resources.
- [ ] NetworkPolicy/firewall/mesh rules restrict sources and are verified **in aggregate**, never trusting a single YAML file.
- [ ] Metrics use a dedicated service identity with mTLS/OAuth2 or equivalent auth; read-only scope, never ops admin tokens.
- [ ] Spring Security filter chains/management contexts verified via HTTP matching real deployment topology.
- [ ] JWT issuer/audience/signature/scopes verified; admin actions enforce object/tenant authorization and auditing.
- [ ] Admin mutations use proper methods, validation, deadlines, quotas/idempotency, and CSRF when session-backed.
- [ ] Internal OpenAPI/Swagger UI excluded from public deployments; specs reviewed for secrets or undisclosed endpoints.
- [ ] Swagger UI/browser auth implements SSO/sessions/CSP/CSRF properly; zero arbitrary CORS opening.
- [ ] Metric labels stay low-cardinality without PII/tokens; scrape overhead bounded.
- [ ] Logs/audits omit credentials and alert on unauthorized access and policy changes.
- [ ] Tested 2xx, 401, 403, 404, 429, 503, path rewrites, and unexpected HTTP methods.
- [ ] Tested from Internet, random pods, monitoring pods, and SRE gateways; never solely `curl localhost` or `MockMvc`.
- [ ] Runbooks, rollbacks, and temporary diagnostic enable/disable procedures documented.

## 15. References

- [Spring Boot — Production-ready Endpoints](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html) — exposing and securing Actuator.
- [Spring Boot — Kubernetes Probes](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html#actuator.endpoints.kubernetes-probes) — liveness, readiness, and additional paths.
- [Spring Security — Authorize HTTP Requests](https://docs.spring.io/spring-security/reference/servlet/authorization/authorize-http-requests.html) — matchers, authorities, and request authorization.
- [Spring Security — OAuth2 Resource Server](https://docs.spring.io/spring-security/reference/servlet/oauth2/resource-server/index.html) — Bearer tokens, JWTs, and access control.
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/) — pod selection model, ingress rules, and additive behavior.
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — health checks and lifecycles.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/) — jobs, scrape settings, and service discovery.
- [Micrometer — Prometheus](https://docs.micrometer.io/micrometer/reference/implementations/prometheus.html) — registry and exposition.
- [springdoc-openapi — Getting Started](https://springdoc.org/) — API docs and Swagger UI config.
- [OWASP API Security Top 10 (2023)](https://owasp.org/API-Security/editions/2023/en/0x11-t10/) — authorization, misconfiguration, resource consumption.
- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110) — HTTP methods, status codes, and semantics.
- [RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457) — structured, non-leaking error representations.
