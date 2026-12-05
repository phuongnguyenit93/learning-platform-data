# Setting Safe Default Values and Explicitly Specifying Parameter Units

A centralized configuration repository often contains many parameters that directly affect application stability and security: timeouts, request sizes, concurrent connections, retry counts, memory limits, or feature states. A missing value or an unclear unit can cause a service to wait too long, overload downstream dependencies, or behave differently across environments.

When designing a repository for Spring Cloud Config, define default values with safe behavior, specify units directly in the value or key name, and validate constraints before the application applies the configuration. Shared configuration should provide an operable baseline; profile-specific or application-specific configuration should override it only when there is a specific, tested reason.

## 1. Why Do Default Values and Units Matter?

Suppose two applications both read the key `client.timeout`, but one team interprets `500` as milliseconds while the other interprets it as seconds. A seemingly minor change could make requests time out after half a second or after more than eight minutes. Likewise, `max-size: 10` does not say whether it means 10 bytes, 10 KB, or 10 MB.

Default values give an application predictable behavior when deployers omit an optional parameter. Explicit units ensure configuration authors, reviewers, and programs share the exact same interpretation. These two principles go together:

- Defaults must be bounded and aligned with safe feature behavior.
- Units must appear clearly in the key name or value, and the Java data type must accurately reflect that quantity.
- Mandatory parameters for security or critical connections must be validated at startup; never substitute a permissive placeholder just to let the application keep running.

No single set of default values fits every service. The numbers in this lesson are illustrative baselines to start designing from; adjust them according to your system's SLAs, traffic, resource limits, and load-test results.

## 2. Establishing a Baseline in the Configuration Repository

With Spring Cloud Config backed by Git, you can place shared values in `application.yml` and override only what is needed in environment-specific or application-specific configuration.

Example repository structure:

```text
config-repo/
├── application.yml
├── application-dev.yml
├── application-prod.yml
├── order-service.yml
└── order-service-prod.yml
```

Meaning:

- `application.yml`: shared baseline for applications.
- `application-dev.yml`: values suited for the development environment.
- `application-prod.yml`: approved shared values for production.
- `order-service.yml`: parameters specific to `order-service`.
- `order-service-prod.yml`: overrides exclusively for `order-service` in production.

Place keys with the same meaning at the same logical path across files. Do not invent names like `timeout`, `timeoutValue`, and `request-time` across different applications when they represent the same kind of duration. A consistent convention enables comparison, auditing, and automated configuration checks.

Example baseline in `application.yml`:

```yaml
app:
  http:
    connect-timeout: 500ms
    read-timeout: 3s
    max-connections: 50
    max-request-size: 2MB

  retry:
    max-retries: 2
    initial-backoff: 200ms
    max-backoff: 2s

  features:
    bulk-import-enabled: false
```

The keys are named by meaning: timeouts are durations, `max-connections` is a connection count, `max-request-size` is a data size, and `bulk-import-enabled` is an on/off flag. Defaults cap connections, request size, and retry attempts; a feature capable of generating heavy load stays disabled until explicitly enabled.

## 3. What Makes a Default Value Safe?

Whether a value is safe depends on its impact when used. Consider the consequences of that value when the application encounters errors, when traffic spikes, and when downstream dependencies become unresponsive.

### 3.1. Set Finite Bounds Instead of Unbounded Values

Resource parameters should have finite limits:

- Connection and read timeouts must be finite so requests do not hang indefinitely.
- Connection pools must cap connection counts to avoid generating uncontrolled load on databases or external services.
- Request, upload, and message sizes must be bounded to prevent excessive memory consumption.
- Retries must cap attempt counts and wait intervals; unbounded retries can worsen overload on downstream dependencies.

Do not use `0`, negative numbers, or huge values if a library interprets them as infinite, disabling timeouts, or removing limits. The meaning of `0` varies across libraries; check the documentation of the underlying component before choosing it.

### 3.2. Default Toward Safety When No Decision Has Been Made

For features that incur cost, mutate data, or expand access surface area, the default state should generally be disabled or restricted. For example:

```yaml
app:
  features:
    bulk-import-enabled: false
    experimental-payment-flow-enabled: false

  access:
    allow-anonymous: false
```

These are application-defined keys; they only take effect when source code binds and enforces them. `allow-anonymous: false` expresses a default choice requiring authentication. Never treat setting a key in Git as sufficient to protect an endpoint if security configuration does not actually consult that key.

Do not use weak defaults for security settings such as passwords, signing keys, tokens, or permission lists. Secrets must come from a secret manager or equivalent security mechanism. If a required secret is missing, the application should fail clearly rather than falling back to an empty string, sample password, or default credential.

### 3.3. Distinguish Defaults from Required Configuration

An optional parameter can have a sensible default, such as maximum request size. A required parameter for authenticating or connecting to a critical system may have no safe default. Classify them explicitly:

| Parameter Category | Handling When Missing | Example |
|---|---|---|
| Optional, safe to operate with baseline | Use a finite default | `read-timeout: 3s` |
| Required per environment | Validate and halt startup if missing | Production database URL, auth issuer |
| Secrets | Fetch from secret manager; fail if missing | Password, private key, API token |
| High-risk features | Disabled by default; enabled only via approved change | Bulk import, batch write operations |

If a client uses `optional:configserver:`, the application can start up even when Config Server is unreachable. Use this only when in-application defaults suffice for safe operation and no required parameter is skipped. If remote configuration is mandatory for connecting or securing the service, let the application fail fast when it cannot load configuration.

## 4. Explicitly Specifying Parameter Units

There are two common ways to eliminate ambiguity: use unit-aware data types with suffixes in values, or embed the unit in the key name when an integer is required.

### 4.1. Durations: Use `ms`, `s`, `m`, `h` Suffixes

Spring Boot can bind duration strings to `java.time.Duration`. For example:

```yaml
app:
  http:
    connect-timeout: 500ms
    read-timeout: 3s
  retry:
    initial-backoff: 200ms
    max-backoff: 2s
```

These values explicitly indicate milliseconds and seconds. Avoid configuring `timeout: 500` without an accompanying unit convention. When an integer in milliseconds is needed, name the key clearly such as `connect-timeout-ms: 500` and bind it to an appropriately named integer field.

### 4.2. Sizes: Use Suffixes and the `DataSize` Type

For request, file, or buffer sizes, you can use values such as `2MB`, `512KB` and bind them to `org.springframework.util.unit.DataSize`:

```yaml
app:
  http:
    max-request-size: 2MB
    upload-chunk-size: 512KB
```

If an API or library only accepts byte counts, use a key like `max-request-size-bytes` and state the converted value clearly. Never write `max-request-size: 2` and rely on readers guessing the unit.

### 4.3. Counts, Rates, and Ratios

Not every parameter is a duration or size. For counts, the key name should make clear that it counts items or connections:

```yaml
app:
  http:
    max-connections: 50
  retry:
    max-retries: 2
  rate-limit:
    requests-per-second: 100
  cache:
    hit-ratio-threshold: 0.85
```

`requests-per-second` states the rate in requests per second. `hit-ratio-threshold` uses a ratio from `0` to `1`; document this convention explicitly or rename it to `hit-ratio-percent` if storing values from `0` to `100`. Avoid mixing both conventions across applications.

For monetary amounts, always specify the currency using a separate field or an ISO code such as `VND`, `USD`; never store a bare monetary number without indicating the currency. For calendar timestamps, specify the time zone or use UTC to prevent differing interpretations across environments.

### 4.4. Choosing the Matching Java Data Type

When binding configuration, select a Java type that accurately models the quantity:

| Quantity | Suggested Java Type | Example Configuration Value |
|---|---|---|
| Duration | `java.time.Duration` | `500ms`, `3s`, `2m` |
| Data size | `org.springframework.util.unit.DataSize` | `512KB`, `2MB` |
| Connection count, retry count | `int` or `long` | `50`, `2` |
| Ratio | `BigDecimal` or `double` as required | `0.85`, or `85` if key states percent |
| Feature toggle | `boolean` | `true`, `false` |

Do not bind a duration to `long` and leave everyone to guess the unit. If using `long`, encode the unit directly in the property name, such as `readTimeoutMs` or `read-timeout-ms`.

## 5. Binding and Validating Configuration with `@ConfigurationProperties`

`@ConfigurationProperties` groups related keys into a typed object. The following record binds parameters under `app.http`:

```java
import java.time.Duration;

import org.springframework.boot.context.properties.ConfigurationProperties;
import org.springframework.validation.annotation.Validated;
import org.springframework.util.unit.DataSize;

import jakarta.validation.constraints.Max;
import jakarta.validation.constraints.Min;
import jakarta.validation.constraints.NotNull;

@ConfigurationProperties(prefix = "app.http")
@Validated
public record HttpProperties(
        @NotNull Duration connectTimeout,
        @NotNull Duration readTimeout,
        @Min(1) @Max(200) int maxConnections,
        @NotNull DataSize maxRequestSize) {
}
```

Register properties scanning on the application class:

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

For validation to activate, the project needs a Jakarta Bean Validation implementation, typically added via `spring-boot-starter-validation`. Constraints like `@NotNull`, `@Min`, and `@Max` allow the application to reject missing or out-of-bounds configuration immediately at startup. You can add cross-field validation too—for example, requiring `max-backoff` to be greater than or equal to `initial-backoff`.

The record above treats its fields as required: the repository must supply all keys. For optional parameters, you can define defaults in the configuration class via field initializers or `@DefaultValue` on constructor binding in supported Spring Boot versions. Whichever mechanism you use, maintain a single authoritative source for baseline values and ensure fallbacks inside the binary do not drift from the baseline in Git.

## 6. Overriding by Profile While Preserving the Baseline

Environments with different loads and limits may need distinct values. Start from the shared baseline and override only the keys that genuinely need to change.

Example `application-prod.yml` raising the connection limit after load testing:

```yaml
app:
  http:
    max-connections: 100
    max-request-size: 2MB
```

Example `order-service-prod.yml` adjusting read timeout because a downstream dependency has higher latency:

```yaml
app:
  http:
    read-timeout: 5s
```

Do not copy the entire `application.yml` into each profile file. When the baseline improves, inheriting profiles receive the improvement without updating multiple duplicates. Override only when operational data or environment requirements prove it is necessary.

When multiple property sources declare the same key, precedence order determines the final value. Environment variables, JVM system properties, command-line arguments, and Spring Cloud Config override policies can also affect the effective value. Therefore, inspect the client's actual Environment and `PropertySource` list when confirming values, rather than reading a single YAML file.

## 7. Complete Example: Bounded Timeouts and Retries

An HTTP client configuration can be structured as follows:

```yaml
# application.yml
app:
  http:
    connect-timeout: 500ms
    read-timeout: 3s
    max-connections: 50
    max-request-size: 2MB
  retry:
    max-retries: 2
    initial-backoff: 200ms
    max-backoff: 2s
```

Operational meaning:

- New connections must complete within a finite duration.
- Reading a response has its own bounded timeout.
- The pool cannot open an unbounded number of connections.
- Requests larger than the limit must be rejected or handled by a dedicated upload policy.
- Retries have a maximum attempt count and a capped backoff duration.

Retries should apply only to operations safe to retry—typically idempotent requests or requests carrying an idempotency key. Never blindly retry balance debits, order creation, or payments, as that can cause duplicate side effects. When a downstream service is overloaded, aggressive retries can amplify cascading failures; combine backoff, jitter, and circuit breakers suited to your system characteristics.

## 8. Handling Missing or Unreachable Remote Configuration

Default value design must account for moments when a Config Client cannot retrieve configuration from Config Server:

- If every necessary setting has a safe in-application fallback, you may consider `optional:configserver:` for suitable environments.
- If missing configuration would break authentication, database connectivity, or routing, treat remote config as mandatory and let the application halt startup.
- Do not use default values to mask syntax errors, wrong profiles, wrong labels, or missing secrets.
- Log errors by key and configuration source with enough detail for diagnosis; never print secret values.

For example, if `app.http.read-timeout` defaults to `3s`, the client can still serve safely if an environment override is missing. However, if `security.jwt.issuer-uri` is mandatory for token verification, never substitute a dummy issuer or disable verification just to keep the application running.

## 9. Review Workflow for Default Value Changes

Before merging a change into the configuration repository, reviewers should check:

1. **Meaning and units:** key name, value, and Java type represent the same quantity; no unitless numbers for durations or sizes.
2. **Bounds:** timeouts, retry counts, connection counts, and payload sizes have finite, reasonable limits.
3. **Behavior when missing:** distinguish optional parameters, required parameters, and secrets; never fall back to weak values.
4. **Impact scope:** identify whether the change is in `application.yml`, a profile file, or an application-specific file; check whether other clients inherit that key.
5. **Compatibility:** verify source code binds the corresponding key and data type; check whether the consuming library expects the same unit.
6. **Testing:** verify configuration across each profile, validation on missing/out-of-bounds values, and behavior under load.
7. **Traceability and rollback:** record the released commit/label and know how to revert to the previous version.

Never put passwords, tokens, private keys, or private certificates in Git. Security values must come from a secret manager with least-privilege access. Configuration repositories require source-code-level reviews because a single bad value can alter the behavior of multiple applications without building a new artifact.

## 10. Common Design Mistakes

- **`timeout: 500`:** unit unknown; change to `timeout: 500ms` or `timeout-ms: 500`.
- **`max-size: 10`:** unclear whether bytes or MB; use `max-request-size: 10MB` or `max-request-size-bytes`.
- **Unbounded retries:** can overload downstream systems; cap attempt count and backoff.
- **Using `0` to mean default:** a library might interpret it as infinite or disabled; read documentation and choose an explicit value.
- **Weak fallbacks for required configuration:** can let services start in an unsafe state; validate and fail fast when missing.
- **Copying the entire baseline into every profile:** creates multiple copies that easily drift; override only differences.
- **Not testing binding types:** YAML has a value, yet the application ignores or misinterprets it; use `@ConfigurationProperties` and validation.
- **Assuming Git holds the final value:** another property source may override it; inspect the actual client Environment.

A well-designed configuration repository lets operators immediately understand what each parameter controls, what unit it is measured in, what limits apply, and what happens when it is missing. With Spring Cloud Config, a shared baseline, controlled profile overrides, and Config Client validation yield configuration that is easier to review, easier to trace, and safer to distribute across multiple Spring Boot applications.
