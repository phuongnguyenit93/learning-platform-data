# Actuator Endpoints

## Learning Objectives

After this lesson, you will be able to:

- Explain the role of Spring Boot Actuator and how management endpoints are exposed via HTTP or JMX.
- Map management endpoints, listeners, ports, network paths, and accessible principals.
- Distinguish endpoints serving health/metrics from endpoints that can disclose configuration or alter application state.
- Assess risks from `env`, `configprops`, `beans`, `mappings`, `heapdump`, `threaddump`, `loggers`, and `shutdown`.
- Design authentication, authorization, network isolation, and exposure policies following least privilege.
- Protect health checks, readiness/liveness probes, and metrics without leaking internal details.
- Control reverse proxies, TLS, CORS, CSRF, auditing, and runtime configuration changes.
- Test Actuator endpoints within approved scope using fixtures and appropriately privileged accounts.

## 1. What is Spring Boot Actuator?

**Spring Boot Actuator** provides monitoring and management features for running Spring Boot applications. Actuator exposes endpoints to read application status, health, metrics, configuration details, threads, and beans, or to perform certain supported management operations.

Actuator is commonly used by:
- Monitoring and alerting systems.
- Kubernetes liveness/readiness probes.
- Load balancers and service discovery.
- Observability platforms such as Prometheus.
- Operations and production support teams.
- Administration and deployment automation tools.

Default HTTP endpoints typically use `/actuator` as the base path, though the path, port, exposure method, and access permissions can be changed through configuration. Actuator can also expose endpoints via JMX.

While Actuator helps operate applications, its endpoints can disclose internal structure, environment data, paths, dependencies, or routes, or allow state changes. Therefore, **management endpoints are part of the attack surface** and must be managed as an administrative interface.

## 2. Why do Actuator endpoints need to be inventoried?

An application may expose different endpoints depending on dependencies, Spring Boot version, and configuration. Seeing only a `health` endpoint does not mean other endpoints are disabled or unreachable via JMX.

Inventory should cover:
- HTTP endpoints and base path.
- JMX endpoints and MBean exposure.
- Management server port and bind address.
- Endpoint enabled/access states.
- HTTP exposure include/exclude settings.
- Authentication and authorization.
- Security filter chains and role mappings.
- Reverse proxies, ingress, load balancers, and firewalls.
- Health groups, readiness, and liveness.
- Metrics exporters and scrape targets.
- State-changing endpoints.
- Auditing, logging, and ownership.

### 2.1. Minimum inventory

| Field | Content |
|---|---|
| Application ID | Application identifier |
| Spring Boot version | Framework version |
| Actuator dependency | Dependency status and version |
| Base path | Management endpoint URL path |
| Transport | HTTP, JMX, or both |
| Management port | Port and bind address |
| Exposed endpoints | List of exposed endpoints |
| Enabled/access | Whether endpoints are enabled and accessible |
| Authentication | Authentication mechanism |
| Authorization | Permitted roles/principals |
| Network scope | Public, private, management, or localhost |
| Proxy path | Ingress, gateway, or reverse proxy |
| Health groups | Liveness, readiness, and health detail policies |
| Metrics | Exporter, scrape identity, and label policy |
| Owner | Operations team and application team |
| Review evidence | Evidence, exceptions, and review date |

## 3. Where does Actuator sit in the attack surface?

Actuator acts as an interface between the running application and operational systems. It can receive requests from monitoring agents, orchestrators, admin workstations, or unintended clients if network and security policies are not restrictive.

~~~mermaid
flowchart LR
    A[Admin / Monitoring] --> B[VPN / Management network]
    C[Load balancer / Ingress] --> D[Application network]
    B --> E[Management listener]
    D --> F[Application listener]
    E --> G[Actuator endpoint]
    F --> H[Business API]
    G --> I[Health / Metrics]
    G --> J[Diagnostic / Configuration]
    G --> K[State-changing operations]
    G --> L[Audit and application internals]
~~~

The diagram illustrates an architecture with a dedicated management listener. Some applications share the same port for business APIs and Actuator. In that case, security filters, reverse proxies, and network policies must clearly distinguish access paths.

### 3.1. Trust boundaries

- Internet or public clients.
- API gateways, ingress, and reverse proxies.
- Application listener.
- Management listener.
- Monitoring agents and metrics scrapers.
- Kubernetes nodes/kubelets.
- Admin workstations or bastions.
- JMX connectors and local processes.
- Application processes and runtime data.
- Secret managers, config servers, and dependencies.

### 3.2. Mapping questions

- Which endpoints are exposed over HTTP?
- Are any endpoints exposed over JMX?
- Which subnets can reach the management port?
- Do business APIs and Actuator share a listener?
- Are there endpoints that allow modifying runtime state?
- Who has permission to read `env`/`configprops` or download `heapdump`?
- Do health details disclose dependencies or internal addresses?
- Do metrics labels contain tenant, user, or sensitive data?
- Does the proxy route Actuator onto a public domain?
- Is auditing recorded when admins access or modify configuration?

## 4. Actuator endpoint categories

Endpoint names and behaviors depend on the Spring Boot version, dependencies, and configuration. The examples below describe common endpoints; not every application has all endpoints.

| Endpoint | Purpose | Risks to assess |
|---|---|---|
| `health` | Application and dependency status | Discloses components, topology, or error details |
| `info` | Application/build information | Discloses version, commit, environment, or metadata |
| `metrics` | Runtime metrics | Discloses metric names, dependencies, and activity |
| `prometheus` | Scrape-formatted metrics | Discloses labels and operational details |
| `env` | Environment properties | Discloses config, paths, or unsanitized secrets |
| `configprops` | Configuration properties | Discloses configuration structure and values |
| `beans` | Application context beans | Discloses internal components and dependencies |
| `conditions` | Auto-configuration report | Discloses classes, dependencies, and config conditions |
| `mappings` | Request mappings | Discloses internal routes and APIs |
| `threaddump` | Thread states and stacks | Discloses classes, paths, queries, or stack data |
| `heapdump` | Heap dump | May contain credentials, tokens, and sensitive data |
| `loggers` | View/change logging levels | Can alter logging behavior and increase costs |
| `shutdown` | Request application shutdown | Causes service disruption |
| `scheduledtasks` | Task schedules | Discloses jobs and operational schedules |
| `caches` | Cache information/operations | Discloses keys/metadata or affects cache state |
| `httpexchanges` | HTTP exchange information | May disclose headers, URLs, or request data |
| `startup` | Startup step details | Discloses initialization structure and timings |
| `sessions` | Session details depending on config | Discloses session metadata |
| `logfile` | Read log files if configured | Discloses logs, stack traces, and sensitive data |

### 4.1. Observational vs. state-changing endpoints

Some endpoints primarily read data. Others accept write operations or alter state. For example, `loggers` may support changing logging levels and `shutdown` can request the application to stop if enabled and exposed.

Do not assess endpoints solely by name. Verify supported HTTP methods, access levels, and actual operations in the running version.

### 4.2. Enabled, access, and exposure

Distinguish between:
- Whether an endpoint is created/enabled.
- Whether an endpoint is permitted under the access policy.
- Whether an endpoint is exposed over HTTP or JMX.
- Which principals are authorized to access an exposed endpoint.

Disabling HTTP exposure does not mean an endpoint cannot be accessed via JMX. Similarly, an unexposed endpoint should not be assumed protected if JMX or another management transport remains open.

## 5. HTTP exposure and base path

Actuator can expose endpoints under a base path, typically `/actuator`. The base path can be changed via configuration.

### 5.1. Expose only necessary endpoints

Prefer a small allowlist, such as `health`, `info`, and `metrics` when needed. Avoid exposing all endpoints and relying on users not knowing the URLs.

### 5.2. Include and exclude

Include/exclude configurations determine which endpoints appear over HTTP. Both must be checked to understand the final result. Excludes can be used to remove sensitive endpoints from a broad include list.

### 5.3. Base path is not a security control

Changing `/actuator` to a hard-to-guess path does not replace authentication, authorization, or network isolation. Endpoints can still be discovered via source maps, logs, routes, dependencies, or request behavior.

### 5.4. HTTP methods

Some endpoints are read-only via `GET`; others may support `POST` or corresponding operations. Verify supported methods and reject unnecessary methods at the application security and proxy layers.

## 6. Management server port and bind address

Spring Boot can share the application port or configure a separate management server port.

### 6.1. Sharing the port

The advantage is fewer listeners and simpler deployment. The disadvantage is that business APIs and management endpoints share network paths, reverse proxies, and part of the security configuration. Ensure Actuator routes have dedicated policies.

### 6.2. Dedicated management port

A dedicated management port separates administrative flows from user traffic. However, the new listener is still a network endpoint requiring firewall rules, security groups, bind address configuration, and monitoring.

A separate port is not automatically private. If bound to a public interface or allowed by network routes, the endpoint can still be accessed externally.

### 6.3. Bind address

Verify whether the management listener binds to loopback, a private interface, or a wildcard address. In containers, container loopback is not equivalent to node loopback; verify actual probe and monitoring sources before restricting the bind address.

### 6.4. IPv4 and IPv6

Review both IPv4 and IPv6 listeners. Security groups, firewalls, routes, and DNS may differ. Do not assume blocking IPv4 also blocks IPv6.

### 6.5. Kubernetes

If the management port runs inside a Pod, Kubernetes Services, NetworkPolicies, node routing, and kubelet probes determine reachability. Do not create a public Service for the management port without an approved requirement.

## 7. Authentication for Actuator

Authentication identifies the principal accessing an endpoint. Options may include:
- Spring Security with username/password.
- OAuth2/OIDC bearer tokens.
- Mutual TLS or client certificates via a gateway.
- Reverse proxy authentication.
- Workload identities or service identities.
- Network-restricted access combined with identity.

### 7.1. Do not rely solely on internal networks

Private subnets reduce reachability, but workloads in the same network can be compromised. Management endpoints still require authentication per the threat model.

### 7.2. Dedicated identity for monitoring

Metrics scrapers or monitoring agents should use identities permitted only to read necessary endpoints. Do not give full application admin credentials to Prometheus or health checkers.

### 7.3. Admin identity

Operators should use individual identities, MFA, and privileged access workflows when accessing sensitive endpoints. Do not share admin accounts across teams.

### 7.4. Reverse proxy authentication

If a proxy authenticates on behalf of the application, the backend should trust identity headers only from authenticated proxies and prevent clients from sending forged headers directly to the backend. Restrict paths that bypass the proxy.

### 7.5. JMX authentication

JMX connectors have their own authentication and TLS mechanisms depending on configuration. Protect both the registry port and connector port; never expose unauthenticated JMX to the network. Local JMX must also consider process and host permissions.

## 8. Authorization and role separation

After authentication, authorization determines which endpoints a principal may access.

A reference permission model:

| Principal | Endpoints/permissions |
|---|---|
| Kubelet/probe | Minimal health group, no details |
| Metrics scraper | Read-only Prometheus/metrics |
| Support operator | `health`, `info`, and approved diagnostics |
| SRE/administrator | Diagnostic endpoints per privileged procedure |
| Application user | No Actuator permissions |
| Anonymous client | Only evaluated public endpoints |

### 8.1. Per-endpoint permissions

Do not grant access to all of Actuator just because a principal needs to check health. Separate permissions for health, metrics, diagnostics, and state-changing operations.

### 8.2. State-changing permissions

Endpoints like `loggers` or `shutdown` require separate permissions and auditing. Do not grant them to monitoring agents or standard application users.

### 8.3. Security filter chain

The Spring Security filter chain must apply properly to Actuator requests. When using multiple `SecurityFilterChain` beans, verify chain ordering, request matchers, and which chain actually processes the management path.

An overly broad `permitAll` rule or incorrect matcher can accidentally open all endpoints. Test both permitted endpoints and endpoints that must be denied.

### 8.4. Deny by default

If a principal lacks the appropriate role, the request must be denied. Do not enforce URL allowlists at the proxy while omitting backend authorization if the backend is reachable via other paths.

## 9. Health endpoints and status information

Health endpoints are typically used to check whether an application and its dependencies are operational.

### 9.1. Health status

Health can reflect `UP`, `DOWN`, `OUT_OF_SERVICE`, or `UNKNOWN` along with component indicators depending on the system. Statuses help orchestrators and monitoring decide on routing and restarts.

### 9.2. Health details

Health details can disclose:
- Database, broker, or dependency names.
- Hostnames, ports, and service names.
- Error messages or exceptions.
- Storage and disk information.
- Cloud or integration component details.

Default detail visibility may be restricted depending on version/configuration. Verify actual behavior and enforce a policy hiding details from untrusted callers.

### 9.3. Health groups

Separate health groups for liveness, readiness, and overall status where needed. Avoid making liveness depend on an external service, which can cause the orchestrator to continuously restart the app during a temporary dependency outage.

### 9.4. Health checks are not authorization

Health endpoints provide status only. Do not treat `health` returning `UP` as proof that a user or service is authorized to call business APIs.

## 10. Liveness, readiness, and Kubernetes probes

Kubernetes can call health endpoints to decide whether a container needs restarting or a Pod is ready to receive traffic.

- **Liveness:** checks whether the process needs to be restarted.
- **Readiness:** checks whether the Pod can accept business requests.
- **Startup probe:** gives the application time to initialize before liveness/readiness probes apply.

### 10.1. Choosing appropriate endpoints

Use separate health groups for liveness and readiness where needed. Liveness should generally not depend on a database or broker if restarting the application will not recover the dependency.

### 10.2. Limiting probe information

Probes only need status. Do not return dependency details, credentials, or exceptions to arbitrary callers. If kubelet needs to reach the endpoint, design NetworkPolicies and ports so legitimate probes work.

### 10.3. Probe abuse

A health endpoint could be called too frequently or trigger expensive dependency checks. Configure reasonable timeouts, periods, thresholds, and implementations; avoid running heavy queries on every probe.

### 10.4. Do not use probes as sole monitoring

Probes serve orchestrator operational decisions. External monitoring, alerting, dashboards, and auditing for management endpoints are still required.

## 11. Metrics and Prometheus endpoints

Metrics endpoints provide visibility into the JVM, HTTP requests, database pools, caches, queues, and application metrics.

### 11.1. Metrics disclosure

Metrics can reveal:
- Service names, instances, and environments.
- Internal endpoints or routes.
- Database pools and brokers.
- Tenant or customer labels.
- Error rates and user activity.
- Versions or infrastructure components.

Do not place tokens, emails, user IDs, session IDs, or personal data into metric labels.

### 11.2. High cardinality

Labels with many unique values can increase memory, storage, and query costs. Do not use full URLs or user IDs as labels without controlled design.

### 11.3. Scrape authentication

Metrics scrapers need dedicated identities with read-only permissions. If using a proxy or service mesh, verify scrape paths and certificates.

### 11.4. Metrics do not replace auditing

Metrics are typically aggregated and do not necessarily record individual admin access or configuration changes. Dedicated audit events are needed for sensitive operations.

## 12. The `env` and `configprops` endpoints

The `env` and `configprops` endpoints can display property sources, configuration structures, and property values depending on sanitization level.

Risks include:
- Environment variable names and secret references.
- Database URLs, hostnames, and ports.
- File paths, profiles, and config servers.
- OAuth client metadata or integration endpoints.
- Keys/tokens if sanitization is missing or misconfigured.
- Internal structures aiding attackers in mapping the system.

### 12.1. Sanitization

Do not assume all sensitive values are masked across all versions and all property names. Verify actual sanitization rules, custom key patterns, and how endpoints handle nested properties.

### 12.2. Do not expose to anonymous callers

Typically, `env` and `configprops` should only be available to operators with special diagnostic permissions, or exposure should be disabled. Never use these endpoints as a configuration page for application users.

### 12.3. Secret managers

Prefer storing secrets in a secret manager and avoid putting secrets into configurations that could be dumped. Even if values are sanitized, property names and metadata can still disclose information.

### 12.4. Incident response

If `env`/`configprops` are exposed, determine which fields actually appeared, who called them, and the exposure window. Rotate secrets if there is evidence sensitive values were disclosed.

## 13. The `beans`, `conditions`, and `mappings` endpoints

These endpoints assist with debugging applications but expose internal structure.

### 13.1. Beans

The bean list can disclose classes, dependencies, scopes, and integration components. This helps attackers understand frameworks and application structure.

### 13.2. Conditions

The conditions report can reveal auto-configuration, libraries, profiles, and runtime conditions. Restrict access to technical teams requiring diagnostics.

### 13.3. Mappings

Mappings can list routes, HTTP methods, and handlers. Internal routes or admin APIs may be disclosed, helping attackers map endpoints.

### 13.4. Risk reduction

Do not expose these diagnostic endpoints broadly. Use logs, traces, and controlled internal tools when detailed information is needed.

## 14. `heapdump` and `threaddump`

### 14.1. Heapdump

A heap dump can contain in-memory objects, including:
- Access tokens and refresh tokens.
- Passwords or secrets.
- Session data.
- Request/response payloads.
- Customer data and caches.
- Connection strings and credentials.
- Uncleared temporary data.

Heapdumps can be large and consume CPU, memory, disk, and time. An endpoint allowing heap dump downloads can become an exfiltration vector or cause denial of service.

Allow only privileged operators under an approved diagnostic workflow. Protect dump files, restrict storage locations, encrypt, and enforce retention and access controls. Never upload dumps to unapproved external services.

### 14.2. Threaddump

A thread dump can contain stack traces, classes, paths, queries, URLs, thread names, and partial request-related data. This is useful for debugging but can help attackers understand the application.

### 14.3. Out-of-band collection

Where possible, use controlled operational procedures to collect diagnostic artifacts directly from the management environment. Avoid public download endpoints and store evidence in protected locations.

## 15. `loggers` and logging-modification endpoints

The `loggers` endpoint can display logging levels and, in some configurations, allow changing levels at runtime.

Risks:
- Enabling `DEBUG`/`TRACE` leaks sensitive data.
- Increased log volume exhausts disk or raises costs.
- Logs may capture tokens, request bodies, or personal data.
- Disabling or lowering log levels degrades incident detection.
- Level changes can impact performance.

Measures:
- Allow only authorized operators to make changes.
- Audit principal, logger name, old/new levels, and timestamp.
- Time-bound changes and automatically restore baseline.
- Do not log secrets or sensitive data.
- Alert when the root logger or security loggers are modified.

## 16. `shutdown` and state-changing endpoints

The `shutdown` endpoint, if enabled and exposed, can request the application to stop. This can cause downtime, drop in-flight processing, or trigger failover.

### 16.1. Closed by default

Do not enable the `shutdown` endpoint without a clear operational use case. If required, allow only privileged principals via a management network and an approval workflow.

### 16.2. Controlling side effects

Assess which endpoints support `POST`, `DELETE`, or state-changing operations. Apply appropriate authorization, CSRF protection, auditing, and rate limiting.

### 16.3. Separate from health/metrics

Do not use a single role for health checks, metrics, and shutdown. Monitoring agents should not have permission to stop the application.

## 17. HTTP exchanges, sessions, caches, and logfile

### 17.1. HTTP exchanges

Request/response records may contain URLs, headers, statuses, and sensitive data depending on the recorder. Limit capture, masking, and retention; do not treat exchange repositories as harmless logs.

### 17.2. Sessions

Session endpoints can disclose session metadata or identifiers. Protect them as authentication data; never expose session IDs to unauthorized users.

### 17.3. Caches

Cache endpoints may list cache names or support clear operations depending on configuration. Clearing caches can spike database load or alter application behavior. Require separate permissions and auditing.

### 17.4. Logfile

If a log file is exposed, contents may include stack traces, request data, tokens, or system information. Prefer centralized logging with RBAC, masking, and retention rather than exposing logs over a public endpoint.

## 18. JMX and other management transports

Actuator endpoints can be exposed via JMX. Check both HTTP exposure and JMX exposure.

Protect:
- JMX registry port.
- RMI connector port.
- Authentication and access files.
- TLS and certificates.
- Host firewalls.
- Local process permissions.
- Remote management configurations.

JMX must not be exposed unauthenticated over the network. An overly privileged JMX principal can read runtime information or execute administrative operations depending on MBeans.

Disable remote JMX if unnecessary. If needed, restrict sources, require authentication/TLS, and use dedicated roles.

## 19. Reverse proxies, ingress, and API gateways

Proxies can route Actuator by path or port. An overly broad route configuration can accidentally expose management endpoints on a public domain.

Check:
- `/actuator` routes or custom base paths.
- Path rewrites and trailing slashes.
- HTTP method and header forwarding.
- Authentication at the edge and backend.
- Trusted proxies and source IP handling.
- Caching behavior.
- CORS and CSRF.
- Whether direct routes to Pods or nodes bypass the proxy.

### 19.1. Block unnecessary routes

If only the `health` endpoint is permitted through the load balancer, route only that specific path and method. Do not proxy the entire management base path to the Internet.

### 19.2. Do not rely solely on proxies

Backends may still be reachable directly via Pod IPs, node ports, services, or management ports. Network policies and backend authorization must align with edge policies.

### 19.3. Caching

Do not cache responses containing health details, `env`, `configprops`, private metrics, or diagnostic outputs at shared CDNs/proxies. Set appropriate `Cache-Control` headers and verify actual behavior.

## 20. CORS, CSRF, and browser access

CORS controls whether browser JavaScript can read cross-origin responses; it is not authentication or authorization.

If management endpoints can be accessed from a browser:
- Allow only necessary origins.
- Never use wildcard origins with credentials.
- Restrict methods and headers.
- Protect cookies and sessions.
- Apply appropriate CSRF protection for state-changing operations.
- Avoid placing management UIs in the same trust zone as public websites.

If using bearer tokens not sent automatically by browsers, the CSRF threat model differs from cookie-based sessions, but tokens still need protection from XSS and logs. Do not disable CSRF globally just to make Actuator work without evaluation.

## 21. Network isolation and management access

Management endpoints should have dedicated access paths for operators and monitoring.

Measures:
- Private subnets or management networks.
- Firewall/security group allowlists.
- Kubernetes NetworkPolicies.
- VPN, bastion, or privileged access gateways.
- Separate management ports from public Services.
- Allow only monitoring agents to scrape required metrics.
- Restrict JMX remote access.
- Control both IPv4 and IPv6.
- Record audits for administrative access paths.

Do not assume private networks are unconditionally trusted. Identity and authorization must still be enforced.

## 22. Minimal exposure configuration

Illustrative YAML example for an application requiring only `health`, `info`, and Prometheus metrics over HTTP:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
  endpoint:
    health:
      show-details: never
      show-components: never
  server:
    port: 8081
~~~

This configuration only illustrates endpoint exposure and health details. It does not automatically configure authentication, authorization, firewalls, TLS, or JMX. Verify endpoint access behavior according to the actual Spring Boot version and dependencies.

### 22.1. Avoid wildcard includes

Avoid exposing all endpoints via wildcard in production without thorough evaluation and strict controls. Using an allowlist reduces the chance of accidentally exposing new endpoints when upgrading dependencies.

### 22.2. JMX policy

If JMX is not used, disable it or do not expose remote management. If used, explicitly configure authentication, TLS, access files, and firewalls.

### 22.3. Separate configurations by environment

Development may need broader diagnostics than production. Use clear profiles and policies, ensuring the production profile does not unintentionally inherit broad exposure.

### 22.4. Verify effective configuration

Verify the final configuration after merging profiles, environment variables, command-line arguments, config servers, and deployment manifests. Do not review only a single YAML file in the repository.

## 23. Spring Security and endpoint-specific access

An application can use Spring Security to protect management paths. Design by endpoint and principal while remaining compatible with business API security policies.

Conceptual pseudo-code illustrating authorization principles:

~~~java
// Illustrates the concept; integrate into the application's actual SecurityFilterChain.
http
    .securityMatcher("/actuator/**")
    .authorizeHttpRequests(auth -> auth
        .requestMatchers("/actuator/health/liveness").permitAll()
        .requestMatchers("/actuator/health/readiness").permitAll()
        .requestMatchers("/actuator/prometheus").hasAuthority("SCOPE_metrics.read")
        .anyRequest().hasRole("OPS")
    );
~~~

This is a conceptual example, not a complete configuration for all applications. Check filter chain ordering, authentication providers, CSRF, session policies, matchers, health groups, and actual permissions. If the management server uses a separate port or separate security chain, request matchers and filter chains must be designed accordingly.

### 23.1. Minimal public health

If probes require unauthenticated access, permit only minimal health groups and do not return component details. Do not open all health endpoints merely for Kubernetes probes.

### 23.2. Metrics identity

Use a metrics-read-only scope or role. Do not grant the `OPS` role to a Prometheus scraper.

### 23.3. Diagnostics role

Diagnostic endpoints can disclose sensitive data. Grant access to specific operations teams with appropriate durations and auditing.

### 23.4. Admin role

Endpoints with side effects must be reserved for privileged roles and approved change/incident workflows. Do not use a generic admin role for all operators.

## 24. Auditing, logging, and monitoring

Record who accessed which endpoint, from where, at what time, and with what outcome.

### 24.1. Events to collect

- Authentication successes/failures.
- Principal, role, and source network.
- Endpoint path and HTTP method.
- Response status and request ID.
- Endpoint exposure or security configuration changes.
- JMX connections and MBean operations if applicable.
- Log level changes.
- Shutdown requests.
- Diagnostic downloads such as heapdumps.
- Health status transitions.
- Metrics scrape failures and unusual rates.
- Reverse proxy route or firewall changes.

### 24.2. Do not log sensitive data

Do not log `Authorization` headers, cookies, bearer tokens, passwords, or response bodies containing `env`/`heapdump`. Paths may contain sensitive identifiers; mask them per policy.

### 24.3. Alerts

Alert when:
- Diagnostic endpoints are accessed out of schedule.
- `env`/`configprops`/`heapdump` are called.
- `shutdown` or logger levels change.
- Unknown principals access the management port.
- New endpoints appear or exposure changes.
- Health details start returning anomalous components.
- Metrics scrapes spike unexpectedly.
- The management listener binds to a new interface.

### 24.4. Correlation

Use request IDs, principals, source addresses, and deployment versions to correlate Actuator requests with configuration changes or operational incidents.

## 25. Version and dependency management

Actuator is part of the Spring Boot dependency stack. Vulnerabilities or behavior changes can affect endpoints.

Requirements:
- Use supported Spring Boot versions.
- Manage dependencies via a BOM or appropriate version catalog.
- Monitor security advisories for Spring Boot, Spring Framework, and related libraries.
- Review release notes when upgrading for endpoint behavior or access policy changes.
- Scan dependencies and images.
- Test exposure after adding new starters or modules.
- Do not retain unowned custom endpoints or plugins.

Upgrades can add endpoints or alter default access or behavior. After every upgrade, verify effective exposure, authentication, and authorization at runtime.

## 26. Incident response for exposed Actuator endpoints

When unauthorized access or data exposure via a management endpoint is discovered:

### Step 1: Identify scope

Record the application, version, endpoint, base path, port, source IP, principal, timestamp, and network path.

### Step 2: Preserve evidence

Collect access logs, reverse proxy logs, authentication events, JMX logs, configuration snapshots, and deployment history. Do not store sensitive tokens or dumps in unprotected locations.

### Step 3: Containment

Per the incident commander:
- Block unintended routes or network access.
- Disable exposure of sensitive endpoints.
- Revoke potentially compromised principals/tokens.
- Close remote JMX access if exposed outside policy.
- Restrict the management port to the management network.
- Preserve logs and evidence needed for investigation.

### Step 4: Assess data impact

Determine whether the caller read `env`, `configprops`, `heapdump`, `logfile`, `mappings`, `beans`, or `threaddump`. Inspect which sensitive values actually appeared and identify related secrets.

### Step 5: Assess state-changing operations

Check `loggers`, `shutdown`, or cache/configuration actions. Determine whether the application was stopped, logging was altered, or monitoring visibility was degraded.

### Step 6: Remediation

- Narrow exposure and access policies.
- Fix `SecurityFilterChain` and proxy routes.
- Rotate secrets/certificates if evidence shows exposure.
- Update Spring Boot and dependencies as needed.
- Enable auditing and alerts.
- Verify health probes and metrics continue working.

### Step 7: Recovery and review

Test permitted and denied endpoints. Update inventory, exceptions, runbooks, and baselines after the incident.

## 27. Controlled Actuator endpoint testing procedure

### Step 1: Confirm scope

Record the application, environment, version, hostname, port, base path, source network, test principal, and permitted endpoints. Do not test out-of-scope systems.

### Step 2: Gather configuration

Collect dependencies, endpoint enabled/access/exposure settings, management port, bind address, JMX, security chains, proxies, and network policies. Prefer read-only checks.

### Step 3: Enumerate endpoints

Identify HTTP and JMX endpoints that actually exist. Do not infer solely from dependencies or documentation of a different version.

### Step 4: Verify network reachability

From approved sources, confirm the management port is reachable only from the management network. Check both direct paths to Pods/nodes and paths through ingress/proxies.

### Step 5: Verify authentication

Use test principals to confirm anonymous callers are rejected on endpoints requiring authentication. Do not use real credentials belonging to others.

### Step 6: Verify authorization

Confirm probes only access required health endpoints, scrapers only read metrics, and application users cannot access diagnostic/admin endpoints.

### Step 7: Verify sanitization

Use fixtures without real secrets to check `env`/`configprops`, health details, and `logfile`. Do not download production heapdumps solely to prove an endpoint is accessible.

### Step 8: Verify methods and side effects

Confirm disallowed HTTP methods are rejected. Do not call `shutdown`, change loggers, or clear caches on production unless backed by an approved change.

### Step 9: Verify JMX

Confirm remote JMX is not open out of scope, authentication/TLS is required, and MBean permissions are appropriate.

### Step 10: Verify auditing and monitoring

Send approved test requests to confirm logs record principal, endpoint, source, and outcome without logging tokens or sensitive responses.

### Step 11: Record evidence and regression

Record endpoint, method, principal, source zone, response status, and policy. After changes, confirm probes, scrapes, and legitimate operations still work.

## 28. Example read-only verification commands

The commands below illustrate checking endpoints in an approved environment. Use fixtures and do not save sensitive responses.

Check health status:

~~~bash
curl --fail --silent --show-error https://app.internal.example/actuator/health
~~~

Check the `info` endpoint if permitted:

~~~bash
curl --fail --silent --show-error https://app.internal.example/actuator/info
~~~

Check the HTTP status of an authenticated endpoint using issued test credentials:

~~~bash
curl --silent --output /dev/null --write-out "%{http_code}\n" \
  --user "$ACTUATOR_TEST_USER:$ACTUATOR_TEST_PASSWORD" \
  https://app.internal.example/actuator/metrics
~~~

Check listeners on Linux:

~~~bash
ss -lntp
~~~

View Services and NetworkPolicies in an authorized namespace:

~~~bash
kubectl get services,networkpolicies -n application-namespace
~~~

Do not run commands reading full responses from `env`, `configprops`, `heapdump`, or `logfile` on production without approval and data protection procedures. Do not put real passwords directly into shell history; use secure secret injection for test environments.

## 29. Real-world example: Spring Boot API on Kubernetes

A Spring Boot API runs in Kubernetes. The application has a business listener on port `8080` and a management listener on port `8081`. Kubernetes requires health probes; Prometheus needs to scrape metrics; the SRE team needs controlled diagnostics.

Assessment workflow:

1. **Mapping:** identify Pods, Services, ingress, management port, kubelet probes, Prometheus scrapers, and SRE access paths.
2. **Exposure:** expose only `health`, `info`, and `prometheus` over HTTP; diagnostics are not placed on public ingress.
3. **Network:** the management port allows probes and scrapers only from required sources; SREs access via a management gateway.
4. **Authentication:** metrics scrapers use a dedicated service identity; SREs use individual identities and MFA.
5. **Authorization:** probes only read liveness/readiness; scrapers only read metrics; the SRE role has diagnostics per policy.
6. **Health details:** public health responses return only status, without disclosing database hostnames or dependency details.
7. **Secrets:** `env`/`configprops` are not exposed to anonymous users; secrets are sanitized and not logged.
8. **JMX:** remote JMX is disabled if unnecessary; if used, network and authentication are restricted.
9. **Auditing:** log requests to sensitive endpoints and logger level changes.
10. **Testing:** confirm application users cannot access diagnostic endpoints and scrapers cannot invoke state-changing operations.
11. **Monitoring:** alert when management routes or ports change, `heapdump` is called, or unknown principals access it.
12. **Review:** update the inventory after every Spring Boot upgrade or ingress change.

The desired outcome is stable health probes and metrics, operators having privileges matched to need, and diagnostic endpoints not becoming paths to access data or control the application.

## 30. Sample inventory for Actuator endpoints

Illustrative metadata example:

~~~yaml
application_id: ORDER-API-01
framework: spring-boot
environment: production
owner: order-platform
actuator:
  base_path: /actuator
  transport:
    http: enabled
    jmx_remote: disabled
  management_server:
    port: 8081
    network_scope: private
    public_ingress: prohibited
  web_exposure:
    include:
      - health
      - info
      - prometheus
    exclude:
      - env
      - configprops
      - heapdump
      - threaddump
      - shutdown
  health:
    details_for_anonymous: never
    liveness_group: enabled
    readiness_group: enabled
  authorization:
    probe: health_only
    metrics_scraper: metrics_read_only
    sre: approved_diagnostics
    application_user: denied
  jmx:
    remote_access: disabled
  audit:
    management_access: enabled
    state_change: enabled
monitoring:
  endpoint_exposure_drift: alerted
  diagnostic_download: alerted
  logger_change: alerted
review:
  owner: order-platform
  date: "2027-05-01"
~~~

These values are illustrative only. Effective configuration must be verified, because endpoints can be exposed via HTTP, JMX, proxies, or another management listener.

## 31. Common mistakes

**Exposing all endpoints:** a single debug endpoint can disclose configuration or allow state changes.

**Only changing the base path:** hard-to-guess paths do not replace authentication and authorization.

**Assuming a separate port is automatically private:** firewalls, routing, and bind addresses still determine reachability.

**Protecting solely with a firewall:** compromised internal workloads can still reach endpoints without identity controls.

**Granting monitoring agents admin privileges:** scrapers only need to read metrics or health.

**Displaying health details publicly:** component details can disclose topology and dependencies.

**Trusting default sanitization unconditionally:** custom properties, versions, or nested structures can leak sensitive values.

**Exposing `env`/`configprops` for support convenience:** these endpoints can disclose configurations and secret references.

**Allowing uncontrolled `heapdump`:** dumps can contain sensitive data and cause heavy load.

**Not auditing `loggers`/`shutdown`:** runtime actions can impact availability and investigability.

**Forgetting JMX:** disabling HTTP exposure while leaving remote JMX open can still expose the management surface.

**Overly broad proxy routes:** public ingress may unintentionally forward all of `/actuator`.

**Disabling CSRF globally:** can open risks for side-effect endpoints if browser/session authentication is used.

**Not rechecking after upgrades:** newer versions can alter endpoints, default access, or behavior.

**Using probes as the sole monitoring:** probes do not replace auditing, metrics, and alerts.

## 32. Actuator endpoint review checklist

- [ ] Spring Boot version and Actuator dependency are inventoried.
- [ ] HTTP and JMX endpoints are inventoried.
- [ ] Actual endpoint enabled/access/exposure states are verified.
- [ ] HTTP exposure uses a small allowlist matching actual need.
- [ ] `env`/`configprops`/`beans`/`conditions`/`mappings` endpoints are restricted.
- [ ] `heapdump`, `threaddump`, and `logfile` are specially protected.
- [ ] `shutdown` and state-changing operations are disabled if not needed.
- [ ] Management port, bind address, and IPv4/IPv6 are reviewed.
- [ ] Management listener is not exposed via public ingress.
- [ ] `SecurityFilterChain` and matchers are tested.
- [ ] Authentication and role separation are enforced.
- [ ] Probes access only minimal health groups.
- [ ] Health details do not disclose dependencies to untrusted callers.
- [ ] Metrics scrapers have dedicated read-only identities.
- [ ] Metrics labels do not contain personal data or secrets.
- [ ] JMX remote access is disabled or protected with authentication/TLS.
- [ ] Reverse proxies route only permitted endpoints and methods.
- [ ] Direct paths to Pods/nodes do not bypass policies.
- [ ] CORS, CSRF, and browser access are evaluated.
- [ ] Logs do not record tokens, cookies, passwords, or sensitive responses.
- [ ] Auditing exists for endpoint access and state-changing operations.
- [ ] Alerts exist for diagnostic downloads, logger changes, and exposure drift.
- [ ] Dependencies are kept updated and exposure is checked after upgrades.
- [ ] An incident response procedure exists for exposed Actuator endpoints.
- [ ] Owner, exception expiry, and review schedule are up to date.

## 33. Conclusion

Actuator endpoints serve as the operational interface of Spring Boot applications and can provide information or operations directly impacting runtime. The attack surface includes HTTP endpoints, JMX, management ports, security filter chains, reverse proxies, health/metrics, diagnostic endpoints, and state-changing operations.

Secure design requires exposing only genuinely necessary endpoints, separating privileges across probes, monitoring, diagnostics, and admins, restricting management networks, authenticating principals, and auditing sensitive operations. Endpoints such as `env`, `configprops`, `heapdump`, `threaddump`, `mappings`, `logfile`, and `shutdown` require special scrutiny because they can disclose data or impact availability. After every framework upgrade or ingress change, re-verify effective configuration and test both permitted and denied access paths.

## Key Terms to Remember

- **Spring Boot Actuator:** monitoring and management feature set for Spring Boot applications.
- **Actuator endpoint:** interface to read status or execute administrative operations.
- **Management port:** port dedicated to management endpoints.
- **Base path:** URL prefix containing HTTP endpoints.
- **Exposure:** how endpoints are published over HTTP or JMX.
- **JMX:** Java Management Extensions, a mechanism for managing and monitoring Java components.
- **Health group:** group of health indicators serving a specific check purpose.
- **Liveness probe:** check determining whether a container needs to be restarted.
- **Readiness probe:** check determining whether a Pod is ready to receive traffic.
- **Prometheus:** monitoring system collecting metrics via a scrape model.
- **Sanitization:** masking or removing sensitive values from output.
- **Heapdump:** snapshot of JVM heap memory.
- **Threaddump:** snapshot of JVM threads and stack traces.
- **SecurityFilterChain:** Spring Security filter chain processing requests.
- **Management plane:** plane dedicated to administration and operations.
- **Least privilege:** granting only the minimum necessary permissions.
- **Exposure drift:** unintended changes in the list of exposed endpoints.
