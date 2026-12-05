# Checking Syntax, Data Types, and Constraints Before Merging

In a system using Spring Cloud Config, a YAML change can be distributed to multiple applications, profiles, and replicas. A YAML file that parses successfully does not mean the application can bind its values, nor does it prove the configuration is valid in business terms. For example, `retry-count: "three"` is valid YAML but cannot bind to an `int`; `timeout: 0s` may bind successfully but fail to meet operational requirements.

Before merging changes into the Config repository, validation is needed across multiple layers: YAML syntax, structure and key names, Spring Boot Binder type conversion, validation constraints, effective values after merging profiles/property sources, and application behavior. Config Server can read and distribute property sources, but it does not automatically know every business rule in each Config Client's `@ConfigurationProperties`. Therefore, the pipeline must validate both the repository and its consumers.

## 1. Learning objectives

After this lesson, you will be able to:

- Distinguish between YAML parsing, schema validation, Spring property binding, and business validation.
- Detect invalid indentation, duplicate keys, ambiguous data types, and unquoted values.
- Design a configuration contract with clear types, units, defaults, scopes, and bounds.
- Use `@ConfigurationProperties`, Jakarta Bean Validation, and nested validation.
- Validate `Duration`, `DataSize`, enums, URIs, lists, and maps according to the application's exact types.
- Validate cross-field constraints and conditional dependencies between properties.
- Verify application/profile/label combinations and property source precedence before merging.
- Organize CI gates so configuration errors are caught in pull requests.
- Validate placeholders, ciphertexts, and secrets without printing sensitive values.
- Distinguish configuration errors caused by the repository from errors caused by code versions or deployment environments.

## 2. Five layers of configuration validation

A complete validation process should separate the following layers:

| Layer | Question | Examples of errors detected |
| --- | --- | --- |
| 1. YAML syntax | Can the file be parsed? | Invalid indentation, tabs, unclosed quotes |
| 2. Structure/schema | Do the structure and key names match the contract? | Wrong prefix, unknown keys, missing required fields, duplicate keys |
| 3. Type binding | Can Spring convert the values to Java types? | String cannot bind to `int`, `Duration`, `URI` |
| 4. Constraint validation | Are values within valid bounds? | Negative retry count, zero timeout, blank URL |
| 5. Effective/runtime behavior | After profiles and overrides, does the app behave properly? | Production profile missing key, unexpected local override, conflicting timeouts |

Additional layers for production environments include secret scanning, policies controlling configuration sources, and approval from application owners. No single layer fully replaces the others.

```mermaid
flowchart TD
    A[Pull request modifying Config repository] --> B[YAML parser + duplicate key check]
    B --> C[Schema / naming / unknown-key checks]
    C --> D[Spring Boot Binder + Bean Validation]
    D --> E[Application / profile / label matrix]
    E --> F[Effective property precedence + integration test]
    F --> G[Secret scan + review + approval]
    G --> H[Merge and release configuration]
```

## 3. Checking YAML syntax first

YAML uses indentation to represent structure. A single misaligned indentation can move a key to a different level or cause the parser to reject the file.

Valid example:

```yaml
orders:
  client:
    connect-timeout: 500ms
    read-timeout: 3s
    retry:
      max-attempts: 3
```

Invalid structure due to indentation:

```yaml
orders:
  client:
    connect-timeout: 500ms
   read-timeout: 3s
```

Tools such as `yamllint` or a YAML parser in CI can detect syntax and style errors. Configure the parser in a mode that rejects duplicate mapping keys if the tool defaults to allowing duplicate keys to overwrite earlier ones.

Example static check command:

```bash
yamllint -s config-repo/
```

This command is illustrative for when CI already has `yamllint` installed and properly configured. Not every style warning is a runtime error, but parse errors and duplicate keys must fail the pipeline.

### Common YAML pitfalls

| Case | Risk example | Safe way to write it |
| --- | --- | --- |
| Indentation | A key is shifted to the wrong level | Use consistent spaces, typically 2 spaces |
| Tabs | Tabs used for indentation | Use spaces only |
| `:` in strings | `url: https://host:8443/path` can be hard to read or parse depending on context | Quote URL strings: `url: "https://host:8443/path"` |
| `#` character | `password: abc#123` preserves `#123` in scalar; `password: abc # comment` starts an inline comment | Quote when you want to clearly represent strings with special characters |
| Boolean-like values | `enabled: on` may be interpreted as boolean by older parsers | Use `true`/`false` for booleans; quote if a literal string is intended |
| Null and empty string | `value:`, `value: null`, `value: ""` have different semantics | Choose explicitly between null, empty, or absent |
| IDs with leading zeros | `postal-code: 00123` may undergo type conversion | Quote IDs: `"00123"` |
| Scientific notation | `limit: 1e3` may be interpreted differently by parsers/tools | Use an explicit integer `1000` if the field is an integer |
| Leading/trailing whitespace | Value is unexpectedly trimmed or preserved | Quote and verify semantics |

Do not mechanically quote every value. The YAML type after parsing should match the contract type: booleans should be booleans, numbers should be numbers; identifiers, URLs, codes with leading zeros, or strings containing special characters should be explicitly quoted.

### Checking `.properties` files

A Config repository can contain `.properties` files alongside YAML. These files have no indentation structure; each line represents a key/value pair, `=` or `:` separates key and value, and `#` or `!` at the start of a line (after whitespace) begins a comment.

Example:

~~~properties
orders.client.connect-timeout=500ms
orders.client.read-timeout=3s
orders.client.region=ap-southeast-1
~~~

The pipeline needs to verify:

- Keys/values have valid separators; `=`, `:`, spaces, and backslashes in values are properly escaped when needed.
- Unicode escapes and line continuations do not unintentionally alter values.
- There are no duplicate keys. Java `Properties` typically keeps the last value when a key repeats, so successful parsing alone is not enough to catch this error.
- Only `#` or `!` at the start of a line is treated as a comment; appearing inside a value does not automatically turn the rest of the line into a comment.

Use a parser/linter with duplicate-key rejection for `.properties`, or a dedicated check step on the final artifact. Do not rely solely on whether the application can load the file.

## 4. Detecting duplicate keys

A YAML mapping should not contain the same key multiple times at the same level. Some parsers or compatibility modes silently keep the last value, causing reviewers to read one value while the application receives another.

Contract-invalid example:

```yaml
orders:
  retry-count: 2
  retry-count: 5
```

Do not rely on "last value wins" behavior. Enable duplicate-key rejection in your YAML parser/linter or use a validation tool that supports it. This check is especially important when merging two branches that edit the same section of a file.

Duplicate keys can also appear after merging YAML fragments or generating files. Therefore, run checks on the final artifact that Config Server will read, not only on the diff snippet.

## 5. Designing a configuration contract

Before writing schemas or validations, define the contract for each key:

- Which application/domain owns the name and prefix.
- Expected Java type after binding.
- Accepted units and formats.
- Whether it is required or has a default.
- Min/max limits and allowed value set.
- Dependencies on other keys or profiles.
- Whether it contains sensitive information.
- The owner responsible for approving changes.

Contract example:

| Key | Type | Rules |
| --- | --- | --- |
| `orders.client.base-url` | `URI` | Required, `https` scheme in production |
| `orders.client.connect-timeout` | `Duration` | Required, greater than 0 |
| `orders.client.read-timeout` | `Duration` | Required, not less than connect timeout |
| `orders.client.retry.max-attempts` | `int` | Between 0 and 5 |
| `orders.client.retry.backoff` | `Duration` | Required and greater than 0 |
| `orders.client.mode` | enum | Only accepts values supported by code |

Key names should describe semantics. `timeout` is too generic; `connect-timeout` and `read-timeout` are clearer. Changing a unit or meaning is a contract change requiring a separate migration, not just a YAML value edit.

## 6. Schema validation and its limitations

YAML can be converted into a data structure and validated with JSON Schema or an equivalent schema. Schemas are useful for checking:

- Required fields.
- String/number/boolean/array/object types.
- Enums, patterns, minimum/maximum.
- Object structure and nested properties.
- Disallowed fields if rejecting additional properties is enabled.

Condensed JSON Schema example for a configuration group:

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "type": "object",
  "required": ["orders"],
  "properties": {
    "orders": {
      "type": "object",
      "required": ["client"],
      "properties": {
        "client": {
          "type": "object",
          "required": ["base-url", "connect-timeout", "read-timeout", "mode", "retry"],
          "properties": {
            "base-url": {"type": "string", "format": "uri"},
            "connect-timeout": {"type": "string", "pattern": "^[1-9][0-9]*(ms|s|m)$"},
            "read-timeout": {"type": "string", "pattern": "^[1-9][0-9]*(ms|s|m)$"},
            "mode": {"type": "string", "enum": ["STANDARD", "STRICT"]},
            "retry": {
              "type": "object",
              "required": ["max-attempts", "backoff"],
              "properties": {
                "max-attempts": {"type": "integer", "minimum": 0, "maximum": 5},
                "backoff": {"type": "string", "pattern": "^[1-9][0-9]*(ms|s|m)$"}
              },
              "additionalProperties": false
            }
          },
          "additionalProperties": false
        }
      }
    }
  }
}
```

The schema above is only a structural example. JSON Schema does not automatically understand all conversion rules of Spring Boot Binder; for example, `Duration` can accept multiple string formats depending on converters and annotations. `format: uri` also requires the validator to enable format assertion if format violations are to be treated as hard errors.

You can validate YAML against a schema using `check-jsonschema`:

~~~bash
check-jsonschema --schemafile schemas/orders-client.schema.json config-repo/orders-prod.yml
~~~

Pin the `check-jsonschema` version in CI for consistent results. For `format: uri`, confirm that the validator is enforcing format assertions; not all JSON Schema validators treat `format` as a mandatory constraint by default. Format assertion only checks URI shape—it does not prove the host resolves or the endpoint is reachable.

The `connect-timeout` regex in the schema is a narrow contract accepting only `ms`, `s`, or `m` suffixes. Spring Boot Binder also supports ISO-8601 such as `PT30S`; if the repository contract intends to allow this format, widen the pattern rather than letting the schema and Binder have two different valid value sets.

A single shared schema may not fit every service if each application has its own contract. Schemas can be managed per application or module, then validated against the corresponding files/profiles.

Do not treat schema validation as a substitute for instantiating a real Config Client. Schemas do not check custom bean validation, placeholder resolution, property precedence, or business behavior.

## 7. Validating Spring Boot Binder data types

Spring Boot Binder converts values from `Environment` into Java types of `@ConfigurationProperties`. YAML may parse cleanly yet Binder can still fail type conversion.

Configuration example:

```yaml
orders:
  client:
    base-url: "https://orders.internal.example"
    connect-timeout: 500ms
    read-timeout: 3s
    mode: STRICT
    retry:
      max-attempts: 3
      backoff: 250ms
```

Java example:

```java
import java.net.URI;
import java.time.Duration;

import jakarta.validation.Valid;
import jakarta.validation.constraints.AssertTrue;
import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;
import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;

@Validated
@ConfigurationProperties(prefix = "orders.client")
public class OrdersClientProperties {

    @NotNull
    private URI baseUrl;

    @NotNull
    private Duration connectTimeout;

    @NotNull
    private Duration readTimeout;

    @NotNull
    private ClientMode mode;

    @Valid
    @NotNull
    private Retry retry = new Retry();

    public enum ClientMode {
        STANDARD, STRICT
    }

    public static class Retry {
        @Min(0)
        @Max(5)
        private int maxAttempts;

        @NotNull
        private Duration backoff;

        @AssertTrue(message = "backoff must be greater than zero")
        public boolean isBackoffPositive() {
            return backoff == null || (!backoff.isNegative() && !backoff.isZero());
        }

        // Getters and setters omitted to focus on the contract.
    }

    // Getters and setters for properties omitted.
}
```

Register properties with `@ConfigurationPropertiesScan` or `@EnableConfigurationProperties(OrdersClientProperties.class)`. The appropriate validation dependency is required, typically `spring-boot-starter-validation` in applications using Jakarta Bean Validation.

For prefixes owned by the application, you can enable strict binding to catch misspelled keys:

~~~java
@ConfigurationProperties(
        prefix = "orders.client",
        ignoreUnknownFields = false)
public class OrdersClientProperties {
    // Fields, getters, and setters for the orders.client group.
}
~~~

`ignoreUnknownFields = false` applies only to properties under the prefix bound to this class. It is not a mechanism to reject all unknown keys across the entire Spring `Environment`; prefixes managed by other libraries need separate schemas, metadata, or contract tests. `ignoreInvalidFields` defaults to `false`, so type conversion errors normally already cause binding to fail.

Common type errors:

| Java type | Unsuitable YAML value | Error to catch |
| --- | --- | --- |
| `int` | `max-attempts: many` | Cannot convert to integer |
| `boolean` | `enabled: sometimes` | Cannot convert to boolean |
| `Duration` | `read-timeout: soon` | Cannot parse duration |
| `URI` | `base-url: ://bad` | Invalid or unusable URI |
| enum | `mode: ULTRA` when code lacks this value | Cannot convert to enum |
| `List<String>` | object instead of sequence | Structure does not match target type |

## 8. Checking `Duration` and `DataSize`

For timeouts, backoffs, or lease durations, use `java.time.Duration` instead of unitless integers.

Example:

```yaml
http:
  connect-timeout: 500ms
  read-timeout: 3s
  idle-timeout: PT30S
```

Spring Boot supports duration formats like `10s`, `500ms`, or ISO-8601 such as `PT30S`. If an unadorned number is used, the default unit may depend on `@DurationUnit` or binding rules; therefore, always specify the unit explicitly.

For buffer sizes, payloads, or upload limits, use `org.springframework.util.unit.DataSize`:

```yaml
upload:
  max-file-size: 20MB
  memory-threshold: 512KB
```

Common suffixes include `B`, `KB`, `MB`, `GB`, and `TB` following Spring Boot conventions. Avoid bare numbers if readers might confuse bytes with kilobytes or megabytes.

Check operational limits as well. `read-timeout: 0s` can carry special meaning in some libraries (such as infinite or disabled timeout), so do not rely solely on Binder accepting the value. The contract must clearly specify whether zero is allowed.

## 9. Checking enum, URI, list, and map

### Enum

When configuring an enum, the value must belong to the set supported by the code:

```yaml
orders:
  client:
    mode: STRICT
```

Do not add a new enum value to the Config repository before consumer code supports it. If Config Server serves `mode: STRICT` to a replica running older code without that enum value, binding may fail and prevent the application from starting.

### URI

```yaml
orders:
  client:
    base-url: "https://orders.internal.example/api"
```

Check not only URI syntax but also scheme, host, and environment policies. For example, production may require `https`, while tests allow loopback HTTP.

### List and map

```yaml
feature-flags:
  enabled:
    - order-search
    - bulk-export

tenant-limits:
  tenant-a: 100
  tenant-b: 250
```

Clarify the semantics when lists/maps are overridden by profiles or other property sources:

- Scalars like timeout take the value from the higher-priority property source.
- Maps can merge entries from multiple sources; if the same key appears multiple times, the value from the higher-priority source wins.
- Lists are typically replaced as a whole by the list from the higher-priority source rather than appending elements from lower-priority lists. For indexed lists, verify the actual Binder result.

Shared file example:

~~~yaml
service:
  allowed-origins:
    - https://portal.example.com
    - https://admin.example.com
tenant-limits:
  tenant-a: 100
  tenant-b: 250
~~~

The production file may replace the entire list while still inheriting non-overridden Map entries:

~~~yaml
service:
  allowed-origins:
    - https://portal.example.com
tenant-limits:
  tenant-a: 150
~~~

Active profiles take higher precedence than default configuration; when multiple profiles are active, profiles listed later can override earlier ones. Application-specific files are more specific than shared files, and profile-specific files are more specific than non-profile files. Therefore, check the exact profile order that clients send to Config Server.

The properties `spring.profiles.active`, `spring.profiles.default`, and `spring.profiles.include` may only be declared in profile-unspecific documents. Do not place them in profile-specific files or in documents activated by `spring.config.activate.on-profile`.

## 10. Validating bounds with Jakarta Bean Validation

Binding only proves a value can be converted to a Java type. Bean Validation checks constraints on the bound values.

Common annotations:

| Annotation | Purpose | Example |
| --- | --- | --- |
| `@NotNull` | Value cannot be null | `Duration connectTimeout` |
| `@NotBlank` | String must contain non-whitespace characters | `String region` |
| `@Min` / `@Max` | Integer/numeric bounds | Retry count |
| `@Positive` / `@PositiveOrZero` | Value must be positive or non-negative | Pool size, attempt count |
| `@Pattern` | String matches regex | Environment code or ID format |
| `@Email` | Email format | Notification address |
| `@Valid` | Validate nested object | Retry settings |

Example:

```java
@Validated
@ConfigurationProperties(prefix = "orders.client.retry")
public class RetryProperties {

    @Min(0)
    @Max(5)
    private int maxAttempts = 2;

    @NotNull
    private Duration backoff = Duration.ofMillis(250);

    // Getters/setters omitted.
}
```

If a value is invalid, Spring Boot reports an error when binding/validating properties during context initialization. Let the application fail fast on required configuration rather than silently falling back to an unapproved default value.

## 11. Validating nested properties

`@Valid` instructs validation to recurse into child objects. Without this annotation, constraints inside nested objects may not execute as expected.

Example:

```java
@Validated
@ConfigurationProperties(prefix = "orders.client")
public class OrdersClientProperties {

    @Valid
    @NotNull
    private Retry retry = new Retry();

    public static class Retry {
        @Min(0)
        @Max(5)
        private int maxAttempts;

        @NotNull
        private Duration backoff;

        // Getters/setters omitted.
    }
}
```

Test cases where the parent object is missing, the child object is null, and a child field has an invalid value. If a default object is pre-initialized, confirm that those defaults are truly suitable for all profiles.

## 12. Validating cross-field constraints

Many rules cannot be expressed with simple single-field annotations. For example:

- `read-timeout` must be greater than or equal to `connect-timeout`.
- If retry is enabled, `max-attempts` must be greater than 0.
- If TLS mode is `MUTUAL`, a client certificate alias must be declared.
- If caching is enabled, TTL must be greater than 0.
- If a production endpoint is configured, the scheme must be HTTPS.

You can use a class-level constraint with a custom `ConstraintValidator`, or a composite validation method where appropriate.

Example using `@AssertTrue`:

```java
@AssertTrue(message = "read-timeout must be >= connect-timeout")
public boolean isTimeoutConfigurationValid() {
    if (connectTimeout == null || readTimeout == null) {
        return true; // @NotNull will report missing values separately.
    }
    return !connectTimeout.isNegative()
            && !connectTimeout.isZero()
            && !readTimeout.isNegative()
            && !readTimeout.isZero()
            && readTimeout.compareTo(connectTimeout) >= 0;
}
```

The method above must reside inside a properties class with validation enabled. For complex rules, use a class-level annotation and dedicated validator so error messages are clear, reusable, and easy to unit test.

Validation messages should name the property and condition without printing sensitive values. For example, `payments.api-key must be configured` is safer than a message containing the actual key value.

## 13. Validating by profile and environment

A configuration may be valid in `dev` but invalid in `prod`. For example, dev uses a local HTTP endpoint while production requires HTTPS.

A repository may contain:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── orders.yml
└── orders-prod.yml
```

Example:

```yaml
# orders.yml
orders:
  client:
    base-url: "http://localhost:9080"
    connect-timeout: 500ms
    read-timeout: 3s
    mode: STANDARD
    retry:
      max-attempts: 3
      backoff: 250ms
```

```yaml
# orders-prod.yml
orders:
  client:
    base-url: "https://orders.internal.example"
    connect-timeout: 500ms
    read-timeout: 3s
    mode: STRICT
    retry:
      max-attempts: 3
      backoff: 250ms
```

The two fixtures above are written completely so they can be validated independently by schema; in a real repository, shared keys might be inherited from `application.yml`, so the pipeline needs to validate the effective Environment after Config Server merges sources. CI must test both profiles. Do not validate only `application.yml` and assume `orders-prod.yml` is also valid.

Some profile-dependent constraints may live in code validators or profile-specific tests. For example, a `prod` profile test should confirm the URI uses HTTPS, a TLS truststore is declared, and no development defaults remain.

## 14. Checking property source precedence

Config Server returns property sources by application, profile, and label. Config Client also has local configuration, environment variables, system properties, and command-line arguments. A valid value in Git can be overridden by another source.

Git example:

```yaml
orders:
  client:
    max-connections: 100
```

Environment variable:

```text
ORDERS_CLIENT_MAX_CONNECTIONS=500
```

The application may receive `500` instead of `100` depending on configuration source precedence. Therefore, validation must check the effective value in the client context, not just parse Git files.

Verification steps:

1. Specify the application name, profile, and label.
2. Load configuration from Config Server or the corresponding fixture.
3. Apply permitted deployment overrides.
4. Bind to `@ConfigurationProperties`.
5. Run validation on the final values.
6. Assert the effective values of critical keys.

Do not expose `/actuator/env` publicly to inspect precedence. Use a test context or a secured internal endpoint with restricted output.

## 15. Config Server does not validate every client's contract

Config Server is responsible for aggregating and returning `Environment` from the repository/backend. It can parse YAML or other backend-supported formats, but it does not instantiate all `@ConfigurationProperties` beans of every client application to run business validation.

Therefore, both sides are required:

- **Repository pipeline:** checks YAML, duplicate keys, schemas, naming conventions, secret scanning, and application/profile/label structure.
- **Consumer pipeline:** runs Binder/Bean Validation with the exact code version, profile, and property sources the application will use.

If a Config repository change affects multiple services, identify which consumers are impacted and run their corresponding contract tests. A new key might be valid for service A while causing an enum/binding error in service B if both inherit `application.yml`.

## 16. Testing with `ApplicationContextRunner`

`ApplicationContextRunner` is useful for testing `@ConfigurationProperties` in a lightweight Spring context without starting an entire web server.

Test configuration example:

```java
import java.time.Duration;

import org.junit.jupiter.api.Test;
import org.springframework.boot.autoconfigure.AutoConfigurations;
import org.springframework.boot.autoconfigure.context.ConfigurationPropertiesAutoConfiguration;
import org.springframework.boot.autoconfigure.validation.ValidationAutoConfiguration;
import org.springframework.boot.context.properties.EnableConfigurationProperties;
import org.springframework.boot.test.context.runner.ApplicationContextRunner;
import org.springframework.context.annotation.Configuration;

import static org.assertj.core.api.Assertions.assertThat;

class OrdersClientPropertiesTest {

    private final ApplicationContextRunner contextRunner =
            new ApplicationContextRunner()
                    .withConfiguration(AutoConfigurations.of(
                            ConfigurationPropertiesAutoConfiguration.class,
                            ValidationAutoConfiguration.class))
                    .withUserConfiguration(TestConfiguration.class);

    @Test
    void bindsValidProperties() {
        contextRunner
                .withPropertyValues(
                        "orders.client.base-url=https://orders.test",
                        "orders.client.connect-timeout=500ms",
                        "orders.client.read-timeout=3s",
                        "orders.client.mode=STRICT",
                        "orders.client.retry.max-attempts=3",
                        "orders.client.retry.backoff=250ms")
                .run(context -> {
                    assertThat(context).hasNotFailed();
                    OrdersClientProperties properties = context.getBean(
                            OrdersClientProperties.class);
                    assertThat(properties.getReadTimeout())
                            .isEqualTo(Duration.ofSeconds(3));
                });
    }

    @Test
    void rejectsRetryCountOutsideAllowedRange() {
        contextRunner
                .withPropertyValues(
                        "orders.client.base-url=https://orders.test",
                        "orders.client.connect-timeout=500ms",
                        "orders.client.read-timeout=3s",
                        "orders.client.mode=STRICT",
                        "orders.client.retry.max-attempts=99",
                        "orders.client.retry.backoff=250ms")
                .run(context -> assertThat(context).hasFailed());
    }

    @Test
    void rejectsZeroRetryBackoff() {
        contextRunner
                .withPropertyValues(
                        "orders.client.base-url=https://orders.test",
                        "orders.client.connect-timeout=500ms",
                        "orders.client.read-timeout=3s",
                        "orders.client.mode=STRICT",
                        "orders.client.retry.max-attempts=3",
                        "orders.client.retry.backoff=0ms")
                .run(context -> assertThat(context).hasFailed());
    }

    @Test
    void rejectsNegativeRetryBackoff() {
        contextRunner
                .withPropertyValues(
                        "orders.client.base-url=https://orders.test",
                        "orders.client.connect-timeout=500ms",
                        "orders.client.read-timeout=3s",
                        "orders.client.mode=STRICT",
                        "orders.client.retry.max-attempts=3",
                        "orders.client.retry.backoff=-1ms")
                .run(context -> assertThat(context).hasFailed());
    }

    @Configuration(proxyBeanMethods = false)
    @EnableConfigurationProperties(OrdersClientProperties.class)
    static class TestConfiguration {
    }
}
```

`ValidationAutoConfiguration` registers the Validator when `spring-boot-starter-validation` and a Jakarta Validation provider are on the classpath. `TestConfiguration` enables `@EnableConfigurationProperties(OrdersClientProperties.class)`, ensuring the test actually runs Binder together with Bean Validation rather than testing a context without a validator.

`Duration` is not directly supported by `@Positive` like numeric types. Therefore, the nested `Retry` class uses `@AssertTrue` on `isBackoffPositive()` to reject both negative and zero durations; `@NotNull` remains responsible for reporting a missing backoff. Two separate tests verify that both `0ms` and `-1ms` cause the context to fail.

This is an illustrative example; add imports and assertions according to your test framework. Include `spring-boot-starter-validation` if Bean Validation is not yet in the dependency graph. You can assert exception types or redacted error messages, but avoid asserting verbatim messages that contain sensitive configuration values.

## 17. Integration testing with Config Server

Binder tests prove the code's contract, but they do not prove Config Server returns the expected property sources. You should have integration tests using a temporary Git repository or a dedicated test backend.

Verification steps:

1. Create a repository fixture with `application.yml`, application-specific files, and profile-specific files.
2. Create a deterministic commit/tag/branch for the test.
3. Start Config Server with its Git backend pointing to the temporary repository.
4. Request the Environment by application/profile/label.
5. Verify property sources and non-sensitive values.
6. Start a test Config Client with the same application/profile/label.
7. Run Binder and Bean Validation on the loaded configuration.
8. Change the fixture or label to test profile/precedence and refresh if within test scope.

Do not use production repositories or branches actively updated by multiple people. Use a random port and temporary directory; clean up fixtures after tests.

For Config Server with a Git backend, test the endpoint with the exact application/profile/label the client will use:

~~~bash
curl --fail --silent --show-error \
  "https://config-staging.internal.example/orders/prod/release-2026.11" \
  -o environment.json
~~~

Verify HTTP status, `name`, `profiles`, `label`, `version`, required `propertySources`, and mandatory keys. HTTP 200 alone does not prove the Environment contains all required properties. If you want a missing application to return HTTP 404 instead of an empty Environment, configure Config Server with:

~~~yaml
spring:
  cloud:
    config:
      server:
        accept-empty: false
~~~

`accept-empty=false` helps detect missing applications; it does not replace checking required keys in an existing application. For production releases, prefer immutable labels such as Git tags or commit SHAs. A branch like `main` can point to a different commit after CI runs, making the same label non-reproducible.

## 18. Validating placeholders and secrets safely

Configuration can contain placeholders:

```yaml
spring:
  datasource:
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
```

Validation needs to distinguish where and when placeholders are resolved. If an environment variable is not supplied in tests, Binder may receive the literal placeholder or throw an unresolved placeholder error depending on the resolution mechanism and timing.

Principles:

- Use dummy secrets in tests, such as `TEST_ONLY_NOT_A_REAL_SECRET`.
- Do not copy credentials from production into fixtures.
- Verify required placeholders are supplied without printing their values.
- Test `{cipher}` using its dedicated encryption mechanism; a YAML parser does not verify whether ciphertext can be decrypted.
- Use a dedicated test key/keystore to verify decryption integration.
- Redact values in logs, exceptions, CI reports, and test failure output.
- Do not place passwords/tokens in metric tags or labels.

Safe error message example:

```text
Missing required configuration: DB_PASSWORD
```

Avoid messages like:

```text
Invalid DB_PASSWORD value: <actual secret>
```

For encrypted configuration, tests should confirm that the server decrypts successfully using a test-only fixture without printing plaintext. You can verify successful client binding or another non-sensitive property in the same context.

## 19. Unknown keys and obsolete configuration

A key no longer used by code can remain in the Config repository. If undetected, operations teams may assume changing that key affects the application when in reality no consumer reads it.

You can use:

- Schemas with `additionalProperties: false` for tightly contracted subtrees.
- Allowlists of permitted properties per application.
- Configuration metadata generated by Spring Boot to support documentation and IDEs.
- Static scans comparing keys in the repository against code/config contracts.
- Reviews flagging deprecated keys or keys no longer referenced by any consumer.

Do not forbid all unknown keys at the shared root if multiple services inherit `application.yml`. Apply strict schemas per namespace/application to avoid one service accidentally blocking valid configuration for another service.

Spring configuration metadata helps describe properties and support tooling, but it does not replace runtime binding/validation. Metadata may not reflect custom validators or cross-field conditions.

## 20. Organizing CI gates before merging

A sensible pipeline can include:

| Gate | Scope | Pass condition |
| --- | --- | --- |
| Diff hygiene | Git diff | No whitespace errors, out-of-scope files, or obvious secrets |
| YAML lint/parse | All modified YAML files | Parses cleanly, no duplicate keys |
| Schema validation | Application/profile files | Matches schema and no unknown keys in managed subtrees |
| Contract test | Each affected consumer | Binder and Bean Validation succeed |
| Profile matrix | Supported profiles | Each profile has a valid effective configuration |
| Config Server integration | Application/profile/label | Response has expected property sources and revision |
| Secret scan | Diff and repository | No real credentials or disallowed secrets |
| Owner review | Pull request | Service owner and config platform owner approve |

The GitHub Actions workflow example below assumes the repository has `config-repo/`, `schemas/`, and a Maven project with contract tests. CLI tools are version-pinned; actions should be pinned to full commit SHAs if required by organizational policy:

~~~yaml
name: config-validation

on:
  pull_request:

permissions:
  contents: read

jobs:
  syntax:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install pinned validators
        run: python -m pip install yamllint==1.35.1 check-jsonschema==0.28.0
      - name: Lint configuration files
        run: yamllint --strict config-repo/

  schema:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: "3.12"
      - name: Install pinned schema validator
        run: python -m pip install check-jsonschema==0.28.0
      - name: Validate production configuration
        run: check-jsonschema --schemafile schemas/orders-client.schema.json config-repo/orders-prod.yml

  secrets:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - name: Scan Git history with Gitleaks v8.24.2
        run: docker run --rm -v "$PWD:/path" ghcr.io/gitleaks/gitleaks:v8.24.2 git --redact /path

  contract:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - name: Run consumer configuration contract tests
        run: ./mvnw -B -Dtest=OrdersClientPropertiesTest test
~~~

Starting from version 8.19.0, Gitleaks moved repository scanning to `gitleaks git`; the older `detect` command is deprecated. The example workflow pins the image to `v8.24.2` and uses `git --redact`. `fetch-depth: 0` checks out the full Git history instead of the default shallow clone so the scanner can inspect earlier commits. Replace schema paths, config paths, and test classes according to your actual repository.

Configure the required jobs as required status checks in branch protection/rulesets. The workflow above does not use a `paths` filter so checks are always created for every pull request. Adding a workflow-level path filter can prevent required checks from being created on non-matching PRs and leave them stuck pending; skipping a single job inside a workflow may be treated as successful by the platform. Design dependencies and conditions so configuration changes cannot accidentally bypass mandatory gates.

General CI command examples:

```bash
git diff --check
yamllint -s config-repo/
mvn -B test
```

These are only examples. Replace them with your project's tools and test modules. Run the pipeline on the exact artifact/commit to be merged; do not check only modified files if schemas or contracts depend on shared files.

### Example of a pull request blocked before merge

A pull request changes timeout and retry settings but introduces invalid values:

~~~yaml
orders:
  client:
    connect-timeout: 0s
    read-timeout: 5s
    retry:
      max-attempts: 99
      backoff: 0ms
~~~

Expected results when the schema and consumer contract enforce the same limits:

| Check | Result | Reason |
| --- | --- | --- |
| YAML parse | PASS | Valid YAML structure |
| Schema | FAIL | `connect-timeout` and `backoff` do not match positive pattern; `max-attempts` exceeds maximum 5 |
| Spring Binder | PASS | `0s`, `5s`, `99`, and `0ms` all convert to target types |
| Bean Validation | FAIL | Validator rejects zero `connect-timeout`/`backoff` and out-of-range `max-attempts` |
| Secret scan | PASS | Example contains no credentials |
| Contract test | FAIL | Effective configuration violates contract |
| Merge gate | BLOCKED | Required checks failed |

Corrected valid values:

~~~yaml
orders:
  client:
    connect-timeout: 500ms
    read-timeout: 5s
    retry:
      max-attempts: 3
      backoff: 250ms
~~~

This example shows that successful YAML parsing and successful Binder type conversion are not enough; schema and Bean Validation must reject unsafe values.

## 21. Application/profile/label test matrix

A change might affect only one combination of application/profile/label. Define a realistic matrix instead of running every unnecessary combination or testing only a single default profile.

Example:

| Application | Profile | Label | Checks |
| --- | --- | --- | --- |
| `orders` | `dev` | `main` | Binding, local endpoint, timeouts |
| `orders` | `prod` | `release-2026.11` | HTTPS, TLS, retry limits, required secrets |
| `payments` | `prod` | `release-2026.11` | Payment endpoint, credential placeholders, timeouts |
| `inventory` | `staging` | `candidate` | Feature flags, schema compatibility |

If a shared `application.yml` file changes, identify all services that inherit it. If only `orders-prod.yml` changes, at minimum test `orders/prod` along with any relevant overrides.

Labels must point to an actual commit/tag/branch. Avoid mutable branches in reproducible tests if content could change while CI runs; prefer fixture commits or immutable test tags.

## 22. Common pitfalls in pre-merge validation

| Symptom | Possible cause | Resolution |
| --- | --- | --- |
| YAML lint passes but app fails to start | Binder or validation failed | Run Config Client context tests with the right profile |
| Duplicate keys go undetected | Parser does not enable strict duplicate-key mode | Use a linter/parser with duplicate-key rejection |
| `on`/`off` values change type | Different YAML parser/schema versions interpret them differently | Use `true`/`false` for booleans or quote strings |
| Wrong Duration units | Bare numbers or missing suffixes | Explicitly specify `ms`, `s`, `m`, or ISO-8601 |
| New enum breaks older replicas | Config released before code supporting the enum | Deploy compatible code before releasing the new key |
| Production profile missing keys | Only testing default/dev profiles | Add profile matrix and production context validation |
| Effective value differs from Git | Environment variables or local properties override it | Test Binder against the effective Environment |
| Nested validation does not run | Missing `@Valid` on parent object | Add `@Valid` and test invalid child values |
| Config Server serves config but client fails | Server does not run client-side Bean Validation | Add contract tests for each consumer |
| CI logs leak secrets | Assertions/logs print all properties or exceptions | Use test secrets, redact, and assert metadata |
| Obsolete keys still served | No unknown/deprecated key check | Add schemas/allowlists and owner reviews |

## 23. Process for reviewing a configuration pull request

1. **Determine scope:** which files changed, which applications consume them, and which profiles/labels are affected.
2. **Check syntax:** run parser/linter with duplicate-key rejection enabled.
3. **Check schema:** verify key names, structure, and data types against the contract.
4. **Check binding:** instantiate consumers with the exact code version and merged configuration.
5. **Check validation:** run field-level, nested, and cross-field constraints.
6. **Check precedence:** apply local/environment/remote sources and verify effective values.
7. **Check profile matrix:** run required combinations, especially the production profile.
8. **Check secrets:** scan diffs, verify placeholders/ciphertexts, and never print values.
9. **Review impact:** verify compatibility with running code versions and rollback readiness.
10. **Approve:** application owners and platform owners approve according to policy.
11. **Release:** merge, record revision, and monitor Config Server/clients after refresh.

### Rollback and runtime impact

With a Git backend, you can point clients back to a known-good tag/commit or revert the configuration commit and release a new revision. Prefer immutable labels so the exact configuration to restore can be identified. For backends without built-in version control, take snapshots/backups and audit records before editing.

After rolling back, trigger a refresh or restart according to the application's mechanism, then verify effective values on each instance. Do not assume rollback is complete just because a file was reverted: beans may hold old snapshots, connection pools may still hold connections using old credentials, and some changes with side effects such as schema migrations, emitted messages, or credential rotations cannot be reversed merely by restoring YAML. The rollback plan must specify separate compensating or recovery steps for those side effects.

## 24. Production checklist

- [ ] All modified YAML and `.properties` files parse cleanly.
- [ ] Duplicate mapping keys and duplicate properties keys are rejected.
- [ ] Ambiguous strings, IDs, and URLs are properly quoted.
- [ ] Key names and structure match the application's contract.
- [ ] Java types bind successfully for every property.
- [ ] `Duration` and `DataSize` have explicit units.
- [ ] Enums use only values supported by currently running code.
- [ ] Required fields, defaults, min/max, and patterns are validated.
- [ ] Nested properties have `@Valid` where needed.
- [ ] Cross-field constraints are tested.
- [ ] Every affected profile/application/label has been tested.
- [ ] Effective values after property source precedence are verified.
- [ ] Both Config Server responses and Config Client binding are tested.
- [ ] Placeholders and `{cipher}` values are tested using test-only fixtures.
- [ ] Secret scan passes; logs/reports contain no plaintext or credentials.
- [ ] Unknown/deprecated keys are caught according to application policy.
- [ ] CI gates run on the exact commit with reproducible results.
- [ ] Application/platform owners have reviewed and approved.
- [ ] Revision, compatible rollout plan, and rollback plan are in place.

## 25. Conclusion

Pre-merge configuration validation must combine parsers for YAML and `.properties`, schemas for structure and data types, Spring Boot Binder for Java type conversion, and Bean Validation for bounds and business relationships. These steps must run on the effective configuration for the exact application, profile, and label, because property source precedence can cause the value a client receives to differ from any single file's contents.

Config Server only aggregates and distributes the Environment; each consumer still must validate its `@ConfigurationProperties` contract and runtime behavior. Required CI checks, secret scanning, owner reviews, immutable labels, and rollback plans catch errors before release. During rollback, verify refresh on every instance and handle side effects such as migrations, credential rotation, or already-sent messages separately.

## 26. References

- [Spring Boot — Externalized Configuration](https://docs.spring.io/spring-boot/reference/features/external-config.html)
- [Spring Boot — Type-safe Configuration Properties](https://docs.spring.io/spring-boot/reference/features/external-config.html#features.external-config.typesafe-configuration-properties)
- [Spring Boot — Validation](https://docs.spring.io/spring-boot/reference/io/validation.html)
- [Spring Cloud Config — Config Client](https://docs.spring.io/spring-cloud-config/reference/client.html)
- [Spring Cloud Config — Environment Repository](https://docs.spring.io/spring-cloud-config/reference/server/environment-repository.html)
- [YAML 1.2.2 Specification](https://yaml.org/spec/1.2.2/)
- [JSON Schema Specification](https://json-schema.org/specification)
- [GitHub Docs — Required status checks](https://docs.github.com/en/pull-requests/reference/status-checks)
- [Gitleaks — CLI usage and commands](https://github.com/gitleaks/gitleaks#usage)
