# Designing Clear Override Rules and Testing with Conflict Examples

In a system using Spring Cloud Config, the same property can appear in many places: default files inside the application, profile-specific files, Git repositories, Config Server, environment variables, JVM system properties, or command-line arguments. Spring Boot can still start normally even when a key is declared multiple times, yet the final value may differ from what the configuration author expected.

To keep configuration consistent, a team must define which source owns each group of properties, which sources are allowed to override, and how to verify behavior when conflicts occur. This lesson covers the precedence layers in Spring Boot and Spring Cloud Config, two common override policies, how to inspect `PropertySource` entries, and reproducible test examples.

## 1. Distinguishing Precedence Layers

No single rule explains every conflict. Configuration is merged across multiple stages:

1. **Select the remote configuration set**: application, profile, and label determine which files or revision Config Server reads.
2. **Combine property sources on Config Server**: shared files, profile-specific files, application-specific files, and composite backends contribute property sources.
3. **Load Config Data on the client**: files and imported locations enter the Spring `Environment` in Config Data order.
4. **Merge the Spring Boot Environment**: environment variables, JVM system properties, command-line arguments, and other sources hold distinct precedence positions.
5. **Bind and consume**: `@ConfigurationProperties`, `@Value`, or `Environment` read the resolved value.

For example, Git may return `orders.http.read-timeout=10s`, yet the client may still receive another value if the remote override policy lets a local source take higher precedence. Conversely, if two files in the repository declare the same key, check the property source order returned by Config Server.

Stage diagram:

```mermaid
flowchart TD
    A[Application + Profile + Label] --> B[Config Server selects files and revision]
    B --> C[Remote PropertySources]
    C --> D[Client Config Data imports]
    E[Classpath / File / Config tree] --> D
    D --> F[Spring Environment]
    G[Environment variables / System properties / CLI] --> F
    F --> H[Property resolution]
    H --> I[ConfigurationProperties / Value / Environment]
```

Diagnose the right layer before modifying configuration. If Config Server already returns the wrong value, check the repository, profile, label, and remote source order. If the server response is right but the client receives the wrong value, check Config Data imports and client-side property sources.

## 2. Establishing Property Ownership

Before choosing precedence order, agree on which source is responsible for each group of keys. An ownership table reduces multiple teams editing the same property.

| Property Group | Recommended Owning Source | Allowed Override Sources |
| --- | --- | --- |
| Safe default values | Classpath inside the application | Deployment file or Config Server |
| Environment-specific timeouts, retries, feature flags | Git via Config Server | Configuration release process; controlled runtime exceptions |
| Secrets such as passwords, API tokens | Vault/secret manager or config tree | Secret rotation workflow |
| Emergency operational parameters | Managed runtime source | Environment variable or command line per authorization |
| Local diagnostic settings | Separate file on developer machine | Development environment only |

Do not let Git and Vault co-own a key without a clear reason. Likewise, do not let environment variables arbitrarily override every production property if you only need overrides for a few emergency parameters.

You can document rules per critical key:

| Key | Standard Value | Owner | Runtime Override Allowed? |
| --- | --- | --- | --- |
| `orders.http.read-timeout` | Git per profile | Platform team | Yes, only during approved incidents |
| `orders.retry.max-attempts` | Git per profile | Service team | No |
| `orders.db.password` | Vault | Security/DB owner | Not via arbitrary environment variables |
| `feature.new-checkout-enabled` | Git per profile | Product team | Per release process |

Ownership must be paired with review and audit. Without defining who is permitted to change a key, even a technically accurate precedence rule can produce hard-to-control operational changes.

## 3. Precedence Order in Config Server and Spring Boot

On the Config Server side, files can be selected by application and profile, for example:

```text
application.yml
application-prod.yml
orders-service.yml
orders-service-prod.yml
```

Config Server returns property sources in the Environment JSON. When multiple sources declare the same key, the returned property source order determines which source wins under Spring's resolution mechanism.

On the client side, Spring Boot continues combining remote property sources with other Config Data sources. Imports are processed in declaration order; a later import can override an earlier import when both declare the key. Imported configuration has higher precedence than the document declaring that import.

Sources outside Config Data such as command-line arguments, JVM system properties, and environment variables also have their own precedence positions. Therefore, do not treat file ordering in Git as the application's overall precedence order.

You can use the following example to track a single key:

| Source | Declared Value |
| --- | --- |
| `classpath:/defaults.yml` | `5s` |
| `file:./config/common.yml` | `8s` |
| Config Server `orders-service-prod.yml` | `10s` |
| Environment variable | `3s` |
| Command line | `2s` |

The final value cannot be concluded from this table alone without knowing the remote override policy. If the remote property source is given high precedence by default, the Config Server value can beat local files. If the server permits local overrides under the chosen policy, environment variables or the command line can beat remote. Test rather than assume.

## 4. Policy A: Config Server as the Authoritative Source

This option fits when the team wants centralized configuration to govern values for shared environments. Config Server supplies reviewed values; local files and environment variables are not permitted to silently alter those keys.

Example Git repository:

```yaml
# orders-service-prod.yml
orders:
  http:
    read-timeout: 10s
  retry:
    max-attempts: 4
```

Client importing Config Server:

```yaml
spring:
  application:
    name: orders-service
  profiles:
    active: prod
  config:
    import: "configserver:http://config-server:8888"
```

Under Spring Cloud Config's default policy, remote property sources are typically placed at higher precedence than local configuration. Do not enable override-permitting flags if you want to preserve this behavior. In that setup, a local file can hold defaults or development aids, but cannot be used to change keys managed by Config Server.

Benefits:

- Production values are centrally managed and reviewed in one place.
- Instances receive the same configuration policy per application/profile/label.
- Reduces the risk of a container with stale environment variables drifting in behavior.
- Changes are easy to trace through Git revisions.

The trade-off is that emergency operations via environment variables or command-line arguments will not override remote values unless the policy permits it. If an emergency override mechanism is required, design a controlled exception rather than adding arbitrary environment variables.

## 5. Policy B: Allowing Bounded Runtime Overrides

Some platforms need to let operators override specific values via environment variables, JVM system properties, or the command line—for example, reducing a timeout or temporarily disabling a feature. Spring Cloud Config provides properties that control remote overrides.

These properties must be placed in **the remote configuration supplied by Config Server**, not merely added to the client's local file:

```yaml
# application.yml in the Git repository
spring:
  cloud:
    config:
      allowOverride: true
      overrideNone: false
      overrideSystemProperties: false
```

General meaning:

| Property | Role |
| --- | --- |
| `spring.cloud.config.allowOverride` | Allows local sources to override the remote property source |
| `spring.cloud.config.overrideNone` | When `true`, allows local sources to override remote |
| `spring.cloud.config.overrideSystemProperties` | Controls whether system sources such as environment variables, system properties, and command line can override remote |

With `allowOverride: true`, `overrideNone: false`, and `overrideSystemProperties: false`, the goal is to let system sources such as environment variables, JVM system properties, and command-line arguments override remote values, while local configuration files are not automatically elevated ahead of remote in the same way.

Setting `overrideNone: true` lets local sources override remote more broadly. Enable it only after explicitly accepting that local configuration files and other sources may alter values supplied by Config Server.

The exact rules for these flags depend on the Spring Cloud Config version. Verify with the release train in use and test using a non-sensitive key. In particular, `allowOverride` must be sent from the server side in the remote property source; setting it on the client cannot grant override permission to the client itself.

## 6. A Reproducible Conflict Example

Suppose `orders-service-prod.yml` in Git sets:

```yaml
orders:
  http:
    read-timeout: 10s
```

Local file `config/common.yml` sets:

```yaml
orders:
  http:
    read-timeout: 8s
```

The container environment variable sets:

```text
ORDERS_HTTP_READTIMEOUT=3s
```

The command-line argument sets:

```text
--orders.http.read-timeout=2s
```

You can test each scenario:

| Scenario | Policy | Expected Value |
| --- | --- | --- |
| Git remote only | Config Server authoritative | `10s` |
| Git remote and local file | Remote authoritative | `10s` |
| Git remote and environment variable | Runtime override allowed | `3s` |
| Git remote and command line | Runtime override allowed | `2s` |
| Local file placed after defaults file in imports, no remote key | Config Data import order | Value from the later import |

The environment variable name follows relaxed binding rules: uppercase, replacing dots with underscores, and removing hyphens. Thus `orders.http.read-timeout` becomes `ORDERS_HTTP_READTIMEOUT`.

These are expected outcomes under the described policy; confirm them against your actual Spring Boot/Spring Cloud version. If the outcome differs, inspect Config Server's `Environment` response, remote override flags, and client-side property sources.

## 7. Check the Remote Response Before Checking the Client

First, confirm Config Server returns the right data:

```bash
curl http://localhost:8888/orders-service/prod/main
```

In the JSON response, check:

- Whether `name` is `orders-service`.
- Whether `profiles` includes `prod`.
- Whether `label` and the Git revision match the release.
- Whether `propertySources` contains key `orders.http.read-timeout`.
- Whether the key appears in multiple sources.
- Whether the source order matches the designed policy.

If Config Server returns `10s` matching the repository, yet the client reads `3s`, the issue lies in client-side merging or another source permitted to override. If Config Server returns `8s` or another value, inspect files/profile/label and server-side property source order first.

Do not save responses containing passwords or tokens to shared files. When debugging with scripts, print only property source names, revisions, and key presence; never print secret values.

## 8. Verifying Effective Values in Spring Environment

You can expose Actuator endpoints `env` and `configprops` in a test environment:

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,env,configprops
```

After the application starts, query the specific key:

```bash
curl http://localhost:8080/actuator/env/orders.http.read-timeout
```

The response can show the value and property source, depending on the Actuator version and sanitization policy. The `configprops` endpoint lets you verify values bound into configuration beans. Only enable these endpoints on administrative networks with authentication and authorization; never expose them publicly, as they can leak sensitive configuration.

You can check from code via `Environment`:

```java
@Component
public class ConfigDiagnostics {
    private final Environment environment;

    public ConfigDiagnostics(Environment environment) {
        this.environment = environment;
    }

    public Duration readTimeout() {
        return environment.getProperty(
                "orders.http.read-timeout",
                Duration.class);
    }
}
```

To observe `PropertySource` order without printing secret values:

```java
@Component
public class PropertySourceReporter {
    private final ConfigurableEnvironment environment;

    public PropertySourceReporter(ConfigurableEnvironment environment) {
        this.environment = environment;
    }

    public void reportReadTimeoutSources() {
        String key = "orders.http.read-timeout";

        for (PropertySource<?> source : environment.getPropertySources()) {
            if (source.containsProperty(key)) {
                System.out.println("Key found in source: " + source.getName());
            }
        }
    }
}
```

This snippet prints only the names of sources containing the key, not the values. Use it in test environments or internal diagnostic tools; avoid generating excessive logs during application startup.

## 9. Testing Binding with Spring Boot

A strongly typed configuration bean makes verifying the final value straightforward:

```java
@ConfigurationProperties(prefix = "orders.http")
public record OrdersHttpProperties(
        Duration connectTimeout,
        Duration readTimeout) {
}
```

Register the class with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties`:

```java
@SpringBootApplication
@ConfigurationPropertiesScan
public class OrdersApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrdersApplication.class, args);
    }
}
```

You can write an integration test to confirm the client receives remote values when no runtime override is present:

```java
@SpringBootTest(properties = {
        "spring.application.name=orders-service",
        "spring.profiles.active=prod",
        "spring.config.import=configserver:http://localhost:8888"
})
class RemoteConfigurationIT {

    @Autowired
    Environment environment;

    @Autowired
    OrdersHttpProperties properties;

    @Test
    void loadsReadTimeoutFromConfigServer() {
        assertThat(environment.getProperty(
                "orders.http.read-timeout", Duration.class))
                .isEqualTo(Duration.ofSeconds(10));

        assertThat(properties.readTimeout())
                .isEqualTo(Duration.ofSeconds(10));
    }
}
```

This test requires Config Server to be running with the repository properly configured. It verifies both the value in `Environment` and the bound result. Ensure the test environment does not accidentally have an environment variable or command-line argument overriding the key.

To test the runtime override policy, launch the same application with an environment variable or command-line argument per run. For example:

```bash
ORDERS_HTTP_READTIMEOUT=3s java -jar orders-service.jar
```

Or:

```bash
java -jar orders-service.jar --orders.http.read-timeout=2s
```

Under Policy B, check Actuator or a non-sensitive test endpoint to confirm the runtime value won. Under Policy A, confirm the remote value remains unchanged. You do not need a separate test for every permutation; select representative conflicts for each source type and verify them in CI or an integration environment.

## 10. Testing Conflicts Among Multiple Config Data Files

You can test the ordering of local imports without Config Server. For example:

```yaml
spring:
  config:
    import:
      - "classpath:/defaults.yml"
      - "file:./config/common.yml"
```

File `defaults.yml`:

```yaml
orders:
  http:
    read-timeout: 5s
```

File `common.yml`:

```yaml
orders:
  http:
    read-timeout: 8s
```

With the import order above, the location imported later can override the value from the earlier location. You can swap the two import lines and restart to confirm the result changes. Note that this tests local Config Data ordering; when Config Server is added, remote property sources are also subject to Spring Cloud Config's override policy.

## 11. Design Rules to Prevent Conflicts

An easy-to-operate policy usually follows these principles:

- Every key has one primary owning source; avoid duplicating the same key across multiple backends.
- Shared configuration and profile-specific configuration follow clear filename conventions.
- Explicitly choose whether Config Server is authoritative or allows bounded runtime overrides.
- Place remote override flags in the remote repository according to the documentation for your version.
- Reserve environment variables and command-line arguments for approved runtime overrides.
- Never use overrides to mask missing required configuration or bypass validation.
- Check the server's `Environment` response first, then check `Environment` and bean binding on the client.
- Record the application, profile, label, Git revision, and override policy for each deployment.
- Protect Actuator and never print secret values during diagnostics.

When a conflict occurs, identify the key, list every source providing that key, determine the chosen policy, and inspect the winning source. Do not patch individual cases by adding a value to an arbitrary file; fix ownership or the shared policy so all instances produce the same result.

## 12. Review Workflow for a Configuration Change

Before releasing a change that could override an existing key, reviewers can follow these steps:

1. Find all files or backends declaring that key.
2. Identify the owning source from the ownership table.
3. Verify the profile and label of the target environment.
4. Assess whether the change affects other applications.
5. Check remote override flags and permitted runtime sources.
6. Run binding tests and representative conflict tests.
7. Check the `Environment` response and Git revision.
8. Perform a staged rollout, monitor metrics/logs, and confirm instances receive the same value.
9. Record the revision and a rollback plan in case the change causes errors.

This workflow is especially important for keys controlling timeouts, retries, connection pools, feature flags, and service endpoints. An unexpected overridden value can increase load, alter retry behavior, or cause a service to connect to an unintended environment.

## 13. Operational Conclusion

Precedence order is part of configuration system design. Config Server can centralize decision-making authority, or allow specific runtime sources to override within defined bounds. Both models work well when key ownership is clear, override flags are properly placed on the server side, and conflicts are tested before release.

Treat a valid configuration as one that is explainable: you know where the key came from, why that source won, which version it belongs to, and how to re-verify the result on every client. When a team maintains this discipline, configuration changes across multiple Spring Boot applications remain easy to review, easy to trace, and far less likely to cause hard-to-diagnose drift between environments.
