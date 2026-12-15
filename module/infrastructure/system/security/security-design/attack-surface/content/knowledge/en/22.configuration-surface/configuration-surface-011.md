# Actuator exposure: controlling application management and observability surfaces

Spring Boot Actuator provides endpoints for observing application health and operations, such as `health`, `info`, `metrics`, `loggers`, `env`, `configprops`, `beans`, `mappings`, `threaddump`, and `heapdump`. These endpoints help operations teams check service health, collect metrics, diagnose failures, and integrate with monitoring systems. However, they can also disclose internal configuration, infrastructure details, in-memory data, or permit modifying application behavior if exposed with inappropriate permissions.

Actuator exposure is part of the **configuration attack surface**. An administrative endpoint inadvertently exposed via the Internet, ingress, load balancers, service meshes, or JMX ports can create unintended access paths. Even read-only endpoints can disclose routes, bean names, configurations, dependencies, database statuses, environment details, or metrics carrying sensitive data. Mutating endpoints like `loggers` or `shutdown` can alter the system or cause disruption.

In the **SECURITY_SECURITY_DESIGN_ATTACK_SURFACE** module, you must inventory which Actuator endpoints are enabled, exposed over HTTP/JMX, accessible by which identities, routed over which networks, and how they are audited. The goal is to expose only strictly required endpoints, protect them with authentication and authorization, restrict network scope, minimize returned data, and monitor configuration changes throughout the application lifecycle.

## 1. What is Actuator?

Spring Boot Actuator is a set of production-ready features for Spring Boot applications. Actuator provides endpoints and integrations to observe, inspect, and manage running applications. Some endpoints read information; some can accept state-changing operations.

Common functional groups:

- **Health:** application status and dependent components such as databases, disk space, brokers, or external services.
- **Info:** developer-configured application info, such as version, build metadata, or commits.
- **Metrics:** runtime and application metrics.
- **Prometheus:** exports metrics in Prometheus format when the corresponding integration is present.
- **Loggers:** reads and, in certain configs, modifies logger levels.
- **Env:** environment details and property sources.
- **Configprops:** configuration properties bound to beans.
- **Beans:** list of Spring beans and dependency relationships.
- **Mappings:** request mappings registered by the application.
- **Threaddump:** thread details and stack traces.
- **Heapdump:** dumps the heap for memory diagnostics.
- **Shutdown:** requests shutting down the application if enabled and exposed.
- **Conditions:** auto-configuration conditions that matched or did not match.
- **Scheduledtasks:** scheduled jobs.
- **Caches:** cache info and cache operations depending on endpoint/version.
- **Http exchanges:** recorded HTTP exchange details per configuration.

Endpoint lists, mutating capabilities, property names, and default behaviors can vary across Spring Boot versions, added dependencies, and application configuration. Verify the exact deployed version; never rely on an online endpoint list as though every application shares an identical surface.

## 2. Four distinct layers: enabled, access, exposure, and network reachability

A common design mistake is treating toggling a single property as sufficient protection for Actuator. In reality, distinguish these layers:

1. **Enabled:** whether the endpoint is instantiated and active in the application.
2. **Access:** which operation types the endpoint permits, such as read-only or read-write, depending on version capabilities.
3. **Exposure:** which protocols publish the endpoint, typically HTTP or JMX.
4. **Network reachability:** which clients can connect to the listener, port, path, or MBean server.
5. **Authentication/authorization:** whether callers are authenticated and authorized to execute the request.
6. **Data minimization:** how much information the endpoint returns and whether it discloses sensitive data.

An endpoint unexposed over HTTP may still be exposed over JMX. An exposed endpoint blocked by a firewall may still be reachable from internal workloads. A read-only endpoint can still reveal reconnaissance details. An endpoint protected by network policy still requires authorization because network boundaries can shift or be bypassed from a compromised workload.

~~~mermaid
flowchart TD
    Endpoint["Actuator endpoint"] --> Enabled{"Enabled?"}
    Enabled -->|No| Disabled["Inactive"]
    Enabled -->|Yes| Access{"Access policy"}
    Access --> Exposure{"HTTP / JMX exposure"}
    Exposure --> Network["Listener, port, proxy, ingress, firewall"]
    Network --> Auth["Authentication"]
    Auth --> Authz["Authorization"]
    Authz --> Data["Response data / operation"]
~~~

During review, verify the path from client to endpoint and effective permissions at the endpoint. Seeing only an endpoint in code or an exposure property in YAML is insufficient to conclude exposure posture.

## 3. HTTP exposure and JMX exposure

Actuator can publish endpoints over HTTP and JMX. These two channels carry distinct access surfaces and protection mechanisms.

### 3.1. HTTP endpoints

HTTP endpoints typically reside under the management base path, usually `/actuator` by default unless configured otherwise. Examples:

- `/actuator/health`
- `/actuator/info`
- `/actuator/metrics`
- `/actuator/prometheus`
- `/actuator/env`
- `/actuator/loggers`

Actual paths depend on `management.endpoints.web.base-path`, path mappings, management context, and reverse proxies. Never rely on renaming the path to consider an endpoint protected; attackers can discover paths through configs, source, errors, documentation, or authorized scanning.

### 3.2. JMX endpoints

JMX enables managing and observing Java applications via MBeans. Actuator can expose endpoints through the MBean server. If remote JMX is enabled or management ports are open on the network, authorized clients can read info or invoke MBean operations.

Controls:

- Disable JMX exposure if no clear operational need exists.
- If needed, restrict connections solely to approved admin hosts or monitoring agents.
- Enforce authentication, TLS, and authorization suited to JMX deployments.
- Never open remote JMX ports directly to the Internet.
- Control both registry ports and RMI ports when using remote JMX.
- Audit management access and operations.
- Verify actual JMX config in the JVM/container, not solely Actuator properties.

Disabling Actuator JMX exposure does not necessarily mean all JVM JMX interfaces are disabled. Check JVM flags, application servers, agents, and MBeans registered by other libraries.

## 4. Which endpoints can create risk?

Risk depends on endpoint, returned data, caller privileges, version, and configuration. The table below outlines groups needing review; not every endpoint is always dangerous or always enabled.

| Endpoint/group | Legitimate purpose | Risk if mis-exposed |
|---|---|---|
| `health` | Check application health | Leaks database, broker, disk, dependency, or topology via details/components |
| `info` | Build and release metadata | Leaks version, commit, branch, build environment, or internal details |
| `metrics` | Runtime/application metrics | Leaks service names, traffic, queues, tenant labels, or operational data |
| `prometheus` | Scrape metrics | Exposes large volumes of metrics and labels to untrusted networks |
| `env` | Diagnose environment/properties | Leaks property names, sources, endpoints, usernames, or unredacted secrets |
| `configprops` | Diagnose bound configuration | Leaks config structure, credential references, endpoints, and sensitive values |
| `beans` | Inspect Spring context | Leaks classes, bean names, dependencies, and internal components |
| `mappings` | Inspect routes | Leaks API paths, controllers, methods, and functional surface |
| `loggers` | Diagnose log levels | Changing log levels can leak data or increase load |
| `threaddump` | Diagnose threads | Leaks stack traces, classes, request contexts, and runtime details |
| `heapdump` | Memory analysis | May contain tokens, passwords, sessions, PII, and application data |
| `shutdown` | Stop the application | Causes service outage if callers can trigger it |
| `conditions` | Diagnose auto-configuration | Leaks dependencies, features, and internal config |
| `scheduledtasks` | Inspect scheduled jobs | Leaks task names, schedules, and internal architecture |
| `caches` | Inspect or manipulate caches | Leaks cache names/structures; mutations can impact availability |
| `httpexchanges` | Diagnose HTTP exchanges | Can expose URLs, headers, or request data depending on recorder/config |

### 4.1. `health` is not always harmless

Health endpoints are commonly used for liveness/readiness probes. Simple `UP`/`DOWN` status may be appropriate to expose in some architectures, yet details and component statuses can reveal:

- Database engines or dependency names.
- Message brokers, caches, or external services in use.
- Hosts/disks/paths and resource conditions.
- Service dependency graphs.
- Connectivity status to internal systems.

Publish only high-level status if external clients genuinely need it. Configure `show-details`/`show-components` appropriately with authorization, and separate health groups for liveness/readiness when required by the architecture.

### 4.2. `env` and `configprops`

`env`/`configprops` aid troubleshooting configuration issues, yet property names and source names also carry reconnaissance value. Some Spring Boot versions/configs sanitize recognized sensitive property names; never assume all custom keys are masked.

Do not rely on default sanitization as the sole defense. Never store plaintext secrets in property sources when secret managers/references can be used. Never expose `env`/`configprops` to untrusted callers; inspect actual responses with custom keys like `apiCredential`, `signingMaterial`, or `internalEndpoint`.

### 4.3. `heapdump` and `threaddump`

`heapdump` can hold live JVM objects, including access tokens, sessions, passwords, request payloads, personal data, and connection details. Heap dumps are typically large, can strain I/O/disk, and the files themselves require protection as sensitive data.

`threaddump` does not normally dump the entire heap yet can expose classes, methods, thread names, stacks, request contexts, or data written into thread names/logging contexts.

Never expose `heapdump`/`threaddump` broadly. When diagnostics are needed, use break-glass workflows or controlled internal tools, store files in secured storage, restrict downloads, and delete per approved retention.

### 4.4. `loggers` and `shutdown`

`loggers` can allow reading or altering log levels. Raising `DEBUG`/`TRACE` on broad packages can log extra headers, payloads, or sensitive details while increasing CPU, disk, and log costs. `shutdown` can halt the application and cause outages if enabled, exposed, and mis-authorized.

Enable log-level modification only when operationally needed, restrict callers, audit, enforce change expirations, and restore levels post-diagnosis. `shutdown` should be disabled unless an approved use case exists; if needed, allow only privileged operators via management channels.

## 5. Inventorying the Actuator attack surface

Inventories must record endpoints and full access paths, not merely property lists.

| Field | Information to record |
|---|---|
| Application/service | Service name, owner, and environment |
| Spring Boot version | Framework version and Actuator dependency |
| Endpoint ID | Registered endpoint ID |
| Enabled/access | Enabled status and operation permissions if supported by version |
| Exposure | HTTP, JMX, or other channels |
| HTTP path | Base path, path mapping, and endpoint URL |
| Management port | Port, address, protocol, and TLS |
| Security chain | Authentication mechanism and authorization rules |
| Principal/role | Allowed users, service accounts, OAuth scopes, or roles |
| Network path | Ingress, load balancer, Service, proxy, mesh, firewall, and NetworkPolicy |
| Response data | Details, components, properties, metric labels, or dumps |
| Write operation | Endpoints capable of altering logs, caches, shutdown, or other state |
| Consumer | Monitoring, orchestrator, operator, support tool, or external client |
| Audit | Request logs, admin actions, access denials, and config changes |
| Owner/review | Owner, exposure justification, review date, and exception expiry |
| Evidence | Config snapshots, security tests, network routes, and redacted response samples |

Never store responses containing secrets, heap dumps, tokens, or user data in the inventory. Use endpoint IDs, policy references, owners, and redacted evidence.

### 5.1. Discovery sources

- Dependency trees/build files to determine Actuator versions and starters.
- `application.yml`/`application.properties` and profile-specific configurations.
- Environment variables, config servers, and deployment manifests.
- Spring Security filter chains and authorization configurations.
- JVM arguments and JMX configurations.
- Dockerfiles, container ports, compose files, and Kubernetes Services/Ingresses.
- API gateways, reverse proxies, load balancers, and service meshes.
- Firewalls, security groups, NetworkPolicies, and routing tables.
- Monitoring agents, Prometheus scrape configs, and operator integrations.
- Runtime endpoint discovery, application logs, and security audits.

Reading only `application.yml` can miss production profiles, environment variables, Helm values, config servers, or command-line overrides. Verify runtime configuration in the in-scope environment.

## 6. Exposure by environment and profile

Actuator is typically configured differently across local, test, staging, and production. Convenient development settings can accidentally enter production images, or production profiles can inherit overly broad exposure.

Controls:

- Maintain a dedicated endpoint allowlist for production.
- Never let default profiles expose `env`, `beans`, `mappings`, or `heapdump` merely for debugging.
- Review all overrides in environment variables and deployment manifests.
- Ensure test profiles are never misapplied in production.
- Inspect config servers and command-line arguments.
- Bind exposure policies to deployment environments, not solely source profiles.
- Validate production configurations in CI or deployment checks.

Never treat profile names as proof of environment. Workloads can boot with wrong profiles or receive environment variable overrides. Verify runtime properties and live endpoints.

## 7. Configuring exposure via allowlists

For HTTP, expose only endpoints needed for operations. Illustrative configuration:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
    jmx:
      exposure:
        exclude: "*"
  endpoint:
    health:
      show-details: when-authorized
      show-components: when-authorized
      roles: OPS
    shutdown:
      enabled: false
  server:
    port: 8081
    address: 127.0.0.1
~~~

Adapt this example to your Spring Boot version, topology, and monitoring architecture:

- Include `health`/`info`/`prometheus` only if genuinely required.
- Exclude all JMX exposure if the organization does not use Actuator over JMX; verify property syntax per version.
- Restrict health details so only authorized callers can view them.
- Disable `shutdown` if no use case exists.
- Port and address are examples only; binding loopback fits only when consumers run inside the same network namespace/host by design.

If Prometheus scrapers run from another Pod, binding to `127.0.0.1` inside the Pod prevents scraping. When listeners must bind Pod interfaces, pair with internal Services, NetworkPolicies, and proper authorization. Never open management ports to public ingress merely to fix scrape failures.

### 7.1. Include and exclude

Allowlisting via `include` prevents newly added endpoints from automatically becoming public on dependency or version upgrades. However, verify `include`/`exclude` semantics and defaults for your exact version. A broad include like `"*"` can expose both current endpoints and future endpoints added later.

Never rely on excluding a few sensitive endpoints as the sole strategy while leaving the remainder wide open. Prefer including strictly required endpoints and confirming unlisted endpoints are unreachable.

### 7.2. Enabled and access

Where supported by your version, disable unused endpoints or restrict them to read-only. Property syntax and support vary by Spring Boot version; consult matching documentation and verify runtime behavior. Even when endpoints are disabled, verify custom routes, JMX MBeans, and application-built diagnostic endpoints.

## 8. Authentication and authorization

Never treat dedicated management ports, internal networks, or obscure paths as authentication. Actuator endpoints must be protected by authentication and authorization matching their callers.

### 8.1. Authentication

Options include:

- Spring Security with sessions or HTTP Basic inside controlled management channels.
- OAuth 2.0/OIDC access tokens for monitoring/operators.
- mTLS between monitoring agents and management endpoints.
- Service/workload identities in cloud/Kubernetes environments.
- Reverse proxies/API gateways authenticating prior to forwarding, combined with app-level checks where appropriate.

Select mechanisms by caller type. Monitoring agents should not use personal operator accounts; operators should not share untracked generic credentials. Credentials belong in secret managers with lifecycles and rotation.

### 8.2. Per-endpoint authorization

Not every caller needs identical permissions:

| Caller | Appropriate permissions |
|---|---|
| Public load balancer probe | High-level health status only if genuinely needed |
| Kubernetes liveness/readiness probe | Minimal probe endpoint, no sensitive details |
| Prometheus scraper | Metrics endpoint only, from permitted identities/networks |
| Support/operations | Health details and approved diagnostic endpoints |
| Security administrator | Role-scoped administration with audits and step-up access |
| Regular application user | No Actuator permissions |

A user authorized to check `health` should not automatically view `env`, `heapdump`, `mappings`, or `loggers`. Enforce per-endpoint and per-operation authorization where supported by the framework/config.

### 8.3. Spring Security example

Illustrative example using Spring Boot Actuator `EndpointRequest` and Spring Security to restrict management endpoints. Integrate with existing filter chains and verify APIs per dependency version:

~~~java
@Bean
@Order(1)
SecurityFilterChain actuatorSecurity(HttpSecurity http) throws Exception {
    http
        .securityMatcher(EndpointRequest.toAnyEndpoint())
        .authorizeHttpRequests(auth -> auth
            .requestMatchers(EndpointRequest.to("health")).permitAll()
            .anyRequest().hasRole("OPS")
        )
        .httpBasic(Customizer.withDefaults());

    return http.build();
}
~~~

In this example, `health` permits unauthenticated access assuming it returns only summary status; all remaining Actuator endpoints require role `OPS`. In production, prefer OAuth2 resource servers, mTLS, or service identities over Basic authentication. If HTTP Basic is used, enforce TLS and dedicated credentials.

This filter chain does not replace the application's security chain. Ensure requests outside management endpoints are still handled by appropriate chains, chain ordering is right, and no other chain inadvertently grants broad access. If health details are enabled, `permitAll` can expose details; verify actual responses.

### 8.4. CSRF and state-changing operations

Some management endpoints use state-changing HTTP methods. When using cookie/session authentication, maintain proper CSRF protection for state-changing requests. Never disable CSRF globally merely to make management endpoints work. With non-cookie machine-to-machine tokens, CSRF considerations differ yet authentication, authorization, and method controls remain essential.

## 9. Management ports and network isolation

Spring Boot supports a dedicated management port via `management.server.port`. Separate ports decouple listeners and routing, yet do not automatically form a network boundary. If containers publish both application ports and management ports to hosts/LoadBalancers, endpoints remain externally reachable.

Controls:

- Bind only to required interfaces.
- Never publish management ports on public load balancers/ingresses.
- Use internal Services or private endpoints for monitoring.
- Block traffic from unneeded namespaces, subnets, or security groups.
- Enforce NetworkPolicies/firewalls and inspect egress/return paths.
- Separate management listeners from public application ingress.
- Enforce TLS/mTLS when traffic leaves trusted hosts or network namespaces.
- Monitor port mappings in container runtimes and cloud load balancers.

### 9.1. Reverse proxies and ingress

Reverse proxies can inadvertently forward all paths to backends, including `/actuator`. Rules blocking only the default path fail when base paths change or aliases exist.

Review:

- Do proxy routes forward management paths?
- Are path rewrites or prefix normalizations present?
- Do wildcard routes send all URLs to the service?
- Can management ports be reached directly bypassing proxies?
- Does the application improperly trust client-supplied proxy headers?
- Are paths reachable from internal ingress or other debug ports?

If using proxies for authentication, ensure backends cannot be accessed directly from untrusted networks and never trust client-asserted identity headers. Prefer authenticating at the application or a tightly controlled trust boundary.

### 9.2. Kubernetes

In Kubernetes, inspect:

- Whether container ports and Service ports expose management listeners.
- Whether Ingress/Gateway routes target management Services.
- Whether Services unexpectedly use `LoadBalancer` or `NodePort`.
- Whether NetworkPolicies restrict scraper/operator namespaces.
- Whether Pods share listeners/ports with public applications.
- Whether sidecars/service meshes expose management endpoints externally.
- Which endpoints liveness/readiness probes call and whether authentication is needed.
- Who holds RBAC permissions for debug/`port-forward`.

Never assume `ClusterIP` means only monitoring can reach it. Many cluster workloads can connect to a `ClusterIP` unless NetworkPolicies or service mesh authorization restrict traffic.

## 10. Health groups, liveness, and readiness

Orchestrators rely on health endpoints to decide whether to restart or route traffic to Pods/instances. Liveness and readiness serve distinct roles:

- **Liveness:** whether the application remains healthy enough not to require restarting.
- **Readiness:** whether the application is ready to receive traffic.
- **Startup:** whether the application has finished booting, if configured.

Avoid putting every external dependency into liveness checks if dependency outages would trigger orchestrator restarts across all instances. That can turn a database or broker issue into a restart storm.

Design:

- Use health groups aligned to probes and consumers.
- Never return dependency details to public clients.
- Include dependencies in readiness only when required by business logic.
- Avoid overly frequent health checks or expensive queries.
- Enforce timeouts and handle dependency failures.
- Separate internal probe endpoints from operator health endpoints if needed.
- Confirm health statuses never expose hostnames, credentials, or connection strings.

## 11. Metrics and Prometheus exposure

Metrics expose latency, throughput, error rates, JVM, connection pools, and business operations. The Prometheus endpoint returns large metric and label sets, risking information disclosure or resource exhaustion.

### 11.1. Data inside metrics

Metrics may contain:

- Service names, application names, environments, and instance IDs.
- Queue, database pool, cache, or dependency names.
- HTTP routes and status codes.
- Tenant/customer identifiers if mis-instrumented.
- Feature names, regions, or deployment versions.
- Error, retry, and downstream dependency details.

Never place emails, user IDs, tokens, session IDs, request IDs, or personal data in metric labels. High label cardinality inflates memory, storage, and query cost; identifying labels leak data.

### 11.2. Protecting scrape endpoints

- Permit only approved Prometheus/monitoring identities.
- Restrict routes to internal networks and management ports.
- Enforce mTLS or tokens if required by threat models.
- Never expose `/actuator/prometheus` over public ingress.
- Inspect metric names and labels before production release.
- Set appropriate scrape intervals and timeouts.
- Monitor request rates and response sizes.
- Never use metrics endpoints as end-user data APIs.

Frequent Prometheus scraping does not justify making endpoints public. When monitoring agents sit inside clusters or private networks, authorize only the exact scrape sources.

## 12. Sensitive details in `info`, `mappings`, and diagnostic endpoints

`info` can contain build metadata, commit IDs, versions, or custom properties. `mappings` and `beans` expose application structure. `conditions` reveals enabled dependencies and features. These help attackers pinpoint frameworks, routes, libraries, and targets.

Controls:

- Publish only approved build metadata.
- Never put internal hostnames, private repository URLs, sensitive branch names, or environment secrets in `info`.
- Restrict `mappings`, `beans`, and `conditions` to operators.
- Redact sensitive request paths/parameters in `httpexchanges`.
- Never store `Authorization`, `Cookie`, or sensitive bodies in exchange recorders.
- Enforce short retention and access policies on diagnostic data.
- Treat endpoint responses as internal operational data, not default public content.

## 13. Rate limiting, resource exhaustion, and abuse

Some endpoints generate large responses or run heavy operations. `heapdump`, `threaddump`, `metrics`, `mappings`, and state-query endpoints can degrade performance if called repeatedly or concurrently.

Measures:

- Restrict network sources and identities.
- Enforce rate limits at gateways/proxies where appropriate.
- Cap response sizes and timeouts.
- Never let public callers generate heap dumps or thread dumps.
- Monitor call counts and endpoint processing durations.
- Require dedicated roles for heavy diagnostic actions.
- Assess impacts on CPU, heap, disk, and log volume.
- Maintain operator procedures for generating dumps during incidents.

Rate limiting does not replace authorization. Authorized callers can still abuse endpoints if roles are overly broad or operational guardrails are absent.

## 14. Auditing and monitoring Actuator

Log requests to management endpoints and config changes affecting exposure. Logs must trace principals, endpoints, methods, response statuses, and access sources without storing sensitive responses.

### 14.1. Events to track

- Requests to Actuator endpoints by ID, method, status, and caller identity.
- Authentication failures and authorization denials.
- Access to `env`, `configprops`, `beans`, `mappings`, `heapdump`, `threaddump`, or `shutdown`.
- Log-level modifications via `loggers`.
- Changes to management port, address, base path, and exposure properties.
- Changes to Spring Security filter chains or role mappings.
- Changes to ingress, Services, load balancers, firewalls, or NetworkPolicies.
- Remote JMX enablement, ports, and authentication configurations.
- Changes to health detail/component policies.
- Changes to Prometheus scrape targets or monitoring identities.
- Generation of heap dumps or diagnostic files and download/delete actions.

### 14.2. Protecting logs

- Never log secrets, authorization headers, cookies, or heap dump contents.
- Redact query parameters and request data that may carry tokens.
- Ship critical audits to independent storage.
- Restrict log deletion/modification rights.
- Synchronize clocks and record request IDs, application instances, principals, and endpoints.
- Set retention per data sensitivity and investigative needs.
- Monitor for disabled audits or altered log destinations.

### 14.3. Anomaly signals

- Sensitive endpoints accessed from public IPs or unexpected namespaces.
- Bursts of `env`/`configprops`/`mappings` requests from one principal.
- `heapdump`/`threaddump` generated outside incident windows.
- Log levels raised to `DEBUG`/`TRACE` on sensitive packages.
- `shutdown` invoked or unusual request methods observed.
- Prometheus scrapes from new sources or sudden request spikes.
- Spikes in `401`/`403` on management paths.
- Management ports appearing in new load balancers or ingresses.
- Remote JMX enabled outside change windows.
- Health details abruptly exposed broadly.

Correlate application logs, Spring Security events, proxy/load balancer logs, Kubernetes audits, cloud network logs, and configuration change history. Do not rely solely on application access logs if proxies or network paths can be bypassed.

## 15. Incident response when Actuator is exposed

If management endpoints are found unintentionally public, determine which endpoints were reachable, for how long, and what data was returned.

Reference procedure:

1. Identify application, version, environment, management port/path, and exposed endpoints.
2. Trace access paths across ingress, load balancers, Services, JMX, or port mappings.
3. Isolate unauthorized access paths using network rules/proxy policies per emergency change process.
4. Collect access logs, authentication events, config snapshots, and network evidence.
5. Determine which endpoints were invoked, principals/sources, response sizes, and timestamps.
6. If `env`/`configprops`/`heapdump` could have exposed credentials, rotate/revoke affected credentials.
7. Inspect `loggers`, `shutdown`, and state-changing operations.
8. Check whether artifacts/heap dumps/diagnostic files were downloaded or stored insecurely.
9. Fix allowlists, authentication/authorization, management networking, and data minimization.
10. Re-verify with authorized and unauthorized requests from distinct network zones.
11. Update inventories, incident records, and review services sharing templates/configs.

Merely changing the management path or port does not remediate exposed credentials. Whenever secrets or tokens may have appeared in responses, assess and revoke them per incident procedures.

## 16. Example: Prometheus scraping and operator access

A Spring Boot application runs in Kubernetes. Operations needs Prometheus to scrape metrics, while operators need health details during incidents. Initially, all Actuator endpoints were exposed via wildcard, the management port sat in a shared Service, and Ingress had a wildcard path forwarding to Pods.

Review findings:

- `env`, `configprops`, `mappings`, and `heapdump` were reachable via ingress.
- Health details disclosed databases and brokers.
- Prometheus endpoints carried labels containing tenant identifiers.
- `loggers` allowed changing log levels without a dedicated role.
- Monitoring service accounts held broader permissions than scraping required.

Improved design:

1. Include only `health`, `info`, and `prometheus` over HTTP; disable or remove unnecessary endpoints.
2. Disable JMX exposure if unneeded and inspect JVM remote JMX separately.
3. Separate the internal management Service from public Ingress.
4. NetworkPolicy allows only the monitoring namespace to reach required metrics and probes.
5. Prometheus uses an identity restricted to scraping; operators authenticate separately.
6. Health probes return minimal status; details require role `OPS`.
7. Strip tenant/user identifiers from metric labels and check cardinality.
8. Disable `shutdown`; restrict `loggers` and audit log-level modifications.
9. Never expose `env`/`configprops`/`heapdump`/`mappings` to general callers.
10. Alert if management routes or ports appear in ingress/load balancers.

The updated design preserves observability while confining endpoints to consumers and trust boundaries. Monitoring needs no administrative privileges; operators do not need routine heap dump downloads; public users never see management interfaces.

## 17. Security baseline for Actuator exposure

| Domain | Recommended baseline |
|---|---|
| Inventory | Record endpoint IDs, versions, exposure, owners, consumers, and management paths |
| Exposure | Allowlist required endpoints; avoid wildcards in production |
| Enabled/access | Disable unused endpoints; restrict read-only where supported by version |
| HTTP | Management listeners/ports excluded from public ingress |
| JMX | Disabled if unneeded; remote JMX enforces authentication, TLS, and network limits |
| Authentication | All management endpoints enforce explicit identities |
| Authorization | Per-endpoint/operation and role permissions; separate probes, scrapers, operators |
| Health | Minimal status for probes/public; details only for authorized callers |
| Env/configprops | Never broadly exposed; never rely solely on default sanitization |
| Diagnostics | `heapdump`/`threaddump` restricted to privileged workflows and protected storage |
| Write operations | Disable `shutdown` if unneeded; restrict `loggers`/cache mutations |
| Metrics | Internal scrape only, no PII/secrets in labels, control cardinality |
| Network | Firewalls/NetworkPolicies, private Services, proxy routes, and port mappings reviewed |
| Logging | Audit requests and admin actions, redaction, retention, and independent sinks |
| Configuration | Review profiles, env overrides, config servers, and runtime properties |
| Incident | Capability to isolate routes, rotate credentials, and assess exposure |
| Lifecycle | Re-review on Spring Boot upgrades, new endpoints, or ingress/monitoring changes |

Exceptions require owners, justifications, specific endpoints, network scopes, expirations, and compensating controls. Never use secret management paths or IP allowlists as sole controls.

## 18. Controlled Actuator exposure review process

Reviews should trace from endpoints out to networks and callers:

1. **Lock scope:** service, Spring Boot version, environment, cluster/account, domain, and management port.
2. **Build endpoint inventory:** enabled, access, HTTP/JMX exposure, paths, and operations.
3. **Collect runtime config:** profiles, environment overrides, config servers, JVM arguments, and deployment manifests.
4. **Diagram data flows:** clients, proxies, ingress, Services, listeners, Spring Security, and endpoints.
5. **Classify consumers:** health probes, Prometheus, operators, support tools, and application users.
6. **Check authentication:** tokens, mTLS, Basic/sessions, service identities, and secret lifecycles.
7. **Check authorization:** endpoints/operations, role mappings, filter chain ordering, and CSRF.
8. **Check network:** port mappings, routes, ingress, JMX, NetworkPolicies, firewalls, and direct backend access.
9. **Inspect responses:** health details, `info`, metric labels, `env`/`configprops`, `mappings`, and diagnostic outputs.
10. **Inspect write operations:** `loggers`, `shutdown`, caches, and side-effecting endpoints.
11. **Check audits:** requests, denied accesses, admin changes, dump creation, and configuration updates.
12. **Model attack paths:** external/internal callers → routes/ports → Actuator endpoints → data/operations.
13. **Remediate:** allowlists, authorization, network isolation, redaction, and endpoint disablement.
14. **Re-verify:** test authorized/unauthorized callers from each network zone and confirm unlisted endpoints are blocked.

Only test authorized applications and environments. Never trigger large heap dumps, invoke `shutdown`, or alter production log levels merely to prove risk. Use staging/test instances, test endpoints, and dedicated identities.

## 19. Testing checklist

| Scenario | Expected outcome |
|---|---|
| Public caller accesses `env`/`configprops` | Rejected or endpoint unexposed |
| Public caller accesses `heapdump`/`threaddump` | Rejected |
| Caller lacking role `OPS` accesses `mappings`/`beans` | Rejected |
| Monitoring identity calls `prometheus` | Permitted within approved network/scope |
| Workload outside monitoring namespace calls `prometheus` | Blocked per policy |
| Health probe calls liveness/readiness | Receives only minimal required status |
| Unauthorized caller requests health details | Components/details hidden |
| HTTP management port published to public ingress | Detected and prevented |
| Unapproved remote JMX | No remote access path exists |
| New endpoint added after upgrade | Does not become public outside allowlist |
| `env` custom key contains mock token | Response omits value; endpoint protected |
| Metric labels contain user/tenant identifiers | Stripped or replaced with non-identifying labels |
| Caller attempts to modify log levels | Only authorized operators succeed |
| `shutdown` endpoint invoked | Endpoint disabled or caller lacks permissions |
| CSRF/session request to state-changing endpoint | Protected by appropriate mechanism |
| Management route added to ingress | Triggers alert/change review |
| Security filter chain modified | Tests confirm management paths still require permissions |
| Access logs show `heapdump` or `env` request | Audited with protected response metadata |
| Spring Boot upgraded | Endpoints/exposure/defaults re-reviewed |

Record service ID, Spring Boot version, endpoint ID, test identity, source network, HTTP status, request ID, and timestamp. Never save heap dumps, secrets, tokens, or sensitive responses in reports.

## 20. Common mistakes

- **Exposing all endpoints via wildcard:** new or sensitive endpoints become unexpectedly public.
- **Disabling HTTP while forgetting JMX:** MBeans can still provide an access path.
- **Assuming a separate management port is private:** containers, Services, or LoadBalancers can still publish that port.
- **Using obscure paths as security:** changing base paths does not replace authentication/authorization.
- **Relying solely on IP allowlists:** compromised internal workloads can still call endpoints.
- **Assuming `health` is harmless:** details can reveal dependencies and infrastructure state.
- **Trusting default sanitization of `env`/`configprops`:** custom properties may go unrecognized as sensitive.
- **Exposing `heapdump` to support:** dumps can contain tokens, sessions, and user data.
- **Allowing broad `loggers` mutations:** `DEBUG`/`TRACE` can leak data and spike load.
- **Enabling `shutdown` without separate authorization:** callers can cause service outages.
- **Sharing one credential for scrapers and operators:** permissions are hard to bound and trace.
- **Allowing Prometheus scrapes from broad networks:** metrics disclose internal structure and activity.
- **Putting PII into metric labels:** increases cardinality and creates data leakage channels.
- **Checking only source config:** misses runtime overrides, config servers, ingress, and port mappings.
- **Skipping reviews after framework upgrades:** endpoints or default behaviors can shift between versions.

## 21. Self-check

1. What is Actuator and why does it expand the configuration attack surface?
2. How do enabled, access, exposure, and network reachability differ?
3. What access paths do HTTP exposure and JMX exposure create?
4. Why can the `health` endpoint reveal topology and dependency status?
5. How can `env`/`configprops`, `mappings`, and `beans` aid reconnaissance?
6. What sensitive data can `heapdump` and `threaddump` contain?
7. Why do separate management ports or obscure paths not replace authentication/authorization?
8. How should the `prometheus` endpoint restrict networking and metric labels?
9. Why should permissions for health probes, metrics scrapers, and operators be separated?
10. When using Spring Security, how must filter chain order, authorization, and CSRF be verified?
11. When Actuator is found exposed, why must potentially leaked credentials and JMX/proxy routes be checked?
12. How must inventories link endpoints, identities, network routes, response data, and audit evidence?

Once able to answer these questions, you can inventory Actuator endpoints by protocol and environment, distinguish exposure from authorization, restrict networks/callers, minimize returned data, and detect management config changes. A secure Actuator still supports operations effectively while publishing only exact endpoints, to exact identities, over exact network paths, with only necessary information.
