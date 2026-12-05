# Separating Consul Config from Consul Service Discovery

Spring Cloud Consul integrates Consul with Spring Boot applications through multiple independent features. **Consul Config** reads configuration from Consul Key/Value (KV) and places values into the Spring `Environment`. **Consul Service Discovery** registers instances into the service catalog, performs health checks, and enables applications to look up other services' addresses. Both features connect to the Consul Agent, yet serve two different purposes.

An application can use Config without registering as a service, use Discovery without reading KV, or enable both. Choosing the right starter and `enabled` property reduces unnecessary dependencies, ACL permissions, and startup behaviors. In particular, do not treat the fact that an application can connect to Consul as proof that it has registered as a service or loaded configuration.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish Consul KV configuration from the Consul service catalog.
- Choose starters for Config-only, Discovery-only, or both.
- Load configuration from Consul using `spring.config.import`.
- Understand context paths by application name, profile, and default context.
- Distinguish Config Watch from Catalog Watch.
- Enable or disable Config and Discovery independently.
- Verify ACL tokens, health checks, service registration, and loaded configuration.

## 1. Two Features, Two Types of Data

Consul provides multiple APIs. Spring Cloud Consul uses different APIs for configuration and discovery:

| Feature | Consul data used | Result in the application |
|---|---|---|
| Consul Config | KV store: keys, values, and configuration contexts | `PropertySource` in Spring `Environment`. |
| Consul Service Discovery | Service catalog, instance metadata, and health checks | `DiscoveryClient`, service instances, and Spring Cloud LoadBalancer integration. |

For example, `catalog-service` can read `catalog.search.timeout` from KV without registering itself in the service catalog. A batch worker that exposes no HTTP port may still need Consul Config to read schedules or connection details; that worker may not need Discovery.

Conversely, an API may register in Consul so other services can discover it, while its configuration comes entirely from files, environment variables, or Spring Cloud Config Server. That API does not need Consul Config.

```mermaid
flowchart TD
    A[Spring Boot application] --> B[Consul Agent HTTP API]
    B --> C[Consul KV store]
    B --> D[Consul Service Catalog]
    C --> E[Consul Config]
    E --> F[Spring Environment / PropertySource]
    D --> G[Consul Service Discovery]
    G --> H[DiscoveryClient / LoadBalancer]
```

Both features can share the same Consul Agent address, typically `localhost:8500` when the agent runs alongside the application. Sharing an agent does not merge Config and Discovery into a single feature.

## 2. Choosing Dependencies by Need

Spring Cloud Consul provides a separate starter for each feature:

| Need | Starter |
|---|---|
| Only read configuration from Consul KV | `spring-cloud-starter-consul-config` |
| Only register and discover services | `spring-cloud-starter-consul-discovery` |
| Both Config and Discovery | Add both starters or use `spring-cloud-starter-consul-all`. |

Gradle example for a Config-only application:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-config'
}
```

A Discovery-only application:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-discovery'
}
```

An application needing both:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-config'
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-discovery'
}
```

Use a Spring Cloud BOM to manage starter versions compatible with Spring Boot. Avoid pinning differing Spring Cloud Consul versions per dependency. If an application needs only one feature, use the dedicated starter rather than `spring-cloud-starter-consul-all` to avoid activating unnecessary integrations.

## 3. Consul Config Reads KV Directly

Consul Config is a distributed configuration approach that serves as an alternative to the Spring Cloud Config Server/Client model. With the `spring-cloud-starter-consul-config` starter, each Config Client connects to the Consul Agent and reads contexts from the KV store.

In the modern Spring Boot Config Data mechanism, declare the import in `application.yml`:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "optional:consul:"
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
        profile-separator: ','
```

`spring.config.import=optional:consul:` instructs Spring Boot to load Config Data from Consul. The `optional:` prefix allows the application to continue starting if Consul Config cannot supply this source. Omit `optional:` if Consul configuration is mandatory and the application must not start when Consul is unreachable.

With Config Data import in Spring Boot 2.4 and later, you do not need to create `bootstrap.yml` just to connect to Consul. If the project intentionally enables legacy bootstrap processing or uses `spring-cloud-starter-bootstrap`, properties controlling Consul Config must be placed in the bootstrap context per the legacy mechanism in use.

Consul Config reads KV directly; it does not require the application to register in the service catalog. Therefore, a Config-only application can omit `spring-cloud-starter-consul-discovery`.

## 4. Context Paths Built from Application and Profile

Consul Config organizes configuration into contexts in KV. By default, the prefix is `config`, the application name comes from `spring.application.name`, the default context is `application`, and the profile separator is a comma.

For example, `catalog-service` running with the `prod` profile looks up contexts in order from specific to general:

```text
config/catalog-service,prod/
config/catalog-service/
config/application,prod/
config/application/
```

| Context | Scope |
|---|---|
| `config/catalog-service,prod/` | Catalog-specific configuration in the `prod` profile. |
| `config/catalog-service/` | Catalog-specific default configuration. |
| `config/application,prod/` | Shared configuration for the `prod` profile. |
| `config/application/` | Shared default configuration. |

More specific property sources are placed ahead of more general sources. Therefore, a value in `config/catalog-service,prod/` can override a value for the same key in `config/application/`.

Customization properties:

| Property | Meaning | Typical default |
|---|---|---|
| `spring.cloud.consul.config.prefix` | Root prefix in KV | `config` |
| `spring.cloud.consul.config.default-context` | Shared context for applications | `application` |
| `spring.cloud.consul.config.name` | Application context name instead of `spring.application.name` | Application name |
| `spring.cloud.consul.config.profile-separator` | Profile separator string | `,` |
| `spring.cloud.consul.config.enabled` | Enable/disable Consul Config | `true` when Config starter is used |

Example changing prefix and separator:

```yaml
spring:
  cloud:
    consul:
      config:
        prefix: platform-config
        default-context: shared
        profile-separator: '-'
```

Then profile contexts can take the form `platform-config/catalog-service-prod/` and `platform-config/shared-prod/`. Align path conventions with the team managing Consul before changing prefixes or separators, because the application will look up keys at the new locations.

## 5. Storing Key/Values or a YAML Document

Consul Config supports multiple formats. With the default `KEY_VALUE` format, each key under a context can represent one property. Example:

```text
config/catalog-service,prod/catalog.search.timeout = 2s
config/catalog-service,prod/catalog.search.retry-count = 3
```

If you want to store a YAML or Properties document in one key, set `format` accordingly. YAML example:

```yaml
spring:
  cloud:
    consul:
      config:
        format: YAML
        data-key: data
```

Store the YAML content in the `data` key of the corresponding context, for example `config/catalog-service,prod/data`:

```yaml
catalog:
  search:
    timeout: 2s
    retry-count: 3
```

With the `PROPERTIES` format, storage also uses the data key specified by `data-key`. `data-key` defaults to `data`. Do not confuse this `data` key with the entire context; it is the container for the YAML/Properties blob inside the context.

If using `git2consul` to sync files from Git into individual keys in Consul, you can consider the `FILES` format. In that case, filenames become keys and `.yml` or `.properties` files are parsed according to Config Watch/Config loader rules. Choose one consistent storage approach to avoid the same property appearing across multiple formats that are hard to control.

## 6. Config Watch Monitors Only KV Configuration

Consul Config includes Config Watch. Watch uses a blocking query on a KV prefix to detect changes in configuration data. When a change relevant to the application's contexts occurs, Spring Cloud Consul publishes a refresh event equivalent to calling the application's `/refresh` endpoint.

Configuration example:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: true
          delay: 1000
          wait-time: 55
```

| Property | Meaning |
|---|---|
| `spring.cloud.consul.config.watch.enabled` | Enable/disable watching for KV changes; typically enabled by default. |
| `spring.cloud.consul.config.watch.delay` | Delay interval between watch runs, in milliseconds; defaults to `1000`. |
| `spring.cloud.consul.config.watch.wait-time` | Duration the blocking query waits for changes, in seconds; typically defaults to `55`. |

You can disable Config Watch if the application only needs to read configuration at startup or wants to control refreshes through a separate process:

```yaml
spring:
  cloud:
    consul:
      config:
        watch:
          enabled: false
```

Config Watch monitors only KV contexts. It does not register services, update instance lists, or perform health checks for the service catalog.

## 7. Consul Service Discovery Registers and Discovers Services

Service Discovery uses Consul's service catalog. When an application registers, Consul receives metadata such as service name, instance ID, host, port, and tags. Other applications can use `DiscoveryClient` or Spring Cloud LoadBalancer to look up instances by logical name instead of hardcoding IP addresses/ports.

Dependency example:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-discovery'
}
```

Service registration configuration example:

```yaml
spring:
  application:
    name: catalog-service
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
      discovery:
        enabled: true
        register: true
        service-name: catalog-service
        health-check-path: /actuator/health
        health-check-interval: 10s
```

Consul Discovery typically registers an HTTP health check to `/actuator/health` and checks it periodically by default. If the health check fails, the instance can be marked critical in the catalog. Ensure an Actuator health endpoint or another suitable health check configuration exists for the application.

In Java code, the application can use `DiscoveryClient`:

```java
import java.util.List;
import org.springframework.cloud.client.ServiceInstance;
import org.springframework.cloud.client.discovery.DiscoveryClient;
import org.springframework.stereotype.Service;

@Service
public class InventoryEndpointLookup {
    private final DiscoveryClient discoveryClient;

    public InventoryEndpointLookup(DiscoveryClient discoveryClient) {
        this.discoveryClient = discoveryClient;
    }

    public List<ServiceInstance> inventoryInstances() {
        return discoveryClient.getInstances("inventory-service");
    }
}
```

Discovery returns the list of registered instances. Instance selection and load balancing can be handled by Spring Cloud LoadBalancer when using a client annotated with `@LoadBalanced`.

## 8. Catalog Watch Differs from Config Watch

Spring Cloud Consul has different watch mechanisms:

| Mechanism | Watches | Result |
|---|---|---|
| Consul Config Watch | KV changes in configuration contexts | Publishes a refresh event to update Environment. |
| Consul Catalog Watch | Service list changes in the catalog | Publishes heartbeat/events so discovery clients update service info. |
| Health check | Status of an instance/service | Consul marks status as passing, warning, or critical per the check. |

Catalog Watch does not read `config/` and does not alter `PropertySource`s. Config Watch does not register or deregister services. Health checks do not refresh configuration on their own.

This distinction matters when diagnosing issues. If a KV key changes but `Environment` does not update, inspect Config Watch and refresh processing. If a new service has registered but clients cannot find instances yet, inspect Catalog Watch, service name, ACLs, and health check status.

## 9. Enabling Config While Disabling Discovery

This setup suits a batch worker or an application that needs to fetch configuration from KV without appearing in the service catalog.

Dependencies include only Config:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-config'
}
```

Configuration:

```yaml
spring:
  application:
    name: report-worker
  config:
    import: "optional:consul:"
  cloud:
    consul:
      config:
        enabled: true
      discovery:
        enabled: false
```

If an application uses an all-in-one starter or another dependency pulls Discovery in, `spring.cloud.consul.discovery.enabled=false` disables the Discovery Client. If you only want to disable registration while still using DiscoveryClient to look up services, use:

```yaml
spring:
  cloud:
    consul:
      discovery:
        register: false
```

`register: false` is not equivalent to `enabled: false`: it prevents registering the local service while still allowing Discovery Client to be used for lookups. When running Config-only, there is no need to configure service registration health checks because the application does not register an instance.

## 10. Enabling Discovery While Disabling Config

An API can register in Consul so other services can find it while fetching configuration from Config Server or external files. Dependencies include only Discovery:

```groovy
dependencies {
    implementation 'org.springframework.cloud:spring-cloud-starter-consul-discovery'
}
```

Configuration:

```yaml
spring:
  application:
    name: inventory-service
  cloud:
    consul:
      discovery:
        enabled: true
        register: true
      config:
        enabled: false
```

If the Config starter is not on the classpath, `spring.config.import=consul:` is not needed. If the application uses an all-in-one starter or a dependency pulls Consul Config in, `spring.cloud.consul.config.enabled=false` disables Config integration.

The application can still use `spring.config.import=configserver:...` to read from Spring Cloud Config Server. Disabling Consul Config does not affect the Spring Cloud Config Client if both mechanisms are configured independently.

## 11. Using Both Config and Discovery Together

A microservice may need both features: reading configuration from Consul KV and registering its address in the service catalog. In that case, add both starters and configure both branches separately:

```yaml
spring:
  application:
    name: catalog-service
  config:
    import: "optional:consul:"
  cloud:
    consul:
      host: consul-agent.internal
      port: 8500
      config:
        enabled: true
        prefix: config
        default-context: application
      discovery:
        enabled: true
        register: true
        service-name: catalog-service
```

In this model:

- Config reads `config/catalog-service...` and `config/application...` from KV.
- Discovery registers `catalog-service` in the service catalog.
- Config Watch monitors KV to publish refresh events.
- Health checks and Catalog Watch monitor service status and service lists.

If only one feature encounters an error, do not assume the other feature is also broken. Check the logs and health of each integration separately.

## 12. Separate ACL Tokens and Permissions

Consul ACLs control KV read/write permissions and service registration/lookup permissions. If an application only needs Config, grant `read` permission on the exact KV prefixes and do not grant write or service registration permissions if unneeded.

Spring Cloud Consul can configure separate tokens for each feature:

```yaml
spring:
  cloud:
    consul:
      config:
        acl-token: ${CONSUL_CONFIG_TOKEN}
      discovery:
        acl-token: ${CONSUL_DISCOVERY_TOKEN}
```

Token variables must be supplied through a secret manager or deployment platform; never commit real values to Git. Use least-privilege tokens and separate Config and Discovery tokens if required by security policy.

An illustrative read-only KV policy might look like:

```hcl
key_prefix "config/catalog-service" {
  policy = "read"
}

key_prefix "config/application" {
  policy = "read"
}
```

This policy only illustrates read permissions for Catalog and shared configuration contexts. Verify the exact prefix, profile paths, and required permissions for your Consul version. Configuration update pipelines should use a separate identity with write access on managed paths; do not grant write access to every Config Client.

Discovery needs catalog read permission for service lookup; workloads registering services need appropriate write permissions on the service name and node/agent per Consul policy. Do not grant KV write permission merely because an application can register a service, and vice versa.

## 13. Fail-Fast and Behavior When Consul Is Unavailable

Consul Config can be configured to halt application startup if configuration cannot be fetched. With Config Data import:

```yaml
spring:
  config:
    import: "consul:"
```

Omitting `optional:` means the source is required; if it cannot connect or load data, startup can fail. For local or test environments that do not require Consul, you can use `optional:consul:`.

The `spring.cloud.consul.config.fail-fast` property also controls behavior when configuration queries fail in mechanisms supporting it. When set to `false`, the module can log a warning and allow the application to continue starting. Be clear whether Config Data or legacy bootstrap is in use and test actual behavior; do not rely on a fail-fast setting to accidentally skip mandatory configuration in production.

Discovery has its own policy for service registration, such as `spring.cloud.consul.discovery.fail-fast`. If Config reads KV successfully while Discovery fails to register, or vice versa, logs for each integration will identify which branch failed.

## 14. Diagnosing Confusion Between Config and Discovery

| Symptom | What to check | What not to conclude immediately |
|---|---|---|
| Application reads KV but does not appear in catalog | Presence of `consul-discovery` starter, `discovery.enabled`, `register`, ACL, and agent | Connected Consul Config does not mean the service registered. |
| Service registered but properties are missing | Config starter, `spring.config.import`, prefix, context, profile, and KV ACL | Successful service registration does not mean KV was read. |
| KV edited but Environment did not update | Config Watch, watch delay/wait-time, refresh event, and bean refresh support | Catalog Watch does not monitor KV. |
| New service does not appear in lookup | Service name, health status, Catalog Watch, and discovery ACL | Config Watch does not update the service catalog. |
| 403 when reading KV | Config ACL token and key prefix policy | A Discovery ACL token does not automatically grant KV read permission. |
| 403 when registering or looking up | Discovery ACL token and service/node policy | A Config ACL token does not automatically grant service catalog permission. |
| Application fails at startup | `optional:consul:`, Config fail-fast, agent host/port, and network | Not every Consul error is a discovery error. |

Investigation steps:

1. Identify whether the Config starter, Discovery starter, or both are on the classpath.
2. Check `spring.config.import` and `spring.cloud.consul.config.enabled` if Config is needed.
3. Check service registration and `spring.cloud.consul.discovery.enabled/register` if Discovery is needed.
4. Check host/port and connectivity to the Consul Agent.
5. Check the ACL token corresponding to the KV API or service catalog.
6. For Config, check KV contexts, profiles, format, and Config Watch.
7. For Discovery, check service name, instance ID, health check, and Catalog Watch.

## 15. Testing Three Deployment Modes

You should have separate tests for Config-only, Discovery-only, and combined modes to confirm the two features are genuinely independent.

| Scenario | Test configuration | Expected outcome |
|---|---|---|
| Config-only | Config starter, KV context has properties, Discovery disabled | Properties appear in Environment; service does not auto-register in catalog. |
| Discovery-only | Discovery starter, registration enabled, Config disabled | Service appears in catalog and health check works; no KV context required. |
| Combined | Both starters, KV contexts, and registration | Properties loaded, service registered, and both watches operate independently. |

Tests should additionally verify:

- Config reads the right application/profile and context order.
- Config Watch publishes a refresh event when KV changes.
- Disabling Config Watch does not disable Catalog Watch.
- Disabling Discovery registration does not stop Config Data import from working.
- A token with only KV read permission cannot register services.
- A token with only service catalog permission cannot read secret KV entries.
- When Consul is unavailable, optional/required behavior matches environment policy.

## 16. Key Takeaways

- Consul Config reads KV and creates `PropertySource`s; Consul Service Discovery handles the service catalog, registration, and health checks.
- The two features share the Consul Agent but have separate starters, properties, ACLs, and watches.
- Use `spring-cloud-starter-consul-config` when only configuration is needed; use `spring-cloud-starter-consul-discovery` when only discovery is needed.
- `spring.config.import=optional:consul:` is the modern Config Data way to load KV; omit `optional:` when the source is required.
- Default config contexts are derived from application name, profile, default context, and prefix.
- Config Watch monitors KV; Catalog Watch monitors the service catalog; health checks evaluate instances.
- `spring.cloud.consul.config.enabled` and `spring.cloud.consul.discovery.enabled` allow independent toggling.
- `spring.cloud.consul.discovery.register=false` prevents local service registration while still keeping Discovery Client available for lookups.
- ACL tokens and policies should be separated by KV and service catalog permissions.
- Test Config-only, Discovery-only, and combined modes to prevent unintended coupling.

Separating Consul Config from Consul Service Discovery ensures each application carries only the integration it needs. By choosing the right starter, toggling the proper branch, assigning separate ACLs, and monitoring the appropriate watch type, operations teams can use Consul as a configuration source, a service registry, or both without confusing state between them.

## References

- [Spring Cloud Consul – Distributed Configuration](https://docs.spring.io/spring-cloud-consul/reference/config.html)
- [Spring Cloud Consul – Service Discovery](https://docs.spring.io/spring-cloud-consul/reference/discovery.html)
- [Spring Cloud Consul – Common Application Properties](https://docs.spring.io/spring-cloud-consul/reference/appendix.html)
