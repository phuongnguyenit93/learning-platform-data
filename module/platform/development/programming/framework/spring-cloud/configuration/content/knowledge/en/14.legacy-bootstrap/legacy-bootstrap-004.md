# Config-First and Discovery-First in the Bootstrap Model

In the legacy bootstrap model of Spring Cloud Config Client, the application must locate the Config Server before it can download centralized configuration. There are two common server discovery approaches: **config-first**, where the client knows the Config Server URI ahead of time; and **discovery-first**, where the client queries a service registry to look up a Config Server instance by service ID.

Both approaches serve the same goal of fetching configuration by application, profile, and label. The difference lies in how the Config Server address is resolved, which infrastructure components are required, and how failures are handled when the service registry or Config Server is not yet available. Choosing the right model keeps startup predictable and avoids circular dependencies between the Config Server, service registry, and applications.

## 1. Bootstrap Context in the Legacy Config Client

In the legacy model, Spring Cloud creates a bootstrap context to load properties required to initialize the main application. The Config Client uses this context to locate the Config Server, send configuration requests, and add remote `PropertySource` instances into the `Environment`.

The properties needed to locate the server must be available before calling the Config Server. They are typically placed in `bootstrap.yml` or supplied via environment variables/startup arguments. For example, the client needs to know:

- `spring.application.name`: the application name for which the Config Server looks up configuration.
- The Config Server URI if using config-first.
- Service discovery settings and service ID if using discovery-first.
- Authentication and TLS details required to access the infrastructure.

General bootstrap flow:

```mermaid
flowchart TD
    A[Start Spring Boot client] --> B[Create bootstrap context]
    B --> C{Config Server lookup mode}
    C -->|Config-first| D[Read configured server URI]
    C -->|Discovery-first| E[Query service registry]
    E --> F[Resolve Config Server instance]
    D --> G[Connect to Config Server]
    F --> G
    G --> H[Request application / profile / label]
    H --> I[Load remote PropertySources]
    I --> J[Create main application context]
```

Config-first and discovery-first are two strategies for locating the Config Server during the bootstrap phase. They do not change the meaning of application, profile, or label in the configuration request.

## 2. Config-First: Declaring the URI Directly

With config-first, the client knows the Config Server address in advance. This is the simplest approach when the server address is stable or provided via deployment configuration.

Client `bootstrap.yml` example:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      uri: http://config-server.internal:8888
      fail-fast: true
```

The client connects directly to the declared URI. The Config Server receives the request for `orders-service` and the active profile, reads the configuration backend, and returns the property sources.

Advantages of config-first:

- No service registry is required to locate the Config Server.
- Fewer dependencies during the bootstrap phase.
- Easy to verify with `curl`, logs, and network configuration.
- Well-suited for stable DNS addresses, internal services, or small environments.

Limitations of config-first:

- The client must know the exact URI.
- When the Config Server changes hostname, port, or topology, client configuration or deployment configuration must be updated.
- If there are multiple Config Server instances, a stable address must sit in front of them, such as DNS, a load balancer, or a service virtual IP.

The URI can be supplied via an environment variable instead of hardcoding it in the file:

```bash
SPRING_CLOUD_CONFIG_URI=https://config.example.internal
```

With HTTPS, the client must trust the server certificate and validate the hostname. Timeouts, TLS, and authentication are separate settings; declaring the URI alone does not address those requirements.

## 3. Discovery-First: Locating Config Server via a Service Registry

With discovery-first, the client does not need to know a specific Config Server URI in advance. The client queries the service registry, looks up the Config Server's service ID, and uses an instance address published by the registry.

Example client `bootstrap.yml` using Eureka:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver
      fail-fast: true

eureka:
  client:
    service-url:
      defaultZone: http://eureka.internal:8761/eureka/
```

Two important properties:

- `spring.cloud.config.discovery.enabled: true` enables locating the Config Server through `DiscoveryClient`.
- `spring.cloud.config.discovery.service-id` specifies the service ID to look up. The default value is typically `configserver`; declaring it explicitly helps avoid name mismatches across environments.

The client also needs the corresponding discovery client dependency, such as `spring-cloud-starter-netflix-eureka-client` when using Eureka. For Consul or other registries, use the starter and configuration for that ecosystem.

Discovery-first is useful when:

- The Config Server has multiple instances and instance addresses can change.
- The infrastructure already has a service registry as a shared service discovery source.
- You want clients to locate the Config Server by service ID rather than storing physical addresses.
- Environments have different topologies while sharing the same service name.

In return, discovery-first introduces an extra dependency during bootstrap: the client must be able to reach the registry before fetching configuration from the Config Server.

## 4. Registering the Config Server with the Registry

For clients to discover the Config Server, the Config Server itself must register with the service registry. Example Eureka configuration on the Config Server side:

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
          uri: https://git.example.internal/platform/config-repo.git

eureka:
  client:
    service-url:
      defaultZone: http://eureka.internal:8761/eureka/
  instance:
    prefer-ip-address: true
```

The server application must also enable Config Server with `@EnableConfigServer` and include the discovery client dependency. `spring.application.name` must match the service ID looked up by clients—in this example, `configserver`.

`prefer-ip-address: true` is only appropriate when the IP address published by the registry is reachable from clients. In container or Kubernetes environments, consider using a hostname/service DNS that clients can resolve. An unreachable instance address causes discovery to return a result while the client still fails to connect.

When there are multiple Config Server instances, the registry publishes the registered instances. Instance selection or load balancing depends on the discovery client, load balancer, and configuration of the Spring Cloud version in use. Verify actual behavior instead of assuming every client is always distributed evenly.

## 5. What Must Be Available Before Loading Remote Config

Discovery-first does not eliminate the need for initial configuration. The client needs sufficient information to connect to the service registry, because the Config Server itself is what provides centralized configuration.

For example, the following properties must be available in the bootstrap context or an equivalent early configuration source:

```yaml
spring:
  application:
    name: orders-service
  cloud:
    config:
      discovery:
        enabled: true
        service-id: configserver

eureka:
  client:
    service-url:
      defaultZone: ${EUREKA_SERVER_URL:http://localhost:8761/eureka/}
```

Properties used to locate the registry cannot live solely inside the remote Config Server repository that the client cannot yet reach. If the client needs the Config Server to learn the Eureka address, yet needs Eureka to locate the Config Server, the system falls into a circular dependency.

Therefore, keep minimal details such as the registry URI, truststore, and registry access credentials in bootstrap configuration or a secure deployment mechanism. Remaining business configuration can be loaded from the Config Server after a successful connection.

## 6. Comparing Config-First and Discovery-First

| Criterion | Config-first | Discovery-first |
|---|---|---|
| Server lookup method | Uses a URI declared on the client. | Looks up a service ID in the registry. |
| Bootstrap dependencies | Config Server and network access to the URI. | Service registry, discovery client, Config Server, and network access to instances. |
| Instance address changes | Requires updating the URI or DNS/load balancer infrastructure. | Registry updates the instance list; client looks up by service ID. |
| Number of components to configure | Fewer. | More, due to requiring registry and discovery integration. |
| Best suited for | Stable addresses, simple environments. | Systems with service discovery and multiple dynamic instances. |
| Main risks | Stale URI or unavailable endpoint. | Registry unavailable, wrong service ID registered, or unreachable instance. |

Neither option is universally better. If a system does not yet have a service registry, config-first is usually easier to operate. If discovery is already a standard platform layer and the Config Server has multiple dynamic instances, discovery-first can reduce managing static URIs on each client.

## 7. Authentication, TLS, and Protecting Bootstrap Information

The Config Server typically serves internal configuration, so its endpoints may require authentication. In the legacy bootstrap model, the client can declare a username/password or corresponding credentials in bootstrap configuration:

```yaml
spring:
  cloud:
    config:
      username: ${CONFIG_SERVER_USERNAME}
      password: ${CONFIG_SERVER_PASSWORD}
```

Actual values should be provided from a secret manager or the platform's secret management mechanism. Never commit passwords, tokens, or private keys to configuration repositories.

With discovery-first, the registry only provides instance metadata; it does not replace authentication between the client and Config Server. The client still needs credentials or an appropriate token mechanism to call configuration endpoints. If the registry advertises an HTTPS URI, the client must trust the Config Server's certificate.

Also secure the connection to the registry. Use TLS and separate authentication credentials if the service registry requires them. Avoid exposing sensitive information in instance metadata, discovery logs, or health details.

## 8. Fail-Fast, Retry, and Startup Time

In legacy bootstrap, `spring.cloud.config.fail-fast: true` tells the application to fail startup if remote configuration cannot be fetched under the Config Client's conditions. This is appropriate when centralized configuration is mandatory for the service to operate safely.

Retry can be configured if the application has dependencies and settings compatible with the Spring Cloud version in use:

```yaml
spring:
  cloud:
    config:
      fail-fast: true
      retry:
        max-attempts: 5
        initial-interval: 1000
        max-interval: 4000
        multiplier: 1.5
```

Retry can help survive brief interruptions when the Config Server or registry is still starting up. However, retry does not replace readiness checks or proper dependency ordering. If the registry stays down for a long time, a discovery-first client still cannot locate the Config Server; increasing attempts only extends the wait time.

When budgeting startup time, account for accessing the registry, resolving instances, connecting to the Config Server, reading the configuration backend, and retry attempts. Coordinate connect timeout, read timeout, retry, and the platform's startup budget.

## 9. Common Errors

| Symptom | Possible cause | Resolution |
|---|---|---|
| Client connects to wrong Config Server address | Stale config-first URI or wrong port. | Check `spring.cloud.config.uri`, DNS, and deployment configuration. |
| Discovery cannot find `configserver` | Server not registered, mismatched service ID, or registry not updated yet. | Check `spring.application.name` on server and `discovery.service-id` on client. |
| Registry returns instance but client cannot connect | Advertised hostname/IP is unreachable from client. | Check instance metadata, DNS, network routes, and server port. |
| Client cannot reach registry during bootstrap | Registry URI, credentials, or TLS not configured locally. | Put minimal details in bootstrap configuration and verify registry connectivity. |
| Application startup hits circular dependency | Registry or Config Server itself needs config from Config Server to start. | Separate minimal infrastructure config from remote config. |
| Config Server found but returns `401`/`403` | Incorrect credentials or endpoint access permissions. | Check Config Server authentication separately from registry authentication. |
| Client gets config in one environment but not another | URI, service ID, DNS, or registry namespace differs. | Compare bootstrap properties and service registration across environments. |

## 10. Step-by-Step Diagnostic Procedure

When a client fails to fetch configuration, identify whether config-first or discovery-first is being used before investigating:

1. **Check bootstrap mode:** confirm the application enables the bootstrap context per the version in use and that `bootstrap.yml` is loaded.
2. **Check application:** confirm `spring.application.name` matches the configuration file name and what the client requests.
3. **If config-first:** check URI, DNS, port, TLS, authentication, and direct reachability from the client runtime.
4. **If discovery-first:** check registry connectivity, discovery client, service ID, registered instances, and advertised instance addresses.
5. **Check Config Server:** call the health endpoint and verify the server can read its Git/Native backend.
6. **Check request:** confirm the profile, label, and Environment response contain the expected property sources.
7. **Check logs:** correlate client, registry, and Config Server logs by timestamp to find the first failing step.

With config-first, you can test the endpoint directly:

```bash
curl -i http://config-server.internal:8888/orders-service/prod/main
```

With discovery-first, first verify that the registry has registered service ID `configserver` and returns valid instance addresses. Then test calling the Environment API using that instance address from the client's network environment.

## 11. Legacy Bootstrap vs. Config Data API

Config-first and discovery-first in this lesson focus on the legacy bootstrap context model, typically using `bootstrap.yml`, `spring.cloud.config.uri`, and `spring.cloud.config.discovery.*` properties.

Modern Spring Boot applications typically use the Config Data API with `spring.config.import`:

```yaml
spring:
  application:
    name: orders-service
  config:
    import: "configserver:http://config-server:8888"
```

The Config Data API has a different configuration loading mechanism and property source ordering than legacy bootstrap. Some discovery capabilities and related properties still depend on the release train and discovery client integration. When migrating, do not copy bootstrap configuration verbatim to the Config Data API without checking the documentation for the version in use.

For legacy projects, ensure the bootstrap context is enabled. In older Spring Cloud versions, bootstrap was typically enabled by default; in newer Spring Boot/Spring Cloud generations, `spring-cloud-starter-bootstrap` or corresponding configuration may be required to re-enable it. Follow the exact guide for the release train in your project.

## 12. Choosing the Right Strategy

Choose **config-first** when the Config Server has a stable URI, environments change infrequently, or the organization wants to keep bootstrap simple. A stable DNS alias or load balancer can hide instance changes without requiring client-side service discovery.

Choose **discovery-first** when the system already operates a reliable registry, the Config Server may scale or change instances frequently, and clients can access the registry right at bootstrap time. Ensure the Config Server registers under the correct service ID, instances advertise reachable addresses, and the registry does not circularly depend on configuration it helps distribute.

In both models, explicitly manage minimal bootstrap configuration, protect credentials, set sensible timeouts/retries, and test requests by application/profile/label before rolling out changes to production.

## 13. Summary

- Config-first uses a pre-declared Config Server URI, typically via `spring.cloud.config.uri` in bootstrap configuration.
- Discovery-first uses `spring.cloud.config.discovery.enabled: true` and `service-id` to locate the Config Server through a service registry.
- Discovery-first requires a discovery client, and the Config Server must register under the service ID looked up by clients.
- Registry access details must be available before fetching remote config; do not place settings needed to locate the Config Server solely inside the Config Server itself.
- Config Server discovery does not replace authentication, TLS, or verifying reachable instance addresses.
- `fail-fast`, retry, and timeouts must align with the availability of the registry, Config Server, and backend.
- When migrating from legacy bootstrap to the Config Data API, re-verify the loading mechanism and discovery behavior for your Spring Cloud version.
