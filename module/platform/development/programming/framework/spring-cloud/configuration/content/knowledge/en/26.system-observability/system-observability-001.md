# Monitoring Config Server and Repository Health

A Config Server is only useful when it can provide the right Environment to requesting applications. A running Java process returning HTTP 200 on the health endpoint does not guarantee it can read the Git repository, query the database, or retrieve secrets from Vault. Therefore, you need to monitor both the health of the Config Server itself and its ability to read repositories across actual applications, profiles, and labels.

Spring Boot Actuator provides health endpoints; Spring Cloud Config Server adds a health indicator to check the ability to retrieve configuration from `EnvironmentRepository`. Representative contexts can be configured so health checks verify the exact repositories and configuration versions that must be served. When integrating with a load balancer or Kubernetes, distinguish liveness from readiness: a backend failure typically renders a node unready to serve traffic, but does not necessarily mean the process needs to be restarted.

## 1. Layers to Observe

The health of a configuration system spans multiple layers:

~~~mermaid
flowchart TD
    A[Config Client] --> B[Load balancer / Config Server URL]
    B --> C[Config Server process]
    C --> D[EnvironmentRepository]
    D --> E[Git / JDBC / Vault / Native / Composite]
    C --> F[Actuator health]
    F --> G[Config Server health indicator]
    G --> D
    H[Metrics, logs, traces and alerts] --> F
    H --> C
    H --> D
~~~

| Layer | Question to Answer | Observable Signals |
|---|---|---|
| Process | Are the JVM and application still running? | Liveness, process/JVM metrics |
| HTTP server | Is the Config Server accepting requests? | Readiness, request rate, latency, HTTP status |
| Repository abstraction | Can the server build an Environment? | Config Server health indicator |
| Specific backend | Are Git, JDBC, Vault, or the filesystem accessible? | Health checks, backend logs, connection/query metrics |
| Actual configuration | Do critical applications/profiles/labels return complete properties? | Environment endpoint, metadata, smoke tests |
| Client impact | Can services fetch configuration and start up? | Client logs, startup failures, refresh results |

Do not collapse everything into a single signal. A Config Server can be UP while a specific repository or label is failing; conversely, a secondary backend may fail while applications that do not use it continue running normally.

## 2. Adding Spring Boot Actuator to Config Server

Config Server needs Actuator to expose health endpoints. With Maven:

~~~xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-config-server</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.boot</groupId>
        <artifactId>spring-boot-starter-actuator</artifactId>
    </dependency>
</dependencies>
~~~

The Config Server application also needs server mode enabled:

~~~java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.cloud.config.server.EnableConfigServer;

@SpringBootApplication
@EnableConfigServer
public class ConfigServerApplication {

    public static void main(String[] args) {
        SpringApplication.run(ConfigServerApplication.class, args);
    }
}
~~~

Expose health and info over HTTP:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      show-details: when-authorized
~~~

Actuator only exposes a limited set of endpoints by default. Only add endpoints actually needed for monitoring. Do not expose `env`, `configprops`, `beans`, or broad administrative endpoints to public networks just so a monitoring tool can read health.

If using a separate management port or base path, the health URL changes according to the configuration:

~~~yaml
management:
  server:
    port: 9001
  endpoints:
    web:
      base-path: /manage
      exposure:
        include: health,info
~~~

In that case, the health endpoint resides at `/manage/health` on port 9001. Configure the load balancer and monitoring to use the right port/path; do not assume every deployment uses `/actuator/health` on the application port.

## 3. Reading Overall Health

Call the endpoint:

~~~bash
curl --fail https://config-server.internal/actuator/health
~~~

A successful response conceptually looks like this:

~~~json
{
  "status": "UP",
  "components": {
    "diskSpace": {
      "status": "UP"
    },
    "ping": {
      "status": "UP"
    },
    "configServer": {
      "status": "UP"
    }
  }
}
~~~

The exact component list depends on dependencies, Spring Boot/Spring Cloud versions, and registered health contributors. The Config Server health indicator usually appears under the `configServer` component. If health details are hidden, unauthorized callers may only see the overall status.

`UP` means the configured health contributors reported a healthy state at check time. It does not prove every application/profile/label in the repository is valid, nor does it prove every client has received new configuration.

You can query an individual component if endpoint settings and access permissions allow:

~~~bash
curl --fail https://config-server.internal/actuator/health/configServer
~~~

If the component ID differs in the version you use, inspect the component list in the overall health response and use the exact published ID. Do not rely on a hard-coded path if you have customized the health contributor.

## 4. What Does the Config Server Health Indicator Check?

Spring Cloud Config Server includes a health indicator for `EnvironmentRepository`. By default, the health indicator performs a sample Environment lookup using the configured repository. The purpose is to confirm the server can construct an Environment from the backend.

With a Git backend, this operation can confirm the repository can serve a sample context from the current local clone/cache. Do not assume it always forces the server to fetch the remote Git repository on every health check. If you need to confirm new commits have arrived, inspect the `version` metadata or run a smoke test against a specific label.

With JDBC, the health check confirms a sample configuration query can execute via the repository. With Vault or a composite backend, the result depends on how the corresponding `EnvironmentRepository` reads data and handles errors. A successful health check on the default context does not guarantee every path, policy, or member repository can serve all applications.

The health indicator is useful for catching common backend failures, but it must be supplemented with representative checks for the system's critical configurations.

## 5. Configuring Health Checks by Application, Profile, and Label

You can declare repository contexts for the health indicator to check. For example:

~~~yaml
spring:
  cloud:
    config:
      server:
        health:
          enabled: true
          repositories:
            orders-production:
              name: orders-service
              profiles: prod
              label: release-2026.11
            payments-production:
              name: payment-service
              profiles: prod
              label: release-2026.11
            catalog-staging:
              name: catalog-service
              profiles: staging
              label: main
~~~

Each entry represents an application, profile, and label triple that Config Server should attempt to read. An entry key like `orders-production` is the check identifier in the health report; `name` is the requested application.

Choose contexts with operational meaning:

- The most critical applications in production.
- Profiles actually deployed in practice.
- Release labels that need to be served.
- Member repositories in a composite setup if they have separate access paths.

There is no need to list every profile and label combination if they add no diagnostic value. Too many health checks can increase backend requests, slow down the health endpoint, and make overall status overly sensitive to low-priority contexts.

Exact property names and detailed configuration options may vary across release trains. Cross-check the configuration metadata of the exact Spring Cloud Config version in your project when using advanced health settings.

## 6. Disabling or Tuning Health Checks

In some environments, you can disable the Config Server health indicator:

~~~yaml
spring:
  cloud:
    config:
      server:
        health:
          enabled: false
~~~

Only disable it with a clear reason, such as when backend health is monitored by another dedicated mechanism and the current health contributor causes overly expensive checks. When disabled, `/actuator/health` may still report UP even if Config Server cannot read the repository. Replace it with an appropriate readiness signal if the load balancer or orchestrator relies on health to route traffic.

If health checks are slow, first examine the number of checked contexts, backend access duration, timeouts, and cache behavior. Do not set unbounded timeouts or disable health merely to mask connectivity errors.

## 7. Distinguishing Liveness and Readiness

The two probes serve different purposes:

- **Liveness:** Is the process still alive and able to continue running? If liveness fails, the orchestrator may restart the container.
- **Readiness:** Can the instance serve configuration requests right now? If readiness fails, the load balancer/orchestrator should stop sending new requests to that node.

Enable health probes:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info
  endpoint:
    health:
      probes:
        enabled: true
~~~

Commonly used URLs:

~~~text
/actuator/health/liveness
/actuator/health/readiness
~~~

For Config Server, avoid putting all remote dependencies into liveness. If the Git remote temporarily loses connectivity, continuously restarting every Config Server can increase load and eliminate the ability to serve from usable clones/caches. Repository checks can be added to readiness based on system requirements so a node stops receiving new requests when it cannot read required configuration.

Example of adding the Config Server health contributor to the readiness group:

~~~yaml
management:
  endpoint:
    health:
      probes:
        enabled: true
      group:
        readiness:
          include: readinessState,configServer
~~~

The `configServer` contributor name should be confirmed from the actual health response. If the application has custom health indicators or a version assigns a different ID, use the exact ID. Including the backend in readiness means a backend outage can remove nodes from the load balancer; choose this policy based on cache-serving capability and consistency requirements.

## 8. Monitoring Git Repositories

With a Git backend, monitor both the readability of the local clone and synchronization status with the remote:

- Did clone-on-start succeed?
- Does the repository have the branch/tag/commit label that needs to be served?
- Are repository read credentials still valid?
- Is the Git remote experiencing timeouts, rate limits, or TLS errors?
- Which commit is each Config Server replica serving?
- Is the clone/cache corrupted or out of disk space?

Example Git configuration:

~~~yaml
spring:
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repo.git
          default-label: main
          clone-on-start: true
          refresh-rate: 30
~~~

`refresh-rate` controls the minimum interval between repository refreshes according to the Git backend mechanism of the version in use; a value of `0` typically requests a fetch on every access. Weigh load on the Git remote and update latency before choosing a value. Do not assume health checks always force a remote refresh.

The Environment response can contain metadata such as `version` when provided by the backend. Call a representative endpoint:

~~~bash
curl --fail \
  https://config-server.internal/orders-service/prod/release-2026.11
~~~

Compare `version`, `label`, `profiles`, and property sources across replicas. Using immutable tags or commit SHAs makes verifying consistency much more predictable than using mutable branches.

## 9. Monitoring JDBC, Vault, Native, and Composite Repositories

Health checks should reflect how each backend is actually used:

| Backend | Recommended Checks | Risks to Monitor |
|---|---|---|
| JDBC | Representative context query, connection pool, schema | DB failover, timeout, replica lag, missing rows |
| Vault | Authentication using Config Server identity, reading permitted paths | Expired token/lease, policy changes, TLS or Vault cluster errors |
| Native filesystem | Reading representative files, checking mounts and permissions | Disconnected volume, missing files, non-atomic rollouts |
| Composite | Checking each member source and merged result | One backend failing, priority order changes, out-of-sync data |

With a composite repository, an aggregated context might still return an Environment even if one backend fails to provide data for that key. If a member backend is required, create a dedicated health check for a path or context that requires it and track the status of each source.

Do not check only the TCP port. A successful connection does not prove the identity has permission to read the right path, that the database query runs, or that the Git label exists.

## 10. Verifying Actual Configuration via the Environment Endpoint

The health indicator is a general check; to verify a specific configuration, call the Environment endpoint:

~~~bash
curl --fail \
  https://config-server.internal/orders-service/prod/release-2026.11
~~~

Verify:

1. `name` matches the application.
2. `profiles` matches the profile.
3. `label` matches the requested ref.
4. `version` matches the expected backend commit or version if provided.
5. `propertySources` contains all required configuration sources.
6. Required keys exist and have valid types/values.

Do not dump the entire response into monitoring logs if it may contain sensitive data. Use a smoke test script that extracts only metadata and non-sensitive keys. For decrypted secrets, check only presence or bindability; do not print plaintext.

PowerShell example displaying only metadata:

~~~powershell
$environment = Invoke-RestMethod -Uri "https://config-server.internal/orders-service/prod/release-2026.11"

[PSCustomObject]@{
    Name = $environment.name
    Profiles = ($environment.profiles -join ",")
    Label = $environment.label
    Version = $environment.version
    PropertySourceCount = $environment.propertySources.Count
}
~~~

## 11. Using Readiness via a Load Balancer

If there are multiple Config Server replicas, the load balancer should only route requests to ready nodes. A load balancer health check configuration might look like:

~~~text
GET /actuator/health/readiness
Expected status: 200
Interval: based on SLO and recovery time
Timeout: shorter than Config Client request timeout
Unhealthy threshold: sufficient to avoid dropping nodes on a transient network glitch
~~~

These are conceptual parameters; exact values depend on infrastructure. Avoid setting an interval so short that a slow Git fetch causes all nodes to be marked unhealthy simultaneously.

If readiness depends on repositories, check whether the backend can serve from cache. A node unable to fetch the remote but still able to serve cached configuration can be considered ready under a policy that accepts stale config; in that case, expose a separate degraded status and set a staleness limit. If configuration must always be up to date, readiness should fail when the source cannot be verified.

## 12. Metrics and Alerting

Actuator health shows status at the moment of the call; metrics show trends and impact:

- Request rate and latency of Config Server endpoints.
- HTTP 4xx/5xx rates and timeouts.
- Request counts by application/profile if safely instrumented.
- JVM heap, garbage collection, CPU, and thread usage.
- Git fetch/clone duration and remote access errors.
- JDBC connection pool usage, query latency, and failure rate.
- Vault authentication/read failures.
- Ready replica count and time a node spends removed from the pool.
- Client startup failures, refresh failures, and retry counts.

If using Prometheus, add the registry and expose the endpoint:

~~~xml
<dependency>
    <groupId>io.micrometer</groupId>
    <artifactId>micrometer-registry-prometheus</artifactId>
</dependency>
~~~

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,prometheus
~~~

Scrape `/actuator/prometheus` from a secured monitoring network. Do not create high-cardinality metric labels such as commit SHA, request ID, or arbitrary property names. That metadata fits better in logs or events.

Alerts should be based on impact symptoms:

- Zero Config Server replicas ready.
- Environment request error rate exceeding threshold.
- Sustained p95/p99 latency increase.
- Repeated repository health failures.
- Config Server returning an older version than the approved release.
- Vault/JDBC/Git authentication failures.
- Clients unable to retrieve configuration during startup or refresh.

Do not alert on a single slow health check. Use evaluation windows, consecutive failure counts, and service impact severity.

## 13. Logs and Traces for Root-Cause Analysis

Logs should help identify which request failed and on which backend:

- Correlation ID or trace ID.
- Config Server instance handling the request.
- Requested application, profile, and label.
- Selected backend repository.
- Processing duration and error type.
- Returned commit/version if available.

Do not log passwords, tokens, private keys, plaintext secrets, or entire property sources. For authentication errors, record the error type and a masked principal per policy—never log credentials.

Distributed tracing can link requests from Config Client through the load balancer to Config Server and the backend if components are instrumented. Traces should help distinguish wait time at the gateway, Config Server, and backend. Do not put sensitive configuration values into span attributes.

## 14. Protecting Health and Monitoring Endpoints

Health details can reveal hostnames, repository names, backend paths, authentication errors, or internal topology. You should:

- Expose only necessary endpoints.
- Restrict the management port via private networks or network policies.
- Protect health details and metrics with authentication/authorization where appropriate.
- Use HTTPS when endpoints traverse untrusted networks.
- Grant read-only access to monitoring systems.
- Do not expose the Environment endpoint to periodic probes.
- Do not display secret values in Actuator.
- Separate the load balancer probe endpoint from detailed operator endpoints if needed.

The readiness endpoint may be accessed unauthenticated by the load balancer inside a private network, whereas health details should be restricted to operators. The exact design must balance probe requirements and platform security policies.

## 15. Investigation Workflow When Health Reports DOWN

When Config Server health transitions to DOWN or readiness fails:

1. Identify which component reports DOWN in the health response.
2. Check the Config Server process, HTTP server, and resource usage.
3. Identify which application/profile/label health check is failing.
4. Inspect the corresponding backend: Git, JDBC, Vault, filesystem, or composite component.
5. Verify network, DNS, TLS, credentials, and permissions directly from the Config Server instance.
6. Call a representative Environment endpoint to capture the exact error; avoid printing secrets.
7. Compare Config Server replicas if running multiple nodes.
8. Determine whether the issue is transient, a configuration error, or a backend change.
9. Restore the backend or roll back configuration; monitor readiness before returning the node to the pool.
10. Verify that Config Clients have re-fetched configuration and dependent services have recovered.

If only one repository context is failing, determine which applications depend on that context. It may not be necessary to remove every Config Server from the pool if other contexts remain servable and availability policy permits; however, never report the entire system healthy while a mandatory configuration cannot be read.

## 16. Common Issues

| Symptom | Possible Cause | How to Check |
|---|---|---|
| `/actuator/health` UP but clients fail to fetch config | Health checks only a sample context or not the required label | Add representative repository health checks and Environment smoke tests |
| `configServer` DOWN | Repository cannot build an Environment | Check health details, backend logs, and application/profile/label |
| Git health UP but configuration is stale | Local clone/cache has not fetched new commits | Compare `version`, check `refresh-rate`, and remote fetch |
| Only one application fails | Application-specific context or profile-specific path missing/wrong | Call the exact Environment endpoint for that application |
| Vault health/read fails | Token, policy, lease, or TLS error | Verify identity and path from Config Server |
| JDBC health fails | Database down, wrong schema, or query timeout | Check connection pool, schema, and DB metrics |
| Readiness flaps continuously | Probe overly sensitive or unstable backend timeouts | Adjust thresholds, timeouts, and readiness dependencies |
| All nodes removed from load balancer | Readiness depends on a globally failing backend | Inspect shared backend and degraded/cache policy |
| Health details do not appear | `show-details` or access permissions disallow it | Check authorization and Actuator configuration |
| Metrics endpoint returns 404 | Registry not added or endpoint not exposed | Check dependencies and management exposure |

## 17. Production Observability Checklist

- [ ] Config Server has Actuator and exposes only necessary endpoints.
- [ ] Health response includes the Config Server component when applicable.
- [ ] Representative health check contexts are configured for critical applications/profiles/labels.
- [ ] Clarified whether health checks inspect local cache or remote backend.
- [ ] Liveness and readiness serve distinct purposes.
- [ ] Readiness reflects configuration-serving capability per SLO.
- [ ] Git/JDBC/Vault/native/composite backends have appropriate monitoring signals.
- [ ] Environment smoke tests exist for critical releases/labels.
- [ ] Versions are compared across Config Server replicas.
- [ ] Metrics exist for HTTP, JVM, backend latency, and error rates.
- [ ] Alerts are based on symptoms and sustained duration.
- [ ] Logs/traces contain no secrets or full configuration dumps.
- [ ] Health details and management endpoints are secured.
- [ ] Runbooks exist for investigating DOWN, degraded, and backend failover states.

Effective health monitoring must answer two questions: is Config Server still running, and can it provide the exact configuration set applications require? Actuator together with the Config Server health indicator forms the checking foundation; representative contexts, Environment smoke tests, backend metrics, and readiness policies help detect operationally meaningful failures. By clearly separating liveness, readiness, and data freshness, operations teams can handle repository incidents without causing extra disruption from misguided restarts or node removals.
