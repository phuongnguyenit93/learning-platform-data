# Data Types, Binding, and Configuration Constraint Validation

In the **Profiles and Precedence** chapter of the **Spring Cloud Kubernetes** module, after selecting sources and determining effective values, the application must still convert configuration data into Java types and verify whether those values satisfy business constraints.

A ConfigMap accepted by Kubernetes can still contain `max-retries: many`. The value `100` converts to an integer yet may exceed operational limits. Two timeouts can both be valid types yet contradict each other.

This lesson uses `inventory-service`, loading configuration for a client calling an external inventory system. Examples use **Spring Boot 3.5.x**, **Spring Cloud Kubernetes 3.3.x**, **Fabric8**, and **Config Data**. Configuration includes URL, timeouts, retry count, operating mode, region list, and connection pool limits.

## 1. Three Distinct Steps: Source Loading, Binding, and Validation

```mermaid
flowchart TD
    A["ConfigMap, Secret, files, and env vars"] --> B["Load PropertySources"]
    B --> C["Resolve effective config by precedence"]
    C --> D["Binder converts to Java types"]
    D --> E["Validate configuration constraints"]
    E --> F["Create configuration-consuming components"]
```

This diagram represents a mental model for the application; for complex structures, the Binder may perform lookups and conversions element by element.

| Processing layer | Question | Example failure |
|---|---|---|
| Source loading | Can the right ConfigMap/Secret be read? | Wrong namespace, missing API read permissions |
| Binding | Can the data convert to the target type? | String `many` cannot convert to `Integer` |
| Validation | Does the converted value satisfy the contract? | Retry count is 100 while the limit is 5 |

`spring.cloud.kubernetes.config.fail-fast` controls failing when reading a configuration source encounters an error. It does not define the business client's retry cap or the relationship between two timeouts. Those constraints belong to the application.

Also distinguish configuration validation from connectivity checks: a syntactically valid URI does not prove the target system is running or that credentials are accepted.

## 2. Types in ConfigMaps vs. Types in the Application

### 2.1. Direct Values in `data` Are Strings

A ConfigMap's `data` field holds UTF-8 strings. Therefore, when placing properties directly inside it, numbers and booleans must be represented as strings:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-client
  namespace: inventory-dev
data:
  inventory.client.max-retries: "2"
  inventory.client.connect-timeout: "750ms"
```

Putting `"2"` in a ConfigMap does not force Java to keep it as a `String`. The Binder converts it to the target type declared by the configuration class. [ConfigMap Object](https://kubernetes.io/docs/concepts/configuration/configmap/#configmap-object).

Conversely, Kubernetes manifest type errors can occur before Spring ever runs. For example, a bare number where the Kubernetes API expects a string is not a Java Bean Validation failure.

### 2.2. Using Embedded YAML for Lists and Nested Objects

The main example uses a single key holding an entire YAML file:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: inventory-client
  namespace: inventory-dev
data:
  application.yaml: |-
    inventory:
      client:
        base-url: https://stock.example.test
        connect-timeout: 750ms
        read-timeout: 3s
        max-retries: 2
        mode: SYNC
        regions:
          - sg-1
          - sg-2
        pool:
          max-connections: 12
```

At the outer layer, `application.yaml` still has a string value. Inside that string, Spring Cloud Kubernetes parses the YAML content into configuration properties, including nested structures and list elements. [ConfigMap PropertySource 3.3](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config/configmap-propertysource.html).

Do not wrap a whole list in quotes expecting arbitrary JSON or YAML strings to turn into the intended collection automatically. For structured data, declare explicit structure inside embedded YAML.

## 3. Preparing the Loading Path and Validator

The application needs the Kubernetes config starter and a Bean Validation implementation:

```xml
<dependency>
    <groupId>org.springframework.cloud</groupId>
    <artifactId>spring-cloud-starter-kubernetes-fabric8-config</artifactId>
</dependency>

<dependency>
    <groupId>org.springframework.boot</groupId>
    <artifactId>spring-boot-starter-validation</artifactId>
</dependency>
```

Use a Spring Cloud BOM compatible with your chosen Spring Boot version. Validation annotations in the example belong to `jakarta.validation`, matching Spring Boot 3.x.

The `application.yaml` packaged with the application only declares the path to the ConfigMap:

```yaml
spring:
  application:
    name: inventory-service
  config:
    import: "kubernetes:"
  cloud:
    kubernetes:
      config:
        enabled: true
        name: inventory-client
        namespace: inventory-dev
        include-profile-specific-sources: false
        fail-fast: true
      secrets:
        enabled: false
```

The namespace, ConfigMap, and ServiceAccount API read permissions must be prepared beforehand. This lesson pins a single source and disables Secrets to focus on binding; required client properties have no fallback values in the packaged file.

Do not enable legacy bootstrap and `spring.config.import` simultaneously. [Kubernetes PropertySource and Config Data](https://docs.spring.io/spring-cloud-kubernetes/reference/3.3/property-source-config.html).

## 4. Building a Strongly Typed Configuration Class with a Clear Contract

Contract for the example:

| Property | Java type | Constraint |
|---|---|---|
| `base-url` | `URI` | Required, has host, and uses HTTPS |
| `connect-timeout` | `Duration` | Positive, no greater than `read-timeout` |
| `read-timeout` | `Duration` | Positive, no more than 30 seconds |
| `max-retries` | `Integer` | Required, from 0 to 5 |
| `mode` | `Enum` | Required, `SYNC` or `ASYNC` |
| `regions` | `List<String>` | At least one element, each string non-blank |
| `pool.max-connections` | `Integer` inside `Pool` object | Required, from 1 to 100 |

The HTTPS requirement and numeric bounds are policies of the sample client, not general limits of Kubernetes or Spring Cloud Kubernetes.

Record declaration:

```java
package com.example.inventory;

import java.net.URI;
import java.time.Duration;
import java.util.List;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotEmpty;
import jakarta.validation.constraints.NotNull;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@ConfigurationProperties(
        prefix = "inventory.client",
        ignoreUnknownFields = false)
@Validated
public record InventoryClientProperties(
        @NotNull URI baseUrl,
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout,
        @NotNull @Min(0) @Max(5) Integer maxRetries,
        @NotNull Mode mode,
        @NotEmpty List<@NotBlank String> regions,
        @NotNull @Valid Pool pool) {

    public enum Mode {
        SYNC, ASYNC
    }

    public record Pool(
            @NotNull @Min(1) @Max(100) Integer maxConnections) {
    }

    @AssertTrue(message = "base-url must use HTTPS and have a host")
    public boolean isBaseUrlValid() {
        if (baseUrl == null) {
            return true;
        }

        return "https".equalsIgnoreCase(baseUrl.getScheme())
                && baseUrl.getHost() != null
                && !baseUrl.getHost().isBlank();
    }

    @AssertTrue(message =
            "timeouts must be positive, connect-timeout must not exceed read-timeout, "
                    + "and read-timeout must not exceed 30 seconds")
    public boolean isTimeoutsValid() {
        if (connectTimeout == null || readTimeout == null) {
            return true;
        }

        return !connectTimeout.isZero()
                && !connectTimeout.isNegative()
                && !readTimeout.isZero()
                && !readTimeout.isNegative()
                && connectTimeout.compareTo(readTimeout) <= 0
                && readTimeout.compareTo(Duration.ofSeconds(30)) <= 0;
    }
}
```

The two boolean getters are validated with `@AssertTrue` to express cross-field and custom conditions. When a value is `null`, they return `true` so `@NotNull` remains responsible for reporting the missing value and avoids a `NullPointerException` inside the validator. [Jakarta AssertTrue](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/AssertTrue.html).

Register the record with Spring Boot:

```java
package com.example.inventory;

import org.springframework.boot.SpringApplication;
import org.springframework.boot.autoconfigure.SpringBootApplication;
import org.springframework.boot.context.properties.EnableConfigurationProperties;

@SpringBootApplication
@EnableConfigurationProperties(InventoryClientProperties.class)
public class InventoryApplication {

    public static void main(String[] args) {
        SpringApplication.run(InventoryApplication.class, args);
    }
}
```

`@EnableConfigurationProperties` registers the configuration type so the Binder creates and binds the bean. Do not add `@Component` to the record as a replacement for constructor-binding registration. [EnableConfigurationProperties](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/EnableConfigurationProperties.html).

For a record with a single canonical constructor, `@ConstructorBinding` is unnecessary. Business components accept `InventoryClientProperties` via constructor injection and use typed values directly instead of parsing strings into numbers at every call site.

## 5. Choosing the Right Annotations and Distinguishing Missing Values from Defaults

### 5.1. `@NotNull`, `@NotBlank`, and `@NotEmpty` Are Not Interchangeable

| Constraint | Used for | What it checks in this lesson |
|---|---|---|
| `@NotNull` | Reference types | `URI`, `Duration`, `Integer`, enum, or `Pool` object must exist |
| `@NotBlank` | String/`CharSequence` | Region names must contain non-whitespace characters |
| `@NotEmpty` | Collections and certain container types | `regions` list must have at least one element |
| `@Min`, `@Max` | Supported numeric types | Bounds for `max-retries` and `max-connections` |
| `@Valid` | Nested objects or elements to validate recursively | Descends into `Pool` to validate `maxConnections` |

`@NotBlank` is for `CharSequence`; never place it on `Duration`, `URI`, or `Integer`. [Jakarta NotBlank](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/NotBlank.html).

`@Min` permits `null`, so `@Min(0)` alone does not guarantee a required value is present. It is also not a constraint for `Duration`; the example uses a boolean getter to validate durations. [Jakarta Min](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/constraints/Min.html).

For `pool`, `@NotNull` requires the object to exist, while `@Valid` triggers validation of constraints inside it. `@Valid` alone does not turn a `null` object into a required-field error. [Validation cascading](https://jakarta.ee/specifications/bean-validation/3.0/apidocs/jakarta/validation/Valid.html).

### 5.2. Wrapper Types Express Required Fields

In the sample record, `maxRetries` is `Integer` rather than `int`. When no value is provided, `null` lets `@NotNull` detect the missing field. By contrast, primitives take default values such as `0` or `false` and cannot distinguish "zero" from "unconfigured".

For `max-retries`, `0` is a valid setting: do not retry. Never use `value == 0` to infer that a key was absent.

If a property genuinely has a default, declare that default intentionally. For example, in an alternative design you could write a `Duration` component as:

```java
@DefaultValue("1s") @NotNull Duration connectTimeout
```

The annotation here is `org.springframework.boot.context.properties.bind.DefaultValue`. That represents changing the field's contract, not a line to add to the mandatory sample in section 4.

Do not use defaults to hide a missing mandatory endpoint or credentials. Any chosen default must make operational sense and still pass constraint validation.

### 5.3. Validation Only Runs When All Mechanisms Are Present

For the constraints above to take effect, all four conditions must hold:

1. The configuration type is registered and bound by Spring Boot.
2. `@Validated` is present on the configuration type.
3. A Bean Validation implementation is on the classpath.
4. `@Valid` is placed wherever nested configuration must be validated.

Adding validation annotations to a record whose constructor is invoked manually by application code does not trigger Spring Boot configuration validation. [ConfigurationProperties validation](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.validation).

## 6. Java Types Should Express Units and Valid Value Sets

Common types when designing configuration contracts:

| Target type | Example input | Semantics to clarify |
|---|---|---|
| `Integer` | `2` | Integer; still requires min/max bounds |
| `Boolean` | `true`, `false` | On/off flag; do not equate `false` with missing |
| `Enum` | `SYNC`, `ASYNC` | Closed set of modes supported by the application |
| `Duration` | `750ms`, `3s`, `PT3S` | Duration with explicit time unit |
| `DataSize` | `256KB`, `2MB` | Data size |
| `URI` | `https://stock.example.test` | Address syntax; add scheme/host policy separately |
| `List<String>` | YAML list of regions | Multiple ordered values |
| `Map<String, Integer>` | Map of names to weights | Values by key; validate both keys and values |

This table describes type options, not a requirement to add every type to the sample record. If adding `DataSize`, `Map`, or `Boolean` for a client, add the corresponding record components and update the contract.

### 6.1. Put Time Units Directly in Values

For `Duration`, a bare number defaults to milliseconds unless a unit annotation changes it. Therefore:

```yaml
read-timeout: 3s
```

differs from:

```yaml
read-timeout: 3
```

The latter does not represent three seconds by default. You can use `@DurationUnit(ChronoUnit.SECONDS)` to define the unit when inputs omit one, yet it is still best practice to write units explicitly in deployment configuration. [DurationUnit](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/convert/DurationUnit.html).

`DataSize` also has unit rules; bare numbers default to bytes unless changed via `@DataSizeUnit`. Do not use a plain numeric field and leave every client call site guessing the unit differently. [Converting Duration and DataSize](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.conversion).

### 6.2. Successful Binding Does Not Mean Valid Semantics

The following examples illustrate distinct failure modes:

| Input data | Binding | Validation against sample contract |
|---|---|---|
| `max-retries` is `many` | Fails to convert to `Integer` | No valid value to check min/max |
| `max-retries` is `100` | Converts cleanly | Violates max bound of 5 |
| `connect-timeout` is `5s`, `read-timeout` is `3s` | Both convert cleanly | Violates timeout relationship |
| `base-url` is `/stock` | May create a relative `URI` | Missing host and not HTTPS |
| `pool.max-connections` is `0` | Converts cleanly | Violates minimum bound of 1 |
| `regions` has an element of spaces only | List binds cleanly | Violates `@NotBlank` on element |

Do not silently replace invalid values with defaults inside a converter or client factory. Doing so lets the application start with behavior violating its contract unbeknownst to operators.

## 7. Binding Must Be Analyzed Alongside Profiles and Source Precedence

Suppose the ConfigMap validly defines `max-retries: 2`, yet the container sets:

```yaml
env:
  - name: INVENTORY_CLIENT_MAXRETRIES
    value: many
```

The effective value from the environment variable cannot convert to `Integer`. The Binder does not fall back to `2` from the lower-precedence source simply because the higher-precedence value is invalid.

Similarly:

```yaml
env:
  - name: INVENTORY_CLIENT_READTIMEOUT
    value: 100ms
```

If the effective `connect-timeout` remains `750ms`, both `Duration` values bind cleanly, yet the timeout-relationship validation fails.

Selected environment variable names for the sample contract:

| Property | Environment variable |
|---|---|
| `inventory.client.max-retries` | `INVENTORY_CLIENT_MAXRETRIES` |
| `inventory.client.connect-timeout` | `INVENTORY_CLIENT_CONNECTTIMEOUT` |
| `inventory.client.pool.max-connections` | `INVENTORY_CLIENT_POOL_MAXCONNECTIONS` |

This follows Spring Boot's relaxed binding rules: dots become underscores, hyphens are dropped, and characters become uppercase. When a profile or overriding source alters the outcome, locate the effective value before modifying validation annotations.

### Lists Can Be Replaced Entirely

With a ConfigMap containing:

```yaml
regions:
  - sg-1
  - sg-2
```

and an environment variable:

```yaml
env:
  - name: INVENTORY_CLIENT_REGIONS
    value: sg-3
```

the effective list may contain only `sg-3` rather than appending to form three regions. Spring Boot handles `List` overrides by replacing the list; for `Map`, entries may be gathered from multiple sources with precedence deciding colliding keys. [Merging complex types](https://docs.spring.io/spring-boot/3.5/reference/features/external-config.html#features.external-config.typesafe-configuration-properties.merging-complex-types).

If the contract requires a specific set of regions, `@NotEmpty` is not enough. Add content or completeness validation matching business requirements.

## 8. Catching Typos and Distinguishing Error Categories

The sample record sets `ignoreUnknownFields = false`. If configuration under the `inventory.client` prefix contains a key outside the contract, such as `read-timout`, the application can report an unbound property instead of silently ignoring it.

The two flags on `@ConfigurationProperties` have distinct roles:

| Flag | Default | Meaning |
|---|---|---|
| `ignoreUnknownFields` | `true` | Allows ignoring properties not belonging to the config type |
| `ignoreInvalidFields` | `false` | Does not silently ignore data that cannot convert to target types |

Do not enable `ignoreInvalidFields` to make an application "tolerate any config". It can mask conversion bugs the application needs to surface. [ConfigurationProperties API](https://docs.spring.io/spring-boot/3.5/api/java/org/springframework/boot/context/properties/ConfigurationProperties.html).

Unbound-key checking is scoped to the prefix and depends on whether a source supports enumerating property names. It is not a schema validator for every key across the cluster.

When using strict binding, coordinate contract changes: adding a new key to a ConfigMap before older application versions recognize that key can cause older versions to fail startup. Pipelines must plan compatibility between configuration and application releases.

### Reading Errors by Processing Layer

| Symptom | Layer to inspect first | What to verify |
|---|---|---|
| API rejects manifest because data type is wrong | Kubernetes | Value types in manifest, string quoting |
| Forbidden or source-loading failure | Spring Cloud Kubernetes/API | Namespace, ServiceAccount, `get`/`list` permissions |
| Cannot convert to `Duration`, `Integer`, or enum | Binder/converter | Effective string and target Java type |
| `must not be null` or min/max failure | Bean Validation | Required fields and value bounds |
| Message about timeout relationship | Custom application constraint | Related values after precedence resolution |
| Unbound or unknown property under prefix | Strict binding | Typos, prefix, or schema mismatch |
| Bind/validate pass yet API calls fail | Config-consuming component | Connectivity, TLS, auth, and target system health |

Exception names and formatting vary by version. When reading failure analysis output, look for property name, origin (if shown), target conversion type, and the failing constraint.

## 9. Validation Timing, Config Updates, and Sensitive Data

### 9.1. Validate Before Accepting Traffic

In standard startup configuration, configuration beans are created and validated during startup. Do not defer mandatory binding until the first incoming request.

If an application enables lazy initialization or manages configuration bean lifecycles manually, ensure a validation step completes before readiness allows traffic. The HTTP server starting up does not prove every business configuration has been validated.

### 9.2. Updating a ConfigMap Does Not Guarantee the Client Changed

The record example in this lesson illustrates binding and validation at bean creation. When configuration changes, determine:

1. Has the `PropertySource` received the new data?
2. Does your mechanism re-bind and re-validate this configuration type?
3. Has the client holding old values been recreated or updated?
4. If the new data is invalid, how does the application handle the error state?

Configuration Watcher or refresh should not be assumed to update the entire object graph automatically and roll back atomically on error. For this example, a controlled rollout is a clear way to rebuild configuration and clients cleanly from scratch; each new Pod must pass checks before receiving traffic.

### 9.3. Never Expose Secrets in Validation Error Messages

The main example contains no credentials. If properties loaded from a Secret are added later:

- Write constraint messages describing the key and rule, without interpolating the token/password into the message.
- Check how the framework and logging stack handle rejected values.
- Never log the whole record containing secrets: an auto-generated `toString` can include component values.
- Protect configuration diagnostic endpoints and restrict exposed fields.

A value successfully bound as a `String` only proves data is present in that type. `@NotBlank` does not prove a token has not expired or is accepted by the target system.

## 10. Practice: Varying One Input Condition at a Time

Use the dummy-data ConfigMap from section 2, the record from section 4, and an application with source read permissions. Change only one condition at a time, then start a new process/Pod to observe the outcome clearly.

| Run | Change | Expected outcome |
|---|---|---|
| 1 | Keep sample configuration unchanged | Binding and validation succeed |
| 2 | Set `max-retries` to `many` | Type-conversion error |
| 3 | Set `max-retries` to `6` | Maximum-bound validation error |
| 4 | Remove `max-retries` with no other source | Required `@NotNull` error |
| 5 | Set `pool.max-connections` to `0` | Validation error inside nested object |
| 6 | Remove `pool` completely | `@NotNull` error for `pool` |
| 7 | Set `connect-timeout` `5s`, `read-timeout` `3s` | Timeout relationship error |
| 8 | Set `read-timeout` `31s` | Policy duration-limit error |
| 9 | Set `mode` to a value outside the enum | Enum conversion error |
| 10 | Include a whitespace-only element in `regions` | `@NotBlank` error on list element |
| 11 | Add key `read-timout` under the prefix | Unbound-property error under strict binding |
| 12 | Valid ConfigMap, yet env `MAXRETRIES` is `many` | Error due to effective value from higher source |

In run 12, the full environment variable name is `INVENTORY_CLIENT_MAXRETRIES`. After testing, remove the override variable so it does not skew subsequent runs.

Recorded observations should include property name, effective source, Java type, failing constraint, and when the application stopped. Acceptable configuration must pass both type conversion and contract validation before business components consume it.
