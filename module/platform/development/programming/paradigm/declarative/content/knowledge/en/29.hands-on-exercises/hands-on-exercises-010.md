# Designing Typed Configuration with Defaults, Overrides, and Validation

In a declarative system, configuration describes desired state or behavior: network ports, timeouts, worker counts, feature flags, allowed origin lists, or resource limits. If configuration is just a bag of arbitrary strings, type and value errors often surface only after the program is already running. Typed configuration turns configuration data into an explicit contract: every field has a type, default, override rule, and validity condition.

In this hands-on exercise, you will design a configuration resolver for a small reporting service. The resolver accepts configuration layers in precedence order, merges them into a final configuration, binds raw data to Java types, and validates constraints before the application starts.

You will practice core concepts of declarative programming: describing desired state, applying precedence rules, preserving consistent semantics, and letting the engine enforce the contract prior to execution.

## 1. Objectives and Deliverables

After this exercise, you will be able to:

- Design a typed configuration schema with default values.
- Define precedence across defaults, files, environment variables, and command-line arguments.
- Merge nested objects with explicit rules for maps, lists, scalars, and nulls.
- Distinguish a missing field from a field explicitly set to null.
- Convert raw data strictly into Java records, enums, and `Duration`.
- Validate constraints on individual fields and across multiple fields.
- Report all detectable configuration errors in a single validation pass.
- Trace each final value back to the source that provided it.
- Write tests for precedence, merging, type conversion, and validation.

*Recommended environment: Java 17 or later. Examples use Java records and standard libraries; YAML/JSON parsing can use whichever parser your project already uses.*

Final deliverables include:

1. A configuration schema for the reporting service.
2. A resolver applying defaults and override layers.
3. An immutable, bound, validated Java configuration.
4. A test suite verifying contract rules.
5. An explanation report showing which source provided each final value.

## 2. Problem: Configuring a Reporting Service

The service needs configuration for its HTTP port, timeout, workers, and a preview feature. Operators should be able to set defaults inside the application, override via environment-specific files, use environment variables in containers, and pass command-line arguments for ad-hoc runs.

Business schema:

| Path | Type | Default | Rules |
| --- | --- | --- | --- |
| server.port | integer | 8080 | Between 1 and 65535. |
| server.request-timeout | Duration | PT3S | Greater than 0 and at most 5 minutes. |
| worker.max-concurrency | integer | 8 | Between 1 and 128. |
| worker.queue-capacity | integer | 128 | Between 1 and 10000. |
| features.preview | boolean | false | Only true/false accepted. |
| features.allowed-origins | list of string | [] | No blank or duplicate entries. |

There is an additional cross-field constraint: if `features.preview` is `true`, `features.allowed-origins` must contain at least one element. This prevents enabling preview without specifying allowed origins.

## 3. Defining Precedence Before Writing Code

A field may appear in multiple sources. Define precedence once and apply it consistently.

In this lesson, the order from lowest to highest is:

~~~text
Built-in defaults
      ↓
Configuration file
      ↓
Environment variables
      ↓
Command-line arguments
~~~

Lower layers provide baseline values; higher layers override only the fields they declare.

### 3.1. Preparing Data for Each Source

Defaults defined in the application:

~~~yaml
server:
  port: 8080
  request-timeout: PT3S
worker:
  max-concurrency: 8
  queue-capacity: 128
features:
  preview: false
  allowed-origins: []
~~~

File `application-prod.yml`:

~~~yaml
server:
  port: 9000
worker:
  max-concurrency: 12
features:
  allowed-origins:
    - https://reports.example.test
~~~

Environment variables:

~~~text
APP_SERVER_PORT=9100
APP_FEATURES_PREVIEW=true
~~~

Command line:

~~~text
--server.port=9200
--worker.queue-capacity=256
~~~

### 3.2. Computing Expected Results by Hand

Before writing the resolver, determine the final values:

| Path | Default | File | Environment | CLI | Result |
| --- | --- | --- | --- | --- | --- |
| server.port | 8080 | 9000 | 9100 | 9200 | **9200** |
| server.request-timeout | PT3S | — | — | — | **PT3S** |
| worker.max-concurrency | 8 | 12 | — | — | **12** |
| worker.queue-capacity | 128 | — | — | 256 | **256** |
| features.preview | false | — | true | — | **true** |
| features.allowed-origins | [] | [reports origin] | — | — | [reports origin] |

This result serves as the oracle for precedence tests.

Never let precedence depend on arbitrary file-load order or map key iteration order. Precedence is part of the contract and must be documented.

## 4. Specifying Merge Semantics

"Override configuration" is ambiguous unless you specify how nested objects, lists, and nulls are handled.

In this exercise, apply these rules:

| Value in higher layer | Rule |
| --- | --- |
| Scalar (port, preview) | Replaces the lower layer's value. |
| Map/object (server, worker) | Deep-merges key by key. |
| List (allowed-origins) | Replaces the entire list; never auto-appends. |
| Absent field | Keeps the value from the lower layer. |
| Field explicitly set to null | Treated as a supplied value and rejected if non-nullable. |
| Key not in schema | Reports an unknown-key error. |

### 4.1. Why Do Maps Deep-Merge?

A file setting only `server.port` should not erase `server.request-timeout`. Both fields are independent properties of the same object.

### 4.2. Why Do Lists Replace Entirely?

If a file declares two origins and an environment variable declares one origin, appending lists could unintentionally retain stale origins. Replace semantics are more predictable and safer for allowlists. If appending is genuinely desired, define an explicit operation like `allowed-origins-add` instead of doing it implicitly.

### 4.3. Missing vs. Null

- **Missing:** the current source expresses no opinion; keep the lower layer's value.
- **Null:** the current source actively provides null.

For `server.port`, null is invalid. Never interpret null as "use default" because that hides configuration mistakes. For genuinely nullable fields, the contract may define null as clearing the value, applied explicitly per field.

## 5. Designing Immutable Java Types

Use records to represent configuration after binding and validation. The application should not read raw maps everywhere.

~~~java
import java.time.Duration;
import java.util.List;

public record AppConfig(
    ServerConfig server,
    WorkerConfig worker,
    FeatureConfig features
) {}

public record ServerConfig(
    int port,
    Duration requestTimeout
) {}

public record WorkerConfig(
    int maxConcurrency,
    int queueCapacity
) {}

public record FeatureConfig(
    boolean preview,
    List<String> allowedOrigins
) {
    public FeatureConfig {
        allowedOrigins = List.copyOf(allowedOrigins);
    }
}
~~~

These records are immutable at the reference level and the list is defensively copied. Never pass raw `Map<String,Object>` down into business layers.

### 5.1. Using Types That Express Meaning

- Port and concurrency are integers.
- Timeout is a `Duration`, not `"3s"` strings scattered across code.
- Feature flags are booleans.
- Allowed origins are `List<String>`.
- If configuration includes currency or byte sizes, consider domain types such as `Money` or `DataSize` rather than unitless numbers.

### 5.2. Do Not Use Strings for Every Field

If every value is a `String`, code might accidentally compare `"100"` and `"20"` lexicographically or misinterpret timeout units. Bind to concrete types right after merging so errors surface at startup.

## 6. Implementing Recursive Merge

Assume the YAML/JSON parser has converted each source into `Map<String, Object>`. The resolver handles only merging and binding, independent of any specific parser.

~~~java
import java.util.LinkedHashMap;
import java.util.Map;

public final class ConfigMerge {
    private ConfigMerge() {}

    public static Map<String, Object> merge(
        Map<String, Object> lower,
        Map<String, Object> higher
    ) {
        Map<String, Object> result = new LinkedHashMap<>(lower);

        for (var entry : higher.entrySet()) {
            String key = entry.getKey();
            Object lowerValue = result.get(key);
            Object higherValue = entry.getValue();

            if (lowerValue instanceof Map<?, ?> lowerMap
                    && higherValue instanceof Map<?, ?> higherMap) {
                result.put(key, merge(
                    asStringMap(lowerMap),
                    asStringMap(higherMap)
                ));
            } else {
                // Scalar, list, or null: higher layer replaces lower layer.
                result.put(key, higherValue);
            }
        }

        return result;
    }

    private static Map<String, Object> asStringMap(Map<?, ?> source) {
        Map<String, Object> result = new LinkedHashMap<>();
        for (var entry : source.entrySet()) {
            if (!(entry.getKey() instanceof String key)) {
                throw new IllegalArgumentException(
                    "Configuration object keys must be strings"
                );
            }
            result.put(key, entry.getValue());
        }
        return result;
    }
}
~~~

The function above performs only merging. It does not yet check unknown keys, data types, nullability, or size limits; those checks must run before configuration is used.

### 6.1. Verifying Merge with a Small Example

Lower layer:

~~~yaml
server:
  port: 8080
  request-timeout: PT3S
~~~

Higher layer:

~~~yaml
server:
  port: 9000
~~~

Result:

~~~yaml
server:
  port: 9000
  request-timeout: PT3S
~~~

If `server` were replaced as a whole object, the default timeout would be lost. This test confirms recursive merging.

## 7. Normalizing Environment Variables and CLI into One Shape

After reading sources, normalize them into nested maps using the same schema keys.

| External source | Canonical path |
| --- | --- |
| APP_SERVER_PORT | server.port |
| APP_SERVER_REQUEST_TIMEOUT | server.request-timeout |
| APP_WORKER_MAX_CONCURRENCY | worker.max-concurrency |
| APP_FEATURES_PREVIEW | features.preview |
| --server.port=9200 | server.port |

### 7.1. Environment Variables Need a Strict Parser

Environment variables are always strings. Convert `"9100"` to integer and `"true"` to boolean according to the schema.

Do not use `Boolean.parseBoolean` if you want to catch invalid values, because it returns `false` for every string other than `"true"`, including `"yes"` or `"tru"`.

~~~java
static boolean parseBooleanStrict(String raw, String path) {
    if (raw.equalsIgnoreCase("true")) return true;
    if (raw.equalsIgnoreCase("false")) return false;
    throw new IllegalArgumentException(
        path + " must be 'true' or 'false'"
    );
}
~~~

### 7.2. Command Line Should Not Guess Types

`--worker.max-concurrency=12` can be parsed as a string and then bound against the schema. If a user passes `--worker.max-concurrency=fast`, the resolver must report an integer type error instead of ignoring it and falling back to default.

### 7.3. Unknown Environment Variables

Not every process environment variable belongs to the application. Inspect only a defined prefix, such as `APP_`. However, if a variable starts with `APP_` and its mapped key is not in the schema, report an unknown key to catch typos.

## 8. Strictly Binding Maps to Java Types

After merging, convert the raw map into `AppConfig`. Do not let conversion errors surface late during the first request.

Helper methods can be implemented as follows:

~~~java
import java.math.BigDecimal;
import java.time.Duration;
import java.time.format.DateTimeParseException;
import java.util.List;
import java.util.Map;

static Object required(Map<String, Object> map, String key, String path) {
    if (!map.containsKey(key)) {
        throw new IllegalArgumentException(path + " is required");
    }
    Object value = map.get(key);
    if (value == null) {
        throw new IllegalArgumentException(path + " must not be null");
    }
    return value;
}

static int asInt(Object value, String path) {
    try {
        return new BigDecimal(value.toString()).intValueExact();
    } catch (NumberFormatException | ArithmeticException ex) {
        throw new IllegalArgumentException(
            path + " must be an integer", ex
        );
    }
}

static boolean asBoolean(Object value, String path) {
    if (value instanceof Boolean bool) return bool;
    if (value instanceof String raw) {
        if (raw.equalsIgnoreCase("true")) return true;
        if (raw.equalsIgnoreCase("false")) return false;
    }
    throw new IllegalArgumentException(
        path + " must be true or false"
    );
}

static Duration asDuration(Object value, String path) {
    if (!(value instanceof String raw)) {
        throw new IllegalArgumentException(
            path + " must be an ISO-8601 duration"
        );
    }
    try {
        return Duration.parse(raw);
    } catch (DateTimeParseException ex) {
        throw new IllegalArgumentException(
            path + " has invalid duration: " + raw, ex
        );
    }
}

static List<String> asStringList(Object value, String path) {
    if (!(value instanceof List<?> rawList)) {
        throw new IllegalArgumentException(path + " must be a list");
    }
    for (Object item : rawList) {
        if (!(item instanceof String)) {
            throw new IllegalArgumentException(
                path + " must contain only strings"
            );
        }
    }
    return rawList.stream().map(String.class::cast).toList();
}
~~~

This example illustrates strict conversion. In real applications, use dedicated exceptions/domain errors carrying path, source, and error code instead of concatenating messages alone.

### 8.1. Building AppConfig

After retrieving child objects from the map, construct the records:

~~~java
AppConfig config = new AppConfig(
    new ServerConfig(
        asInt(required(server, "port", "server.port"), "server.port"),
        asDuration(
            required(server, "request-timeout", "server.request-timeout"),
            "server.request-timeout"
        )
    ),
    new WorkerConfig(
        asInt(required(worker, "max-concurrency", "worker.max-concurrency"),
              "worker.max-concurrency"),
        asInt(required(worker, "queue-capacity", "worker.queue-capacity"),
              "worker.queue-capacity")
    ),
    new FeatureConfig(
        asBoolean(required(features, "preview", "features.preview"),
                  "features.preview"),
        asStringList(
            required(features, "allowed-origins", "features.allowed-origins"),
            "features.allowed-origins"
        )
    )
);
~~~

Here `server`, `worker`, and `features` are child maps already verified to be object maps. If a map is missing or null, the binder must report the corresponding path error.

## 9. Validating After Binding

Binding verifies types. Validation verifies whether values are valid within the business domain.

~~~java
import java.time.Duration;
import java.util.ArrayList;
import java.util.HashSet;
import java.util.List;

static List<String> validate(AppConfig config) {
    List<String> errors = new ArrayList<>();

    int port = config.server().port();
    if (port < 1 || port > 65535) {
        errors.add("server.port must be between 1 and 65535");
    }

    Duration timeout = config.server().requestTimeout();
    if (timeout.isZero() || timeout.isNegative()
            || timeout.compareTo(Duration.ofMinutes(5)) > 0) {
        errors.add(
            "server.request-timeout must be greater than 0 and at most 5 minutes"
        );
    }

    int concurrency = config.worker().maxConcurrency();
    if (concurrency < 1 || concurrency > 128) {
        errors.add("worker.max-concurrency must be between 1 and 128");
    }

    int queueCapacity = config.worker().queueCapacity();
    if (queueCapacity < 1 || queueCapacity > 10000) {
        errors.add("worker.queue-capacity must be between 1 and 10000");
    }

    List<String> origins = config.features().allowedOrigins();
    if (origins.stream().anyMatch(String::isBlank)) {
        errors.add("features.allowed-origins must not contain blank values");
    }
    if (new HashSet<>(origins).size() != origins.size()) {
        errors.add("features.allowed-origins must not contain duplicates");
    }
    if (config.features().preview() && origins.isEmpty()) {
        errors.add(
            "features.allowed-origins is required when features.preview is true"
        );
    }

    return List.copyOf(errors);
}
~~~

### 9.1. Why Validate After Binding?

After binding, code operates on `int`, `Duration`, and `List<String>` instead of repeatedly checking `Object`. This separates two questions:

- Does the data have the right type?
- Is that rightly typed value valid according to business rules?

For instance, `"70000"` binds cleanly to an integer, yet is invalid because the port exceeds the allowed range.

### 9.2. Reporting Multiple Errors in One Pass

Validation should collect multiple independent errors and return them together. Operators can fix everything at once instead of restarting repeatedly for one error at a time.

If one field fails to bind, the binder can continue checking remaining fields and accumulate diagnostics. Never construct a complete `AppConfig` if type errors exist; the final outcome must be either a valid configuration or a list of diagnostics.

### 9.3. Cross-Field Validation

The rule requiring at least one origin when `preview = true` is an example of cross-field validation. Such rules generally cannot be expressed solely through a single field's type.

In larger systems, group validations by domain for easier testing and explanation.

## 10. Unknown Keys and Typo Detection

Suppose a file contains:

~~~yaml
server:
  prot: 9000
~~~

If the resolver ignores unknown keys, the application may start on default port 8080 while the operator believes they switched it to 9000.

The policy should be to reject unknown keys within the application's namespace, with a diagnostic suggesting the closest valid key:

~~~text
CONFIG_UNKNOWN_KEY
path: server.prot
message: Unknown configuration key 'server.prot'. Did you mean 'server.port'?
source: application-prod.yml:2
~~~

If forward compatibility is needed for extensions, reserve an explicit namespace such as `extensions.*` and specify who owns it. Never silently accept arbitrary keys.

## 11. Tracing Provenance of Each Value

After merging, operators often ask why `server.port` is 9200. Therefore, the resolver should track provenance alongside values.

One model:

~~~java
public record ConfigValue<T>(T value, String source, String location) {}
~~~

Explanation example:

| Path | Final value | Winning source |
| --- | --- | --- |
| server.port | 9200 | CLI --server.port=9200 |
| server.request-timeout | PT3S | Built-in default |
| worker.max-concurrency | 12 | application-prod.yml |
| worker.queue-capacity | 256 | CLI --worker.queue-capacity=256 |
| features.preview | true | APP_FEATURES_PREVIEW |
| features.allowed-origins | [reports origin] | application-prod.yml |

Provenance is invaluable when investigating overridden configuration. Never log secret values; log only the source reference or the fact that it is set.

### 11.1. Provenance Must Be Tracked Per Field

If a file overrides `server.port`, `server.request-timeout` still comes from default. Do not attribute the entire `server` object to the file, as that misleads operators.

### 11.2. Keeping Both Raw and Parsed Values When Needed

For environment variables, you can retain the source key and redacted raw value alongside the typed value. This helps explain conversion errors without exposing secrets.

## 12. Complete Pipeline Resolver

Combine the steps into a deterministic pipeline:

~~~mermaid
flowchart TD
    A[Built-in defaults] --> F[Deep merge]
    B[Configuration file] --> F
    C[Environment variables] --> D[Normalize keys and values]
    D --> F
    E[CLI arguments] --> G[Normalize keys and values]
    G --> F
    F --> H[Reject unknown keys]
    H --> I[Bind to typed records]
    I --> J[Field and cross-field validation]
    J --> K{No errors?}
    K -->|Yes| L[Immutable AppConfig + provenance]
    K -->|No| M[Diagnostics; startup rejected]
~~~

Recommended processing order:

1. Load defaults.
2. Parse files and normalize keys.
3. Read environment variables by prefix and map to canonical keys.
4. Parse CLI into key/value pairs per schema.
5. Deep-merge according to precedence.
6. Check unknown keys and nullability.
7. Bind to Java types.
8. Validate field and cross-field rules.
9. Return immutable configuration with provenance, or return all errors.

Never start servers or spawn workers before validation succeeds.

## 13. Writing Tests for the Resolver

Tests lock down the semantics of the configuration contract. Minimum cases:

| Test | Input | Expected result |
| --- | --- | --- |
| Default only | No overrides | Uses all defaults. |
| File override | File sets port 9000 | Port is 9000. |
| Environment override | Env sets port 9100 | Env beats file. |
| CLI override | CLI sets port 9200 | CLI beats all lower sources. |
| Nested map merge | File sets only port | Default timeout remains intact. |
| List replace | Higher layer sets one origin | Final list has only that origin. |
| Missing field | Higher layer omits timeout | Keeps lower layer's value. |
| Explicit null | server.port: null | Nullability error. |
| Wrong type | preview: yes | Boolean error, not coerced to false. |
| Unknown key | server.prot | Unknown-key error. |
| Range violation | Port 70000 | Validation error. |
| Cross-field violation | Preview true, origins empty | Cross-field validation error. |
| Provenance | CLI sets port | Port source is CLI. |

### 13.1. JUnit 5 Example for Precedence

~~~java
import static org.junit.jupiter.api.Assertions.assertEquals;
import org.junit.jupiter.api.Test;

class ConfigMergeTest {
    @Test
    void higherLayerWinsForScalar() {
        var defaults = Map.<String, Object>of(
            "server", Map.of("port", 8080, "request-timeout", "PT3S")
        );
        var cli = Map.<String, Object>of(
            "server", Map.of("port", 9200)
        );

        var merged = ConfigMerge.merge(defaults, cli);
        var server = (Map<?, ?>) merged.get("server");

        assertEquals(9200, server.get("port"));
        assertEquals("PT3S", server.get("request-timeout"));
    }
}
~~~

### 13.2. Testing List Replacement

~~~java
@Test
void higherLayerReplacesList() {
    var lower = Map.<String, Object>of(
        "features", Map.of("allowed-origins", List.of("https://a.test"))
    );
    var higher = Map.<String, Object>of(
        "features", Map.of("allowed-origins", List.of("https://b.test"))
    );

    var merged = ConfigMerge.merge(lower, higher);
    var features = (Map<?, ?>) merged.get("features");

    assertEquals(List.of("https://b.test"), features.get("allowed-origins"));
}
~~~

### 13.3. Testing Cross-Field Validation

~~~java
@Test
void previewRequiresAnAllowedOrigin() {
    var config = new AppConfig(
        new ServerConfig(8080, Duration.ofSeconds(3)),
        new WorkerConfig(8, 128),
        new FeatureConfig(true, List.of())
    );

    assertTrue(validate(config).contains(
        "features.allowed-origins is required when features.preview is true"
    ));
}
~~~

This test verifies business rules without needing to boot the entire service.

## 14. Step-by-Step Implementation

Follow the stages in order, keeping each change small so errors are easy to isolate.

### Stage A — Define Schema and Defaults

1. Create `AppConfig`, `ServerConfig`, `WorkerConfig`, and `FeatureConfig` records.
2. Declare the default map per the table in Section 2.
3. Write a test confirming default-only produces a valid configuration.

**Done condition:** business code receives only typed config and never reads raw maps.

### Stage B — Merge Sources

1. Implement deep merge for maps.
2. Verify scalars are replaced.
3. Verify lists are replaced entirely.
4. Verify missing fields keep lower-layer values.
5. Verify null is preserved as an explicit value so the binder can reject it.
6. Combine file, environment, and CLI in proper precedence order.

**Done condition:** the example in Section 3 yields exact port 9200, concurrency 12, queue 256, and preview true.

### Stage C — Bind and Validate

1. Write strict parsers for integer, boolean, `Duration`, and string list.
2. Validate required fields and nulls.
3. Reject unknown keys.
4. Validate ranges and cross-field rules.
5. Collect multiple independent diagnostics in a single run.

**Done condition:** invalid config cannot construct an `AppConfig` passed to services.

### Stage D — Provenance and Diagnostics

1. Track the source of each key during merging.
2. Record file/line or environment variable/CLI argument name when available.
3. When binding or validation fails, report path and source.
4. Never write secrets or sensitive raw values to logs.

**Done condition:** you can explain why `server.port` has its final value and which source won.

### Stage E — Complete the Tests

1. Write precedence tests across all four sources.
2. Write map merge and list replacement tests.
3. Write missing/null/unknown-key tests.
4. Write wrong-type and out-of-range tests.
5. Write cross-field and provenance tests.
6. Write multi-error tests.

**Done condition:** tests lock down the contract without depending on arbitrary map order or developer machine environment.

## 15. Expected Output for the Main Example

With the defaults, file, environment, and CLI from Section 3, the final typed configuration equals:

~~~java
new AppConfig(
    new ServerConfig(9200, Duration.ofSeconds(3)),
    new WorkerConfig(12, 256),
    new FeatureConfig(
        true,
        List.of("https://reports.example.test")
    )
);
~~~

Validation must succeed because:

- Port 9200 is within the valid range.
- Timeout 3 seconds is greater than 0 and under 5 minutes.
- Concurrency 12 is within 1–128.
- Queue capacity 256 is within 1–10000.
- Preview is enabled and has an allowed origin.
- Origins are non-blank and have no duplicates.

Provenance must show:

- `server.port` came from CLI.
- `server.request-timeout` came from default.
- `worker.max-concurrency` came from file.
- `worker.queue-capacity` came from CLI.
- `features.preview` came from environment.
- `features.allowed-origins` came from file.

## 16. Failure Scenarios for Self-Verification

Try each configuration below and record the expected diagnostic.

### Case 1: Typo

~~~yaml
server:
  prot: 9000
~~~

Expected: `CONFIG_UNKNOWN_KEY`, pointing to `server.prot` and suggesting `server.port`.

### Case 2: Wrong Type

~~~yaml
worker:
  max-concurrency: many
~~~

Expected: type binding error at `worker.max-concurrency`, including file source.

### Case 3: Out-of-Range Value

~~~yaml
server:
  port: 70000
~~~

Expected: integer binding succeeds, then validation reports port out of bounds.

### Case 4: Explicit Null

~~~yaml
server:
  port: null
~~~

Expected: nullability error; never silently fall back to 8080.

### Case 5: Invalid Cross-Field Combination

~~~yaml
features:
  preview: true
  allowed-origins: []
~~~

Expected: error on `features.allowed-origins` because preview requires at least one origin.

### Case 6: CLI Overrides File and Environment

~~~text
file: server.port = 9000
env:  APP_SERVER_PORT = 9100
cli:  --server.port=9200
~~~

Expected: final port is 9200 and provenance points to CLI.

## 17. Extended Discussion Questions

After completing the basic version, consider:

1. If configuration changes while the service is running, which parts can be safely reloaded?
2. If `request-timeout` changes from 3 seconds to 1 second, are in-flight requests affected?
3. Should secret configuration be separated from regular configuration?
4. How can secret references be supported without placing secrets in files or logs?
5. If `dev`, `test`, and `prod` profiles exist, where do profiles fit in the precedence order?
6. If a field is deprecated, at which version should the resolver warn versus reject?
7. If the configuration schema evolves, how do you detect incompatible legacy files?
8. How do you ensure two instances receive the exact same resolved configuration during a deployment?

### 17.1. Reloading Configuration

Reloading requires explicit semantics. Classify fields as:

- **Startup-only:** applied only at boot, such as bound port listeners or pre-sized thread pools.
- **Reloadable:** safely changeable at runtime, such as feature flags or log levels.
- **Requires-drain/restart:** requires draining requests or workers before taking effect.

Validate the entire new configuration first, then swap configuration snapshots atomically. Never update fields piecemeal if requests might observe a half-old, half-new state.

### 17.2. Secret References

Instead of writing passwords inline:

~~~yaml
database:
  password: plain-text-secret
~~~

declare a reference:

~~~yaml
database:
  password-ref: secret://reporting/database-password
~~~

The resolver must verify secret read permissions, never print values in diagnostics, and define behavior when the secret provider is unavailable.

## 18. Design Review Checklist

| Question | Satisfied when |
| --- | --- |
| Does every field have a clear type? | No arbitrary strings in domain config. |
| Are defaults deterministic? | Same schema and inputs yield the same result. |
| Is precedence documented? | CLI > environment > file > default in this lesson. |
| Do maps/lists/nulls have defined semantics? | Merging does not rely on implicit behavior. |
| Are unknown keys handled? | Typos are never ignored. |
| Is binding strict? | No arbitrary type coercion. |
| Is validation complete? | Covers range and cross-field constraints. |
| Do diagnostics include sources? | Shows which field and layer caused errors/overrides. |
| Is config immutable? | Domain cannot mutate config after resolution. |
| Are there contract tests? | Precedence, merge, type, validation, and provenance tests exist. |
| Are secrets protected? | Never exposed in logs or explanations. |

## 19. Connection to Declarative Programming

Typed configuration is a declarative specification: users state desired values and constraints; the resolver combines sources, the binder creates typed structures, and the validator verifies the contract before the system acts.

A sound design clearly separates:

- **Declaration:** values declared in each source.
- **Resolution:** precedence and merge rules producing a single configuration.
- **Binding:** converting raw data into domain types.
- **Validation:** checking per-field and cross-field conditions.
- **Application:** the system consuming a validated configuration snapshot.

When these steps have clear semantics and tests, configuration becomes a verifiable input rather than an unpredictable set of environment variables.

## Conclusion

Define the schema, defaults, precedence, and merge semantics before writing the resolver. Deep-merge maps recursively, replace lists wholesale per the chosen contract, distinguish missing from null, bind types strictly, and validate cross-field constraints. Record provenance per field to explain the source of final values, while rejecting unknown keys and protecting secrets.

Your test suite must prove the final configuration is deterministic, strongly typed, valid, and explainable. When the application accepts only an immutable, validated configuration, configuration errors are caught early and intended behavior stays consistent across development, testing, and production environments.
