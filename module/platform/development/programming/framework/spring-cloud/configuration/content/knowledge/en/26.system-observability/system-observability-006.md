# Cross-Checking Environment, configprops, and Active Bean Values

When a configuration property has an unexpected value, looking only at the YAML file or the Config Server response is not enough. A Spring Boot application processes configuration across multiple layers: `Environment` merges `PropertySource` entries, the Binder binds values into `@ConfigurationProperties` beans, and business code may read directly, copy, cache, or transform that value. These three layers can diverge after a refresh or when an application has multiple configuration sources.

Spring Boot Actuator provides two essential endpoints for investigation: `/actuator/env` shows values in `Environment` and their supplying sources; `/actuator/configprops` shows `@ConfigurationProperties` beans along with their bound values and inputs. The value actually used by a business bean must be inspected on that bean itself or through a safe diagnostic probe exposed by the application. This lesson establishes a workflow for cross-checking all three layers to pinpoint where a value was overridden or left stale.

## 1. Three Configuration Layers to Distinguish

```text
Config Server / file / environment / system property / command line
                         |
                         v
                 Spring Environment
              (PropertySource precedence)
                         |
              Binder / @Value injection
                         |
                         v
             @ConfigurationProperties bean
                         |
             constructor / cache / copy
                         |
                         v
             Running business bean
```

| Layer | Question to Answer | Inspection Tool |
|---|---|---|
| `Environment` | What value does Spring resolve the key to, and which source wins? | `Environment.getProperty(...)`, Actuator `/env` |
| `@ConfigurationProperties` | What value was bound into the configuration bean, with which prefix and origin? | Actuator `/configprops`, configuration bean getters |
| Runtime bean | What value is the business component actually using right now? | Safe getters/diagnostic methods, controlled logs/metrics, debugger, or tests |

For example: Config Server returns `orders.timeout=5s`, while the environment variable `ORDERS_TIMEOUT=2s` has higher precedence. Then `Environment` resolves `2s`, the configuration bean binds to `Duration.ofSeconds(2)`, and the business bean may keep using `5s` if it copied the value prior to refresh. These three numbers answer three different questions.

## 2. `Environment` Is Where Spring Resolves Properties

Spring `Environment` holds an ordered list of `PropertySource` instances. Each source can supply the same key, for example:

- Config Data from `application.yml` and profile-specific files.
- Property sources from Spring Cloud Config Server.
- Process environment variables.
- Java system properties.
- Command-line arguments.
- Custom configuration sources added by the application or libraries.

When calling `environment.getProperty("orders.timeout")`, Spring searches in property source precedence order. The higher-priority source determines the returned value. `/actuator/env` lets you inspect the precedence-ordered list of sources and see which source supplies the queried key.

Example read in Java:

```java
import java.time.Duration;

import org.springframework.core.env.Environment;
import org.springframework.stereotype.Component;

@Component
public class EnvironmentProbe {

    private final Environment environment;

    public EnvironmentProbe(Environment environment) {
        this.environment = environment;
    }

    public Duration currentTimeout() {
        return environment.getProperty(
                "orders.timeout", Duration.class, Duration.ofSeconds(3));
    }
}
```

`Environment.getProperty` can convert values to the requested target type via the conversion service. If the key is missing, the overload with a default returns the fallback value; the overload without a default may return `null`. When comparing against `configprops`, identify both the target data type and any active defaults.

### `PropertySource` Order and the Winning Source

An `/actuator/env` response conceptually looks like:

```json
{
  "activeProfiles": ["prod"],
  "defaultProfiles": ["default"],
  "propertySources": [
    {
      "name": "commandLineArgs",
      "properties": {
        "orders.timeout": { "value": "750ms" }
      }
    },
    {
      "name": "systemEnvironment",
      "properties": {
        "ORDERS_TIMEOUT": { "value": "2s" }
      }
    },
    {
      "name": "configserver:.../order-service-prod.yml",
      "properties": {
        "orders.timeout": { "value": "5s" }
      }
    }
  ]
}
```

This is a condensed structural example, not a fixed response across every version. Property source names and environment variable formatting may vary. Inspect the actual order in the response from the target instance.

With the list ordered from highest to lowest precedence, the first entry containing the matching key is the winning source. Lower entries may still appear with different values; their presence does not mean they are in effect.

### Notes on Spring Cloud Config Data and Legacy Bootstrap

Do not assume a single simplified order for every Config Client mode. With `spring.config.import=configserver:...`, remote configuration loads as Config Data, and higher-precedence Spring Boot sources such as environment variables, system properties, and command-line options can override it under standard precedence rules. With legacy Config First Bootstrap, remote property sources default to higher precedence than local property sources and disallow local overrides. To allow overrides there, the remote source must set `spring.cloud.config.allow-override=true`; `override-system-properties` and `override-none` further govern override scope. Therefore, inspect the actual order in `/actuator/env` rather than assuming environment variables always beat remote configuration.

## 3. Using Actuator `/env` to Find Values and Origins

The `env` endpoint displays property sources of `ConfigurableEnvironment`. You can inspect the full environment:

```bash
curl -sS http://localhost:8080/actuator/env
```

During an incident, query a specific key to reduce payload size and avoid accidentally collecting unrelated data:

```bash
curl -sS \
  http://localhost:8080/actuator/env/orders.timeout
```

A single-property response typically includes:

| Field | Meaning |
|---|---|
| `activeProfiles` | Profiles currently active on the instance |
| `defaultProfiles` | Default profiles |
| `property.source` | Name of the property source providing the effective value |
| `property.value` | Resolved value, if permitted for display |
| `propertySources` | Sources in precedence order that declare the key |
| `propertySources[].name` | Name of each source |
| `propertySources[].property.origin` | Origin location if the source provides metadata, such as file and line/column |

`origin` is very helpful when locating the defining file or position. For remote Config Data, source names may carry repository/file details; for environment variables, origin may show the variable name. Custom property sources might not provide origin metadata. When origin is absent, you can still identify the winning source name, though you should not guess the file or line number.

### Distinguishing Config Server Response from Client `Environment`

Config Server exposes an Environment endpoint of the form:

```text
GET /{application}/{profile}/{label}
```

For example:

```bash
curl -sS https://config.example.com/order-service/prod/main
```

This response shows the remote configuration assembled by the server. Meanwhile, `/actuator/env/orders.timeout` on the Config Client shows the resolved value after all client-side configuration sources participate. If Config Server returns `5s` while the client resolves `2s`, look for a higher-precedence client-side property source or check the override rules of the Config Data/legacy bootstrap mode in use.

Never use the Config Server response to infer client runtime values directly. Query the exact client instance having the issue, with the right profile and at the right time.

## 4. `configprops` Shows Bound Configuration Beans

`/actuator/configprops` reports beans registered via `@ConfigurationProperties`. It is not a list of all Spring beans and does not replace `/env`.

Query all configuration beans:

```bash
curl -sS http://localhost:8080/actuator/configprops
```

You can filter by prefix:

```bash
curl -sS \
  http://localhost:8080/actuator/configprops/orders
```

The response has a general structure like:

```json
{
  "contexts": {
    "application": {
      "beans": {
        "orders-com.example.OrderProperties": {
          "prefix": "orders",
          "properties": {
            "timeout": "PT2S",
            "maxAttempts": 4
          },
          "inputs": {
            "timeout": {
              "value": "2s",
              "origin": "System Environment Property \"ORDERS_TIMEOUT\""
            },
            "maxAttempts": {
              "value": "4",
              "origin": "class path resource [application-prod.yml]"
            }
          }
        }
      }
    }
  }
}
```

Bean names, type representations, and origins in the example are illustrative. Key fields:

- `prefix`: prefix of the configuration bean.
- `properties`: current values on the bean after binding, already converted to the corresponding Java types.
- `inputs`: source inputs used to bind each property, including origin if available.
- `contexts`: application contexts where the bean is registered.

`inputs` and `properties` serve different purposes. `inputs` traces back to the configuration source; `properties` shows what value the configuration bean currently holds. If a property is absent from `Environment` and the bean uses a code default, `inputs` may lack an origin while `properties` still shows the default value.

### Why Might a Bean Be Missing from `configprops`?

Check these possibilities:

- The class lacks `@ConfigurationProperties`.
- The class is annotated but not registered via `@ConfigurationPropertiesScan`, `@EnableConfigurationProperties`, or equivalent.
- The queried prefix does not match.
- The bean belongs to another application context in a context hierarchy.
- The application lacks Actuator or the endpoint is not exposed.

Fields injected with `@Value` into an ordinary `@Component` do not automatically appear as a `@ConfigurationProperties` bean. To observe them, inspect the bean directly or migrate structured settings to `@ConfigurationProperties` where appropriate.

## 5. Example `@ConfigurationProperties` and Business Bean

Suppose an application manages order timeout and retry count. Create the configuration class:

```java
package com.example.orders;

import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;

@ConfigurationProperties(prefix = "orders")
public class OrderProperties {

    private Duration timeout = Duration.ofSeconds(3);
    private int maxAttempts = 3;

    public Duration getTimeout() {
        return timeout;
    }

    public void setTimeout(Duration timeout) {
        this.timeout = timeout;
    }

    public int getMaxAttempts() {
        return maxAttempts;
    }

    public void setMaxAttempts(int maxAttempts) {
        this.maxAttempts = maxAttempts;
    }
}
```

Register via scanning:

```java
import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.ConfigurationPropertiesScan;

@SpringBootApplication
@ConfigurationPropertiesScan
public class OrderServiceApplication {
    public static void main(String[] args) {
        SpringApplication.run(OrderServiceApplication.class, args);
    }
}
```

Or register explicitly:

```java
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.context.annotation.Configuration;

@Configuration
@EnableConfigurationProperties(OrderProperties.class)
public class OrderConfiguration {
}
```

Suppose configuration sources include:

```yaml
# application-prod.yml
orders:
  timeout: 5s
  max-attempts: 4
```

```text
ORDERS_TIMEOUT=2s
```

If environment variables take precedence over Config Data in the active setup, `Environment` returns timeout `2s`; Binder converts it to `Duration` and the `OrderProperties` bean holds `Duration.ofSeconds(2)`. `maxAttempts` still takes `4` from the file if no higher-precedence source declares that key.

## 6. Business Bean Values Can Differ from Configuration Beans

A common bug occurs when a business bean copies configuration in its constructor:

```java
import java.time.Duration;

import org.springframework.stereotype.Service;

@Service
public class OrderExecutor {

    private final Duration timeoutAtCreation;
    private final OrderProperties properties;

    public OrderExecutor(OrderProperties properties) {
        this.properties = properties;
        this.timeoutAtCreation = properties.getTimeout();
    }

    public Duration timeoutFromPropertiesBean() {
        return properties.getTimeout();
    }

    public Duration timeoutActuallyUsed() {
        return timeoutAtCreation;
    }
}
```

`OrderExecutor` is a standard singleton. `timeoutAtCreation` is assigned once when the constructor runs. If Spring Cloud rebinds `OrderProperties` after an `EnvironmentChangeEvent`, `properties.getTimeout()` may return the new value, whereas `timeoutAtCreation` remains the old snapshot.

This is why `/configprops` can show the new value while live business requests still use the old timeout. Identify which bean holds the actual runtime value, and check whether configuration was copied into fields, caches, clients, or pools.

Common patterns that retain stale values:

- Assigning values from `Environment` or `@Value` into `final` fields in a constructor.
- Copying fields from `@ConfigurationProperties` into another object during initialization.
- Constructing an HTTP client, executor, connection pool, or SDK client from initial configuration.
- Caching configuration results in a singleton, static field, or external cache.
- Instantiating non-Spring-managed child objects and retaining long-lived references.
- Consumers holding a direct reference to a refresh-scoped bean's target rather than its proxy.

## 7. Reading Runtime Values Deliberately

Actuator `/configprops` only reports `@ConfigurationProperties` beans. It cannot deduce which local variables, snapshots, or internal state a business bean is using. For diagnosis, provide small, controlled observability inside the application itself.

Example diagnostic method returning only non-sensitive values:

```java
import java.time.Duration;

public record OrderRuntimeSnapshot(
        Duration configuredTimeout,
        Duration timeoutActuallyUsed,
        int configuredMaxAttempts) {
}
```

```java
import org.springframework.stereotype.Service;

@Service
public class OrderDiagnostics {

    private final OrderProperties properties;
    private final OrderExecutor executor;

    public OrderDiagnostics(
            OrderProperties properties,
            OrderExecutor executor) {
        this.properties = properties;
        this.executor = executor;
    }

    public OrderRuntimeSnapshot snapshot() {
        return new OrderRuntimeSnapshot(
                properties.getTimeout(),
                executor.timeoutActuallyUsed(),
                properties.getMaxAttempts());
    }
}
```

Expose snapshots only over an authenticated and authorized internal channel, or emit structured logs during investigation. Never return passwords, tokens, private keys, URLs with credentials, or entire configuration objects on a public endpoint. If you prefer not to add a custom endpoint, use breakpoints, temporary metrics/logs, or integration tests on the bean.

### Do Not Use `System.getenv()` to Represent Spring's Active Value

`System.getenv("ORDERS_TIMEOUT")` reads only the process environment variable. It does not merge Config Server, config files, system properties, command-line arguments, and defaults. Similarly, `System.getProperty("orders.timeout")` reads only Java system properties. To see what Spring resolved, check `Environment`; to see what the bean bound, call getters on `@ConfigurationProperties`; to see what business logic actually executes with, inspect the business bean.

## 8. Cross-Checking the Three Layers in a Real Scenario

Suppose Config Server returns:

```yaml
orders:
  timeout: 5s
  max-attempts: 4
```

The container starts with:

```text
ORDERS_TIMEOUT=2s
```

Observed results might be:

| Check Location | `orders.timeout` | Meaning |
|---|---:|---|
| Config Server Environment API | `5s` | Remote value returned by server |
| Client `/actuator/env/orders.timeout` | `2s` | Environment variable wins in client's Environment |
| Client `/actuator/configprops` | `PT2S` | `OrderProperties.timeout` bound as Duration |
| `OrderExecutor.timeoutFromPropertiesBean()` | `PT2S` | Reads current configuration bean directly |
| `OrderExecutor.timeoutActuallyUsed()` | `PT5S` | Snapshot copied earlier when constructor ran |

Do not compare the string `5s` with `PT5S` and mistakenly conclude they differ. One is configuration input syntax; the other is standard ISO-8601 `Duration` formatting. Compare by data type and equivalent meaning.

## 9. Cross-Checking After a Refresh

Spring Cloud does not continuously poll Config Server by default to detect changes. Applications require a mechanism to trigger updates in `Environment`, such as a secured refresh operation, webhook/Bus, or deployment workflow.

When `EnvironmentChangeEvent` is published, Spring Cloud handles several common updates:

- Rebinding eligible `@ConfigurationProperties` beans.
- Updating logger levels when `logging.level.*` keys change.
- Letting custom listeners react to the set of changed keys.

Post-refresh cross-check workflow:

1. Confirm the new configuration source was picked up by Config Server with the right application/profile/label.
2. Trigger refresh via the system's mechanism.
3. Query `/actuator/env/{property}` on the target client instance to confirm `Environment` changed.
4. Query `/actuator/configprops/{prefix}` to confirm the configuration bean rebound.
5. Check the business bean's getter or snapshot to confirm code is using the new value.
6. With multiple replicas, repeat checks per instance or use instance-tagged aggregate metrics.

`/actuator/refresh` and Spring Cloud Bus may participate in this flow depending on how the application loads configuration and its version. An HTTP 200 response from a refresh endpoint does not prove every object in the context changed. Verify each layer.

### Mutable `@ConfigurationProperties` and `@RefreshScope`

Mutable JavaBeans with getters/setters can be updated in place by the rebinder. Business beans that call the getter on every use will see the new value; beans that copied the value into private fields can still hold the old snapshot.

For beans that must be recreated from new configuration, `@RefreshScope` places the bean behind a scoped proxy. When the scope refreshes, the old target is evicted from cache and a new target is created on the next proxy call. Consumers must hold the Spring-injected proxy, never the raw target or an old snapshot.

Constructor-bound `@ConfigurationProperties` and Java records are not updated in place by the standard rebinder. When using immutable configuration, recreate value objects through a provider with a controlled refresh lifecycle or restart when needed. For stateful resources such as connection pools, verify safe recreation and resource closure before choosing live refresh.

## 10. Diagnostic Matrix When the Three Layers Disagree

| Observation | Possible Cause | Next Step |
|---|---|---|
| Config Server stale, client Environment stale | Commit not fetched, wrong label/profile, webhook/refresh did not run | Check server response, Git revision, and refresh trigger |
| Config Server fresh, client Environment stale | Client did not refresh, calling wrong Config Server/label, local import not updated | Check client logs, Config Server requests, and client property sources |
| Environment fresh, configprops stale | Bean not rebound, constructor-bound object, bean improperly registered, or refresh event did not arrive | Check bean registration, binding style, and `EnvironmentChangeEvent` logs |
| Environment fresh, configprops fresh, business bean stale | Bean copied value, cached it, built client/resource at startup, or holds raw target | Inspect constructor, fields, caches, dependency lifecycles, and proxies |
| Expected bean missing from configprops | Missing `@ConfigurationProperties`, not scanned/enabled, or wrong context/prefix | Check annotations and registration |
| `inputs` missing origin | Code default value, custom source lacks metadata, or no input provided | Check defaults and `PropertySource` implementation |
| Value displays as `******` | Actuator sanitization is active | Verify source/metadata; never disable sanitization just to view secrets |
| Different replicas return different values | Config Server replicas on different revisions, differing env vars, or Bus missed instances | Compare instance IDs, sources, revisions, and refresh timestamps |
| Environment and bean match yet behavior is still wrong | Code transforms value, unit mismatch, cache, or external dependency not updated | Check post-conversion value and final execution component |

## 11. Configuring Actuator for Controlled Diagnostics

Add `spring-boot-starter-actuator` to the application if missing, then expose only required endpoints. Example for an internal diagnostic environment:

```xml
<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-actuator</artifactId>
</dependency>
```

```yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,env,configprops
  endpoint:
    env:
      show-values: never
    configprops:
      show-values: never
```

By default, Actuator exposes only `health` over HTTP. `env` and `configprops` must be exposed explicitly. Sensitive values in both endpoints are sanitized to `******` by default.

If Spring Security is on the classpath and the application defines no custom `SecurityFilterChain`, Spring Boot automatically secures Actuator endpoints other than `health`. When defining a custom `SecurityFilterChain`, this auto-configuration may back off; add explicit rules for `/actuator/env/**` and `/actuator/configprops/**`, and protect all remaining Actuator routes. Never open all of Actuator just to inspect one property.

If authorized operations teams need to view non-sensitive values, use `when-authorized` with an explicit role:

```yaml
management:
  endpoint:
    env:
      show-values: when-authorized
      roles: CONFIG_DIAGNOSTICS
    configprops:
      show-values: when-authorized
      roles: CONFIG_DIAGNOSTICS
```

For HTTP endpoints, a user is considered authorized when authenticated and holding a declared role. If no roles are specified, any authenticated user may be treated as authorized under `when-authorized`. Therefore, configure specific roles and matching Spring Security policies. A custom `SanitizingFunction` can still mask sensitive values.

Protection principles:

- Open endpoints only on a management network or dedicated management port.
- Use authentication, authorization, and audit logs; never rely on obscure URLs.
- Keep `show-values: never` in production unless there is a clear requirement.
- Never set `show-values: always` for `env` or `configprops` in environments using secrets.
- Never paste full responses into tickets, chat, or public logs.
- Never log Authorization headers, passwords, tokens, private keys, or secret values.
- Restrict exposed prefixes/endpoints to investigation needs when supported by your version and configuration.
- When defining a custom `SecurityFilterChain`, explicitly secure all required endpoints since Actuator's auto-configured security may back off.

## 12. Standard Investigation Workflow for a Single Property

When receiving a report that "the application is using the wrong configuration," follow these steps in order:

### Step 1: Lock Down the Exact Instance and Key

Record service name, instance ID/pod, profile, label, incident timestamp, property key, and observed behavior. Do not compare two different replicas or two different environments.

### Step 2: Verify Config Server

Call `/{application}/{profile}/{label}` to check whether the server returns the expected property sources and revision. If the server is already wrong, investigate the repository, profile, label, or composite precedence first.

### Step 3: Verify Client `Environment`

Call `/actuator/env/{property}`. Record the winning source, origin if present, active profiles, and other sources declaring the key. Compare with the server's value to spot local overrides.

### Step 4: Verify the Configuration Bean

Call `/actuator/configprops/{prefix}`. Locate the bean by name/prefix, compare `properties` against `inputs`, and check data types, defaults, and validation. If the bean is absent, check registration.

### Step 5: Verify the Runtime Business Value

Check the consuming bean's getter or snapshot. Look for `final` fields, constructor copies, `@Value`, caches, static state, SDK clients, connection pools, and non-Spring-managed objects.

### Step 6: Verify Refresh and Convergence

Inspect event/refresh logs, refresh timestamps, and every replica. Once values are right, confirm business behavior via a test request or safe metric. If dependencies cannot refresh, plan a restart/rolling deployment.

### Step 7: Document the Findings

A concise investigation record might include:

| Field | Example |
|---|---|
| Instance | `order-service-7d8c9f6b9-x2k4p` |
| Property | `orders.timeout` |
| Config Server | `5s`, label `main`, commit `abc123` |
| Environment | `2s`, source `systemEnvironment`, origin `ORDERS_TIMEOUT` |
| configprops | `PT2S` in bean `OrderProperties` |
| Runtime bean | `PT5S` in `OrderExecutor.timeoutAtCreation` |
| Root cause | Business bean copied timeout in constructor before refresh |
| Corrective action | Read current getter or refresh/recreate consuming bean |

Do not include secret values in the record. Source names, origins, version hashes/IDs, and conclusions suffice to reproduce most incidents.

## 13. Common Misconceptions When Reading Actuator

| Misconception | Accurate Understanding |
|---|---|
| `/env` shows the value the bean is using | `/env` shows only the value in `Environment` and its source |
| `/configprops` lists every Spring bean | Endpoint reports only `@ConfigurationProperties` beans |
| `inputs` and `properties` are the same thing | `inputs` describes input sources/values used for binding; `properties` holds bound values on the bean |
| If Config Server returns the right value, the client must have it | The client also has its own property sources and overrides |
| If `configprops` is right, every business bean is right | A business bean may have copied/cached a different value |
| Refresh returning HTTP 200 means the whole app updated | Verify `Environment`, configuration beans, refresh-scoped targets, and consumers |
| `******` means the property has no value | The value may exist and be masked by sanitization |
| Missing origin means there is no source | Custom `PropertySource`s or defaults may omit origin metadata |
| Updating `Environment` automatically updates `@Value` fields | `@Value` injected into singletons is not automatically re-injected; a recreation mechanism is required |
| All replicas receive the same refresh event | Verify Bus delivery and values on every instance |

## 14. Operational Checklist

| Check | Passing Condition |
|---|---|
| Instance identity | Exact pod/instance and profile identified |
| Config Server | Application/profile/label and revision match expectations |
| Environment | Key resolves to expected effective value; winning source and origin (if available) known |
| Local override | Environment variables, system properties, command line, and Config Data reconciled |
| configprops | Expected bean prefix appears; typed values bound properly |
| Binding defaults | Defaults, conversions, and validations clearly understood |
| Runtime bean | Consumers do not unintentionally retain stale snapshots/cached values |
| Refresh mechanism | Events/endpoints actually update `Environment` on the instance |
| Refresh scope | Consumers hold proxies and targets recreate when needed |
| Multi-instance | Replicas share the same revision and consistent refresh timestamps |
| Actuator security | Endpoints exposed only on management network with authorization |
| Sanitization | Secrets remain masked; full value display is not enabled |
| Evidence | Recorded source/origin/version and root cause without recording secrets |

## 15. Key Principles to Remember

- `/actuator/env` answers what value Spring resolves a key to and which property source wins.
- `/actuator/configprops` answers what value a `@ConfigurationProperties` bean holds and which input/origin bound it.
- Business bean runtime values must be inspected at the consuming component itself; Actuator does not automatically surface every snapshot, cache, or copied value.
- Config Server's Environment API and the client's `/actuator/env` are two different views; local property sources can override remote configuration.
- Compare by data type and meaning, not merely string representations like `5s` vs. `PT5S`.
- `EnvironmentChangeEvent` can rebind `@ConfigurationProperties` and update logging levels; beans holding private snapshots may still stay stale.
- `@RefreshScope` uses proxies and recreates targets when needed; consumers must go through the proxy.
- Actuator exposes only `health` over HTTP by default; `env` and `configprops` must be exposed explicitly.
- Values in `env` and `configprops` are sanitized by default; keep roles, network boundaries, and auditing around diagnostic endpoints.
- After a refresh, verify individual instances and real business values before concluding the system has converged.

Cross-checking `Environment`, `configprops`, and active bean values traces a property from its configuration source to final runtime behavior. `Environment` reveals the winning value, `configprops` reveals the binding outcome, and the business bean reveals what the application actually executes with. Inspecting these three layers sequentially on the right instance—while securing Actuator endpoints—lets teams pinpoint exactly where configuration was overridden, unbound, or trapped in an old snapshot.

## References

- [Spring Boot Actuator — Endpoints and Sanitization](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html)
- [Spring Boot Actuator API — Environment (`env`)](https://docs.spring.io/spring-boot/api/rest/actuator/env.html)
- [Spring Boot Actuator API — Configuration Properties (`configprops`)](https://docs.spring.io/spring-boot/api/rest/actuator/configprops.html)
- [Spring Cloud Commons — Environment Changes and Refresh](https://docs.spring.io/spring-cloud-commons/reference/spring-cloud-commons/application-context-services.html)
- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
