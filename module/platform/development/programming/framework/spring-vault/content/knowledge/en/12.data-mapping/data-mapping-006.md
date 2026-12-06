# Handling Missing Fields, Nulls, and Evolving Data Structures

## Lesson Objectives

In **Spring Vault**, successfully reading a response from HashiCorp Vault does not guarantee the Java application received a complete and valid secret. An entire secret path may not exist; a JSON object may omit a key; a key may be present with a `null` value; data may be an empty string, an empty list, or change from a number to a string. As schemas evolve over time, an older application version may also misread or ignore fields written by a newer version.

This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module. Learners will practice working at the boundary between `VaultTemplate`/`VaultOperations`, JSON data from KV v1/KV v2, Java DTOs, and safe configuration rules. After completing it, you will be able to:

1. Distinguish **no response**, **missing field**, **JSON null**, **empty value**, and **wrong-type value**.
2. Read `Map<String, Object>` using `containsKey()` to preserve whether a key is present.
3. Understand why JavaBean and `record` DTOs usually cannot distinguish a missing key from a `null` key through getters alone.
4. Build centralized mapping/validation functions that apply defaults only to fields permitted to have defaults.
5. Handle renames, added fields, type changes, and nested structure changes without silently ignoring configuration errors.
6. Design tests and schema migration workflows alongside rotation, access permissions, and KV v2 versioning.

> **Context:** Assume the Java application already connects to Vault via Spring Vault, authenticates appropriately for its workload (such as AppRole, Kubernetes, or another suitable method), and has a policy granting read access to the required path. Examples use dummy secrets and never put production tokens or passwords in source code. Token/lease management, Transit encryption, PKI, and monitoring are related topics in the Spring Vault curriculum; Java data types do not replace those mechanisms.

## 1. Data States That Must Not Be Treated as Equivalent

Suppose a payment gateway configuration requires an `api_key`, an HTTPS `endpoint`, and a timeout. Consider six common states:

| State | Example | Possible Meaning | Initial Handling |
|---|---|---|---|
| Secret does not exist at path | `kv.get("payments/runtime") == null` | No record exists at the path being read | Check the response before calling `getData()` |
| Response exists, but `data` payload is absent | `response.getData() == null` | The response does not contain the expected data payload | Do not proceed as if data were valid |
| JSON is missing a key | `{"endpoint":"https://example.invalid"}` without `api_key` | The writer did not provide the field | Use `containsKey("api_key")` to detect |
| JSON has the key set to `null` | `{"api_key":null}` | The key is present, but explicitly written as null | Distinguish from an absent key if the contract requires it |
| JSON has an empty value | `{"api_key":""}` or `{"regions":[]}` | Valid JSON type, yet potentially unusable | Enforce business constraints |
| JSON has the wrong type | `{"timeout_seconds":"thirty"}` | Invalid schema or badly written data | Reject or convert under explicit rules |

These cases are **semantically distinct**. If a secret holds a mandatory API key, you usually must reject missing keys, `null`, and blank strings alike. For an optional `description` field, both missing and `null` may be acceptable. For `timeout_seconds`, you might allow **a missing key** to fall back to a default while still rejecting **a key set to null**, in order to catch incomplete writes or schema errors.

### 1.1. "Not Found" Differs from an Access Error

An HTTP 403 caused by a Vault policy denial or a workload authentication error does not mean the secret does not exist. Likewise, network timeouts and deserialization failures are not `null` data. Never write a `catch (Exception)` block that turns all failures into `Map.of()` or an empty DTO: doing so discards root-cause details and can cause the application to run with wrong credentials.

### 1.2. "Empty Value" Depends on the Data Type

- `""` is valid JSON string syntax, yet usually invalid for a password, API key, or hostname.
- `"   "` differs from an empty string character-wise; use `isBlank()` when the contract disallows whitespace-only values.
- `[]` is an empty array; valid if the field is an optional list, invalid if the service requires at least one endpoint.
- `{}` is an empty object; it may fail to satisfy a required nested object schema.
- `0` and `false` are **present values**, not "missing"; do not apply truthy/falsy heuristics from other languages to treat them as absent.

Examples in this lesson use Java 17+ to illustrate pattern matching with `instanceof` and `record`. On older Java versions, adjust the Java syntax accordingly.

## 2. KV v2 JSON Has Its Own Wrapper Layer

In KV v2, when calling the HTTP endpoint directly, the `data` field appears at **two levels**:

```json
{
  "request_id": "request-example",
  "data": {
    "data": {
      "api_key": "<secret-value>",
      "endpoint": "https://payments.internal.example",
      "timeout_seconds": 20
    },
    "metadata": {
      "version": 7,
      "created_time": "2026-11-20T09:00:00Z"
    }
  }
}
```

The outermost `data` belongs to Vault's response envelope; the inner `data` object contains business fields, and the sibling `metadata` describes KV v2 storage versioning. When calling:

```java
VaultResponse response =
        vaultOperations.read("secret/data/payments/runtime");
```

`response.getData()` corresponds to the object containing KV v2's `data` and `metadata`. To reach `api_key`, retrieve the `data` key from this map and validate its type before reading deeper.

In the more common approach, use Spring Vault's dedicated KV API:

```java
import java.util.Map;
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponse response = kv.get("payments/runtime");

if (response == null || response.getData() == null) {
    throw new IllegalStateException(
            "Missing required payment data in Vault");
}

Map<String, Object> businessData = response.getRequiredData();
```

`"secret"` is the mount name, and `"payments/runtime"` is the **logical path relative to the mount**. With `opsForKeyValue(..., KV_2)`, do not prepend `data/` to the logical path. `businessData` in the snippet above holds the business fields directly at the expected level.

Comparison diagram:

```text
Direct KV v2 endpoint:                  High-level KV API:

VaultResponse.getData()                 kv.get("payments/runtime")
  ├── data                                └── VaultResponse.getData()
  │    ├── api_key                              ├── api_key
  │    ├── endpoint                             ├── endpoint
  │    └── timeout_seconds                      └── timeout_seconds
  └── metadata
       └── version
```

This matters when diagnosing "missing field" issues: if the application reads at the wrong nesting level, `data.get("api_key")` can return `null` even though the key exists in the inner object. Confirm the read API and path before concluding data is missing.

## 3. Using `Map.containsKey()` to Distinguish Missing Keys from Nulls

In Java, `Map.get(key)` returns `null` in **both situations**: when the key is absent and when the key has a null value.

```java
import java.util.LinkedHashMap;
import java.util.Map;

Map<String, Object> data = new LinkedHashMap<>();
data.put("description", null);

System.out.println(data.get("description"));          // null
System.out.println(data.get("unknown"));              // null
System.out.println(data.containsKey("description"));  // true
System.out.println(data.containsKey("unknown"));      // false
```

`containsKey()` is a simple tool for preserving **presence information**—whether a key exists in the object. This fits PATCH-style configuration updates or migrations, where "field omitted" can differ from "field explicitly set to null".

### 3.1. Reading a Required Field

```java
static String requireText(
        Map<String, Object> data, String key) {

    if (!data.containsKey(key)) {
        throw new IllegalArgumentException(
                "Missing required field: " + key);
    }

    Object value = data.get(key);
    if (!(value instanceof String text) || text.isBlank()) {
        throw new IllegalArgumentException(
                key + " must be a non-empty string");
    }
    return text;
}
```

If the key is missing, the message clearly states "Missing required field". If the key is present yet null, mistyped, or whitespace-only, the function rejects it based on **value** requirements. This code intentionally avoids printing secret contents; `key` here is an application-defined schema field name.

### 3.2. Reading an Optional Field

Suppose `description` may be absent, null, or a string:

```java
static String optionalDescription(Map<String, Object> data) {
    if (!data.containsKey("description")) {
        return null; // Description not provided.
    }

    Object value = data.get("description");
    if (value == null) {
        return null; // JSON null allowed per contract.
    }
    if (value instanceof String description) {
        return description;
    }

    throw new IllegalArgumentException(
            "description must be a string or null");
}
```

In this case, the two states "absent" and "null" are **deliberately normalized** to Java `null`. If business logic must distinguish them, do not collapse that difference prematurely.

### 3.3. An Explicit Model for Presence

When the application genuinely needs to know whether a field was supplied, you can define an intermediate type:

```java
public record FieldPresence<T>(boolean present, T value) {

    public static <T> FieldPresence<T> absent() {
        return new FieldPresence<>(false, null);
    }

    public static <T> FieldPresence<T> present(T value) {
        return new FieldPresence<>(true, value);
    }
}
```

```java
static FieldPresence<Object> field(
        Map<String, Object> source, String key) {
    return source.containsKey(key)
            ? FieldPresence.present(source.get(key))
            : FieldPresence.absent();
}

FieldPresence<Object> note = field(businessData, "description");

if (!note.present()) {
    // Key is absent from JSON data.
} else if (note.value() == null) {
    // Key is present with JSON null value.
} else {
    // Must check the type of note.value() before using it.
}
```

`FieldPresence` is an **application-defined type**, not a required Spring Vault type. It illustrates the boundary between **detecting presence** and **converting values**. Do not assume `T` has been validated merely because it sits inside a generic `record`.

## 4. Typed DTOs: Benefits and Limitations with Nulls

Reading KV directly into a DTO avoids passing `Map<String, Object>` across business classes:

```java
import java.util.List;

public class PaymentSecretDto {

    private String apiKey;
    private String endpoint;
    private Integer timeoutSeconds;
    private List<String> regions;

    public PaymentSecretDto() {
    }

    public String getApiKey() {
        return apiKey;
    }
    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public String getEndpoint() {
        return endpoint;
    }
    public void setEndpoint(String endpoint) {
        this.endpoint = endpoint;
    }

    public Integer getTimeoutSeconds() {
        return timeoutSeconds;
    }
    public void setTimeoutSeconds(Integer timeoutSeconds) {
        this.timeoutSeconds = timeoutSeconds;
    }

    public List<String> getRegions() {
        return regions;
    }
    public void setRegions(List<String> regions) {
        this.regions = regions;
    }
}
```

```java
VaultResponseSupport<PaymentSecretDto> response =
        kv.get("payments/runtime", PaymentSecretDto.class);

if (response == null || response.getData() == null) {
    throw new IllegalStateException("Missing payment secret");
}

PaymentSecretDto dto = response.getRequiredData();
```

This example uses Spring Vault's `VaultResponseSupport<T>`; it wraps the `data` payload mapped to `PaymentSecretDto`. Business data lives in the DTO, while response request ID/lease details (if provided by the endpoint) remain on the response object and Vault lifecycle mechanisms.

### 4.1. Why Use Wrapper Types?

| Property | Primitive Java Type | Reference Type |
|---|---|---|
| Timeout | `int`, default value upon initialization is `0` | `Integer`, defaults to `null` |
| Enable flag | `boolean`, defaults to `false` | `Boolean`, defaults to `null` |
| Floating-point number | `double`, defaults to `0.0` | `Double`, defaults to `null` |

If JSON omits `enabled` while the DTO uses `boolean`, receiving `false` can mislead readers into thinking "Vault sent false". With `Boolean`, `null` signals that no Java value was supplied; the validation step can decide whether that represents missing configuration or an allowed default.

**Limitation:** inspecting `getTimeoutSeconds() == null` alone generally cannot tell an **omitted key** apart from a key **present with JSON null**. Both can become `null`. Use a Map, tree model, or setter tracking when you must distinguish them.

### 4.2. `Optional<T>` Does Not Solve Presence on Its Own

`Optional<T>` is reasonable in certain Java APIs to express potentially absent values, but do not assume a JSON mapper by default:

- maps every `Optional<T>` without dedicated module/support;
- preserves the distinction between a missing key and a JSON null key;
- performs required-field validation merely because a property uses `Optional`.

If a schema genuinely has three states (*absent / present-null / present-value*), model that deliberately with something like `FieldPresence<T>` or check via `Map.containsKey()`/JSON tree before converting to a DTO. Wrapping every field in `Optional` does not make a schema any more accurate.

### 4.3. Jackson and Null Values

When the client converts JSON with Jackson 2.x, you can control some per-property behaviors:

```java
import com.fasterxml.jackson.annotation.JsonSetter;
import com.fasterxml.jackson.annotation.Nulls;

public class StrictApiKeyDto {
    private String apiKey;

    public StrictApiKeyDto() {
    }

    public String getApiKey() {
        return apiKey;
    }

    @JsonSetter(value = "api_key", nulls = Nulls.FAIL)
    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }
}
```

In Jackson 2.x, `Nulls.FAIL` can make deserialization reject an **explicit JSON null** on that property. This does **not** mean an absent key will be rejected; the setter may never be invoked when the key is omitted. Post-mapping validation is therefore still required:

```java
if (dto.getApiKey() == null || dto.getApiKey().isBlank()) {
    throw new IllegalStateException("api_key is required");
}
```

If using `@JsonProperty(required = true)`, do not assume every JavaBean style and Jackson configuration enforces missing-field constraints identically; behavior with constructor/creator properties can differ from plain setters. Verify on the actual mapper version in use.

**Important:** these annotations only take effect when mapping uses a converter that supports the corresponding Jackson features. Never assume an `ObjectMapper` created separately for MVC is the same instance Spring Vault uses.

## 5. Choosing a Default Policy: Safe Defaults or Rejection

Default values can reduce configuration errors for certain **non-sensitive** fields such as timeouts, yet can mask serious incidents if misapplied to API keys or access controls.

| Field | Illustrative Policy | Rationale |
|---|---|---|
| `api_key` | Required; reject missing/null/blank | Never fall back to a default token or hardcoded credential |
| `endpoint` | Required; validate HTTPS and host | Never send secrets to an unverified destination |
| `timeout_seconds` | May default when **key is missing**, yet reject when key exists with null/wrong type | Supports legacy configs while still catching invalid writes |
| `regions` | Required; non-empty array | The example service needs at least one region |
| `description` | Optional; both missing and null accepted | Purely descriptive internal metadata |
| `enabled` | Policy-dependent; generally require an explicit Boolean if controlling sensitive behavior | Avoid turning a missing key into false/true and altering behavior silently |

Note that **default-on-missing** differs from **default-on-null**. Do not write:

```java
// Do not use for fields that must distinguish missing from null:
Object rawTimeout = data.getOrDefault("timeout_seconds", 10);
```

`Map.getOrDefault(...)` returns `null` when the key **is present** with a null value; it only uses the default when the key is absent. That snippet neither "fixes" a null key nor validates that the key holds a valid number. Writing `value == null ? default : value` is even riskier when null should trigger an error.

## 6. Complete Example: Mapping a Map to Validated Configuration

At the Vault read boundary, you can read into a `Map` first to check presence, then convert to a typed application configuration. Suppose the payment contract is:

```json
{
  "api_key": "<secret-value>",
  "endpoint": "https://payments.internal.example/api",
  "timeout_seconds": 15,
  "regions": ["ap-southeast-1", "eu-west-1"],
  "description": null
}
```

Rules:

- `api_key` and `endpoint`: required, String type, non-blank.
- `regions`: non-empty array; every element is a non-blank String.
- `timeout_seconds`: defaults to 10 seconds **only when the key is absent**; if supplied, must be an integer JSON number within 1–120.
- `description`: optional; absent or null is allowed, while any non-null value must be a String.

### 6.1. Defining the Typed Output

```java
import java.net.URI;
import java.time.Duration;
import java.util.List;

public record PaymentSettings(
        String apiKey,
        URI endpoint,
        Duration timeout,
        List<String> regions,
        String description) {

    @Override
    public String toString() {
        return "PaymentSettings[redacted]";
    }
}
```

This is a custom `record` with normalized fields. Overriding `toString()` prevents leaking `apiKey` during string-based logging; you must still **never** serialize this object directly into logs or HTTP responses, since serializers can invoke accessors and expose secret fields.

### 6.2. Parser Checking Both Presence and Data Types

```java
import java.math.BigDecimal;
import java.net.URI;
import java.time.Duration;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;

public final class PaymentSettingsMapper {

    private static final int DEFAULT_TIMEOUT_SECONDS = 10;

    private PaymentSettingsMapper() {
    }

    public static PaymentSettings from(Map<String, Object> data) {
        if (data == null) {
            throw new IllegalArgumentException("Missing payment data");
        }

        String apiKey = requireText(data, "api_key");
        String endpointValue = requireText(data, "endpoint");
        URI endpoint = requireHttpsEndpoint(endpointValue);

        int timeoutSeconds = data.containsKey("timeout_seconds")
                ? requireInt(data, "timeout_seconds")
                : DEFAULT_TIMEOUT_SECONDS;

        if (timeoutSeconds < 1 || timeoutSeconds > 120) {
            throw new IllegalArgumentException(
                    "timeout_seconds must be between 1 and 120");
        }

        List<String> regions = requireStrings(data, "regions");
        if (regions.isEmpty()) {
            throw new IllegalArgumentException(
                    "regions must have at least one element");
        }

        String description = optionalDescription(data);

        return new PaymentSettings(
                apiKey,
                endpoint,
                Duration.ofSeconds(timeoutSeconds),
                regions,
                description);
    }

    private static String requireText(
            Map<String, Object> data, String key) {

        if (!data.containsKey(key)) {
            throw new IllegalArgumentException(
                    "Missing required field: " + key);
        }
        Object value = data.get(key);
        if (!(value instanceof String text) || text.isBlank()) {
            throw new IllegalArgumentException(
                    key + " must be a non-empty string");
        }
        return text;
    }

    private static int requireInt(
            Map<String, Object> data, String key) {

        Object value = data.get(key);
        if (!(value instanceof Number number)) {
            throw new IllegalArgumentException(
                    key + " must be an integer JSON number");
        }
        try {
            return new BigDecimal(number.toString()).intValueExact();
        } catch (ArithmeticException | NumberFormatException ex) {
            throw new IllegalArgumentException(
                    key + " must be a valid integer");
        }
    }

    private static List<String> requireStrings(
            Map<String, Object> data, String key) {

        Object value = data.get(key);
        if (!(value instanceof List<?> raw)) {
            throw new IllegalArgumentException(
                    key + " must be a JSON array");
        }

        List<String> result = new ArrayList<>();
        for (int index = 0; index < raw.size(); index++) {
            Object element = raw.get(index);
            if (!(element instanceof String text) || text.isBlank()) {
                throw new IllegalArgumentException(
                        key + "[" + index + "] must be a non-empty string");
            }
            result.add(text);
        }
        return List.copyOf(result);
    }

    private static String optionalDescription(Map<String, Object> data) {
        if (!data.containsKey("description")
                || data.get("description") == null) {
            return null;
        }
        Object value = data.get("description");
        if (!(value instanceof String description)) {
            throw new IllegalArgumentException(
                    "description must be a string or null");
        }
        return description;
    }

    private static URI requireHttpsEndpoint(String text) {
        URI uri;
        try {
            uri = URI.create(text);
        } catch (IllegalArgumentException ex) {
            throw new IllegalArgumentException(
                    "endpoint is not a valid URI");
        }

        if (!"https".equalsIgnoreCase(uri.getScheme())
                || uri.getHost() == null
                || uri.getUserInfo() != null) {
            throw new IllegalArgumentException(
                    "endpoint must be an HTTPS URL with a valid host");
        }
        return uri;
    }
}
```

`requireInt()` accepts Java subtypes of `Number` while enforcing integrality and `int` range using `BigDecimal.intValueExact()`. This is a **post-deserialization** check: if the decoder already lost JSON number precision earlier, this method cannot recover the original value. For financial data or critical numbers, choose precision-preserving types and JSON mapper rules from the beginning.

`requireStrings()` uses `List<?>` to validate each element, avoiding casting `Object` directly to `List<String>` without runtime verification. For DTOs and other nested objects, apply the same principle at every level.

To avoid opening connections to unexpected hosts in production systems, `requireHttpsEndpoint()` may also need a host allowlist and checks on port, path, query, or fragment. The example shows minimal conditions purely to illustrate validation.

### 6.3. Placing the Parser at the Spring Vault Boundary

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponse;

public final class PaymentSettingsProvider {

    private final VaultKeyValueOperations kv;

    public PaymentSettingsProvider(VaultOperations operations) {
        this.kv = operations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public PaymentSettings load() {
        VaultResponse response = kv.get("payments/runtime");

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "Required payment secret not found");
        }

        return PaymentSettingsMapper.from(
                response.getRequiredData());
    }
}
```

`PaymentSettingsProvider` is responsible for accessing Vault and returning validated configuration. The payment service only needs `PaymentSettings`, without knowing about `Map`, `data.data` JSON wrappers, or KV paths. For critical configuration, the application must decide explicitly **when to re-read** data after rotation and whether a previously validated snapshot may be retained; generics/DTOs do not refresh values by themselves.

## 7. When JSON Changes Structure: Types of Schema Changes

Secrets in Vault may be updated by deployment tools, pipelines, operators, or different application versions. A **schema** is the contract governing field names, types, required/optional status, and nesting; Vault KV stores the data without automatically enforcing that full contract on Java DTOs.

| Change Type | Old → New Example | Risk for Older Applications |
|---|---|---|
| Add optional field | Add `description` | Strict mappers may reject unknown keys |
| Add required field | Add `tenant_id` | Older clients do not supply it; newer clients may reject old data |
| Rename key | `timeout_seconds` → `connect_timeout_seconds` | Older getters receive null or fall back to wrong defaults |
| Change type | `"15"` → `15` | Depends on coercion policy; deserialization may fail |
| Change nesting depth | `db_url` → `database.url` | Older DTO/map cannot find the field |
| Change meaning | `timeout_seconds` effectively becomes milliseconds | Data still looks numeric, but the unit is misinterpreted |
| Narrow value domain | `region` accepts only a subset of regions | Legacy data has the right type yet is invalid for business rules |
| Remove field | Drop `api_key` or `regions` | Missing configuration can cause startup failures or unsafe behavior |

Schema compatibility does not merely mean JSON "still deserializes". Some changes **look identical syntactically yet differ semantically**: for example, changing a time unit from seconds to milliseconds while keeping the same key name silently breaks application behavior.

### 7.1. Distinguishing Schema Version from KV v2 Version

KV v2 maintains storage version metadata, such as `metadata.version = 7`. This records write history, **not** the application's data contract version. Rotating `api_key` creates a new KV version even when the schema has not changed.

If explicit schema versioning is needed, place `schema_version` directly inside the **business data**:

```json
{
  "schema_version": 2,
  "api_key": "<secret-value>",
  "endpoint": "https://payments.internal.example",
  "connect_timeout_seconds": 15
}
```

This field follows its own rules: an integer within the supported version set, separate from Vault metadata. Never assume `metadata.version == schema_version`.

## 8. Renaming Fields During a Transition Period

Suppose the old version stored `timeout_seconds`, and the new version stores `connect_timeout_seconds`. During a *rolling upgrade*, the adapter must handle both old and new payloads.

### 8.1. Checking Presence Before Choosing a Name

Do not silently read the new key and fall back to the old key when the new key **is present with null**; that could indicate broken configuration that needs to be caught.

```java
static int readMigratingTimeout(Map<String, Object> data) {
    boolean hasOld = data.containsKey("timeout_seconds");
    boolean hasNew = data.containsKey("connect_timeout_seconds");

    if (hasOld && hasNew) {
        throw new IllegalArgumentException(
                "Both timeout names appear simultaneously in secret");
    }

    if (hasNew) {
        return requireInt(data, "connect_timeout_seconds");
    }
    if (hasOld) {
        return requireInt(data, "timeout_seconds");
    }

    throw new IllegalArgumentException(
            "Missing required timeout configuration");
}
```

`requireInt` here is a helper sharing the same contract as in `PaymentSettingsMapper`, placed in the same mapper class or a suitable utility. It rejects nulls, strings, and non-integers, and never falls back to a default when the key is present with invalid data.

Some systems adopt a policy where "the new key wins if both exist". If so, explicitly specify how to check whether **the two values conflict**, how to log safe warnings, and when to retire the old name. The example above uses the strict approach: rejecting simultaneous keys to avoid implicit precedence.

### 8.2. Using `@JsonAlias` on DTOs When Conflict Detection Is Not Required

With Jackson 2.x:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class TimeoutDto {

    @JsonProperty("connect_timeout_seconds")
    @JsonAlias("timeout_seconds")
    private Integer connectTimeoutSeconds;

    public TimeoutDto() {
    }

    public Integer getConnectTimeoutSeconds() {
        return connectTimeoutSeconds;
    }
    public void setConnectTimeoutSeconds(Integer value) {
        this.connectTimeoutSeconds = value;
    }
}
```

`@JsonAlias` accepts alternative names during deserialization; under normal serialization rules, the primary name is `connect_timeout_seconds`. However, aliases do not **detect two keys present at the same time** under custom rules, nor do they migrate stored secrets to the new schema. When you need presence and conflict detection, inspect at the Map or JSON tree level **before** aliases merge into one property.

### 8.3. Safe Change Rollout Process

1. **Identify all readers and writers** of the secret, running application versions, and the active schema.
2. **Deploy compatible readers first:** support both old and new data while validating conflicts, nulls, types, and ranges.
3. **Roll out writers using the new schema:** standardize on the canonical key and decide how to handle old fields; avoid competing writers changing schemas inconsistently.
4. **Test rolling deployments:** verify both existing old instances and new instances read data successfully during the transition.
5. **Monitor errors without exposing secrets:** track schema error rates, missing keys, and Vault read failures; never log payloads.
6. **Remove legacy name support:** once all readers are upgraded, remove aliases and legacy rules.

`api_key` values may rotate during this same window; manage rotation as a separate value lifecycle rather than treating every KV version increment as a schema migration.

## 9. Changing Nested Structures: Avoid Semantically Wrong Flattening

An older secret has:

```json
{
  "database_url": "jdbc:postgresql://db.internal.example:5432/app",
  "pool_max_size": 10
}
```

The new version:

```json
{
  "database": {
    "url": "jdbc:postgresql://db.internal.example:5432/app",
    "pool": {
      "max_size": 10
    }
  }
}
```

This changes **JSON depth**, not merely a `snake_case` → `camelCase` convention. A standard naming strategy will not convert `"database_url"` into `"database": {"url": ...}`. You need nested DTOs or an explicit structural mapping function.

Example of safely reading a nested object:

```java
static Map<?, ?> requireObject(Object value, String path) {
    if (!(value instanceof Map<?, ?> object)) {
        throw new IllegalArgumentException(
                path + " must be a JSON object");
    }
    return object;
}

Map<?, ?> database = requireObject(
        data.get("database"), "database");
Map<?, ?> pool = requireObject(
        database.get("pool"), "database.pool");

Object maxSize = pool.get("max_size");
if (!(maxSize instanceof Number)) {
    throw new IllegalArgumentException(
            "database.pool.max_size must be a number");
}
```

This snippet demonstrates level-by-level structural validation; it does not yet verify that `maxSize` is a positive integer or within expected limits. When those constraints are needed, use an exact integer conversion helper and add validation.

**Do not confuse dotted keys with nested objects.** `"database.pool.max_size"` is a single literal JSON key, unlike three nested levels `database → pool → max_size`. Supporting both old and new schemas requires defining the exact structure for each version.

## 10. KV v2: Data Changes, Versions, and Write Operations

When handling schema evolution on KV v2, distinguish **reading and writing secret contents** from **reading version metadata**:

| Concept | Role | Notes |
|---|---|---|
| KV v2 `data` | Secret fields read by the application | Schema can change depending on writers |
| KV v2 `metadata.version` | Storage revision incremented across writes | Not automatically the business `schema_version` |
| CAS (*check-and-set*) | Write guard under concurrent writers | Specify the expected version instead of overwriting blindly |
| Full-content writes | May replace the entire key set of the new version depending on API | Be careful not to drop fields unknown to an older writer |
| PATCH with appropriate semantics | Modifies part of the data via supported APIs | Do not equate every `put` with `patch`; verify null/field-removal semantics and permissions |
| Soft delete, version delete, or destroy | Alters readability of a secret version | Not equivalent to a missing JSON field in a payload |

**Example write risk:** an older tool knows only `api_key` and `endpoint`, while the newer version also contains `retry_policy`. If the older tool writes the **entire** map with only two fields, the new secret version loses `retry_policy`. Downstream readers then report a "missing field" even though the root cause is the write mechanism.

Before changing schemas in KV v2:

- Choose the right write API: full replacement vs. partial update according to the actual semantics of the engine and Spring Vault.
- Coordinate writers and readers, especially during rolling deployments.
- Use CAS or write synchronization when multiple writers exist if lost updates must be prevented.
- Verify version states, read/write policies, and rollback procedures in a test environment.
- Avoid treating a deleted/destroyed version or policy denial as equivalent to JSON `null`.

If you need to read a **specific KV v2 version**, use the corresponding API, such as `VaultVersionedKeyValueOperations`, per your project's Spring Vault documentation. In this mapping lesson, `kv.get(path)` illustrates standard logical data reads.

## 11. Categorizing Errors So the System Remains Diagnosable

| Error Category | Symptoms | Appropriate Handling |
|---|---|---|
| Missing path/secret | `kv.get(path)` returns no readable response | Report missing required configuration; verify mount and path |
| Insufficient permissions or auth failure | Vault returns 403 or authentication fails | Inspect workload identity, token lifecycle, and Vault policy |
| Transport/TLS/server error | HTTP/I/O/TLS exception | Monitor connectivity health; use bounded retries when appropriate |
| Missing key in payload | `!data.containsKey(key)` | Apply default **only** if permitted by schema; otherwise fail fast |
| Explicit JSON null | `containsKey(key) && get(key) == null` | Accept, reject, or interpret as deletion per contract |
| Wrong data type | String instead of number, list instead of object | Reject/convert per schema and coercion policy |
| Mapped DTO violates business rules | Negative timeout, non-HTTPS URI, empty list | Validate and normalize before building the client |
| Incompatible schema change | Renamed key, new nested object | Adapter migration; test both old and new versions |
| Expired credentials | Secret rotated or lease/token expired | Refresh active configuration and handle lifecycle accordingly |

Never write:

```java
try {
    return readAndMapFromVault();
} catch (Exception ignored) {
    return defaultCredentials(); // Unsafe for required secrets.
}
```

A *last known good* strategy using previously validated configuration may fit certain high-availability systems, provided time limits, rotation policies, monitoring, and safety criteria are explicitly designed. Never make it an indiscriminate fallback for every error.

### 11.1. Logging and Error Messages

Never write full `VaultResponse`, `Map`, DTO, or `PaymentSettings` objects to logs if they contain API keys, passwords, or tokens. `record.toString()`, Lombok `@Data`, and serializers can automatically dump every field into logs. Avoid embedding raw URIs or raw JSON in exceptions if they might contain sensitive values.

Information permitted under operational policies includes: operation type, success/failure status, error category, duration, controlled Vault request IDs, and **schema field names** containing no secrets. When using metadata for observability, verify whether metadata values or warnings might carry sensitive data.

## 12. Testing the Parser Independently: Missing, Null, and Schema Migration

Separating `PaymentSettingsMapper.from(Map<String, Object>)` from Vault calls lets you test data rules without a real server or token.

### 12.1. Test Matrix

| Scenario | Expected Outcome |
|---|---|
| All fields present with valid types | Creates a valid `PaymentSettings` |
| Missing `api_key` | Rejected; never uses a default secret |
| `api_key` set to JSON null | Rejected |
| `api_key` is whitespace-only | Rejected |
| Missing `timeout_seconds` | Uses 10-second default per example contract |
| `timeout_seconds` set to JSON null | Rejected; does not use default |
| `timeout_seconds` is string `"15"` | Rejected because schema requires a number |
| `timeout_seconds` is `2.5` or out of range | Rejected |
| Missing `regions` or `regions: []` | Rejected |
| `regions` contains a number, object, or null | Rejected with exact failing index |
| Missing `description` or `description: null` | Accepted and normalized to `null` |
| `description` is an object | Rejected |
| Both `timeout_seconds` and `connect_timeout_seconds` present during migration | Rejected per no-conflict policy |
| `database_url` changed to `database` object | Requires matching schema adapter; not derived from naming strategy |

### 12.2. JUnit 5 Example Verifying Meaningful Behavior

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNull;
import static org.junit.jupiter.api.Assertions.assertThrows;

import java.time.Duration;
import java.util.LinkedHashMap;
import java.util.List;
import java.util.Map;
import org.junit.jupiter.api.Test;

class PaymentSettingsMapperTest {

    private Map<String, Object> validInput() {
        Map<String, Object> data = new LinkedHashMap<>();
        data.put("api_key", "fake-key-for-test-only");
        data.put("endpoint", "https://payments.internal.example/api");
        data.put("timeout_seconds", 20);
        data.put("regions", List.of("ap-southeast-1"));
        return data;
    }

    @Test
    void usesDefaultOnlyWhenTimeoutFieldIsAbsent() {
        Map<String, Object> data = validInput();
        data.remove("timeout_seconds");

        PaymentSettings settings = PaymentSettingsMapper.from(data);
        assertEquals(Duration.ofSeconds(10), settings.timeout());
    }

    @Test
    void rejectsExplicitNullTimeout() {
        Map<String, Object> data = validInput();
        data.put("timeout_seconds", null);

        assertThrows(IllegalArgumentException.class,
                () -> PaymentSettingsMapper.from(data));
    }

    @Test
    void rejectsMissingApiKey() {
        Map<String, Object> data = validInput();
        data.remove("api_key");

        assertThrows(IllegalArgumentException.class,
                () -> PaymentSettingsMapper.from(data));
    }

    @Test
    void acceptsNullOptionalDescription() {
        Map<String, Object> data = validInput();
        data.put("description", null);

        PaymentSettings settings = PaymentSettingsMapper.from(data);
        assertNull(settings.description());
    }

    @Test
    void rejectsWrongRegionElementType() {
        Map<String, Object> data = validInput();
        data.put("regions", List.of("ap-southeast-1", 42));

        assertThrows(IllegalArgumentException.class,
                () -> PaymentSettingsMapper.from(data));
    }
}
```

Use `LinkedHashMap` so test data can store JSON null; Java's `Map.of(...)` rejects null keys and values. These tests verify **presence/default/validation** behavior rather than merely testing DTO setters. Use dummy data only, and never put secret values in assertion messages or snapshots.

### 12.3. Integration Testing with Vault

Parser unit tests do not prove that Vault reads decode JSON properly. In an isolated environment, prepare a KV v2 mount and a scoped workload identity/policy, then:

1. Write a dummy secret matching the schema keys and read it using `opsForKeyValue(..., KV_2).get(...)`.
2. Verify both empty responses and business data handling without exposing payloads in logs.
3. Write secrets with missing keys, null keys, mistyped arrays, old schemas, and new schemas to verify the parser/DTO.
4. Verify behavior for nonexistent paths, policy denials, and connection failures alongside clear error classification.
5. Test concurrent KV v2 updates if the application uses CAS/PATCH; verify fields from the newer schema are not dropped.
6. Test rotation flows if configuration is cached or clients retain initial settings.

For Java applications using Transit or PKI, payloads and lifecycles differ from KV and may require dedicated mapping approaches; do not blindly reuse the `PaymentSettings` contract across all secrets engines.

## 13. Applied Practice

### Exercise 1 — Four States of the Same Key

Given four objects:

```json
{}
```

```json
{"api_key": null}
```

```json
{"api_key": ""}
```

```json
{"api_key": "fake-key-for-practice"}
```

Describe the results of `containsKey("api_key")`, `get("api_key")`, and `requireText(data, "api_key")` in each case. Explain why calling `get()` alone cannot distinguish the first two JSON payloads.

**Hint:** an absent key causes `containsKey` to return false; a key set to `null` makes `containsKey` return true while `get` still returns null. The last two cases hold String values, yet only the non-blank string satisfies the example contract.

### Exercise 2 — Conditional Defaults

Design a DTO/parser for `enabled`, `batch_size`, and `database_password` with these rules:

- `enabled` is required and must be an explicit Boolean true/false.
- `batch_size` defaults to 50 when **the key is absent**; if present, it must be an integer between 1 and 500.
- `database_password` is required, must have no default, and must not be blank.

Write tests for `{"enabled": false}`, `{"enabled": null}`, and `{"batch_size": null}`. Identify which cases must be rejected and why.

### Exercise 3 — Rolling Migration

The old system uses:

```json
{"timeout_seconds": 15, "api_key": "<secret-value>"}
```

The new system uses:

```json
{"connect_timeout_seconds": 15, "api_key": "<secret-value>"}
```

Propose a strategy for updating readers, updating writers, testing, and removing aliases. Write logic that rejects payloads when both timeout keys appear simultaneously (even if one holds `null`). Explain why KV v2's `metadata.version` should not be treated as the schema version.

### Exercise 4 — Nested Object Changes

Suppose the old secret had `"db_url"`, whereas the new secret has `"database": {"url": "..."}`. Design two DTOs or an adapter with presence checks; reject when neither representation exists or when both appear with conflicting values. List required URL validations and how to report errors without exposing credentials.

## 14. Key Takeaways

- **No response**, **missing key**, **key with JSON null**, **empty value**, and **wrong-type value** are distinct states requiring explicit policies.
- `Map.get()` does not distinguish missing keys from null keys; `Map.containsKey()` or JSON tree/presence tracking preserves that information.
- Typed DTOs are convenient for business code, yet wrapper types like `Integer`/`Boolean` usually cannot tell a missing key apart from JSON null via property values alone; validation is still required.
- Apply defaults only to fields defined as optional; **never** default API keys, passwords, tokens, or access permissions.
- Schema evolution spans field names, types, nesting depth, units, and semantics; `@JsonAlias` is only a tool for accepting legacy names during deserialization, not a replacement for a migration plan.
- KV v2 `metadata.version` tracks storage revisions rather than business `schema_version`. Pay attention to full-write/PATCH/CAS semantics to avoid dropping fields.
- Schema errors must be kept distinct from policy, workload authentication, network, token/lease, and rotation errors; never log DTOs or JSON containing secrets.

## References

- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/core/VaultKeyValueOperations.html): reading KV data as a Map or typed object.
- [Spring Vault — `VaultResponseSupport<T>` API](https://docs.spring.io/spring-vault/docs/current/api/org/springframework/vault/support/VaultResponseSupport.html): `getData()` and `getRequiredData()`.
- [Spring Vault — Vault Secrets Engines](https://docs.spring.io/spring-vault/reference/vault/vault-secret-engines.html): KV v1/KV v2 and versioned APIs.
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): `data`, `metadata`, versions, CAS, and read/write operations.
- [Jackson Annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations): `@JsonSetter`, `@JsonProperty`, and `@JsonAlias` rules by version.
