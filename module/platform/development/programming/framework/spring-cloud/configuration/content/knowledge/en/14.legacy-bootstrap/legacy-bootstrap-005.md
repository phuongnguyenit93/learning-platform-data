# Locating Config Server via Service Discovery and Startup Overhead

In the legacy Config First Bootstrap model, the Config Client needs to know the Config Server address before creating the main application context. If the server address varies across environments or has multiple instances, hardcoding `spring.cloud.config.uri` in every application increases operational overhead. Discovery First Bootstrap solves this by using `DiscoveryClient` to locate the Config Server through a service registry such as Eureka or Consul.

In exchange, the client must contact the service registry before calling the Config Server. Spring Cloud describes this as an extra network round trip during startup. Thus, discovery-first decouples clients from fixed host/port addresses, while placing the registry on the startup critical path and increasing initial latency.

## 1. How Do Config First and Discovery First Differ?

Both approaches fetch configuration from the Config Server, but they differ in how the server address is determined:

| Startup mode | How Config Server is located | Advantages | Cost/conditions |
|---|---|---|---|
| Config First | Client uses a fixed URI in `bootstrap.yml`, environment variables, or system properties | Simple path, no registry lookup needed | Must manage addresses when host/port changes; requires separate load-balancing/DNS mechanism for multiple instances |
| Discovery First | Client uses `DiscoveryClient` to look up a service ID in Eureka, Consul, or a compatible registry | Config Server can change addresses without updating client URIs | Adds a network lookup at startup; registry must be available and reachable |

With Config First, the client typically calls `http://config-server:8888` directly. With Discovery First, the client asks the registry: "Which instances are registered under service ID `configserver`?" Only after receiving instance details does the client call that instance's configuration endpoint.

Discovery First does not replace the Config Server. The service registry only helps locate the server's address and metadata. Application configuration is still read from the Environment Repository used by the Config Server, such as Git.

## 2. Discovery First in Legacy Bootstrap

Legacy bootstrap is the mechanism for initializing remote configuration before the main application context. In modern Spring Cloud versions, bootstrap is no longer enabled automatically merely by having Config Client on the classpath. It can be enabled by adding `spring-cloud-starter-bootstrap` or setting `spring.cloud.bootstrap.enabled=true` via an environment variable or Java system property.

Maven dependency example on the Config Client side, omitting explicit versions when the project already uses the Spring Cloud BOM:

```xml
<dependencies>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-config</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-bootstrap</artifactId>
    </dependency>
    <dependency>
        <groupId>org.springframework.cloud</groupId>
        <artifactId>spring-cloud-starter-netflix-eureka-client</artifactId>
    </dependency>
</dependencies>
```

If using Consul, replace the Eureka Discovery Client with the corresponding discovery starter. Do not include multiple implementations simultaneously unless intentionally combining them.

Once bootstrap is enabled, `bootstrap.yml` is loaded early to supply the information needed to locate the Config Server. This is the appropriate place to declare the service registry that the client must contact before receiving remote configuration.

## 3. Configuring Config Client to Locate Config Server via Eureka

Example `bootstrap.yml` on the `order-service` side:

```yaml
spring:
  application:
    name: order-service
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
      fail-fast: true
      request-connect-timeout: 2000
      request-read-timeout: 5000

eureka:
  client:
    serviceUrl:
      defaultZone: http://eureka-server:8761/eureka/
```

Meaning of the properties:

- `spring.application.name` is the client service name. Config Server typically uses this name to select configuration files such as `order-service.yml` and `order-service-prod.yml`.
- `spring.cloud.config.discovery.enabled: true` enables Config Server lookup via `DiscoveryClient`; by default this property is `false`.
- `spring.cloud.config.discovery.service-id` is the service name the client asks the registry to find. The default value is `configserver`.
- `eureka.client.serviceUrl.defaultZone` provides the registry address. This address must be available in bootstrap or local sources before the client downloads configuration from the Config Server. For Eureka, `defaultZone` is a case-sensitive map key; keep this exact camelCase.
- `fail-fast: true` tells the client to halt startup if remote configuration cannot be fetched.
- `request-connect-timeout` and `request-read-timeout` set limits for connecting to and reading responses from the Config Server; they should not be interpreted as timeouts for all Eureka operations.

If the Config Server registers under another name, such as `central-config`, the client must use `service-id: central-config`. The service ID must match the actual registered name of the server, usually determined by `spring.application.name` on the Config Server.

Do not place the Eureka address solely in remote configuration on the Config Server. The client needs the registry address to find the Config Server; if the registry address itself had to be fetched from the Config Server, it would create an unstartable circular dependency.

## 4. Registering the Config Server with the Service Registry

The Config Server also needs a Discovery Client and must register with the same registry. Eureka dependency example on the Config Server side:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-netflix-eureka-client</artifactId>
</dependency>
```

Example Config Server application configuration:

```yaml
server:
  port: 8888

spring:
  application:
    name: configserver
  cloud:
    config:
      server:
        git:
          uri: https://git.example.com/platform/config-repository.git

eureka:
  client:
    serviceUrl:
      defaultZone: http://eureka-server:8761/eureka/
```

Here, `spring.application.name: configserver` sets the default registration name to match the client-side `service-id`. If the Config Server runs under a context path or needs to provide additional connection details, metadata can be declared in the service registration.

Example of Config Server serving APIs under the `/config` context path:

```yaml
server:
  servlet:
    context-path: /config

eureka:
  instance:
    metadataMap:
      configPath: /config
```

The Config Client can read `configPath` from metadata to call the correct path. If the Config Server uses HTTP Basic Authentication, Spring Cloud Config also supports `user` and `password` metadata to supply authentication credentials to clients. Only use this approach when the registry is tightly secured and metadata is not exposed to unrelated clients; prefer secret and authentication mechanisms aligned with your platform.

Registry metadata can be read by many service consumers. Do not put plaintext passwords or tokens into metadata if registry read access is unrestricted. For more complex authentication mechanisms, you may need to customize the Config Client's HTTP client to supply headers or bearer tokens.

### Registration delay and health status in Eureka

A newly started Config Server may not appear immediately in lookup results for all Eureka clients. Eureka uses heartbeats and registry caches to synchronize registrations; Spring Cloud Netflix documentation notes that this process can take several heartbeat intervals (the default heartbeat is 30 seconds). Therefore, if a client starts immediately after the server, the first lookup may not see the instance yet even though the Config Server port is open.

By default, Eureka determines whether an instance is alive based on heartbeats; Actuator status is not automatically propagated to the registry. If Eureka needs to reflect the application's health indicators, you can enable `eureka.client.healthcheck.enabled: true` in the Config Server's `application.yml`. Do not put this property in `bootstrap.yml`, because configuring health checks too early can cause the instance to register with status `UNKNOWN`.

When investigating "No instances available" errors, check the service ID, registration, heartbeat, registry fetch/cache, and health status. With Consul or other registries, catalog update timing and health checks have their own mechanisms; do not mechanically apply Eureka's intervals.

## 5. Discovery First Startup Flow

General sequence when a client uses legacy bootstrap and Discovery First:

```text
JVM starts
      |
      v
Enable legacy bootstrap
      |
      v
Read bootstrap.yml / environment variables / system properties
      |
      v
Initialize DiscoveryClient with registry address
      |
      v
Look up service ID: configserver
      |
      v
Receive Config Server host, port, and metadata
      |
      v
Call Config Server to fetch Environment for application/profile/label
      |
      v
Add remote property sources to Environment
      |
      v
Initialize main application context
      |
      v
Application ready to serve
```

Exact steps and how the Discovery Client initializes can vary by implementation and version, but the core point remains unchanged: the client must know how to reach the registry before the registry can tell it the Config Server's address.

## 6. Where Does Startup Overhead Come From?

With Config First, the client already has the URI and can connect to the Config Server directly. With Discovery First, the client needs an additional step to look up the service registration. Spring Cloud documentation describes this cost as an extra network round trip at startup.

Startup time can be modeled as:

\[
T_{startup} \approx T_{bootstrap} + T_{registry} + T_{config-fetch} + T_{backend} + T_{retry} + T_{context}
\]

Where:

- `T_bootstrap`: reading and initializing the bootstrap context and required clients.
- `T_registry`: connecting to and querying the service registration.
- `T_config-fetch`: making the HTTP call to the Config Server and receiving the Environment.
- `T_backend`: time for the Config Server to read its backend, e.g., Git fetch/clone if cache is not warm.
- `T_retry`: cumulative wait time if transient errors occur and retry is enabled.
- `T_context`: remaining work to create beans, run startup checks, and become ready to serve.

This is an analytical model, not an exact timing formula. Some operations may overlap or be cached. The additional overhead from discovery depends on network latency, registry response time, retry count, and connection health.

### Common sources of slowness

1. **Slow registry responses:** DNS, TLS, internal networking, or an overloaded registry makes instance lookups slow.
2. **Service ID not found:** the client waits for the registry to update registration or retries until timeout.
3. **Config Server not ready yet:** the registry already returns an instance, but the server is not yet serving HTTP or has not finished reading the Git repository.
4. **Cold Git backend:** the Config Server must clone/fetch the repository or Git host access is slow.
5. **Concurrent client startups:** after deployment, many instances query the registry and call the Config Server simultaneously, causing a traffic spike.
6. **Excessively long retry/backoff:** retry improves resilience to transient failures but prolongs startup when a dependency remains down.

Discovery First can therefore make startup slower than Config First, especially when the registry and Config Server sit in different network zones. The benefit is that clients do not need to know fixed addresses for individual Config Server instances.

## 7. Fail-Fast, Timeout, and Retry

An application must decide whether it is allowed to start when configuration cannot be retrieved. If database endpoints, security keys, or business limits must come from the Config Server, continuing startup with missing configuration can create hard-to-detect bugs. In that case, `spring.cloud.config.fail-fast: true` halts startup if configuration cannot be fetched.

Example connection and read timeout limits:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      request-connect-timeout: 2000
      request-read-timeout: 5000
```

Values in the example are in milliseconds and are only an illustrative starting point. Measure actual latency and set timeouts according to your system's SLOs. Config Server timeouts do not automatically configure timeouts for Eureka or Consul; the registry has its own connection and retry settings.

If the Config Server may be temporarily unavailable during deployments, bounded retry allows the client to try again before failing. How retry is configured depends on the Spring Cloud Config version:

**With Spring Cloud Config 5.1 and later**, retry uses Spring Framework's built-in support without needing the Spring Retry dependency, and can be enabled as follows:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        enabled: true
        max-attempts: 6
        initial-interval: 1000
        max-interval: 5000
        multiplier: 1.5
```

`max-attempts` includes the initial call. With six attempts, the client makes one initial call and up to five retries. Exponential backoff reduces pressure on the server when many clients fail simultaneously.

**With versions prior to 5.1**, traditional retry requires Spring Retry on the classpath; documentation for those versions requires adding `spring-retry` and `spring-boot-starter-aop`, along with `fail-fast: true`. Follow the guide matching the release train managed in your BOM; do not copy dependency configurations from older versions into newer ones without checking.

Config Client retry focuses on the configuration fetch process. Registry lookups have their own timeouts and retry mechanisms defined by the Discovery Client. Measure both segments to know whether slow startup is caused by the service registry or by the HTTP request to the Config Server.

## 8. Service ID, Multiple Instances, and Metadata

A service ID is a logical name, not a hostname or IP. For example, the client requests `configserver`, and the registry returns one or more instances registered under that name. When moving the Config Server to another host or changing its port, clients can still find it if registration is updated properly.

If the Config Server has multiple instances, the registry can return multiple service instances. Instance selection, load balancing, filtering unhealthy instances, and failover depend on the Discovery Client, load balancer integration, and library versions. Do not assume that merely registering multiple instances means every client will automatically fail over to another instance on every HTTP error.

Metadata helps the client construct the complete connection address. Common keys include:

| Metadata | Purpose |
|---|---|
| `configPath` | Context path of the Config Server if the API is not at root |
| `user` | HTTP Basic username when required by the server |
| `password` | HTTP Basic password when required by the server |

Metadata keys and how they are read depend on the Discovery Client. With Eureka, these values are typically placed under `eureka.instance.metadataMap`. With Consul, how metadata is declared and how the Config Client reads it may differ. Always verify what metadata the client actually receives from the registry rather than assuming all implementations behave identically.

## 9. Securing Discovery First Connections

Discovery First introduces another critical information source into the configuration flow: the service registry. Both registry connections and Config Server connections must be protected.

- Grant read permissions on service registrations by application identity if the registry supports ACLs.
- Secure registry endpoints with TLS and authentication; do not allow every workload to read all metadata unnecessarily.
- Do not store plaintext secrets in `bootstrap.yml`, source control, or public metadata.
- If `user`/`password` metadata must be used with Config Client's HTTP Basic mechanism, restrict registry read access and use environment variables/secret stores to inject values.
- Protect the Config Server with TLS, authentication, and per-client authorization.
- Never treat an obscure service ID as a security mechanism.
- Monitor registration changes to detect rogue instances or unexpected addresses.

Because bootstrap occurs before remote configuration is fetched, information needed to connect to the registry and perform initial authentication must come from protected local sources. You cannot use a secret that exists only inside the Config Server to authenticate the initial request to that same Config Server.

## 10. Measuring and Optimizing Startup Overhead

Do not measure only the total time from JVM launch until the application reports ready. Break down milestones to see which stage consumes time:

1. JVM starts and bootstrap context is created.
2. Discovery Client connects to the registry.
3. Service ID lookup request completes and returns instances.
4. Config Client connects to the Config Server.
5. Config Server completes the Environment fetch request.
6. Main application context finishes and health/readiness transitions to ready.

You can correlate Spring Boot startup timing logs, Discovery Client logs, Config Server HTTP access logs, and registry metrics. Attach correlation/request IDs if supported by your system to trace events across services.

Ways to reduce startup time:

- Place the registry close to client workloads and Config Server in terms of network topology.
- Use proper DNS, connection pooling, and TLS configuration; avoid repeated lookups caused by misconfigured registry settings.
- Ensure the Config Server registers as healthy before clients depend on it.
- With Eureka, account for heartbeat intervals and registry caching before starting clients; only enable health propagation in `application.yml` if needed.
- Keep the Git repository reasonably sized and use appropriate caching/cloning strategies on the Config Server.
- Set explicit timeouts, bounded retries, and progressive backoff.
- Avoid restarting many clients simultaneously; use rolling deployments or stagger startup times.
- Measure discovery time and config fetch time separately before changing architecture.

Do not optimize by disabling fail-fast if remote configuration is mandatory. If startup is allowed when the Config Server is unavailable, ensure safe defaults, validation, and alerts when running without remote property sources.

## 11. When Should You Use Discovery First?

Discovery First is generally suitable when:

- The Config Server may change host/port or run multiple instances.
- The system already runs Eureka, Consul, or a reliable service registry.
- Applications need to resolve endpoints by logical name rather than configuring per-environment addresses.
- The organization has clear registration, health-check, security, and monitoring processes for the registry.

Config First is usually simpler when:

- The Config Server has a stable endpoint via DNS, a load balancer, or a Kubernetes Service.
- There is no service registry, or the registry is not on the startup path.
- Startup latency requirements are strict and a single stable address is sufficient.
- The system aims to minimize dependencies that must be ready before an application starts.

In Kubernetes, a stable Service DNS such as `config-server.default.svc` can provide a fixed address to clients. In that scenario, a separate discovery client may not deliver benefits worth the added cost and dependencies. Base the decision on how the platform locates services and actual operational requirements.

## 12. Implementation Checklist

| Item | Condition to confirm |
|---|---|
| Legacy bootstrap | Bootstrap is enabled via starter or system/environment property |
| Discovery dependency | Config Client has the right Discovery Client implementation |
| Registry bootstrap | Registry address, credentials, and TLS are available locally before loading remote config |
| Config Server registration | Server registers under the right service ID and appropriate health status |
| Service ID | `spring.cloud.config.discovery.service-id` matches registered name; default is `configserver` |
| Metadata | `configPath` and auth details are declared accurately if needed |
| Timeout | Discovery and Config Server timeouts are configured and measured separately |
| Fail-fast | Clear decision on whether the app may start without remote config |
| Retry | Bounded retry, backoff, and configuration compatible with the Spring Cloud version |
| Startup metrics | Timestamps captured for registry lookup, config fetch, and application readiness |
| Security | Both registry and Config Server enforce authentication, TLS, and proper access control |

## 13. Key Principles to Remember

- Discovery First uses `DiscoveryClient` to locate the Config Server by service ID; `spring.cloud.config.discovery.enabled` defaults to `false`.
- The default service ID is `configserver`; it can be changed via `spring.cloud.config.discovery.service-id` and must match the Config Server's registered name.
- Legacy bootstrap must be enabled explicitly via `spring-cloud-starter-bootstrap` or `spring.cloud.bootstrap.enabled=true`.
- Registry address and authentication details must be available before the Config Client fetches remote configuration.
- Discovery First adds an extra network round trip at startup but allows the Config Server to change host/port without updating client URIs.
- `fail-fast` determines whether the app stops when configuration cannot be retrieved; retry helps survive transient failures but lengthens startup.
- Config Server timeouts and service registry timeouts are two separate configuration groups.
- Metadata keys `configPath`, `user`, and `password` can assist with URL construction and authentication; secure the registry to avoid exposing sensitive data.
- Measure registry lookup, config fetch, and application context creation times separately before optimizing startup.

Discovery First Bootstrap turns a fixed Config Server address into a service name resolved at startup time. This increases flexibility when deploying multiple instances or relocating the server, while adding the registry to the startup dependency path. When bootstrap data, service ID, metadata, timeouts, and retries are designed clearly, teams can balance service discoverability, availability, and time to readiness.

## References

- [Spring Cloud Config Client — Config First Bootstrap and Discovery First Lookup](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config Client 4.3 — Discovery First and retry](https://docs.spring.io/spring-cloud-config/reference/4.3/client.html)
- [Spring Cloud Netflix Eureka — Service Discovery](https://docs.spring.io/spring-cloud-netflix/reference/spring-cloud-netflix.html)
