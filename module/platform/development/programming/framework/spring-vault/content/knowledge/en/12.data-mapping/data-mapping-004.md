# Property Naming Conventions and JSON Converter Configuration

## Lesson Objectives

In Spring Vault, a secret read from HashiCorp Vault usually passes through JSON before becoming a Java object. JSON may use names like `api_key` or `retry-policy`, whereas Java code conventionally uses `apiKey` and `retryPolicy`. Without an agreed naming convention or proper mapping configuration, fields can end up `null`, be silently ignored, or fail conversion. For API keys, passwords, and security configuration, such mismatches must be caught explicitly.

This lesson belongs to the **Data Mapping** chapter of the **SPRING_VAULT** module. After completing it, you will be able to:

1. Distinguish JSON field names, Java property names, secret paths, and Vault metadata.
2. Choose a stable naming convention for KV secrets and map accurately when Java and JSON use different casing styles.
3. Use Jackson `@JsonProperty`, `@JsonAlias`, or `@JsonNaming` on DTOs and understand when they affect reading and writing.
4. Understand the scope of `ObjectMapper`, Spring Vault HTTP converters, and `VaultConverter` in Vault Repositories.
5. Validate property names, data types, missing or null values, nested objects, and collections when reading KV v2 secrets.
6. Design tests and schema-change workflows without leaking secrets or accidentally losing data.

> **Context:** The Java application is assumed to have a configured `VaultOperations`/`VaultTemplate`, workload-appropriate authentication, and a Vault policy permitting reads on the required paths. Topics such as tokens/leases, Transit encryption, PKI, error handling, observability, and integration testing remain part of learning Spring Vault; in this lesson, they are mentioned only where they affect JSON reading and mapping.

## 1. Three Distinct Names: Vault Path, JSON Key, and Java Property

Suppose KV v2 is mounted at `secret` and the application's secret is stored at the logical path `payment/gateway`. Its business payload looks like this:

```json
{
  "client_id": "checkout-service",
  "api_key": "<secret-value>",
  "connect_timeout_seconds": 15,
  "enabled": true,
  "retry_policy": {
    "max_attempts": 3,
    "backoff_millis": 250
  },
  "allowed_regions": ["ap-southeast-1", "eu-west-1"]
}
```

Each naming layer has its own meaning:

| Component | Example | Meaning |
|---|---|---|
| KV mount | `secret` | Where the secrets engine is mounted in Vault |
| Secret logical path | `payment/gateway` | Identifies the secret record relative to the mount |
| JSON key | `connect_timeout_seconds` | Attribute in the business payload |
| Java property | `connectTimeoutSeconds` | Member name in the Java DTO |
| KV v2 version metadata | `metadata.version` | Storage revision of the secret; not a business key |

With Spring Vault's high-level KV v2 API:

```java
VaultKeyValueOperations kv = vaultOperations.opsForKeyValue(
        "secret", KeyValueBackend.KV_2);

VaultResponseSupport<GatewaySecretDto> response =
        kv.get("payment/gateway", GatewaySecretDto.class);
```

Spring Vault applies the mount and path conventions for the engine. **Converting `snake_case` to `camelCase` applies only to JSON field names and DTO properties; it does not alter `payment/gateway`, change the mount name, or modify Vault policies.**

If you call the KV v2 endpoint directly with `vaultOperations.read("secret/data/payment/gateway")`, the JSON response wraps data inside `data.data`; when using `opsForKeyValue("secret", KV_2).get(...)`, Spring Vault handles the KV v2 wrapper and targets the business data directly.

## 2. Common Naming Conventions

| Style | Example | Typical Context |
|---|---|---|
| `camelCase` | `connectTimeoutSeconds` | Java field, getter, and setter names |
| `snake_case` | `connect_timeout_seconds` | Keys in some JSON APIs and configuration payloads |
| `kebab-case` | `connect-timeout-seconds` | Hyphenated configuration or API keys; not a valid Java identifier |
| `PascalCase` | `ConnectTimeoutSeconds` | Class names or specialized schemas; do not infer from `camelCase` |
| `SCREAMING_SNAKE_CASE` | `CONNECT_TIMEOUT_SECONDS` | Constants or environment variables; needs explicit convention if used in JSON |
| Dotted name | `database.url` | **A single literal key** inside a JSON object, unless an API defines path syntax |
| Nested object | `"database": {"url": "..."}` | Two JSON nesting levels, completely different from the key `"database.url"` |

For example, these two JSON documents are not equivalent:

```json
{
  "database.url": "jdbc:postgresql://db.internal.example:5432/app"
}
```

```json
{
  "database": {
    "url": "jdbc:postgresql://db.internal.example:5432/app"
  }
}
```

The first is a single literal key named `database.url`; the second is a `database` object containing a `url` property. A standard naming strategy will not automatically map both structures into the same DTO. Changing object depth requires a matching DTO or custom mapper.

### 2.1. Conventions Must Accompany a Data Contract

A KV secret contract might specify:

- Keys stored in Vault use lowercase `snake_case`, without embedding secret values in key names.
- Java DTOs use `camelCase` following Java conventions.
- Nested objects are explicitly defined in the schema and mapped via nested DTOs.
- Critical configuration keys like `api_key` are required; optional fields specify clear defaults.
- Renaming a key requires a tested migration procedure rather than editing it in place and assuming clients will adapt.

**Avoid mixing naming styles arbitrarily** within a single secret—such as `api_key`, `connectionTimeout`, and `retry-policy`—unless there is a deliberate reason and explicit mapping rule.

## 3. Reading JSON into a DTO: Why Field Names Matter

When reading untyped data, `VaultResponse.getData()` is typically a `Map<String, Object>`. Inside that `Map`, keys preserve the exact strings from the source payload:

```java
Map<String, Object> data = response.getRequiredData();
Object timeout = data.get("connect_timeout_seconds"); // Has a value when the key exists.
Object wrong = data.get("connectTimeoutSeconds");      // May be null.
```

**`Map.get()` never applies Jackson naming rules automatically.** A naming strategy operates when the mapper converts payloads to DTOs or serializes DTOs; it does not rewrite keys inside a `Map` you already received.

Given the DTO:

```java
public class GatewaySecretDto {
    private String apiKey;
    private Integer connectTimeoutSeconds;

    // Constructors, getters, setters...
}
```

If JSON uses `api_key` while the converter only recognizes `apiKey`, the `apiKey` property may remain unassigned; exact behavior depends on unknown-field settings and converter configuration. Some configurations throw on unknown keys, while others silently ignore them. **Never assume that successfully reading into a DTO means every required field was populated.**

There are three levels of solution:

1. Match JSON key names to Java property names when you control the schema.
2. Specify external names via annotations on individual properties or on the entire DTO.
3. Configure a consistent naming strategy/converter where the Vault client actually deserializes JSON, and still validate business data afterward.

## 4. Approach 1 — Mapping Individual Fields with `@JsonProperty`

When a schema already exists or includes exceptions to the general convention, Jackson 2.x's `@JsonProperty` annotation specifies the **exact JSON name**. Example JavaBean DTO:

```java
import com.fasterxml.jackson.annotation.JsonProperty;
import java.util.List;

public class GatewaySecretDto {

    @JsonProperty("client_id")
    private String clientId;

    @JsonProperty("api_key")
    private String apiKey;

    @JsonProperty("connect_timeout_seconds")
    private Integer connectTimeoutSeconds;

    @JsonProperty("enabled")
    private Boolean enabled;

    @JsonProperty("retry_policy")
    private RetryPolicyDto retryPolicy;

    @JsonProperty("allowed_regions")
    private List<String> allowedRegions;

    public GatewaySecretDto() {
    }

    public String getClientId() {
        return clientId;
    }
    public void setClientId(String clientId) {
        this.clientId = clientId;
    }

    public String getApiKey() {
        return apiKey;
    }
    public void setApiKey(String apiKey) {
        this.apiKey = apiKey;
    }

    public Integer getConnectTimeoutSeconds() {
        return connectTimeoutSeconds;
    }
    public void setConnectTimeoutSeconds(Integer connectTimeoutSeconds) {
        this.connectTimeoutSeconds = connectTimeoutSeconds;
    }

    public Boolean getEnabled() {
        return enabled;
    }
    public void setEnabled(Boolean enabled) {
        this.enabled = enabled;
    }

    public RetryPolicyDto getRetryPolicy() {
        return retryPolicy;
    }
    public void setRetryPolicy(RetryPolicyDto retryPolicy) {
        this.retryPolicy = retryPolicy;
    }

    public List<String> getAllowedRegions() {
        return allowedRegions;
    }
    public void setAllowedRegions(List<String> allowedRegions) {
        this.allowedRegions = allowedRegions;
    }

    public static class RetryPolicyDto {
        @JsonProperty("max_attempts")
        private Integer maxAttempts;

        @JsonProperty("backoff_millis")
        private Integer backoffMillis;

        public RetryPolicyDto() {
        }

        public Integer getMaxAttempts() {
            return maxAttempts;
        }
        public void setMaxAttempts(Integer maxAttempts) {
            this.maxAttempts = maxAttempts;
        }

        public Integer getBackoffMillis() {
            return backoffMillis;
        }
        public void setBackoffMillis(Integer backoffMillis) {
            this.backoffMillis = backoffMillis;
        }
    }
}
```

With an annotation-aware Jackson 2.x converter, `@JsonProperty("api_key")` maps between JSON `api_key` and the Java property `apiKey`. This rule applies to both reading and writing JSON under standard Jackson behavior; it does not modify existing records stored in Vault on its own.

**Strengths:** explicit, well suited for schemas with occasional exceptions or hyphenated key names. **Limitation:** repetitive annotations when nearly every key is `snake_case`. In that case, consider `@JsonNaming` in the next section.

> **Sensitive data note:** Do not use `dto.toString()`, serializers, or debugger dumps in logs because the DTO contains `apiKey`. Name-mapping annotations are not a secret-masking mechanism.

## 5. Approach 2 — Applying `@JsonNaming` to the Entire DTO

When JSON uses `snake_case` consistently, you can declare a class-level strategy with `@JsonNaming` (Jackson 2.x):

```java
import com.fasterxml.jackson.databind.PropertyNamingStrategies;
import com.fasterxml.jackson.databind.annotation.JsonNaming;
import java.util.List;

@JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
public class GatewaySecret {
    public String clientId;
    public String apiKey;
    public Integer connectTimeoutSeconds;
    public Boolean enabled;
    public Retry retryPolicy;
    public List<String> allowedRegions;

    // DTO uses public fields to keep the example brief; production code can use JavaBean style.
    public GatewaySecret() {
    }

    @JsonNaming(PropertyNamingStrategies.SnakeCaseStrategy.class)
    public static class Retry {
        public Integer maxAttempts;
        public Integer backoffMillis;
    }
}
```

With a mapper that honors the annotation, the resulting name pairs are:

| Java Property | JSON Name |
|---|---|
| `clientId` | `client_id` |
| `apiKey` | `api_key` |
| `connectTimeoutSeconds` | `connect_timeout_seconds` |
| `retryPolicy` | `retry_policy` |
| `retryPolicy.maxAttempts` | `retry_policy.max_attempts` (*two-level descriptive path*) |
| `allowedRegions` | `allowed_regions` |

In the `retryPolicy.maxAttempts` row, the actual JSON uses two nested keys: `retry_policy` and `max_attempts`. There is **no** single literal key named `retry_policy.max_attempts` in the example JSON.

**Do not forget nested classes.** Placing the annotation on `GatewaySecret` does not automatically apply that strategy to every inner class; for nested DTOs like `Retry`, annotate the nested class as well or configure the naming strategy on the mapper itself.

Comparing with `@JsonProperty`:

- `@JsonNaming` works well when almost all properties follow the same renaming rule.
- `@JsonProperty` works well for exceptions like `client-id`, `x509_certificate`, or legacy names that cannot be derived from a rule.
- Both can be combined so exceptions are explicitly documented; test how annotations override the naming strategy.

Example handling an exceptional key name:

```java
@JsonProperty("client-id")
private String clientId;
```

Here `client-id` is hyphenated; standard `SNAKE_CASE` does not derive it from `clientId`.

## 6. Approach 3 — `@JsonAlias` During Schema Renames

Suppose a legacy secret stores `timeout_seconds`, and the new version standardizes on `connect_timeout_seconds`. During the transition period, a DTO can accept both forms when **reading**:

```java
import com.fasterxml.jackson.annotation.JsonAlias;
import com.fasterxml.jackson.annotation.JsonProperty;

public class TimeoutDto {

    @JsonProperty("connect_timeout_seconds")
    @JsonAlias({"timeout_seconds"})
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

`@JsonAlias` accepts alternative names during **deserialization**; when serializing the DTO, Jackson uses the primary name `connect_timeout_seconds` specified by `@JsonProperty`. Aliases do not rewrite stored secrets and do not replace a migration lifecycle.

Important note: if JSON contains **both** `timeout_seconds` and `connect_timeout_seconds`, do not rely on field processing order to decide the final value. Define an explicit transition rule (such as forbidding both at once or preferring one and warning on conflict), and validate the data **before** aliases merge into a single property.

For example, checking key presence at the `Map` level:

```java
boolean oldPresent = rawData.containsKey("timeout_seconds");
boolean newPresent = rawData.containsKey("connect_timeout_seconds");

if (oldPresent && newPresent) {
    throw new IllegalArgumentException(
            "Secret must not contain both timeout names simultaneously");
}
```

In this snippet, `rawData` is the map containing the **business data**, not the outer `data` wrapper of the KV v2 endpoint. This check is only needed when your contract requires detecting conflicting synonymous keys; once the schema is updated everywhere, using a single canonical name is simpler.

## 7. Configuring `ObjectMapper` and JSON Converters

With Jackson, rules are commonly placed in two locations:

1. **On the DTO:** using `@JsonProperty`, `@JsonAlias`, or `@JsonNaming`. Rules travel with the DTO type and are applied by annotation-aware mappers.
2. **On the converter:** configuring an `ObjectMapper` so all types processed by that mapper share a naming strategy, date/time format, and unknown-property behavior.

### 7.1. Example Standalone Jackson 2.x Configuration

```java
import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.fasterxml.jackson.databind.PropertyNamingStrategies;

ObjectMapper vaultMapper = new ObjectMapper();
vaultMapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);
vaultMapper.configure(
        DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true);
```

With this mapper, a JavaBean property `apiKey` looks up the key `api_key`. Setting `FAIL_ON_UNKNOWN_PROPERTIES` is **a contract decision**: when enabled, JSON with unexpected keys is rejected unless handled by annotations or another mechanism. When disabled, unknown keys may be ignored. Choosing strict or tolerant mode depends on compatibility needs:

| Scenario | Strict (reject unknown keys) | Tolerant (ignore new keys) |
|---|---|---|
| Secret contains security-sensitive fields | Helps catch typos or misconfigured keys | Risks silently ignoring an important key |
| Multiple application versions share one secret | Can break when extending the schema | Easier to roll out optional fields |
| Need to detect incomplete migrations | Quickly surfaces schema drift | Requires additional validators/monitoring |

Neither setting replaces validation of required fields. For instance, enabling `FAIL_ON_UNKNOWN_PROPERTIES` does not cause the mapper to throw when `api_key` is missing from JSON; the DTO can still hold `null`.

### 7.2. Configuring a Standalone Mapper Is Not Enough to Change Spring Vault Reads

This is one of the easiest points to misunderstand:

```java
ObjectMapper vaultMapper = new ObjectMapper();
vaultMapper.setPropertyNamingStrategy(PropertyNamingStrategies.SNAKE_CASE);

// Creating the vaultMapper variable here does not automatically make
// VaultTemplate or VaultClient use this instance.
```

Spring Vault performs conversion using the HTTP/JSON infrastructure corresponding to its version. In versions built on Spring Web's `RestTemplate`, Jackson can be supplied via `MappingJackson2HttpMessageConverter`; newer versions support `RestClient`/`VaultClient` with their own converter configuration APIs. Spring Vault 4.1 also supports Jackson 3 when present on the classpath, alongside Jackson 2. Consequently, client builder APIs and package imports differ across version lines.

Example of **creating an HTTP message converter for Jackson 2.x**—not yet a complete Vault client setup:

```java
import com.fasterxml.jackson.databind.ObjectMapper;
import org.springframework.http.converter.json.MappingJackson2HttpMessageConverter;

MappingJackson2HttpMessageConverter jsonConverter =
        new MappingJackson2HttpMessageConverter(vaultMapper);

// Attach this converter to the HTTP client actually used by VaultOperations
// using the configuration API for your project's Spring Vault version.
```

To configure this safely in a real project:

1. Identify the exact **Spring Vault, Spring Framework, and Jackson versions** in use.
2. Identify which HTTP client and message converters `VaultOperations`/`VaultTemplate` actually uses; if your application has multiple clients, never assume the MVC mapper or a global `ObjectMapper` bean is automatically shared.
3. Configure the mapper/converter used by the Vault client via the official API for **that version**.
4. Run an integration test calling `kv.get("payment/gateway", GatewaySecretDto.class)` with `snake_case` JSON and nested fields.
5. Avoid mutating the naming strategy on a mapper already shared across threads; configure it before the client starts handling requests.

If only one DTO type needs `snake_case`, placing `@JsonNaming` on that class usually keeps the blast radius clearer than modifying an application-wide converter.

### 7.3. Annotated DTOs vs. Vault Repository `VaultConverter`

Spring Vault has **two mapping mechanisms serving different layers**:

| Mechanism | Where Used | Typical Customization |
|---|---|---|
| Jackson/HTTP JSON mapping | `VaultOperations`, `VaultKeyValueOperations`, and response-based APIs | Jackson annotations; configuring the mapper and HTTP converter used by the actual client |
| `VaultConverter`/`MappingVaultConverter` | Spring Vault Repositories and object-to-`SecretDocument` mapping | Repository mapping rules, `VaultCustomConversions`, and specialized converters |

Do not assume that registering `VaultCustomConversions` for repositories will change `kv.get(path, Dto.class)` mapping. Conversely, changing the HTTP mapper's naming strategy does not automatically rename fields on repository entities.

According to Spring Vault's repository documentation, `VaultConverter` maps nested objects and collections and supports custom conversions; in some cases it also stores type metadata like `_class` to reconstruct entities. That belongs to the repository storage contract and should not be confused with KV v2 version metadata or DTOs read directly through the KV API.

## 8. Value Converters vs. **Name** Converters

Valid field names do not guarantee valid **data types**. JSON has no built-in `Instant`, `Duration`, or enum types guaranteed across all converters.

### 8.1. Date/Time: Standardize Input Representation

Suppose JSON contains:

```json
{
  "rotated_at": "2026-11-25T07:00:00Z",
  "timeout_seconds": 15
}
```

`rotated_at` is an ISO-8601 JSON string, while `timeout_seconds` is a JSON number. You can:

- Read `rotatedAt` into a `String` and call `Instant.parse(...)` at the validation boundary.
- Or map directly to `Instant` when Jackson has the appropriate module/support enabled, such as `JavaTimeModule` in Jackson 2.x.
- Convert `timeoutSeconds` to `Duration.ofSeconds(...)` after validating integrality and bounds.

Example Jackson 2.x setup with `jackson-datatype-jsr310`:

```java
import com.fasterxml.jackson.datatype.jsr310.JavaTimeModule;

vaultMapper.registerModule(new JavaTimeModule());
```

This module handles time types in the manner supported by Jackson 2.x; it does **not** replace defining a data contract format or handling time zones in business code. The module only takes effect if registered on the mapper actually performing deserialization.

### 8.2. Booleans, Enums, and Numbers

| Value in JSON | Pitfall | Guideline |
|---|---|---|
| `true` and `"true"` | Boolean differs from String; mappers may enable coercion | State explicitly that the schema requires a real Boolean; test mapper coercion settings |
| `15` and `"15"` | Number differs from String | If numeric strings are disallowed, configuration or validators must reject them |
| `1.25` | Can become floating-point with limited precision | Use precision-preserving types/converters when decimal accuracy matters |
| `"PRIMARY"` | Enums can be sensitive to spelling and casing | Define allowed values or explicit converters deliberately |
| `null` and missing key | Both can result in `null` on a DTO | Identify required fields and distinguish the two states when business logic requires it |

Example post-deserialization validation:

```java
GatewaySecretDto dto = response.getRequiredData();

if (dto.getApiKey() == null || dto.getApiKey().isBlank()) {
    throw new IllegalStateException("Missing required field api_key");
}

Integer timeout = dto.getConnectTimeoutSeconds();
if (timeout == null || timeout < 1 || timeout > 120) {
    throw new IllegalStateException(
            "connect_timeout_seconds must be between 1 and 120");
}

if (dto.getRetryPolicy() == null
        || dto.getRetryPolicy().getMaxAttempts() == null
        || dto.getRetryPolicy().getMaxAttempts() < 1) {
    throw new IllegalStateException("retry_policy.max_attempts is invalid");
}
```

Do not use `String.valueOf(dto.getApiKey())` to handle missing keys: it turns `null` into the string `"null"` and masks bad data.

## 9. Integration Example: Reading KV v2 with a Naming-Strategy DTO

The Java 17+ example below illustrates the **path through Spring Vault**. To avoid repeating all getters/setters, it reuses the `@JsonNaming` `GatewaySecret` class from Section 5 (in production projects, prefer a JavaBean with private fields or a tested immutable DTO).

```java
import org.springframework.vault.core.VaultKeyValueOperations;
import org.springframework.vault.core.VaultOperations;
import org.springframework.vault.core.VaultKeyValueOperationsSupport.KeyValueBackend;
import org.springframework.vault.support.VaultResponseSupport;

public final class GatewaySecretReader {

    private final VaultKeyValueOperations kv;

    public GatewaySecretReader(VaultOperations vaultOperations) {
        this.kv = vaultOperations.opsForKeyValue(
                "secret", KeyValueBackend.KV_2);
    }

    public GatewaySecret load() {
        VaultResponseSupport<GatewaySecret> response =
                kv.get("payment/gateway", GatewaySecret.class);

        if (response == null || response.getData() == null) {
            throw new IllegalStateException(
                    "payment/gateway secret not found");
        }

        GatewaySecret secret = response.getRequiredData();
        validate(secret);
        return secret;
    }

    private static void validate(GatewaySecret s) {
        if (s.apiKey == null || s.apiKey.isBlank()) {
            throw new IllegalStateException("api_key must not be blank");
        }
        if (s.clientId == null || s.clientId.isBlank()) {
            throw new IllegalStateException("client_id must not be blank");
        }
        if (s.connectTimeoutSeconds == null
                || s.connectTimeoutSeconds < 1
                || s.connectTimeoutSeconds > 120) {
            throw new IllegalStateException(
                    "connect_timeout_seconds is out of range");
        }
        if (s.retryPolicy == null
                || s.retryPolicy.maxAttempts == null
                || s.retryPolicy.maxAttempts < 1) {
            throw new IllegalStateException(
                    "retry_policy.max_attempts is invalid");
        }
        if (s.allowedRegions == null || s.allowedRegions.isEmpty()) {
            throw new IllegalStateException("allowed_regions must not be empty");
        }
        for (int i = 0; i < s.allowedRegions.size(); i++) {
            String value = s.allowedRegions.get(i);
            if (value == null || value.isBlank()) {
                throw new IllegalStateException(
                        "allowed_regions[" + i + "] is invalid");
            }
        }
    }
}
```

Key invariants to maintain:

1. `get("payment/gateway", GatewaySecret.class)` returns `VaultResponseSupport<GatewaySecret>`, or `null` when the path is not found; check the response before calling `getData()`.
2. The DTO represents only business fields. Request IDs, auth metadata, lease IDs, and lease durations belong to the response wrapper and corresponding Vault operations.
3. When mapping fails, error handling must distinguish it from 403 policy denials, workload authentication failures, or network outages. Never replace any of those with an empty DTO just to keep running.
4. `@JsonNaming` works when the client's actual converter uses Jackson and supports that annotation; an integration test confirms this on your active Spring Vault version.
5. The example avoids retaining or printing secret values in logs. After validation, convert the DTO into an immutable configuration dedicated to the payment client rather than passing a mutable DTO across application layers.

## 10. Testing: Proving JSON Names Map Correctly

### 10.1. Jackson Mapping Unit Test

This is a fast test **without Vault** confirming that a Jackson 2.x mapper honors `@JsonNaming`:

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import static org.junit.jupiter.api.Assertions.assertNotNull;

import com.fasterxml.jackson.databind.DeserializationFeature;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.Test;

class GatewaySecretJsonTest {

    private final ObjectMapper mapper = new ObjectMapper()
            .configure(
                    DeserializationFeature.FAIL_ON_UNKNOWN_PROPERTIES, true);

    @Test
    void mapsSnakeCaseAndNestedObject() throws Exception {
        String body = """
                {
                  "client_id": "checkout-service",
                  "api_key": "test-only-key",
                  "connect_timeout_seconds": 15,
                  "enabled": true,
                  "retry_policy": {"max_attempts": 3, "backoff_millis": 250},
                  "allowed_regions": ["ap-southeast-1"]
                }
                """;

        GatewaySecret dto = mapper.readValue(body, GatewaySecret.class);
        assertEquals("checkout-service", dto.clientId);
        assertEquals(15, dto.connectTimeoutSeconds);
        assertEquals(3, dto.retryPolicy.maxAttempts);
        assertEquals("ap-southeast-1", dto.allowedRegions.get(0));
        assertNotNull(dto.apiKey);
        // Do not write the apiKey value to logs or snapshots.
    }
}
```

Here `GatewaySecret` is the `@JsonNaming` DTO from Section 5. `FAIL_ON_UNKNOWN_PROPERTIES` ensures the test rejects unexpected keys; this test does not prove that Spring Vault's internal mapper is configured identically.

### 10.2. Testing Failure Modes

| JSON Input | What to Observe |
|---|---|
| Rename `api_key` to `api-key` | Is it rejected or does `apiKey == null` happen? Validation must catch it |
| Omit `connect_timeout_seconds` | The DTO may receive `null`; the validator must reject it |
| `retry_policy` is a string instead of an object | The mapper must report a type error or the validator must reject it |
| Literal dotted key `retry_policy.max_attempts` | Must not be confused with nested object `retry_policy: {max_attempts: ...}` |
| New key `description` present | Verify strict/tolerant behavior against the contract |
| `"connect_timeout_seconds": "15"` | Verify consistency of numeric coercion rules |
| `"enabled": "true"` | Verify Boolean coercion rules |
| Both old alias and new key present | Must detect or resolve the conflict deterministically |
| `allowed_regions` contains a number or `null` | Mapping/validation must not silently accept invalid elements |

### 10.3. Integration Testing with Vault

A standalone `ObjectMapper` unit test is **not enough** to prove `VaultTemplate` uses the same mapper. Run integration tests against a test Vault instance:

1. Create a test KV v2 mount and a workload identity whose policy only permits reading the test path.
2. Store a secret with `snake_case` keys, nested objects, and collections using **dummy data**.
3. Use the application's actual `VaultOperations` and client configuration to call `kv.get(..., GatewaySecret.class)`.
4. Verify all camelCase properties are populated; test adding an unknown key to confirm strict/tolerant policy behavior.
5. Test missing required keys, wrong types, nonexistent paths, 403 denials, and connection errors; ensure clear error classification.

Avoid printing raw responses, DTOs, or tokens into assertion messages, snapshots, CI logs, or APM traces. When measuring latency or error counts, record only non-sensitive details.

## 11. Guide to Renaming Keys in a Running System

Suppose the system currently stores `dbPassword`, while the new standard requires `db_password`. Safe rollout steps:

1. **Audit the current contract:** check which applications read the key, whether via direct `Map.get(...)` or DTOs, and identify all client versions that must be supported.
2. **Choose the canonical name and compatibility rules:** for example, write only `db_password` after the cutover while readers temporarily accept `dbPassword` via an alias.
3. **Deploy compatible readers first:** add `@JsonAlias` or an adapter checking both names with an explicit rule when both appear.
4. **Update writers and stored data:** write using the new schema while preserving unrelated fields. For KV v2, review `put` vs. `patch` semantics before writing rather than assuming every API updates only a single key.
5. **Observe and verify:** confirm all workloads read successfully and logs contain only non-sensitive status; never record secret values in migration reports.
6. **Remove legacy compatibility:** once older clients reach end of life, remove aliases and legacy constraints, locking in the new schema with tests.

Do not use KV v2 version metadata as the sole substitute for a **schema version**. The storage version increments on every write even when key names stay unchanged. If needed, add a `schema_version` field to the **business data** along with an explicit rollout convention.

## 12. Common Issues and Diagnostics

| Symptom | Possible Cause | How to Investigate |
|---|---|---|
| DTO succeeds, but `apiKey == null` | JSON stores `api_key`, mapper ignores annotations/strategy, or key is missing | Inspect schema, annotations, active mapper, and validation |
| Jackson unit test passes, but Vault call still fails | Vault client uses a different converter or config is not attached to the client | Inspect the HTTP client used by `VaultOperations` and add an integration test |
| `retry_policy` maps, but `maxAttempts == null` | Nested DTO lacks a naming strategy or `@JsonProperty` | Check the nested class and actual JSON payload |
| Changing a shared `ObjectMapper` alters REST controllers unexpectedly | A single global mapper is shared across the app | Scope the converter to the Vault client or use DTO annotations |
| `@JsonAlias` makes it unclear which key won | Payload contains both old and new names | Inspect at the Map level and enforce a conflict rule |
| Raw KV v2 `VaultResponse.getData()` shows an extra `data` layer | KV v2 API envelope | Use `VaultKeyValueOperations` or unwrap the proper layer |
| Configuring `VaultCustomConversions` has no effect on typed KV `get` | Customizing the Repository mapper rather than the HTTP JSON mapper | Distinguish the two mechanisms and check which API is called |
| Secret reads succeed, yet client uses old credentials | DTO was cached in memory prior to rotation | Design an appropriate refresh strategy and account for lease/token lifecycles |

**Important:** a wrong field name is not a Vault policy 403 error, and an auth/policy failure is not a Jackson configuration bug. When catching exceptions, never turn either into an empty `Map` or DTO just to keep running. Renaming properties does not alter Vault policies, token lifetimes, or lease management.

## 13. Practice

### Exercise 1 — Mapping `kebab-case` to Java Properties

A KV secret contains:

```json
{
  "client-id": "billing-service",
  "api-token": "<secret-value>",
  "retry-limit": 4
}
```

Design `BillingSecretDto` with Java properties `clientId`, `apiToken`, and `retryLimit`. Choose whether to apply `@JsonProperty` or an appropriate naming strategy. Write a validator requiring a non-blank token and a retry limit in the range `1..8`. Explain why changing Java property names alone does not modify the stored secret.

### Exercise 2 — Nested Objects and Different Conventions

Given JSON:

```json
{
  "database": {
    "jdbc_url": "jdbc:postgresql://db.internal.example:5432/app",
    "pool_settings": {
      "max_size": 12
    }
  }
}
```

Build `DatabaseSecretDto` containing `DatabaseDto` and `PoolSettingsDto` so business code can read `dto.getDatabase().getPoolSettings().getMaxSize()`. Propose which classes need `@JsonNaming` or which `@JsonProperty` annotations are required. Do not treat `database.pool_settings.max_size` as a single flat key in JSON.

### Exercise 3 — Converter Configuration and Migration

In a unit test, an `ObjectMapper` configured with `SNAKE_CASE` reads `api_key` properly. When executed through `VaultTemplate`, `apiKey` remains `null`. Explain:

1. Why a standalone unit test is insufficient to verify that Vault's mapper is configured.
2. Which option has the smallest scope if only one DTO needs `snake_case`.
3. If `api_key` is renamed to `secret_key`, what behavior must be verified when both keys coexist.
4. Which data must never be written to logs during diagnostics.

**Suggested Answers:** (1) the Vault HTTP client may be using a different converter; (2) `@JsonProperty` or `@JsonNaming` on the relevant DTO; (3) precedence policy, conflict handling, and compatibility window; (4) secret payloads, tokens, passwords, private keys, entire DTOs/Maps, or exceptions containing sensitive values.

## 14. Key Takeaways

- Vault paths, JSON keys, and Java properties are **three independent concepts**. Naming strategies only handle name mapping at the data layer.
- For stable schemas, typed DTOs make Java code clearer and easier to test than passing `Map<String, Object>` across layers.
- `@JsonProperty` targets specific JSON names; `@JsonNaming` applies a shared convention; `@JsonAlias` accepts legacy names when **reading** during transitions.
- A standalone `ObjectMapper` does not automatically configure `VaultTemplate`; attach the right converter/client for your version, or prefer DTO annotations when sufficient.
- `VaultCustomConversions` serves Vault Repository mapping and should not be treated as a replacement configuration for typed KV `get` calls.
- Always validate required fields, nested objects, collections, numeric bounds, and unknown fields; successful mapping alone does not prove configuration is safe.
- Never log secrets while diagnosing mapping, authentication, policy, or rotation issues.

## References

- [Spring Vault — Introduction to VaultTemplate](https://docs.spring.io/spring-vault/reference/vault/imperative-template.html): `VaultOperations` and data-mapping infrastructure.
- [Spring Vault — `VaultKeyValueOperations` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/core/VaultKeyValueOperations.html): reading secrets by path and `Class<T>`.
- [Spring Vault — Vault Repositories / Object to Vault JSON Mapping](https://docs.spring.io/spring-vault/reference/vault/vault-repositories.html): `VaultConverter`, `SecretDocument`, and `VaultCustomConversions`.
- [Spring Vault — `VaultClients` API](https://docs.spring.io/spring-vault/reference/api/java/org/springframework/vault/client/VaultClients.html): configuring HTTP clients and JSON converters by version.
- [Jackson — Annotations](https://github.com/FasterXML/jackson-annotations/wiki/Jackson-Annotations): `@JsonProperty` and `@JsonAlias` behavior (for the corresponding Jackson version).
- [HashiCorp Vault — KV v2 API](https://developer.hashicorp.com/vault/api-docs/secret/kv/kv-v2): paths and `data`/`metadata` layers in KV v2 responses.
